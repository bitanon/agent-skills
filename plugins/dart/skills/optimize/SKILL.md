---
name: "optimize"
description: "Measured playbook for making a Dart hot path faster, VM first: what things cost, tricks that pay off, traps, and how to prove identical output. Read before optimizing, \"make it faster\", or \"push the algorithm further\"."
---

# Optimize: measured tricks, not folklore

**The VM comes first.** A change that makes the VM (AOT and JIT) faster
ships even when node or wasm get slower. Web builds must stay correct; web
speed decides only code that runs only on the web.

Every trick below was measured with AOT on an x64 desktop, Dart 3.14, unless
noted. The numbers show the size of the effect: ratios carry across machines
better than absolute speeds, so re-measure before relying on one. **Add to
this file** when an optimization lands or fails: the trick, the delta per
input size, the runtime and CPU architecture. Put the numbers in the commit
message too; a commit like `Optimize HMAC runtime` that records none loses
the lesson.

## 1. Workflow

1. **Know which machine runs the code.** A VM-only file, a web-only twin and
   a shared file each answer to different measurements (section 14).
2. **Find the bound first.** Convert throughput to cycles per byte or per
   inner operation, and compare with a reference implementation or a sibling
   routine on the same core. Far off means a stall: an allocation, a call
   that did not inline, an interface call, a division, a dependency chain.
   Also time what you cannot change (an SDK call, the output allocation): if
   that alone reaches the target, stop.
3. **Prototype in a scratch file** outside `lib/`: the current code as `v0`,
   the variants, an equality check, then timing, compiled to a native exe
   (JIT ranks differently). A prototype ranks only arithmetic-bound ideas: one
   that feeds several list types to a loop measures interface calls instead.
4. **Confirm in the real build**, before and after, with the baseline in a
   `git worktree` (never `git stash`): the whole program, each build measured
   once over pooled processes (microbench's `--full` or `--processes=N`).
   Whole-program AOT inlines and types differently from a prototype.
5. **Prove identical output** (section 16), then run the repo's gates.

## 2. What things cost on the VM

| Operation | Cost |
|---|---|
| `x ~/ d`, `d` a variable | ~1.65 ns: a hardware `idiv`, even for small `d` |
| `x ~/ d`, `d` a compile-time constant | ~0.8 ns: the VM multiplies |
| `(x * m) >>> e`, a multiply-shift | ~0.5 ns |
| `(x / d).toInt()` or `.floor()` | slower than `~/`: avoid |
| a call that is not inlined | several ns: it can cost more than the work |
| a `Uint8List` byte load with its bounds check | ~0.35 ns per byte, whatever the unroll |
| a `sublist` or a new typed-data view | an allocation: never per block |
| `Uint64List.view` (plus `.buffer`) | ~10 ns of setup: pays only from ~64 bytes |

## 3. Allocation and per-call setup

- **No allocation in the loop.** Removing a per-block `sublist(0)` copy and
  per-block views, preallocating the work buffers once and swapping
  references instead of copying made a memory-hard KDF ~10x faster. Reuse
  buffers and views that live as long as the object.
- **Find where the setup cost sits before optimizing the loop.** At 10-32
  bytes the loop is noise:
  - A table built per object or per call is a per-call cost: building a
    256-entry table in a constructor (~1.9 us) held a 10-byte checksum to
    42 Mbps; a `const` table gave ~2.5 Gbps.
  - An `int`-only path skips per-call objects: computing a result straight
    into an `int`, instead of building a sink, a digest object and a byte
    list and decoding it again, went 1.45 to 4.75 Gbps at 10 bytes.
  - `Uint8List.fromList(constList)` is slow for long lists: 192 elements
    took ~790 ns (`setRange`/`setAll` the same), a plain loop 107 ns. Small
    lists (8) are fine.
  - Write a short result byte by byte into a `Uint8List(n)`:
    `Uint8List.fromList([h >>> 56, ...])` builds a growable list first
    (670 to 1270 Mbps at 10 bytes).
  - Per-instance state beats per-call setup, and lets the class stay `const`.
- **A derived table is built once, not per call.** An `Int64List` of
  slicing tables built per call (~2 us) paid only for long input: it took
  5 MB from 5.6 to 14 Gbps but lost 1 KB from 5.6 to 2.2 (break-even
  ~2 KiB). Held in a `static final` field and built on its first read, the
  same tables served every length (1 KB went from 6.2 to 15 Gbps). Section
  12 says which tables to build that way.
- **Don't make a pass just to size the output.** Allocate for the common
  case and fix up the rare one (trim, or recount only when it occurs):
  dropping counting passes made a decoder 2.1x and an encoder 1.3x faster.

## 4. Locals, not fields

- **Hoist state into `int` locals** in the hot method, run the rounds on the
  locals, write back once. Field and list accesses in a round body are loads
  and bounds checks every time.
- **Field writes per input byte are expensive.** Updating a position, a
  length and a start field per byte held a hash at 2 Gbps; on locals with an
  inner copy loop, 2.64.
- **The input copy can be the bottleneck.** Copying input into a block
  buffer one byte at a time through a field `pos++` cost more than the
  compression. Locals, a chunked copy (`setRange` for a `Uint8List` chunk, a
  byte loop otherwise) and a compress when the block fills gave 1.6-7x across
  a family of hashes, at every size.
- **Constructor loops too:** padding loops that read two `late final` fields
  per byte took 2851 ns per call; on locals, 1883.

## 5. List types and polymorphism

- **Every list class that reaches a loop makes `[]` an interface call.** Real
  programs pass `Uint8List`, plain `List<int>` and `String.codeUnits` to the
  same code. Branch on the type so each loop sees one class: a
  `block is Uint8List` branch took a 10-byte hash from 67 to 91 Mbps, and a
  second copy of an encoder loop under `if (input is Uint8List)` won back
  1.8x lost to a mixed-type call. A `Uint8List` branch can also drop its
  `& 0xFF` masks (+3%).
- **Whole-program type flow decides it, so untouched code moves.** A
  block-cipher mode that read its message byte by byte dropped to 0.87x when
  only other files changed. Read the input once, then work on words
  (section 6): it was 1.2-1.3x faster and stable.
- **Keep different list classes in different loops.** One loop over a
  `List<int>` field that held either a `const` table or a generated
  `Uint32List` ran 2.83 Gbps; a loop per class, 3.77.
- **Index separate lists, not one list with an offset.** Four 256-entry
  S-boxes in one list read as `s[0x100 | x]` or `s[0x100 + x]`; four views
  read as `s1[x]` were ~4x faster on node and ~6% on the VM.

## 6. Words, views and alignment

- **Copy once, then work on words.** For a keystream or a one-shot transform:
  copy the message into the output (`setRange` for a `Uint8List`, a byte
  loop otherwise), then XOR or transform it in place through a `Uint32List`
  view, the tail byte by byte: 2.2x for a stream cipher. Repeat a short key
  to lcm(keyLength, 4) bytes to XOR it a word at a time: 7x.
- **Read words through a typed view, not `ByteData.getUintNN`:** +4-15% at
  large inputs. A view needs its byte offset to be a multiple of the word
  size: check `offsetInBytes` once per call, and copy otherwise (copy plus an
  aligned path measured the same as `getUint64` in place, so there is no
  third path). Views use host byte order, little-endian on every VM target.
- **Below a few KB, `asByteData` beats a view.** On AOT,
  `chunk.buffer.asByteData(chunk.offsetInBytes, chunk.length)` read with
  `getUint64(i, Endian.little)` compiles to one unaligned load: no alignment
  step and no view allocated per call. In a table-driven checksum it beat an
  aligned `Uint64List` view by 8-16% at 64-255 bytes and 7.5% at 1 KB, and
  tied at 2 MB. Use `asByteData`, not `ByteData.view`, which adds a call
  the VM does not inline.
- **Align, then go wide.** For byte-at-a-time state machines, run bytes until
  `(offsetInBytes + i) & 7 == 0`, then read a `Uint64List.view(buffer, 0,
  ...)` (offset 0 is always aligned): +10% to 2x. For scans, skip any
  per-byte prologue: align only, then test 8 words per branch (+13%).
- **Process in place instead of copying blocks.** Reading stripes straight
  from a `Uint8List` input instead of copying each block into a buffer took a
  hash from 7.1 to 41 Gbps.
- **A view is not free at tiny sizes:** one more lazy view per object cost
  4% at 10 bytes while winning 12% at 5 MB. Where the compute dominates
  (a permutation-based hash), an in-place word XOR gained nothing.
- **Read unaligned constants once.** A typed copy made on first use (one
  `setRange`) of constants at an unaligned offset beat `getUint64` per block
  (+2-3%).
- **Wider elements are not automatically faster.** Count operations:
  `Uint64List` limbs with fewer operations beat `Uint32List` limbs with more,
  and a memory-hard KDF got faster with its memory in a `Uint64List`.
- **Never assemble words from raw `List<int>` values.**
  `m[i] ^ (m[i + 1] << 8) ...` lets a value of 0x100 spill into the next
  byte, while a typed store truncates each value to its low byte. Copy into a
  `Uint8List` first, then read words.

## 7. Byte idioms

| Operation | Use | Measured |
|---|---|---|
| Copy `Uint8List` -> `Uint8List` | `setRange` | 3.7-9.8x faster than a loop |
| Copy from a plain `List<int>` | a loop | `setRange` lost 16-25%; `Uint8List.fromList` was 1.7-1.9x slower from 16 B to 1 MB, for growable, fixed and `codeUnits` lists |
| Fill a new `Uint8List` | nothing (it is zeroed); otherwise a loop | a loop beat `fillRange` by ~15% |
| Zero a typed list in use | `setRange` from a list of zeros, through a `Uint8List` view for a wider list | 7-8x faster than a loop or `fillRange` for `Uint32List`s of 256 B-1 KiB, 60x faster than `fillRange` for 4 KiB, 2-4x for a 64-128 B `Uint8List`; within 20% at 46 MB, where memory bounds all three; the view made an 8-word `Uint64List` 3x slower |
| Reverse bytes | a loop | `setRange(0, n, input.reversed)` 26-42x slower |
| Collect chunks into bytes | a growing `Uint8List` or `BytesBuilder` | 17-25x faster than `List<int>.addAll` then `Uint8List.fromList` |

Any `Iterable` (`.reversed`, `.map`, `.skip`, `toList()`) in a byte path
costs an order of magnitude. On dart2js `setRange` lost 5-15% even between
`Uint8List`s; keep the loop in web-only code.

## 8. Inlining

- **`@pragma('vm:prefer-inline')` is a hint.** Helpers called from a large
  function that is itself inlined twice were *not* inlined in the full build
  while a prototype inlined them (1.6 to 1.1 Gbps until written out by hand).
  A rotation helper in a round loop ran 1.63 Gbps in a small exe and 2.64 in
  a large one. In round functions, write the hot code out yourself.
- **Put `@pragma('dart2js:prefer-inline')` beside it, and measure.**
  dart2js ignores the VM hint: shared loops with only the VM pragma ran 3-6x
  slower on node than with both. It pays where dart2js does not inline on
  its own: round helpers got 1.1-9x faster, S-box lookups 3.4-3.8x.
  One-line helpers it already inlined did not change, and a large helper
  over 64-bit register objects got 8-10% slower inlined. The VM ignores
  it, so VM code stays the same (section 16 shows how to check).
- **A loop shared by two callers must inline**, or its one copy sees both
  callers' list classes and every `[]` is an interface call. A slicing-by-8
  checksum loop ran 2.9 Gbps without `prefer-inline`, slower than the byte
  loop it replaced; with it, 9.1-10.5.
- **So must every wrapper around such a loop.** A public byte-to-words
  function that copies through an inlined byte-copy helper lost its
  `prefer-inline`: `List<int>` input got 2.6-4.4x slower at every size,
  because its one copy now saw every caller's list class. Thin entry points
  with a constant flag lose too: 10-23% without the pragma.
- **Constant arguments specialize, if the function inlines.** One routine
  taking a value that one caller passes as `0` ties two hand-written copies
  once inlined (4% slower without the pragma). Divisions by a constant
  argument fold to multiplies: +8% at 32 bytes, a few percent lost at large
  sizes. Measure each side.

## 9. Arithmetic

- **Shift instead of dividing by a power of 2.** `x ~/ (1 << k)` also
  corrects for the sign; `x >>> k` is one instruction (7-17% from `~/ 256`
  to `>>> 8` alone). `x * 256` already compiles to a shift. Use
  `x & (2^k - 1)` for the remainder.
- **Divide by constants with a multiply-shift.** Find `(m, s)` by search,
  verify it exhaustively (or by `v * (m * d - 2^s) < 2^s`), and keep 64-bit
  products off the web with `_web ? v ~/ d : (v * m) >>> s`, which every
  compiler folds. Splitting a five-digit chain of dependent divisions
  (`~/ 7225`, then 3 + 2 digits) made an encoder 15-40% faster.
- **All 64 bits are usable on the VM.** `int` wraps modulo 2^64 and `>>>` is
  unsigned, so a product may reach the sign bit and still shift correctly,
  `a - b * c` is exact modulo 2^64 when the true result is small, and 64-bit
  rotations need no mask. Write 2^63 - 1 as `-1 >>> 1`: dart2js rejects a
  64-bit literal even in code it never runs.
- **Keep 64-bit state in one `int` on the VM,** not in two 32-bit halves
  (the web layout): a 64-bit checksum went 2.3 to 5.6 Gbps (1.2 to 3.8 at
  10 bytes). The web keeps the halves in its own twin.
- **Break carry chains.** `x = limb * c + carry; carry = x ~/ L` waits on
  each division. Estimate the quotient from the limb alone and fix it up
  after adding the carry:

  ```dart
  q = (l * m) >>> (64 - s);          // m = floor((2^64 - 1) / L)
  t = (l << s) - q * lp + carry;     // exact modulo 2^64
  if (t >= lp) { t -= lp; q++; }     // only this waits on the carry
  ```

  **Prove the fix-up bound; don't loop.** A `while` hides a missing proof.
- **Several steps a pass (wavefront).** Apply two or three steps to each
  value while it is in a register: fewer loads, stores and bounds checks,
  and overlapping dependency chains (+30% with 2 steps, +50-75% with 3).
- **Maximize bits per operation**, under the exactness limit
  (`s + bitLength(L) <= 63`), then back off one bit: running at the limit cut
  one encoder to 2/3 speed. Schedule an odd, empty step where there is no
  work yet instead of guarding a shift by 64 in the hot loop.
- **64x64 -> 128 multiply: the `mulhu` carry chain.** `rl = la*lb;
  t = ha*lb + (rl >>> 32); w = (t & m32) + la*hb; hi = ha*hb + (t >>> 32)
  + (w >>> 32); lo = (w << 32) | (rl & m32)` has no intermediate overflow and
  beat summing the middle terms by 9-10%. Return results directly; never
  stash a second result in a top-level variable.
- **Tried and lost:** a reciprocal through `double`; a branchless fix-up
  where the branch is predictable; a sum of products instead of Horner's
  rule for 5 digits.

## 10. Masks and truncation

- **Typed stores truncate,** so `uint32list[j] = x` replaces `& 0xFFFFFFFF`
  on the store, **except on dart2wasm through a view:** a `Uint8List` view
  over a `Uint32List` buffer stored an out-of-range value whole, and a
  counter `c[15]++` carried into the next byte (a keystream corrupted past
  1 MiB, only on wasm). Mask explicitly when storing through any view.
- **Keep every mask that guards an index.** A register that "should" fit can
  be wider than the table (a custom seed), and the index goes out of range.
- **Rotations need the mask on the intermediate value:**
  `((x << n) & _mask32) | (x >>> (32 - n))`.
- **Values used only through their low bits need no mask:** sums that feed
  only XORs, byte-masked indices and 32-bit stores keep their low 32 bits
  exact on the VM and in JS.
- **Measure each redundant mask before dropping it.** Dropping 16 provably
  redundant masks cost ~2% at every size in one round function (so they
  stayed) and changed nothing in another (so they went: simpler code).

## 11. Loop and round structure

- **Unroll by the rotation period and rotate the roles.** In an 8-variable
  round, unrolling 8 rounds and writing each round's results into the
  variables that rotate into place (no `h = g; g = f; ...` shuffle) took a
  hash from 783 to 1030 Mbps; two rounds per pass in a 4-word cipher round,
  +4-6%.
- **Write fixed step sequences out** with constant shifts and indices instead
  of table-driven loops: 1.93 to 2.18 Gbps.
- **Let the compiler prove indices in range.** Touching the last element
  once before the loop (`w[63]`) and bounding the loop so `i + 7` is in range
  removed bounds checks: +4%.
- **Where it cannot, `@pragma('vm:unsafe:no-bounds-checks')`** removes
  them from a function. It pays most where an index moves by a variable
  step:
  - a decode loop whose reads advance that way got 9-49% faster at every
    size and input mix;
  - an encoder that writes 2 or 4 bytes per element at a running position
    (`out[p++]`), into a buffer sized for the worst case, got 1.3-1.4x
    faster from 32 B to 1 MB. Its proof is the buffer size: `width` bytes
    per element, and no element writes more;
  - in hash and checksum code, reads at a running offset or a computed
    index: blocks read in place 1.1-1.47x, S-box tables 1.17-1.35x, a
    message schedule read through a permutation (`m[s[k]]`) 1.05-1.4x,
    memory blocks at computed offsets 1.09-1.23x, a checksum loop
    1.14-1.64x.

  Constant indices gained 0-7%. Reads that a check before the loop already
  bounds gained nothing, nor did table lookups in a serial chain, where
  each index comes from the last lookup (a CRC one byte at a time, an S-box
  round): their latency hides the checks.

  Use it only with a proof, in a comment, that every index is in range: a
  wrong index then corrupts memory instead of throwing. The proof must hold
  for every list a caller can pass:
  - prove each index from lengths read once, never from values read twice:
    a loop that counts in one pass and writes in a second gets no pragma;
  - index with a counter below a length, not with a for-in loop over the
    caller's list, whose iterator may yield more than its `length`;
  - check a table the caller passes once per call, and throw an
    `ArgumentError`, before a word of known width indexes it;
  - check a caller's offset or range once per call, with a `RangeError`,
    and so a public field a caller can set, such as a buffer position: a
    block function that reads 64 bytes at `offset` first checks
    `0 <= offset <= block.length - 64`;
  - under the pragma, touching the last element (above) checks nothing:
    prove each buffer's length from where it is made.

  It acts only in AOT code. JIT keeps every check, so a plain test run never
  executes the unchecked code: also run the tests AOT-compiled
  (`dart test -p vm -c exe`). It covers the indexing written in the marked
  function and the SDK list methods called there (`[]`, typed lists,
  `codeUnitAt`), not code inlined from another function: mark each function
  that indexes, a prefer-inline helper too. A function that only calls
  others gains nothing from it. dart2js and dart2wasm ignore it.
  `vm:align-loops` changed nothing.
- **Move throws out of inlined helpers.** A validator inlined several times
  per loop pass, each copy building a `FormatException` with an
  interpolated message, made its decode loop 8-22% faster once the throw
  moved into a `@pragma('vm:never-inline')` function that returns `Never`.
  On a function the VM already kept out of line, the pragma changed nothing.
- **Keep sentinels out of the fast path.** Nest the whole fast path inside
  `if (ok)` instead of setting a sentinel and testing it later: a combined
  check that ranked +20% in a prototype lost 3% that way, and won 5% nested.
- **Slice table-driven byte loops by 4 or 8.** Slicing-by-4 took a checksum
  at 1 KB from 2.1 to 7 Gbps; by 8, 1.2-2.4x more.
- **Unroll every type branch, not only the `Uint8List` one.** Unrolling the
  `List<int>` path by 8 too (with its `& 0xFF`) took `codeUnits` input from
  11.4 to 13.6 Gbps.
- **Choose a table over per-bit branches.** A GF(2^128) multiply with a
  branch per bit read 198 Mbps; a 4-bit table (16 entries), 3x faster. A
  masked, constant-time bit loop (`t ^= h[i] & -bit`) was 1.4x but lost at
  tiny inputs. Which one ships is a security decision for the maintainer.
- **Branches that are almost never taken cost almost nothing.** So:
  - Folding rare cases into a neighbour's range check simplifies the code
    but did not speed it up: a decode loop went from 6 branches to 4 with
    identical output, within ±3% at every size.
  - Accumulating error bits over a run (`bad |= ...`), testing once and
    re-running the run exactly on error, was 10-15% slower than one
    predicted `break` per item: the extra ALU work cost more.
  - Non-short-circuit checks (`|` of booleans) won on one input mix and
    lost on another.
- **An inner loop per kind of item trades one input for another.** Staying
  in a loop while the next item is of the same kind won 10-17% on uniform
  input and lost 5-13% on input that changes kind every item.

## 12. Tables and constants

- **A `const` table is in memory from the start, a `final` one from its
  first read.** In an AOT build, tree shaking drops the code an app cannot
  reach and the constants only that code reads, so importing a library costs
  nothing by itself. Every constant left is loaded with the program, whether
  or not its code ever runs: a `const` list cost about 24 bytes an entry of
  32-bit values and 16 of 16-bit values (CRC-64 tables of 8,192 entries:
  +188 KiB at startup). A top-level or static `final` is built on its first
  read and costs only its slot before that: a 1 MiB `Int64List` left startup
  memory unchanged and added 1.1 MiB on its first read. `late` changes
  nothing on a top-level or static variable.
- **Build a large table that follows from a few constants once, on first
  use**, into a typed list in a top-level or static `final`. A CRC table is
  linear in its index, so it follows from its 8 entries at the powers of two
  by doubling: eight 256-entry CRC-64 tables need 64 constants instead of
  4,096 pair entries, and nothing at startup. A table made from an S-box
  follows from the S-box and the linear map: 256 bytes and 64 matrix rows
  for Streebog, three 16-entry mini-boxes for Whirlpool. The typed list was
  faster than the `const` list it replaced even for 16- and 32-bit entries
  (CRC-16 1.11-1.26x, CRC-32 up to 1.09x). Don't inline the builder: it
  runs once, and 16 inlined copies made one program 19 KiB larger. Keep a
  table `const` when it is small or follows from no rule, such as bcrypt's
  digits of pi. Declare no other global in a library that
  applications ship: no `var`, no `late` without `final`, and no `final`
  that caches a result, a buffer or state between calls. Keep state in
  objects and a second result in a record or a field. A dev-only tool, such
  as a benchmark harness, may keep global state.
- **Wipe from a block of zeros made per call.** Zeroing a `Uint8List` by
  `setRange` from a fresh `Uint8List` of at most 4 KiB, reused in steps,
  beat storing one byte a step 1.7x at 57 bytes, 9x at 1 KiB and 27x at
  64 KiB; `fillRange` was 3-5x slower than that loop. The allocation costs
  ~18 ns, so below ~56 bytes store 8 zeros a step instead (1.5-1.8x the
  plain loop from 16 bytes). Zero a `Uint32List` or `Uint64List` as words,
  8 a step, not through a byte view: no view and no block to allocate made
  it 4.4-5.4x faster at 8 words and 2.1x at 64, but the block's memmove
  wins past ~1 KiB of 32-bit or ~4 KiB of 64-bit words (1.55x at 1 MiB).
- **Generate tables, never type them.** A script that prints the table and
  self-checks its first rows against a reference; paste its output.
- **A `const` list of 64-bit values is boxed** and up to 5x slower: store
  64-bit tables as 32-bit (high, low) pairs, rebuilt per lookup
  (`(t[2i] << 32) | t[2i + 1]`: two loads), or better in an `Int64List`
  built on first use (one load): over built tables, CRC-64 ran 2.5x,
  Whirlpool 2.1x and Streebog 1.7x faster than over pairs.
- **A `const` table read through a non-inlined helper** adds a call per
  lookup.

## 13. Strings and BigInt

- **`String.fromCharCodes` is fast only from a `Uint8List`:** a plain copy,
  ~0.05 ns per unit. From a `Uint16List` or a plain `List<int>` the SDK
  first scans every unit through a generic loop (2.2-4.8 ns per unit, plus
  ~100 ns per call from a `Uint16List`); `Int16List`, `Uint32List` and
  `Int32List` take the `Iterable` path (15 ns per unit). So:
  - Keep output whose units fit in 0..0xFF (ASCII, Latin-1) in a
    `Uint8List`. A decoder that writes bytes while every unit fits, and
    copies to a `Uint16List` on the first wider one, was 4x faster on
    Latin-1 text.
  - One preallocated typed list plus one `fromCharCodes` beats
    `StringBuffer.writeCharCode` per character (2-2.5x).
- **An SDK routine with a native fast path may not be beatable.**
  `dart:convert` builds its strings privately, without that scan: its
  `utf8.decode` beat a faster decoding loop on short input (below
  ~100-250 bytes). Time it first; stop if the parts you cannot replace
  already reach its total, or delegate the sizes where it wins (re-running
  your own code on its `FormatException` if your messages differ).
- **`BigInt` is slow where you don't expect it:** `toRadixString(16)` costs
  ~45 ns per byte. To get bytes out, split the value in halves
  (`toUnsigned`, `>>`) down to ~96-byte leaves, then peel 48 bits a step
  (`(x & mask).toInt()`, `x >> 48`): 6-11x faster on the VM. Build the mask
  once per call; peeling without the split is quadratic.

## 14. The web

**dart2js** (node):

- Integers are doubles: exact below 2^53, and bitwise operators see only the
  low 32 bits. Below 2^32, `<<`, `|`, `&` and `>>>` are exact, so one code
  path can serve every platform. Past 2^32 use `x * 2^s`, not `x << s`.
- **Bitwise results are unsigned:** `-1 | x` is 4294967295, so a `>= 0`
  test on a bitwise result passes bad values on node while the VM catches
  them. Test the bit: `(v & 0x80000000) == 0`. Never fold a range check
  into a shift of a value that may be negative: `(x - 0xC0) << 6` is
  negative on the VM and huge on node. Subtracting after the bitwise
  operations is safe: `(... | ...) - 0x10000` stays signed everywhere.
- **Range checks by OR miss high bits:** `(x0 | x1) & ~0x7F` passes an
  element of 2^32 + 0x30. Guard with a check the VM folds away,
  `(!_web || x0 * x0 + x1 * x1 < bound)`.
- `x ~/ d` on operands above 2^31 takes a slow path.
- **A cast to a generic type is checked on every call,** even at -O4:
  `out as O` (a type parameter) or `out as List<int>` costs 15-30 ns on a
  typed list. A generic wrapper made a 3-character UTF-8 encode 2x slower
  than the function it called (59 ns against 27-30 ns), while an `is` test
  against a non-generic class cost nothing. When the cast cannot fail, move
  it alone into a helper marked `@pragma('dart2js:as:trust')` with both
  prefer-inline pragmas: the wrapper then cost 31 ns. On the whole method
  the pragma would also trust its input casts; outside the helper they
  still throw a `TypeError` for a wrong input. The VM still checks the
  trusted cast, so VM tests prove it holds.
- **Never `BigInt` in a hot path:** 16-bit limbs that keep every
  intermediate below 2^53 were ~15x faster. A 32x32 -> 64 multiply is four
  16x16 partial products.
- **64-bit registers as a class allocated once** (hi/lo fields) were
  1.5-1.9x faster than index-based helpers over a `List<int>`; allocate them
  in the constructor, never per call.
- **Long unrolled loop bodies make V8 bimodal:** a fully written-out round
  ran fast or 2x slow per process (concurrent OSR); unrolling further made
  V8 refuse to optimize the function (10x slower). Run node benchmarks in 6+
  processes; keep the loop in web-only code.
- **Node's clock is coarse:** time at least ~200 ms per measurement (shorter
  runs gave a fake 7% regression). A compiled JS `main(args)` gets no
  arguments: pass options with `dart compile js -Dname=value`.
- **Plain Node 20 has no `self`:** a compiled JS program that reaches
  `Random.secure()` crashes under `node`, while tests pass (the test runner
  defines `self`). Benchmark with explicit seeds and nonces.

**dart2wasm** (Chrome, `dart test -P wasm`; node 20 is too old for it):

- It has 64-bit integers, but code selected on `dart.library.js_interop`
  sends it down the web path. Measure before changing a dispatcher.
- Its numbers swing with code shape: a scan ranked opposite in a prototype
  and in the library, and moving a dispatch from `=>` into an early `if` cost
  36% on short input. Trust only end-to-end A/B runs of the public API.
  A 64-bit scan won 8-15% from 1 KB and lost 17% at 64 bytes: gate such a
  path on the input length.
- Stores through views do not truncate (section 10).

**Selecting code per platform:**

- `identical(1, 1.0)` is a constant every compiler folds, true only on
  dart2js, so `_web ? exact : fast` costs nothing on the VM.
- When a web path is more than a line, put it in its own file (a
  `_64bit`/`_32bit` twin chosen by a conditional import) so a VM test can
  run both paths. dart2wasm has neither
  `dart.library.io` nor `dart.library.ffi`; `dart.library.js_interop` is
  true on dart2js and dart2wasm, and `dart.library.js` is deprecated.
- **The analyzer and dartdoc read only the default file** of a conditional
  import or export. When the files differ in API, make the full one the
  default: `export 'x.dart' if (dart.library.js_interop) 'x_js.dart';`.
  `x_stub.dart if (dart.library.io) 'x.dart'` hides the API from editors
  and docs.
- **A VM-only API** (one using `Uint64List`, which dart2js lacks) gets an
  empty stub on the web, and its tests a separate file with
  `@TestOn('vm')`: dart2js rejects a file that names the missing type even
  when a test is skipped.

## 15. Benchmarking traps

- **Three sizes, all of them matter:** large (1-2 MB), 1 KB, and the tiny
  inputs that are the real use for keys, MACs, OTPs and IDs. A change that
  wins large and loses tiny is a trade-off for the maintainer, not a win.
- **Test the input type the API passes:** a `String` API hands the loop
  `codeUnits`, not a `Uint8List`. Give every compared library the same input
  type, or the row measures the list type.
- **A one-algorithm exe is monomorphic; real programs are not.** One extra
  call with another list type made a loop 1.8x slower. Add a mixed-type call
  before measuring, and verify in a separate exe (verification with other
  list types makes the timed program polymorphic).
- **A small exe can invert a short-input result:** 6% slower alone, 5%
  faster in the full suite. Decide short inputs in the full program.
- **A program shifts ~10% when variants are added** (code layout, type flow):
  compare within one program, alternate the order, and pool several
  processes.
- **Code placement alone moves a tight loop:** table loops whose code did
  not change ran 7-90% slower in one build. Compiled on both sides with
  `--extra-gen-snapshot-options=--align-all-loops`, they matched within
  1.4%. When a row the change cannot reach moves, compare aligned builds.
- **Measure the harness:** an empty closure costs ~3 ns; consume results
  cheaply (`.length`), not with an expensive sink (one made a decode read
  15x slower).
- **Constant inputs hide data-dependent branches:** repeating one 1 KB
  message let the branch predictor learn a multiply's 8K-branch pattern,
  reading 306 Mbps instead of the 194 that 16 rotating messages gave.
  Input that cycles its kinds in a fixed order (1-, 2-, 3- and 4-byte
  characters in turn) is the same trap: also time realistic mixes, since a
  change can win on one and lose on another.
- **Build inputs lazily:** 2.7 GB of inputs built up front made GC charge
  the libraries that allocate (8.9 vs 19.7 Gbps).
- **Make every row return comparable output and run with `--verify`:** it
  catches a competitor that skipped work (no tag, an unfinished
  `processBytes`, a padded stream mode, an 8-bit counter).
- **Equality first, timing second:** a wrong constant can still give correct
  output through a fix-up path, only slower (30x for a mistyped
  reciprocal). If a variant is inexplicably slow, check its constants.
- **Realistic parameters:** benchmark KDFs at the presets users pick, not toy
  costs whose setup dominates.
- **One benchmark at a time** on a quiet machine; never alongside compiles
  or tests.

## 16. Proving it

- **Output must be byte-identical,** and the expected values come from an
  external reference or the baseline build, never from the new code: vector
  tests, a differential test against a reference package, and for a web twin
  a VM test that runs it against the VM path.
- **A differential dump catches what tests miss.** A scratch program prints
  one hash per routine and variant over lengths 0..300 plus odd large sizes,
  with input as `Uint8List`, as views at offsets 1-7, and as `List<int>`
  holding values outside 0..255; run it in the baseline and new builds and
  diff. Check the hashes are diverse (an all-errors dump is trivially
  equal), and build once without the out-of-range inputs to tell a real bug
  from a change on invalid input.
- **Prove a loop body exhaustively through a step function.** When the
  body decides from a few bytes, copy one step of the old and the new body
  into pure functions (`int step(x, c1, c2, c3)` returning the value and
  length, or -1) and compare them over every input that matters: 2^28
  steps took seconds compiled to native. Compile the same check with
  `dart compile js` and run it on node too: it caught a shift that passed
  every input on the VM. Then fuzz the whole routines against each other
  for the glue.
- **Cover every new path:** list types, byte offsets 0-7 for word reads,
  lengths on both sides of every threshold. A rare branch (a carry, a
  partial block, a fix-up) needs a fixed input: find one by brute force with
  an instrumented scratch copy, and add it as a named test with an external
  expected value. To see which tests reach a line, append
  `throw StateError('PROBE');`, run them, restore, and `diff` the restore.
- **Prove a change leaves VM code alone by its code, not a benchmark:**
  compile the whole program AOT before and after with
  `--extra-gen-snapshot-options=--print-instructions-sizes-to=sizes.json`
  and compare the size of every function, with the checkout path and the
  `@digits` suffix of private names normalized. Equal sizes for every
  function settled a change of `dart2js` pragmas; for any change, the same
  diff lists the functions it reaches.
- **Run node and wasm for shared and web code:** `dart test -p node`, then
  `dart test -P wasm` in its own command. A vector test tagged `vm-only`
  makes node green by skipping; run vectors everywhere.
- **Coverage stays at 100%** (the `testing` skill), but never at the cost
  of speed; never an ignore comment for a path a test can reach.
- **Windows:** `dart` is a `.bat` shim, so `cmd` mangles `^`, `!` and `>` in
  `--name` regexes. Use plain alternations of substrings.

## 17. In this repo

Read `.claude/optimize-notes.md` at the repository root when it exists: the
repository's own files, conventions, commands and open leads. Where it and
this file disagree, the repository's notes win.
