---
name: "optimize"
description: "Measured playbook for making a Dart hot path faster, VM first: what things cost, tricks that pay off, traps, and how to prove identical output. Read before optimizing, \"make it faster\", or \"push the algorithm further\"."
---

# Optimize: measured tricks, not folklore

**The VM comes first.** A change that makes the VM (AOT and JIT) faster
ships even if node or wasm slow down. Web builds must stay correct; web
speed decides only web-only code.

Numbers are AOT on an x64 desktop with Dart 3.14 unless noted. Ratios carry
across machines better than absolute speeds, so re-measure before relying
on one. **Add to this file** when an optimization lands or fails: the
trick, the delta per input size, the runtime and CPU architecture. Put the
numbers in the commit message too; `Optimize HMAC runtime` alone loses the
lesson.

## 1. Workflow

1. **Know which machine runs the code:** VM-only files, web-only twins and
   shared files answer to different measurements (section 14).
2. **Find the bound first.** Convert throughput to cycles per byte or per
   inner operation and compare with a reference or a sibling routine. Far
   off means a stall: an allocation, a call not inlined, an interface call,
   a division, a dependency chain. Time what you cannot change (an SDK
   call, the output allocation): if that alone reaches the target, stop.
   When an SDK routine is the one to beat, read how it is built. The
   installed SDK ships its library sources (`lib/_internal/vm/lib` and
   `vm_shared/lib`): a member marked `@pragma("vm:recognized",
   "asm-intrinsic")` is hand-written machine code, which may use
   instructions no Dart source compiles to (section 9), and
   `runtime/docs/pragmas.md` in the SDK repository lists every pragma the
   VM honours.
3. **Prototype in a scratch file** outside `lib/`: `v0` (the current code),
   the variants, an equality check, then timing, as a native exe (JIT ranks
   differently). It ranks only arithmetic-bound ideas: fed several list
   types, it measures interface calls.
4. **Confirm in the real build** against a baseline `git worktree` (never
   `git stash`), both sides compiled with aligned loops and each measured
   once over pooled processes, as the `benchmark` skill's part B says: the
   whole program inlines and types differently from a prototype.
5. **Prove identical output** (section 16), then run the repo's gates.

## 2. What things cost on the VM

| Operation | Cost |
|---|---|
| `x ~/ d`, `d` a variable | ~1.65 ns: a hardware `idiv`, even for small `d` |
| `x ~/ d`, `d` a compile-time constant | ~0.8 ns: the VM multiplies |
| `(x * m) >>> e`, a multiply-shift | ~0.5 ns |
| `(x / d).toInt()` or `.floor()` | slower than `~/` |
| `a * b` of two `int`s | the low 64 bits only: no member gives the high half |
| `double.toInt()` | a conversion, a range check and a slow path: +0.2-0.4 ns over the multiply it follows |
| one loop pass | its counter, compare and stack check, every pass: the AOT compiler does not unroll |
| a call that is not inlined | several ns, often more than the work |
| a `Uint8List` byte load with its bounds check | ~0.35 ns per byte, whatever the unroll |
| a `sublist` or a new typed-data view | an allocation: never per block |
| `Uint64List.view` (plus `.buffer`) | ~10 ns of setup: pays only from ~64 bytes |

## 3. Allocation and per-call setup

- **No allocation in the loop.** Dropping a per-block `sublist(0)` copy and
  per-block views, allocating work buffers once and swapping references
  instead of copying made a memory-hard KDF ~10x faster. Reuse buffers and
  views that live as long as the object.
- **At 10-32 bytes the setup is the cost, not the loop:**
  - a 256-entry table built in a constructor (~1.9 us) held a 10-byte
    checksum to 42 Mbps; a `const` table gave ~2.5 Gbps;
  - a result computed straight into an `int`, without a sink, a digest
    object and a byte list to decode again, went from 1.45 to 4.75 Gbps at
    10 bytes;
  - `Uint8List.fromList([h >>> 56, ...])` builds a growable list first:
    writing into a `Uint8List(n)` byte by byte went from 670 to 1270 Mbps
    at 10 bytes;
  - `Uint8List.fromList(constList)` of 192 elements took ~790 ns
    (`setRange` and `setAll` the same), a plain loop 107 ns; 8 are fine;
  - a set literal outside a `const` context is built on every call: a
    length check and copy, `validateLength(name, key, {32})`, took 48 ns,
    24 with `const {32}` and 14 with `key.length != 32`;
  - per-instance state beats per-call setup and lets the class stay
    `const`;
  - a new typed list costs by the bytes it zeroes, not by the count of
    lists: three lists of a key took 12.7 ns and one list of 124 words
    19 ns, so merging them saved nothing, and growing one to 60 words cost
    3-8 ns a key.
- **Return what the caller would scan for.** A function that packs its
  output from words can return their OR, so the caller's all-zero test
  costs one instruction, not a pass over the bytes (23 ns as a 32-byte
  loop, 8 written out).
- **Build a derived table once, not per call** (section 12). Slicing tables
  built per call into an `Int64List` (~2 us) took 5 MB from 5.6 to 14 Gbps
  but 1 KB from 5.6 to 2.2 (break-even ~2 KiB); built on first read into a
  `static final`, they took 1 KB from 6.2 to 15 Gbps.
- **Don't make a pass just to size the output.** Allocate for the common
  case and fix up the rare one (trim, or recount only when it occurs):
  dropping counting passes made a decoder 2.1x and an encoder 1.3x faster.
- **Don't run a costly path on a sample's coin flip.** When a choice made
  on a sample sends the whole input down a slower path, require a margin:
  a compressor whose costlier candidate won a 16 KiB sample by 0.2% ran it
  on the whole block, doubled its encode time and still lost by 28%.
  Requiring a sixteenth's lead kept every input where that candidate
  really won (leads of 7-29%) at the same size.

## 4. Locals, not fields

- **Hoist state into `int` locals** in the hot method, run the rounds on
  them, write back once: each field or list access in a round body is a
  load and a bounds check.
- **Field writes per input byte are expensive:** updating position, length
  and start fields per byte held a hash at 2 Gbps; locals with an inner
  copy loop gave 2.64. Constructor loops too: padding loops reading two
  `late final` fields per byte took 2851 ns a call; on locals, 1883.
- **The input copy can be the bottleneck.** Copying input into the block
  buffer byte by byte through a field `pos++` cost more than the
  compression. Locals, a chunked copy (`setRange` for a `Uint8List` chunk,
  a byte loop otherwise) and a compress when the block fills gave 1.6-7x
  across a family of hashes, at every size.
- **Keep a bit reader in locals, refilled a byte at a time.** Entropy
  decoders that read each code through a reader object (a position field,
  up to four byte loads a read) ran 1.6-1.75x slower than a window in
  locals: the bits above a byte position, refilled a byte at a time to at
  least 24, so two codes of up to 12 bits decode per refill, and below
  2^31, so exact on dart2js. Run the window while enough whole bytes
  remain, then hand the position back to the reader for the last ones.

## 5. List types and polymorphism

- **Every list class that reaches a loop makes `[]` an interface call.**
  Programs pass `Uint8List`, plain `List<int>` and `String.codeUnits` to the
  same code, so branch on the type and give each loop one class: a
  `block is Uint8List` branch took a 10-byte hash from 67 to 91 Mbps, and a
  second copy of an encoder loop under `if (input is Uint8List)` won back
  1.8x lost to a mixed-type call. That branch can drop its `& 0xFF` masks
  (+3%).
- **Whole-program type flow decides it, so untouched code moves:** a
  block-cipher mode reading its message byte by byte fell to 0.87x when
  only other files changed. Reading the input once and working on words
  (section 6) was 1.2-1.3x faster and stable.
- **Pass a shared core only plain lists.** One block-cipher mode that gave
  the block function shared by every mode a view of its message made that
  function polymorphic, and every mode benchmarked after it slowed down.
  Copying each block into a plain `Uint32List(4)` took the geomean of 42
  cells from +1.1% to -2.3% against the previous release.
- **An element of a list of lists has no known class.** A run-once table
  builder that passed a field multiply an `Int64List` taken from a
  `List<Int64List>` made that multiply 9% larger in machine code (2028 to
  2204 bytes) and the square 3%, for every caller, the hot ones too. Flat
  buffers read at an offset, copied into lists the builder made with
  `Int64List(10)` before each call, restored both.
- **Keep different list classes in different loops:** one loop over a
  `List<int>` field holding either a `const` table or a generated
  `Uint32List` ran 2.83 Gbps; a loop per class, 3.77.
- **Index separate lists, not one list with an offset:** four 256-entry
  S-boxes read from one list as `s[0x100 | x]` or `s[0x100 + x]` were ~4x
  slower on node and ~6% on the VM than four views read as `s1[x]`.

## 6. Words, views and alignment

- **Copy once, then work on words.** For a keystream or one-shot transform,
  copy the message into the output (`setRange` for a `Uint8List`, a byte
  loop otherwise), then transform it in place through a `Uint32List` view,
  the tail byte by byte: 2.2x for a stream cipher. XOR a short key a word
  at a time by repeating it to lcm(keyLength, 4) bytes: 7x.
- **Read words through a typed view, not `ByteData.getUintNN`** (+4-15% at
  large inputs). A view needs a word-aligned byte offset: check
  `offsetInBytes` once per call and copy otherwise (copy plus aligned path
  measured the same as `getUint64` in place, so no third path). Views use
  host byte order, little-endian on every VM target.
- **Below a few KB, `asByteData` beats a view:** on AOT,
  `chunk.buffer.asByteData(chunk.offsetInBytes, chunk.length)` read with
  `getUint64(i, Endian.little)` is one unaligned load, with no alignment
  step or view per call. In a table-driven checksum it beat an aligned
  `Uint64List` view by 8-16% at 64-255 bytes and 7.5% at 1 KB, and tied at
  2 MB. Avoid `ByteData.view`: it adds a call the VM does not inline.
- **Align, then go wide.** For byte-at-a-time state machines, run bytes
  until `(offsetInBytes + i) & 7 == 0`, then read a
  `Uint64List.view(buffer, 0, ...)` (offset 0 is always aligned): +10% to
  2x. For scans, align with no per-byte prologue and test 8 words per
  branch (+13%).
- **Process in place instead of copying blocks:** reading stripes straight
  from a `Uint8List` input took a hash from 7.1 to 41 Gbps.
- **A view is not free at tiny sizes:** one more lazy view per object cost
  4% at 10 bytes and won 12% at 5 MB. Where compute dominates (a
  permutation-based hash), an in-place word XOR gained nothing.
- **Read unaligned constants once:** a typed copy made on first use (one
  `setRange`) beat `getUint64` per block by 2-3%.
- **Count operations, not element widths:** `Uint64List` limbs with fewer
  operations beat `Uint32List` limbs with more, and a memory-hard KDF got
  faster with its memory in a `Uint64List`.
- **Never assemble words from raw `List<int>` values:**
  `m[i] ^ (m[i + 1] << 8) ...` lets a value of 0x100 spill into the next
  byte, where a typed store keeps only the low byte. Copy into a
  `Uint8List` first.

## 7. Byte idioms

| Operation | Use | Measured |
|---|---|---|
| Copy `Uint8List` -> `Uint8List` | `setRange` | 3.7-9.8x faster than a loop |
| Copy from a plain `List<int>` | a loop | `setRange` lost 16-25%; `Uint8List.fromList` was 1.7-1.9x slower from 16 B to 1 MB, for growable, fixed and `codeUnits` lists |
| Fill a new `Uint8List` | nothing (it is zeroed); otherwise a loop | a loop beat `fillRange` by ~15% |
| Reverse bytes | a loop | `setRange(0, n, input.reversed)` was 26-42x slower |
| Collect chunks into bytes | a growing `Uint8List` or `BytesBuilder` | 17-25x faster than `List<int>.addAll` then `Uint8List.fromList` |

Any `Iterable` (`.reversed`, `.map`, `.skip`, `toList()`) in a byte path
costs an order of magnitude. On dart2js `setRange` lost 5-15% even between
`Uint8List`s; keep the loop in web-only code.

**Wiping a typed list in use:**

- **`Uint8List`:** `setRange` from a per-call block of zeros (at most
  4 KiB, reused in steps) beat one byte a step 1.7x at 57 bytes, 2-4x at
  64-128, 9x at 1 KiB and 27x at 64 KiB; `fillRange` was 3-5x slower than
  the byte loop. Below ~56 bytes the block's ~18 ns does not pay: store 8
  zeros a step (1.5-1.8x the byte loop from 16 bytes).
- **`Uint32List` or `Uint64List`:** storing 8 words a step, with no view or
  block, beat the block through a `Uint8List` view 3-5.4x at 8 words and
  2.1x at 64; the block wins past ~1 KiB of 32-bit or ~4 KiB of 64-bit
  words (1.55x at 1 MiB). The block was 7-8x faster than a one-word loop or
  `fillRange` at 256 B-1 KiB, and 60x `fillRange` at 4 KiB. At 46 MB
  memory bounds them all (within 20%).

## 8. Inlining

- **`@pragma('vm:prefer-inline')` is a hint.** In the full build, helpers
  called from a large function inlined twice were *not* inlined, though a
  prototype inlined them (1.6 to 1.1 Gbps until written out by hand); a
  rotation helper in a round loop ran 1.63 Gbps in a small exe and 2.64 in
  a large one. Write the hot code of round functions out by hand.
- **Add `@pragma('dart2js:prefer-inline')`, and measure.** dart2js ignores
  the VM hint: shared loops with only the VM pragma ran 3-6x slower on node.
  It pays where dart2js does not inline on its own (round helpers 1.1-9x,
  S-box lookups 3.4-3.8x), changed nothing on one-line helpers, and slowed
  a large helper over 64-bit register objects 8-10%. The VM ignores it
  (section 16 shows how to check).
- **A loop shared by two callers must inline**, or its one copy sees both
  callers' list classes and every `[]` is an interface call: a slicing-by-8
  checksum loop ran 2.9 Gbps without `prefer-inline` (slower than the byte
  loop it replaced) and 9.1-10.5 with it. **So must every wrapper around
  it:** a public byte-to-words function that lost the pragma made
  `List<int>` input 2.6-4.4x slower at every size, and thin entry points
  with a constant flag lost 10-23%.
- **Constant arguments specialize, if the function inlines.** A routine
  taking a value one caller passes as `0` tied two hand-written copies once
  inlined (4% slower without the pragma). Divisions by a constant argument
  fold to multiplies: +8% at 32 bytes, a few percent lost at large sizes.
  Measure each side.
- **A large function inlined into a hot loop can lose:** inlining a 2 KB
  field multiply and a 1.3 KB square into the loop that calls them nine
  times a step made an elliptic-curve ladder 7% slower.
- **Keep cold code out of line,** in a `@pragma('vm:never-inline')`
  function. Wipe loops and per-message `erase()` methods there cost no
  speed; inlined, they made a decrypt function 4x and a stream-chunk
  function 7x larger, and a program with every AEAD 57 KB larger. A throw
  goes in one that returns `Never`: a validator was inlined several times
  per loop pass, each copy building a `FormatException` with an
  interpolated message, and moving the throws out made its decode loop
  8-22% faster. On a function the VM already kept out of line, the pragma
  changed nothing.
- **A small loop function may be inlined into some callers and not
  others,** so the same loop runs from several addresses. Compare code
  sizes (section 16) to see it. `@pragma('vm:never-inline')` leaves one
  copy, but at an address that decides its speed: a timing loop calling one
  method per pass took 1.54 ns a pass out of line, against 1.35 inlined;
  adding `@pragma('vm:align-loops')` brought it back to 1.36.
- **Two loop pragmas, for a function that is only tight loops.**
  `@pragma('vm:align-loops')` aligns every loop header of the function (to
  32 bytes on x64 and arm64) and is safe: it gives each build what an
  aligned benchmark build measures. `@pragma('vm:unsafe:no-interrupts')`
  drops the stack check of every loop pass, through which the VM delivers
  messages and schedules its collector, so keep it to functions that run
  for microseconds and allocate nothing. On multiply-and-add loops over
  limbs, each alone gave 0-3% and the two together 3% on a product and
  7-8% on a square. Where a loop body does real work per pass (a hash
  round, a field multiply written out), neither changed anything.

## 9. Arithmetic

- **Shift instead of dividing by a power of 2.** `x ~/ (1 << k)` also
  corrects for the sign; `x >>> k` is one instruction (7-17% from `~/ 256`
  to `>>> 8` alone). `x * 256` already compiles to a shift; take the
  remainder with `x & (2^k - 1)`.
- **Divide by constants with a multiply-shift.** Find `(m, s)` by search,
  verify it exhaustively (or by `v * (m * d - 2^s) < 2^s`), and keep 64-bit
  products off the web with `_web ? v ~/ d : (v * m) >>> s`, which every
  compiler folds. Splitting a five-digit chain of dependent divisions
  (`~/ 7225`, then 3 + 2 digits) made an encoder 15-40% faster.
- **A divisor fixed for one call gets a reciprocal made once per call.**
  Format-preserving encryption divides by its radix many times a call: a
  reciprocal by the round-up method, checked at both ends of every
  quotient for every radix the API takes, took 256 numerals of radix 256
  from 297 to 175 µs. For 16 divisions a call it lost 1-4%: making it
  costs more than a few hardware divides. A value that fits in 31 bits
  stays one `int`, with no limbs: 16 digits 1.60 to 1.15 µs.
- **All 64 bits are usable on the VM.** `int` wraps modulo 2^64 and `>>>`
  is unsigned, so a product may reach the sign bit and still shift
  correctly, `a - b * c` is exact modulo 2^64 when the true result is
  small, and 64-bit rotations need no mask. Write 2^63 - 1 as `-1 >>> 1`:
  dart2js rejects a 64-bit literal even in code it never runs.
- **Keep 64-bit state in one `int` on the VM,** not in two 32-bit halves
  (the web layout, kept in its own twin): a 64-bit checksum went from 2.3
  to 5.6 Gbps (1.2 to 3.8 at 10 bytes).
- **Break carry chains.** `x = limb * c + carry; carry = x ~/ L` waits on
  each division. Estimate the quotient from the limb alone and fix it up
  after adding the carry:

  ```dart
  q = (l * m) >>> (64 - s);          // m = floor((2^64 - 1) / L)
  t = (l << s) - q * lp + carry;     // exact modulo 2^64
  if (t >= lp) { t -= lp; q++; }     // only this waits on the carry
  ```

  **Prove the fix-up bound; don't loop.** A `while` hides a missing proof.
- **Carry non-negative limbs with a mask.** `h1 += h0 >> 26; h0 &= mask`
  (3 operations) in place of a rounded carry
  (`c = (h0 + 2^25) >> 26; h1 += c; h0 -= c << 26`, 5) gave a 10-limb field
  arithmetic 6% in a prototype, and limbs in an `Int64List` instead of an
  `Int32List` 3%; together they made an elliptic-curve ladder 9% faster,
  its squares 23%. Masked limbs grow to twice the rounded size: prove that
  every sum of products stays below 2^63 by an interval analysis of the
  whole data flow, repeated until the ranges stop growing. A limb that can
  go negative still carries with `>>`, never `>>>`.
- **Several steps a pass (wavefront):** applying two or three steps to each
  value while it is in a register saves loads, stores and bounds checks and
  overlaps dependency chains (+30% with 2 steps, +50-75% with 3). Fusing
  the 11 passes over the limbs in a ladder step (swaps, additions and
  subtractions, a small multiply) into 3 made the ladder 13-15% faster.
- **Maximize bits per operation** under the exactness limit
  (`s + bitLength(L) <= 63`), then back off one bit: at the limit, one
  encoder ran at 2/3 speed. Schedule an odd, empty step where there is no
  work yet instead of guarding a shift by 64 in the hot loop.
- **64x64 -> 128 multiply: the `mulhu` carry chain.** `rl = la*lb;
  t = ha*lb + (rl >>> 32); w = (t & m32) + la*hb; hi = ha*hb + (t >>> 32)
  + (w >>> 32); lo = (w << 32) | (rl & m32)` has no intermediate overflow
  and beat summing the middle terms by 9-10%. Return both results directly;
  never stash one in a top-level variable.
  It costs four multiplies and their carries a product, so it is for a few
  wide products, not for the inner loop of a big number: there, narrower
  limbs with late carries win (next).
- **A big-number product in Dart: narrow limbs, late carries, several rows
  a pass.** The SDK's `BigInt` multiplies 64-bit words by a 64x64 -> 128
  instruction in hand-written loops (0.55 µs a 1024-bit Montgomery
  product), which Dart source cannot emit, and its time follows its
  values. What reaches 0.85 µs, in a time fixed by the length:
  - limbs of 28 bits, whose products of 56 bits add up in the 64-bit slots
    of a `Uint64List` for 64 rows before any carry moves: 1.11 µs, against
    1.8-2.1 for 32-bit limbs with a carry at every step;
  - two rows a pass (the second row's Montgomery factor is taken once the
    first has reached its slot), which halves the stores: 1.11 to 0.97;
    four rows, with the first four slots written out: 0.85;
  - a square of its own, each product of two different limbs made once and
    doubled, in the same four-row pass: 0.79;
  - a masked read of a 16-entry table a limb at a time, with one store for
    the 16 reads and the masks in locals, instead of an entry at a time:
    658 to 173 ns for 37 words, 8% of a 2048-bit RSA private-key
    operation.
  Together they took that operation from 3.7 to 2.4 ms, 1.65 times
  `BigInt.modPow`'s; its public operation, nearly all squares, is 20%
  faster than `BigInt`'s.
- **Write out the Montgomery arithmetic of a fixed modulus, by a script.**
  For a 384-bit prime in 32-bit limbs, a script wrote out the multiply, the
  square, the addition and the subtraction, and checked each against the
  generic loops over 200,000 inputs and the edge values. The generic class
  reaches them by `identical(m, theModulus)`, and its multiply sends
  `a == b` to the square. The product scans columns: each 32x32 product
  adds its low half to its column and its high half to the next, so no
  carry chain waits, and the columns stay below 2^37. Where -m^-1 mod 2^32
  is 1, the Montgomery factor of a column is its low word, and its multiple
  of m adds or subtracts it at a few fixed columns, with no multiply.
  Multiply 451 to 73 ns, square 49-52, add 44.8 to 17.6, subtract 32.7 to
  13.8; a modulus of no such form (a curve order) 431 to 118 ns. Other
  moduli keep the loops, so test the loops with one.
- **Slide a window over a public exponent.** A power bit by bit costs a
  square per bit and a multiply per 1 bit, and an inverse by Fermat has
  nearly all ones. A window of up to 4 bits that ends in a 1, over 8 odd
  powers made first, costs one multiply a window: an ECDSA signature 0.32
  to 0.26 ms, a verification 1.01 to 0.94. Only the exponent decides the
  branches, so the base may be secret.
- **Give each point operation its own formula.** On an elliptic curve, a
  doubling by an exception-free doubling formula instead of the complete
  addition of P to itself took 1.53 to 1.30 µs, and an addition of an
  affine point saves a multiply and the work of its Z.
- **Tried and lost for big numbers:** columns summed in one register, with
  no store in the inner loop (25-30% slower: every add waits for the one
  before); the square first and its reduction after, in two passes (7%
  slower than one pass); limbs of 52 bits, the low half of a product from
  the integer multiply and the bits above from a multiply of doubles put
  right by one known bit (exact, but 1.5-1.7 ns a product where 1.18 broke
  even, as each `toInt()` checks its range); limbs as doubles (4x slower
  than integers on the VM, though they win on the web, section 14); a
  wider window where each table read grows with it.
- **Tried and lost:** a reciprocal through `double`; a branchless fix-up
  where the branch is predictable; a sum of products instead of Horner's
  rule for 5 digits; multiplying each output limb's wrapped terms by 19
  instead of the scaled inputs (`19 * g1`) once, to keep fewer values live
  (4% slower).

## 10. Masks and truncation

- **Typed stores truncate,** so `uint32list[j] = x` needs no
  `& 0xFFFFFFFF`, **except on dart2wasm through a view:** a `Uint8List` view
  over a `Uint32List` buffer stored an out-of-range value whole, and a
  counter `c[15]++` carried into the next byte (a keystream corrupted past
  1 MiB, only on wasm). Mask explicitly when storing through any view.
- **Keep every mask that guards an index:** a register that "should" fit
  can be wider than the table (a custom seed) and index out of range.
- **Rotations need the mask on the intermediate value:**
  `((x << n) & _mask32) | (x >>> (32 - n))`.
- **Values used only through their low bits need no mask:** sums that feed
  only XORs, byte-masked indices and 32-bit stores keep their low 32 bits
  exact on the VM and in JS.
- **Measure each redundant mask before dropping it:** dropping 16 provably
  redundant masks cost ~2% at every size in one round function (they
  stayed) and changed nothing in another (they went: simpler code).

## 11. Loop and round structure

- **Unroll by the rotation period and rotate the roles.** In an 8-variable
  round, unrolling 8 rounds and writing each round's results into the
  variables that rotate into place (no `h = g; g = f; ...` shuffle) took a
  hash from 783 to 1030 Mbps; two rounds per pass in a 4-word cipher round
  gave +4-6%.
- **Write fixed step sequences out** with constant shifts and indices
  instead of table-driven loops: 1.93 to 2.18 Gbps. Ten-step passes over
  field limbs cost 1.1-2.9% of an elliptic-curve ladder as loops, and
  10-14 ns a pass run once a call. A `vm:prefer-inline` helper for one
  step, called with constant indices, compiles to the same code as the
  steps written out (equal function sizes, section 16).
- **Let the compiler prove indices in range:** touching the last element
  once before the loop (`w[63]`) and bounding the loop so `i + 7` is in
  range removed bounds checks (+4%).
- **Where it cannot, `@pragma('vm:unsafe:no-bounds-checks')`** removes the
  checks from a function. It pays where an index moves by a variable step
  or is computed, and little where the checks were cheap or hidden:

  | Where | Speedup |
  |---|---|
  | a decode loop | 9-49% at every size and input mix |
  | an encoder writing 2 or 4 bytes per element at `out[p++]` into a worst-case buffer | 1.3-1.4x from 32 B to 1 MB |
  | hashes and checksums: blocks read in place, S-box tables, a schedule read through a permutation (`m[s[k]]`), memory blocks at computed offsets, a checksum loop | 1.05-1.64x (1.1-1.47x, 1.17-1.35x, 1.05-1.4x, 1.09-1.23x, 1.14-1.64x) |
  | entropy coders indexing tables by the bits they read | decoders 1.04-1.21x, an encoder 1.1x |
  | AES block functions, after one check of the round keys and the block | 5-12% in every mode, each ~15% smaller |
  | Twofish, 8 independent S-box lookups a half-round | 4-7% |
  | a 4-bit-table GHASH multiply | 8-13%, each site ~25% smaller |
  | keystream rounds | 1-9% |
  | modular arithmetic written out at three offsets, after one range check of them | add 1.27x (20.9 to 16.5 ns), subtract 1.38x |
  | other constant indices | 0-9% (7.5-9% over the 10-limb `Int64List`s of a field arithmetic) |
  | reads bounded by a check before the loop; serial lookups where each index comes from the last (a CRC a byte at a time, an S-box round, Blowfish's F-function), whose latency hides the checks; a CBC-MAC loop around a block call that has the pragma | nothing (-1.9% to +2.3%) |
  | a lattice base multiply | 0-5% slower |

  A wrong index then corrupts memory instead of throwing, so use it only
  with a proof in a comment that holds for every list a caller can pass:
  - derive each index from lengths read once, never from values read twice
    (no pragma on a loop that counts in one pass and writes in another);
  - index with a counter below a length, not a for-in over the caller's
    list, whose iterator may yield more than its `length`;
  - check a caller's table once per call with an `ArgumentError` before a
    word of known width indexes it, and a caller's offset or range, or a
    public field it can set such as a buffer position, once per call with a
    `RangeError` (a block function reading 64 bytes at `offset` checks
    `0 <= offset <= block.length - 64`; one reading L words at each of o, a
    and b checks `(o | a | b) >= 0` and each `<= s.length - L` in one
    test, and throws from an out-of-line function);
  - prove each buffer's length from where it is made (the encoder's:
    `width` bytes per element, and no element writes more), since touching
    the last element checks nothing under the pragma;
  - where the contract excludes some input, make it harmless rather than
    checking each element: size every table an index can reach for any
    value (256 entries for a byte), and pad a state table so a symbol
    without an entry keeps a state in range. Such input then gives wrong
    output, never an access out of bounds, and the JIT tests prove it.

  It acts only in AOT code (JIT keeps every check), so also run the tests
  AOT-compiled: `dart test -p vm -c exe`. It covers the indexing written in
  the marked function and the SDK list methods it calls (`[]`, typed lists,
  `codeUnitAt`), not code inlined from elsewhere: mark each function that
  indexes, prefer-inline helpers too; one that only calls others gains
  nothing. It does follow the marked function where it is inlined into a
  caller without the pragma, and it covers a `List<int>` parameter that
  the whole program passes only one list class; with two classes, each
  class's own `[]` still checks. So the proof must hold for every caller
  and every list type, not only the ones a test passes. dart2js and
  dart2wasm ignore it.
- **Keep sentinels out of the fast path:** nest the whole fast path inside
  `if (ok)` instead of setting a sentinel and testing it later. A combined
  check that ranked +20% in a prototype lost 3% the sentinel way and won 5%
  nested.
- **Slice table-driven byte loops by 4 or 8:** slicing-by-4 took a checksum
  at 1 KB from 2.1 to 7 Gbps; by 8, another 1.2-2.4x.
- **Unroll every type branch, not only the `Uint8List` one:** unrolling the
  `List<int>` path by 8 too (with its `& 0xFF`) took `codeUnits` input from
  11.4 to 13.6 Gbps.
- **Choose a table over per-bit branches.** A GF(2^128) multiply with a
  branch per bit read 198 Mbps; a 4-bit table (16 entries) was 3x faster. A
  masked, constant-time bit loop (`t ^= h[i] & -bit`) was 1.4x but lost at
  tiny inputs. Which one ships is a security decision for the maintainer.
- **Branches almost never taken cost almost nothing:** folding rare cases
  into a neighbour's range check (6 branches to 4) stayed within ±3%;
  accumulating error bits (`bad |= ...`), testing once per run and
  re-running it on error, was 10-15% slower than one predicted `break` per
  item; non-short-circuit checks (`|` of booleans) won on one input mix and
  lost on another.
- **An inner loop per kind of item trades one input for another:** staying
  in a loop while the next item is of the same kind won 10-17% on uniform
  input and lost 5-13% on input that changes kind every item.

## 12. Tables and constants

- **A `const` table is in memory from the start, a `final` one from its
  first read.** AOT tree shaking drops code an app cannot reach and the
  constants only that code reads, so an import alone costs nothing. Every
  constant left loads with the program, run or not: ~24 bytes an entry for
  32-bit values, 16 for 16-bit (8,192-entry CRC-64 tables: +188 KiB at
  startup). A top-level or static `final` costs only its slot until its
  first read: a 1 MiB `Int64List` left startup memory unchanged and added
  1.1 MiB on first read. `late` changes nothing on a top-level or static.
- **Build a large table that follows from a few constants once, on first
  use,** into a typed list in a top-level or static `final`. A CRC table is
  linear in its index, so it follows by doubling from its 8 entries at the
  powers of two: eight 256-entry CRC-64 tables need 64 constants instead of
  4,096 pair entries, and nothing at startup. A table made from an S-box
  follows from the S-box and the linear map: 256 bytes and 64 matrix rows
  for Streebog, three 16-entry mini-boxes for Whirlpool. The typed list
  beat the `const` list it replaced even for 16- and 32-bit entries (CRC-16
  1.11-1.26x, CRC-32 up to 1.09x), and for 26-bit field limbs read 15,360
  times a call (6.6%): each read of a `const List<int>` checks and untags a
  small integer. Don't inline the builder: it runs once, and 16 inlined
  copies made one program 19 KiB larger. Small tables, and tables that
  follow from no rule (bcrypt's digits of pi), stay `const`.
- **Multiply a fixed point through a table of its multiples.** A secret
  scalar times a curve's base point, with rows of 8 multiples and 4
  doublings between rows, took 65.6 to 24.7 µs on one curve. On another, a
  comb of 97 rows of 8 for signed digits from -8 to 7, with no doubling,
  took 0.85 to 0.25 ms; signed digits halve each row. Each digit reads its
  whole row under masks, negates y under a mask, and adds, keeping the sum
  by a mask for a digit other than 0: no time or index depends on the
  scalar.
- **Count the calls a table built on first use needs to pay back, then cut
  its build.** The first table above cut each call to 24.7 µs, but the
  first call of a fresh process took 406 µs, against 86 µs for the old
  method's own first call. Building all 256 entries in projective
  coordinates and taking them to affine with one shared inversion, instead
  of one per row of 8, cut the build from 321 to 166 µs and the first call
  to 255 µs: the table pays from the 6th call instead of the 9th. Compare
  first calls in fresh processes, not with the old method's steady state,
  and say the break-even where the table goes in.
- **Declare no other global** in a library that applications ship: no
  `var`, no `late` without `final`, no `final` that caches a result, a
  buffer or state between calls. Keep state in objects and a second result
  in a record or a field. A dev-only tool, such as a benchmark harness, may
  keep global state.
- **Generate tables, never type them:** a script prints the table and
  checks its first rows against a reference; paste its output.
- **A `const` list of 64-bit values is boxed** and up to 5x slower. Store
  64-bit tables as 32-bit (high, low) pairs rebuilt per lookup
  (`(t[2i] << 32) | t[2i + 1]`: two loads), or better in an `Int64List`
  built on first use (one load): over built tables CRC-64 ran 2.5x,
  Whirlpool 2.1x and Streebog 1.7x faster than over pairs.
- **A `const` table read through a non-inlined helper** adds a call per
  lookup.

## 13. Strings and BigInt

- **`String.fromCharCodes` is fast only from a `Uint8List`** (~0.05 ns per
  unit, a plain copy). From a `Uint16List` or plain `List<int>` the SDK
  first scans every unit in a generic loop (2.2-4.8 ns per unit, plus
  ~100 ns per call from a `Uint16List`); `Int16List`, `Uint32List` and
  `Int32List` take the `Iterable` path (15 ns per unit). So keep output
  whose units fit in 0..0xFF (ASCII, Latin-1) in a `Uint8List`: a decoder
  that writes bytes until the first wider unit, then copies to a
  `Uint16List`, was 4x faster on Latin-1 text. One preallocated typed list
  and one `fromCharCodes` beat `StringBuffer.writeCharCode` per character
  2-2.5x.
- **An SDK routine with a native fast path may be unbeatable.**
  `dart:convert` builds its strings privately, without that scan: its
  `utf8.decode` beat a faster decoding loop below ~100-250 bytes. Time it
  first; stop if the parts you cannot replace already reach its total, or
  delegate the sizes where it wins (re-running your own code on its
  `FormatException` if your messages differ).
- **`BigInt` is slow where you don't expect it:** `toRadixString(16)` costs
  ~45 ns per byte. To get bytes out, split the value in halves
  (`toUnsigned`, `>>`) down to ~96-byte leaves, then peel 48 bits a step
  (`(x & mask).toInt()`, `x >> 48`): 6-11x faster on the VM. Build the mask
  once per call; peeling without the split is quadratic.

## 14. The web

**dart2js** (node):

- Integers are doubles: exact below 2^53, and bitwise operators see only
  the low 32 bits. Below 2^32, `<<`, `|`, `&` and `>>>` are exact, so one
  code path can serve every platform; past 2^32 use `x * 2^s`, not
  `x << s`.
- **Bitwise results are unsigned:** `-1 | x` is 4294967295, so a `>= 0`
  test on a bitwise result passes bad values on node that the VM catches.
  Test the bit: `(v & 0x80000000) == 0`. Never fold a range check into a
  shift of a value that may be negative: `(x - 0xC0) << 6` is negative on
  the VM and huge on node. Subtracting after the bitwise operations is
  safe: `(... | ...) - 0x10000` stays signed everywhere.
- **Range checks by OR miss high bits:** `(x0 | x1) & ~0x7F` passes an
  element of 2^32 + 0x30. Guard with a check the VM folds away:
  `(!_web || x0 * x0 + x1 * x1 < bound)`.
- `x ~/ d` on operands above 2^31 takes a slow path.
- **A cast to a generic type is checked on every call,** even at -O4:
  `out as O` (a type parameter) or `out as List<int>` costs 15-30 ns on a
  typed list, so a generic wrapper made a 3-character UTF-8 encode take
  59 ns against 27-30 for the function it called; an `is` test against a
  non-generic class cost nothing. Move a cast that cannot fail alone into a
  helper marked `@pragma('dart2js:as:trust')` and both prefer-inline
  pragmas (31 ns). Not on the whole method: it would also trust the input
  casts, which outside the helper still throw a `TypeError`. The VM still
  checks the trusted cast, so VM tests prove it holds.
- **Never `BigInt` in a hot path:** 16-bit limbs that keep every
  intermediate below 2^53 were ~15x faster. A 32x32 -> 64 multiply is four
  16x16 partial products.
- **Keep the limbs of a big number as doubles in a `Float64List`.** Each
  read of a `Uint32List` is converted to a double before it is multiplied;
  a list of doubles is read as it is, which halved a Montgomery product
  summed by columns. Limbs can then be as wide as the sums allow (2 n
  products below 2^53: 20 bits up to 8192-bit numbers), a third fewer
  products than 16 bits: 16.4 to 5.7 µs a 1024-bit product on node, and
  4.4 with a square of its own. Take a carry with
  `(x * 2^-w).floorToDouble()`, and copy the factors in per call. Two
  integer sums a column, each kept below 2^32, were slower than one.
- **A shift cuts a sum at 32 bits:** `x >>> w` of a carry sum above 2^32
  is wrong on the web and right on the VM. Write `x ~/ 2^w` in code both
  run.
- **64-bit registers as a class** (hi/lo fields) were 1.5-1.9x faster than
  index-based helpers over a `List<int>`; allocate them in the constructor,
  never per call.
- **Long unrolled loop bodies make V8 bimodal:** a fully written-out round
  ran fast or 2x slow per process (concurrent OSR), and unrolling further
  made V8 refuse to optimize the function (10x slower). Run node benchmarks
  in 6+ processes; keep the loop in web-only code.
- **dart2js's `Stopwatch` steps by 1 ms on node:** it reads
  `performance.now()` only through a browser's `window` and otherwise falls
  back to `Date.now()`, so short measurements are off (one gave a fake 7%
  regression). Load the compiled program from a wrapper that sets
  `globalThis.window = globalThis` first (microbench's runner does) for
  1 µs steps, or time at least ~200 ms per measurement. A compiled JS
  `main(args)` gets no arguments: pass options with
  `dart compile js -Dname=value`.
- **Plain Node 20 has no `self`:** a compiled program that reaches
  `Random.secure()` crashes under `node`, while tests pass (the test runner
  defines `self`). Benchmark with explicit seeds and nonces.

**dart2wasm** (Chrome, `dart test -P wasm`; node 20 is too old for it):

- It has 64-bit integers, but code selected on `dart.library.js_interop`
  sends it down the web path. Measure before changing a dispatcher.
- Its numbers swing with code shape: a scan ranked opposite in a prototype
  and in the library, and moving a dispatch from `=>` into an early `if`
  cost 36% on short input. Trust only end-to-end A/B runs of the public
  API. A 64-bit scan won 8-15% from 1 KB and lost 17% at 64 bytes: gate
  such a path on the input length.
- Stores through views do not truncate (section 10).

**Selecting code per platform:**

- `identical(1, 1.0)` is a constant every compiler folds, true only on
  dart2js, so `_web ? exact : fast` costs nothing on the VM.
- Put a web path longer than a line in its own file (a `_64bit`/`_32bit`
  twin chosen by a conditional import), so a VM test can run both paths.
  dart2wasm has neither `dart.library.io` nor `dart.library.ffi`;
  `dart.library.js_interop` is true on dart2js and dart2wasm, and
  `dart.library.js` is deprecated.
- **The analyzer and dartdoc read only the default file** of a conditional
  import or export, so when the files differ in API, make the full one the
  default: `export 'x.dart' if (dart.library.js_interop) 'x_js.dart';`.
  `x_stub.dart if (dart.library.io) 'x.dart'` hides the API from editors
  and docs.
- **A VM-only API** (one using `Uint64List`, which dart2js lacks) gets an
  empty stub on the web and its tests a separate file with `@TestOn('vm')`:
  dart2js rejects a file that names the missing type even when the test is
  skipped.

## 15. Benchmarking traps

The `benchmark` skill holds the procedure: aligned builds on both sides,
quick runs confirmed by standard ones, `--verify`, and one benchmark at a
time on a quiet machine. These traps decide what a measurement measures.

- **Three sizes, all of them matter:** large (1-2 MB), 1 KB, and the tiny
  inputs that are the real use of keys, MACs, OTPs and IDs. A change that
  wins large and loses tiny is a trade-off for the maintainer, not a win.
- **Test the input type the API passes:** a `String` API hands the loop
  `codeUnits`, not a `Uint8List`. Give every compared library the same
  input type, or the row measures the list type.
- **A one-algorithm exe is monomorphic; real programs are not:** one extra
  call with another list type made a loop 1.8x slower. Add a mixed-type
  call before measuring, and verify in a separate exe (verifying with other
  list types makes the timed program polymorphic).
- **A small exe can invert a short-input result** (6% slower alone, 5%
  faster in the full suite): decide short inputs in the full program. Two
  pragmas that each won 2-5% read 15-24% slower together at 32 bytes and
  1 KiB in a one-file benchmark, and 1-4% faster in the full program.
- **Adding variants shifts a program ~10%** (code layout, type flow):
  compare within one program, alternate the order and pool processes.
- **Measure the harness:** an empty closure benchmark costs ~1.3 ns a run
  in AOT code (microbench 0.10.3 and later; ~2.4 ns before). Consume
  results cheaply (`.length`), not with an expensive sink (one made a
  decode 15x slower).
- **Constant inputs hide data-dependent branches:** repeating one 1 KB
  message let the branch predictor learn a multiply's 8K-branch pattern
  (306 Mbps, against 194 over 16 rotating messages). Input that cycles its
  kinds in a fixed order (1-, 2-, 3- and 4-byte characters in turn) is the
  same trap; time realistic mixes too, since a change can win on one and
  lose on another.
- **Build inputs lazily:** 2.7 GB built up front made GC charge the
  libraries that allocate (8.9 against 19.7 Gbps).
- **Equality first, timing second:** a wrong constant can still give
  correct output through a fix-up path, only slower (30x for a mistyped
  reciprocal). If a variant is inexplicably slow, check its constants.
- **Realistic parameters:** benchmark KDFs at the presets users pick, not
  toy costs whose setup dominates.

## 16. Proving it

- **Output must be byte-identical,** with expected values from an external
  reference or the baseline build, never from the new code: vector tests, a
  differential test against a reference package, and for a web twin a VM
  test that runs it against the VM path.
- **A differential dump catches what tests miss.** A scratch program prints
  one hash per routine and variant over lengths 0..300 plus odd large
  sizes, with input as `Uint8List`, as views at offsets 1-7, and as
  `List<int>` holding values outside 0..255; run it in both builds and
  diff. Check that the hashes are diverse (an all-errors dump is trivially
  equal), and build once without the out-of-range inputs to tell a real bug
  from a change on invalid input.
- **Prove a loop body exhaustively through a step function.** When the body
  decides from a few bytes, copy one step of the old and the new body into
  pure functions (`int step(x, c1, c2, c3)` returning the value and length,
  or -1) and compare them over every input that matters: 2^28 steps took
  seconds compiled to native. Run the same check through `dart compile js`
  on node too: it caught a shift that passed every input on the VM. Then
  fuzz the whole routines against each other for the glue.
- **Cover every new path:** list types, byte offsets 0-7 for word reads,
  lengths on both sides of every threshold. A rare branch (a carry, a
  partial block, a fix-up) needs a fixed input: find one by brute force
  with an instrumented scratch copy and add it as a named test with an
  external expected value. To see which tests reach a line, append
  `throw StateError('PROBE');`, run them, restore, and `diff` the restore.
- **Prove what a change reaches by its code, not a benchmark.** Compile the
  program AOT before and after with
  `--extra-gen-snapshot-options=--print-instructions-sizes-to=sizes.json`
  and compare each function's size, with checkout paths and the `@digits`
  of private names normalized. Equal sizes proved that `dart2js` pragmas
  left VM code alone; any other change shows as the functions it reaches.
  Code the program never reaches is compiled away (a secret check in a
  benchmark that passes no secret): the diff shows nothing and timings are
  noise. Measure such a path in a small program fed from `args`.
- **Run node and wasm for shared and web code:** `dart test -p node`, then
  `dart test -P wasm` in its own command. A vector test tagged `vm-only`
  makes node green by skipping; run vectors everywhere.
- **Coverage stays at 100%** (the `testing` skill), but never at the cost
  of speed, and never through an ignore comment on a path a test can reach.
- **Windows:** `dart` is a `.bat` shim, so `cmd` mangles `^`, `!` and `>`
  in `--name` regexes. Use plain alternations of substrings.

## 17. In this repo

Read `.claude/optimize-notes.md` at the repository root when it exists: the
repository's own files, conventions, commands and open leads. Where it and
this file disagree, the repository's notes win.
