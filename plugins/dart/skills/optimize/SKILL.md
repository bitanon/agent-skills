---
name: "optimize"
description: "Measured playbook for making a Dart hot path faster, VM first: what things cost, tricks that pay off, traps, and how to prove identical output. Read before optimizing, \"make it faster\", or \"push the algorithm further\"."
---

# Optimize: measured tricks, not folklore

**The VM comes first.** A change that makes the VM (AOT and JIT) faster
ships even if node or wasm slow down. Web builds must stay correct; web
speed decides only web-only code.

Numbers are AOT on an x64 desktop with Dart 3.14. Ratios carry across
machines, absolute speeds do not: re-measure. When a trick lands or fails,
add it here as the rule and one number, and put the full numbers in the
commit message. Keep this file short: the story of a change is not a rule.

## 1. Workflow

1. **Know which machine runs the code:** VM-only files, web-only twins and
   shared files answer to different measurements (section 14).
2. **Find the bound first.** Compare cycles per byte or per inner operation
   with a reference or a sibling routine. Far off means a stall: an
   allocation, a call not inlined, an interface call, a division, a
   dependency chain. Time what you cannot change (an SDK call, the output
   allocation): if that alone reaches the target, stop. To beat an SDK
   routine, read its source in the installed SDK (`lib/_internal/vm/lib`,
   `vm_shared/lib`): a member marked `@pragma("vm:recognized",
   "asm-intrinsic")` is hand-written machine code that Dart source may not
   match. `runtime/docs/pragmas.md` in the SDK repository lists every
   pragma the VM honours.
3. **Prototype in a scratch file** outside `lib/`: the current code, the
   variants, an equality check, then timing as a native exe (JIT ranks
   differently). It ranks only arithmetic-bound ideas: fed several list
   types, it measures interface calls.
4. **Confirm in the real build** against a baseline `git worktree` (never
   `git stash`), as the `benchmark` skill's part B says: the whole program
   inlines and types differently from a prototype.
5. **Prove identical output** (section 16), then run the repo's gates.

## 2. What things cost on the VM

| Operation | Cost |
|---|---|
| `x ~/ d`, `d` a variable | ~1.65 ns: a hardware `idiv` |
| `x ~/ d`, `d` a compile-time constant | ~0.8 ns: the VM multiplies |
| `(x * m) >>> e`, a multiply-shift | ~0.5 ns |
| `(x / d).toInt()` or `.floor()` | slower than `~/` |
| `a * b` of two `int`s | the low 64 bits only: nothing gives the high half |
| `double.toInt()` | a range check and a slow path: +0.2-0.4 ns |
| one loop pass | counter, compare and stack check: AOT does not unroll |
| a call that is not inlined | several ns, often more than the work |
| a `Uint8List` byte load with its bounds check | ~0.35 ns |
| a `sublist` or a new typed-data view | an allocation: never per block |
| `Uint64List.view` (plus `.buffer`) | ~10 ns: pays only from ~64 bytes |

## 3. Allocation and per-call setup

- **No allocation in the loop:** no per-block `sublist` or view; allocate
  work buffers once and swap references instead of copying (~10x for a
  memory-hard KDF).
- **At 10-32 bytes the setup is the cost, not the loop:**
  - a table built in a constructor held a 10-byte checksum to 42 Mbps; a
    `const` table gave 2.5 Gbps;
  - compute straight into an `int`, with no sink or digest object: 3.3x;
  - write into a `Uint8List(n)`, not `Uint8List.fromList([...])`: 1.9x.
    `fromList(constList)` of 192 elements took 790 ns, a loop 107;
  - a set literal outside `const` is built per call:
    `validateLength(name, key, {32})` 48 ns, `const {32}` 24,
    `key.length != 32` 14;
  - a new typed list costs by the bytes it zeroes, not by the count of
    lists: merging lists saves nothing.
- **Return what the caller would scan for:** the OR of the words a function
  packs makes the caller's all-zero test one instruction.
- **Build a derived table once, on first use, not per call** (section 12):
  built per call it broke even only at ~2 KiB of input.
- **Don't make a pass to size the output:** allocate for the common case
  and fix up the rare one (a decoder 2.1x, an encoder 1.3x).
- **Don't run a costly path on a sample's coin flip:** when a choice made
  on a sample sends the whole input down a slower path, require a margin
  (a sixteenth's lead kept every real win; a 0.2% lead doubled encode time).

## 4. Locals, not fields

- **Hoist state into `int` locals,** run the rounds on them, write back
  once: each field or list access in a round is a load and a bounds check.
  Field writes per input byte held a hash at 2 Gbps, against 2.64.
- **The input copy can be the bottleneck:** locals, a chunked copy
  (`setRange` for a `Uint8List` chunk, a byte loop otherwise) and a
  compress when the block fills gave 1.6-7x across a family of hashes.
- **Keep a bit reader as a window in locals,** refilled a byte at a time to
  at least 24 bits and kept below 2^31 (exact on dart2js): 1.6-1.75x over a
  reader object. Hand the position back to the reader for the last bytes.

## 5. List types and polymorphism

- **Every list class that reaches a loop makes `[]` an interface call.**
  Programs pass `Uint8List`, `List<int>` and `String.codeUnits` to the same
  code: branch on the type (`if (input is Uint8List)`) and give each loop
  one class (up to 1.8x). The typed branch can drop its `& 0xFF` masks.
- **`is Uint8List` does not fix a class:** a view is another one, so a
  program that hashes a view anywhere made `block[j]` a call in that
  branch too (a hash 1.3-2x slower, in a benchmark that passed no view).
  `ByteData` has one class: read blocks through `asByteData`, or from a
  buffer the object made itself.
- **Whole-program type flow decides it, so untouched code moves:** a mode
  fell to 0.87x when only other files changed. Pass a shared core only
  plain lists, never a view: copy each block into a plain `Uint32List(4)`.
- **An element of a list of lists has no known class:** a table builder
  passing a `List<Int64List>` element to a field multiply made it 9% larger
  for every caller. Use flat buffers read at an offset.
- **Keep different list classes in different loops** (2.83 to 3.77 Gbps),
  and **index separate lists, not one list with an offset** (four S-boxes
  in one list: ~4x slower on node, 6% on the VM).

## 6. Words, views and alignment

- **Copy once, then work on words:** copy the message into the output,
  transform it in place through a `Uint32List` view, the tail byte by byte
  (2.2x). XOR a short key by repeating it to lcm(keyLength, 4) bytes (7x).
- **Read words through a typed view, not `ByteData.getUintNN`** (+4-15% at
  large inputs). A view needs an aligned `offsetInBytes`: check once per
  call and copy otherwise. Views are little-endian on every VM target.
- **Below a few KB, `chunk.buffer.asByteData(offset, length)`** read with
  `getUint64(i, Endian.little)` beats a view by 8-16%: no setup. Never
  `ByteData.view`, which adds a call the VM does not inline. For big-endian
  words read little-endian and swap by mask and shift (bytes, pairs,
  halves): `Endian.big` swaps in more steps and lost 3-6%.
- **Align, then go wide:** bytes until `(offsetInBytes + i) & 7 == 0`, then
  a `Uint64List.view(buffer, 0, ...)`: +10% to 2x.
- **Process in place instead of copying blocks** (7.1 to 41 Gbps).
- **A view is not free at tiny sizes:** one more lazy view cost 4% at 10
  bytes and won 12% at 5 MB. Read unaligned constants once, into a typed
  copy (2-3% over `getUint64` per block).
- **Count operations, not element widths:** fewer operations on
  `Uint64List` limbs beat more on `Uint32List` limbs.
- **Never assemble words from raw `List<int>` values**
  (`m[i] ^ (m[i + 1] << 8)`): a value of 0x100 spills into the next byte.
  Copy into a `Uint8List` first.

## 7. Byte idioms

| Operation | Use | Measured |
|---|---|---|
| Copy `Uint8List` -> `Uint8List` | `setRange` | 3.7-9.8x faster than a loop |
| Copy from a plain `List<int>` | a loop | `setRange` lost 16-25%, `Uint8List.fromList` 1.7-1.9x |
| Fill a new `Uint8List` | nothing (it is zeroed); otherwise a loop | a loop beat `fillRange` by ~15% |
| Reverse bytes | a loop | `setRange(0, n, input.reversed)` was 26-42x slower |
| Collect chunks into bytes | a growing `Uint8List` or `BytesBuilder` | 17-25x faster than `List<int>.addAll` |

Any `Iterable` (`.reversed`, `.map`, `.skip`, `toList()`) in a byte path
costs an order of magnitude. On dart2js `setRange` lost 5-15% even between
`Uint8List`s: keep the loop in web-only code.

**Wiping a typed list:** a `Uint8List` of 56 bytes or more by `setRange`
from a block of zeros (at most 4 KiB, reused in steps): 2-27x a byte loop;
below that, 8 zeros a step. A `Uint32List` or `Uint64List` 8 words a step;
the zero block through a byte view wins only past ~1 KiB of 32-bit or
~4 KiB of 64-bit words. `fillRange` is 3-5x slower than a byte loop.

## 8. Inlining

- **`@pragma('vm:prefer-inline')` is a hint:** helpers called from a large
  function were not inlined in the full build, though a prototype inlined
  them (1.6 to 1.1 Gbps). Write the hot code of round functions out by
  hand.
- **Add `@pragma('dart2js:prefer-inline')`, and measure:** dart2js ignores
  the VM hint (shared loops 3-6x slower on node without it). It pays on
  round helpers and S-box lookups (1.1-9x), not on one-liners, and slowed a
  large helper over 64-bit register objects 8-10%. The VM ignores it.
- **A loop shared by two callers must inline, with every wrapper around
  it,** or its one copy sees both callers' list classes: a slicing-by-8
  loop ran 2.9 Gbps without the pragma and 9.1-10.5 with it; a wrapper
  that lost it made `List<int>` input 2.6-4.4x slower.
- **Constant arguments specialize, if the function inlines:** a routine
  taking a flag tied two hand-written copies, and a division by a constant
  argument folds to a multiply.
- **A large function inlined into a hot loop can lose:** a 2 KB field
  multiply inlined nine times a step made a ladder 7% slower.
- **Keep cold code out of line** with `@pragma('vm:never-inline')`: wipes
  and per-message `erase()` methods (inlined, one function grew 7x and a
  program 57 KB), and throws, in a function that returns `Never` (a decode
  loop 8-22% faster).
- **A small loop function may be inlined into some callers and not
  others:** compare code sizes (section 16). `vm:never-inline` leaves one
  copy, whose address decides its speed (1.35 to 1.54 ns a pass);
  `@pragma('vm:align-loops')` brought it back, and is safe.
- **`@pragma('vm:unsafe:no-interrupts')`** drops the stack check of every
  loop pass, through which the VM delivers messages and schedules its
  collector: only on functions that run for microseconds and allocate
  nothing. With `vm:align-loops` it gave 3-8% on tight multiply-and-add
  loops over limbs, and nothing where a pass does real work.

## 9. Arithmetic

- **Shift instead of dividing by a power of 2:** `x ~/ 256` also corrects
  for the sign; `x >>> 8` is one instruction (7-17%). Take the remainder
  with `x & (2^k - 1)`.
- **Divide by constants with a multiply-shift.** Find `(m, s)` by search,
  verify it exhaustively (or by `v * (m * d - 2^s) < 2^s`), and keep
  64-bit products off the web with `_web ? v ~/ d : (v * m) >>> s`.
  Splitting a chain of dependent divisions made an encoder 15-40% faster.
- **A divisor fixed for one call gets a reciprocal made once per call**
  (round-up method, checked at both ends of every quotient): 256 divisions
  297 to 175 µs; for 16 divisions it lost 1-4%.
- **All 64 bits are usable on the VM:** `int` wraps modulo 2^64 and `>>>`
  is unsigned, so a product may reach the sign bit, `a - b * c` is exact
  when the true result is small, and rotations need no mask. Write
  2^63 - 1 as `-1 >>> 1`: dart2js rejects a 64-bit literal even in code it
  never runs.
- **Keep 64-bit state in one `int` on the VM,** not two 32-bit halves (the
  web layout, in its own twin): 2.3 to 5.6 Gbps.
- **Break carry chains:** estimate the quotient from the limb alone and fix
  it up after adding the carry. Prove the fix-up bound; a `while` hides a
  missing proof.

  ```dart
  q = (l * m) >>> (64 - s);          // m = floor((2^64 - 1) / L)
  t = (l << s) - q * lp + carry;     // exact modulo 2^64
  if (t >= lp) { t -= lp; q++; }     // only this waits on the carry
  ```
- **Carry non-negative limbs with a mask** (`h1 += h0 >> 26; h0 &= mask`),
  not a rounded carry, and keep limbs in an `Int64List`: a ladder 9%
  faster. Masked limbs grow to twice the size: prove every sum of products
  below 2^63 by an interval analysis of the whole data flow. A limb that
  can go negative carries with `>>`, never `>>>`.
- **Several steps a pass (wavefront):** two or three steps on each value
  while it is in a register gave +30% and +50-75%; fusing 11 passes over
  the limbs of a ladder step into 3 gave 13-15%.
- **Maximize bits per operation** under the exactness limit
  (`s + bitLength(L) <= 63`), then back off one bit: at the limit one
  encoder ran at 2/3 speed.
- **64x64 -> 128 multiply, the `mulhu` carry chain:** `rl = la*lb;
  t = ha*lb + (rl >>> 32); w = (t & m32) + la*hb; hi = ha*hb + (t >>> 32)
  + (w >>> 32); lo = (w << 32) | (rl & m32)`. Return both results; never
  stash one in a top-level variable. It is for a few wide products, not
  the inner loop of a big number.
- **A big-number product: narrow limbs, late carries, several rows a
  pass.** `BigInt` uses a 64x64 -> 128 instruction Dart source cannot emit
  (0.55 µs a 1024-bit Montgomery product), in a time that follows its
  values. Constant-time Dart reaches 0.79-0.85 µs with: 28-bit limbs whose
  products add up in `Uint64List` slots for 64 rows before a carry moves
  (1.11 µs, against 1.8-2.1 for 32-bit limbs); four rows a pass (0.85); a
  square of its own (0.79); a masked read of a 16-entry table a limb at a
  time, masks in locals (658 to 173 ns). A 2048-bit RSA private-key
  operation 3.7 to 2.4 ms.
- **Write out the Montgomery arithmetic of a fixed modulus, by a script**
  that checks it against the generic loops. Scan by columns, each 32x32
  product adding its halves to two columns, so no carry chain waits; where
  -m^-1 mod 2^32 is 1 the reduction needs no multiply. A 384-bit multiply
  451 to 73 ns, add 44.8 to 17.6. Reach it by `identical(m, theModulus)`,
  and keep a test on the generic loops.
- **Slide a window over a public exponent:** up to 4 bits ending in a 1,
  over 8 odd powers (an ECDSA signature 0.32 to 0.26 ms). Only the
  exponent decides the branches, so the base may be secret.
- **Give each point operation its own formula:** a doubling formula instead
  of the complete addition of P to itself (1.53 to 1.30 µs), and a mixed
  addition for an affine point.
- **Tried and lost:** a reciprocal through `double`; a branchless fix-up
  where the branch is predictable; a sum of products instead of Horner's
  rule; columns summed in one register (25-30% slower); a square and its
  reduction in two passes (7%); 52-bit limbs through doubles (each
  `toInt()` checks its range); limbs as doubles on the VM (4x slower; they
  win on the web, section 14); a wider window whose table reads grow.

## 10. Masks and truncation

- **Typed stores truncate,** so `uint32list[j] = x` needs no mask,
  **except on dart2wasm through a view:** a `Uint8List` view over a
  `Uint32List` buffer stored an out-of-range value whole (a counter
  `c[15]++` carried into the next byte). Mask when storing through a view.
- **Keep every mask that guards an index:** a register that "should" fit
  can be wider than the table.
- **Rotations mask the intermediate value:**
  `((x << n) & _mask32) | (x >>> (32 - n))`.
- **Values used only through their low bits need no mask:** sums that feed
  only XORs, byte-masked indices and 32-bit stores.
- **Measure each redundant mask before dropping it:** dropping 16 cost ~2%
  in one round function and nothing in another.

## 11. Loop and round structure

- **Unroll by the rotation period and rotate the roles,** with no
  `h = g; g = f; ...` shuffle: a hash 783 to 1030 Mbps.
- **Write fixed step sequences out** with constant shifts and indices
  (1.93 to 2.18 Gbps). A `vm:prefer-inline` helper for one step, called
  with constant indices, compiles to the same code.
- **Let the compiler prove indices in range:** touch the last element once
  before the loop (`w[63]`) and bound the loop so `i + 7` is in range (+4%).
- **Where it cannot, `@pragma('vm:unsafe:no-bounds-checks')`.** It pays
  where an index is computed or moves by a variable step:

  | Where | Speedup |
  |---|---|
  | a decode loop; an encoder writing at `out[p++]` | 9-49%; 1.3-1.4x |
  | hashes and checksums: blocks in place, S-boxes, `m[s[k]]`, computed offsets | 1.05-1.64x |
  | entropy coders indexing tables by the bits they read | 1.04-1.21x |
  | AES and Twofish block functions, a 4-bit-table GHASH multiply | 4-13% |
  | modular arithmetic at three offsets; a 10-limb field arithmetic | 1.27-1.38x; 7.5-9% |
  | keystream rounds, other constant indices | 0-9% |
  | reads bounded before the loop; serial lookups whose latency hides the check; a loop around a call that has the pragma; a lattice base multiply | nothing, or 0-5% slower |

  A wrong index then corrupts memory instead of throwing. Use it only with
  a proof in a comment that holds for every list any caller can pass:
  - derive each index from lengths read once, never from values read twice
    (no pragma on a loop that counts in one pass and writes in another);
  - index with a counter below a length, not a for-in over the caller's
    list, whose iterator may yield more than its `length`;
  - check a caller's table with an `ArgumentError`, and a caller's offset,
    range or settable field with a `RangeError`, once per call
    (`(o | a | b) >= 0` and each `<= s.length - L`), thrown out of line;
  - prove each buffer's length from where it is made: touching the last
    element checks nothing under the pragma;
  - where the contract excludes some input, make it harmless: size every
    table an index can reach for any value (256 entries for a byte), so
    such input gives wrong output, never an access out of bounds.

  It acts only in AOT code, so also run `dart test -p vm -c exe`. It
  covers the indexing written in the marked function, wherever that is
  inlined, not code inlined into it: mark each function that indexes,
  prefer-inline helpers too. dart2js and dart2wasm ignore it.
- **Keep sentinels out of the fast path:** nest the fast path inside
  `if (ok)` (+5%) instead of testing a sentinel later (-3%).
- **Slice table-driven byte loops by 4 or 8** (2.1 to 7 Gbps at 1 KB; by 8,
  another 1.2-2.4x), and unroll the `List<int>` branch too.
- **Choose a table over per-bit branches:** a 4-bit table made a GF(2^128)
  multiply 3x faster; a masked constant-time bit loop 1.4x. Which ships is
  a security decision for the maintainer.
- **Branches almost never taken cost almost nothing:** accumulating error
  bits and testing once per run was 10-15% slower than one predicted
  `break` per item.
- **An inner loop per kind of item trades one input for another:** +10-17%
  on uniform input, -5-13% on input that changes kind every item.

## 12. Tables and constants

- **A `const` table is in memory from the start, a `final` one from its
  first read.** Tree shaking drops constants only unreachable code reads;
  the rest load with the program (~24 bytes an entry of 32 bits: 8,192
  CRC-64 entries cost 188 KiB at startup). A top-level or static `final`
  costs its slot until first read; `late` changes nothing there.
- **Build a large table that follows from a few constants on first use,**
  into a typed list in a top-level or static `final`: a CRC table by
  doubling from 8 entries, an S-box table from the S-box and its linear
  map. The typed list also reads faster than a `const List<int>` (1.1-1.26x
  for CRC-16, 6.6% for field limbs). Don't inline the builder. Small
  tables, and tables that follow from no rule, stay `const`.
- **A `const` list of 64-bit values is boxed,** up to 5x slower: use an
  `Int64List` built on first use (CRC-64 2.5x over 32-bit pairs).
- **Multiply a fixed point through a table of its multiples:** rows of 8
  with 4 doublings between them (65.6 to 24.7 µs), or a comb of signed
  digits with no doubling (0.85 to 0.25 ms). Each digit reads its whole
  row under masks and negates under a mask: no time or index depends on
  the scalar.
- **Count the calls a table built on first use needs to pay back,** in
  fresh processes, and cut its build (one shared inversion for all
  entries: 321 to 166 µs, paying from the 6th call instead of the 9th).
- **Declare no other global** in a library that applications ship: no
  `var`, no `late` without `final`, no `final` that caches a result, a
  buffer or state between calls. A dev-only tool may keep global state.
- **Generate tables, never type them:** a script prints the table and
  checks its first rows against a reference.

## 13. Strings and BigInt

- **`String.fromCharCodes` is fast only from a `Uint8List`** (~0.05 ns a
  unit). From a `Uint16List` or `List<int>` it scans first (2.2-4.8 ns a
  unit), and other typed lists take the `Iterable` path (15 ns). Keep
  ASCII and Latin-1 output in a `Uint8List`, switching to a `Uint16List`
  at the first wider unit (4x). One typed list and one `fromCharCodes`
  beat `StringBuffer.writeCharCode` 2-2.5x.
- **An SDK routine with a native fast path may be unbeatable:**
  `utf8.decode` won below ~100-250 bytes. Time it first, and delegate the
  sizes where it wins.
- **`BigInt.toRadixString(16)` costs ~45 ns a byte.** To get bytes out,
  split in halves down to ~96-byte leaves, then peel 48 bits a step with a
  mask built once: 6-11x.

## 14. The web

**dart2js** (node):

- Integers are doubles: exact below 2^53, and bitwise operators see only
  the low 32 bits. Past 2^32 use `x * 2^s`, not `x << s`, and `x ~/ 2^w`,
  not `x >>> w`, for a carry sum.
- **Bitwise results are unsigned:** `-1 | x` is 4294967295, so a `>= 0`
  test passes bad values. Test the bit: `(v & 0x80000000) == 0`. Never
  fold a range check into a shift of a value that may be negative;
  subtracting after the bitwise operations is safe.
- **Range checks by OR miss high bits:** `(x0 | x1) & ~0x7F` passes
  2^32 + 0x30. Guard with `(!_web || x0 * x0 + x1 * x1 < bound)`.
- `x ~/ d` on operands above 2^31 takes a slow path.
- **A cast to a generic type is checked on every call** (`out as O`,
  `out as List<int>`: 15-30 ns). Move a cast that cannot fail alone into
  a helper marked `@pragma('dart2js:as:trust')` and both prefer-inline
  pragmas, never the whole method. The VM still checks it.
- **Never `BigInt` in a hot path:** 16-bit limbs below 2^53 were ~15x
  faster. For big numbers, limbs as doubles in a `Float64List`, as wide
  as the sums allow (20 bits up to 8192-bit numbers), with the carry by
  `(x * 2^-w).floorToDouble()`: a 1024-bit product 16.4 to 5.7 µs.
- **64-bit registers as a class** (hi/lo fields) were 1.5-1.9x faster than
  helpers over a `List<int>`; allocate them in the constructor.
- **Long unrolled loop bodies make V8 bimodal** (fast or 2x slow per
  process), or unoptimized (10x). Run node benchmarks in 6+ processes;
  keep the loop in web-only code.
- **dart2js's `Stopwatch` steps by 1 ms on node** unless the program is
  loaded from a wrapper that sets `globalThis.window = globalThis`
  (microbench's runner does). A compiled `main(args)` gets no arguments:
  use `dart compile js -Dname=value`.
- **Plain Node 20 has no `self`:** a program that reaches
  `Random.secure()` crashes under `node`. Benchmark with explicit seeds.

**dart2wasm** (Chrome, `dart test -P wasm`):

- It has 64-bit integers, but code selected on `dart.library.js_interop`
  sends it down the web path.
- Its numbers swing with code shape: trust only end-to-end A/B runs of the
  public API, and gate a wide path on the input length.
- Stores through views do not truncate (section 10).

**Selecting code per platform:**

- `identical(1, 1.0)` is a constant every compiler folds, true only on
  dart2js: `_web ? exact : fast` costs nothing on the VM.
- A web path longer than a line goes in its own file, a `_64bit`/`_32bit`
  twin chosen by a conditional import on `dart.library.js_interop` (true
  on dart2js and dart2wasm), so a VM test can run both.
- **The analyzer and dartdoc read only the default file** of a conditional
  import: make the full API the default
  (`export 'x.dart' if (dart.library.js_interop) 'x_js.dart';`).
- **A VM-only API** (one using `Uint64List`) gets an empty stub on the web
  and its tests a file with `@TestOn('vm')`: dart2js rejects a file that
  names the missing type even when the test is skipped.

## 15. Benchmarking traps

The `benchmark` skill holds the procedure. These decide what a measurement
measures.

- **Three sizes:** large (1-2 MB), 1 KB, and the tiny inputs of keys,
  MACs and IDs. A win at large that loses at tiny is a trade-off for the
  maintainer.
- **Test the input type the API passes** (a `String` API hands the loop
  `codeUnits`), the same for every compared library.
- **A one-algorithm exe is monomorphic; real programs are not** (one call
  with another list type: 1.8x slower). Add a mixed-type call before
  measuring, and verify in a separate exe.
- **A small exe can invert a short-input result:** decide short inputs in
  the full program.
- **Adding variants shifts a program ~10%:** compare within one program,
  alternate the order and pool processes.
- **Measure the harness** (an empty closure costs ~1.3 ns a run), and
  consume results cheaply (`.length`).
- **Constant or cyclic inputs hide data-dependent branches** (306 Mbps on
  one message, 194 over 16): time realistic mixes.
- **Build inputs lazily,** or GC charges the libraries that allocate.
- **Equality first, timing second:** a wrong constant can give correct
  output through a fix-up path, only 30x slower.
- **Realistic parameters:** KDFs at the presets users pick.

## 16. Proving it

- **Output must be byte-identical,** with expected values from an external
  reference or the baseline build, never from the new code: vectors, a
  differential test against a reference package, and for a web twin a VM
  test against the VM path.
- **A differential dump catches what tests miss:** one hash per routine
  over lengths 0..300 plus odd large sizes, with input as `Uint8List`,
  views at offsets 1-7, and `List<int>` holding values outside 0..255,
  run in both builds and diffed. Check that the hashes are diverse.
- **Prove a loop body exhaustively through a step function:** copy one
  step of the old and the new body into pure functions and compare them
  over every input that matters (2^28 steps take seconds natively), on
  node too. Then fuzz the whole routines for the glue.
- **Cover every new path:** list types, byte offsets 0-7, lengths on both
  sides of every threshold. A rare branch needs a fixed input, found by
  brute force with an instrumented scratch copy. To see which tests reach
  a line, add `throw StateError('PROBE');`, run, and restore.
- **Prove what a change reaches by its code:** compile AOT before and
  after with
  `--extra-gen-snapshot-options=--print-instructions-sizes-to=sizes.json`
  and compare each function's size. Code the program never reaches is
  compiled away: measure such a path in a small program fed from `args`.
- **Run node and wasm for shared and web code:** `dart test -p node`, then
  `dart test -P wasm` on its own. A vector test tagged `vm-only` makes
  node green by skipping.
- **Coverage stays at 100%** (the `testing` skill), never at the cost of
  speed and never through an ignore comment on a reachable path.
- **Windows:** `dart` is a `.bat` shim, so `cmd` mangles `^`, `!` and `>`
  in `--name` regexes. Use plain alternations of substrings.

## 17. In this repo

Read `.claude/optimize-notes.md` at the repository root when it exists: the
repository's own files, conventions, commands and open leads. Where it and
this file disagree, the repository's notes win.
