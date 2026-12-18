---
name: "testing"
description: "Write tests whose expected values come from outside the code, in the shared test/ layout with long vectors in fixtures/, run them on the VM, node and wasm, and keep lib/ at 100% line coverage by closing each uncovered line by its cause. For a new algorithm, a large refactor, an audit or \"is this correct?\", add two independent references, mutation checks and an evidence table. Use when writing or fixing tests, when the coverage check fails, or when new lib/ code lands."
---

# Testing

"Correct" is a claim about evidence: every variant and every path of the
code gives the answer that a source outside the code gives. A test adds to
that evidence only when its expected value comes from outside the code, it
runs on every platform the code runs on, and every line of `lib/` is
reached by a test that checks what the line did. First read the
repository's notes (last section): its references, where each kind of test
lives, and its traps.

## Hard rules

- **The expected value comes from outside the code under test:** a spec,
  a published test vector, or an independent implementation. Never from
  the code's own output.
- **A round trip proves nothing alone.** Decode of encode, decrypt of
  encrypt: a completely wrong transform can still round-trip.
- **Never invent a vector.** Cite its source (RFC, FIPS, NIST, the
  reference repository). If none exists, generate it with an independent
  implementation and record the exact command in a comment.
- **A skipped test is not a passing one.** A test that runs only on the VM
  leaves the web unproven; say so.
- **Don't change a test to make it pass.** A test that disagrees with a
  cited source is a finding: report it and ask. Never loosen an `expect`,
  change an expected value, or skip a test to get green.
- **A throw is checked by its type and its text.** A bare
  `throwsFormatException` or `throwsArgumentError` also passes when an
  earlier check throws the same type, so the check under test may never
  run. Match the whole `'$e'` with the shared matcher in `test/utils.dart`:
  ```dart
  /// Matches a call that throws a [T] whose `toString()` matches [message].
  Matcher throwsWith<T>(Object message) =>
      throwsA(isA<T>().having((e) => '$e', 'toString()', message));
  ```
  ```dart
  expect(() => fromHex('0g'),
      throwsWith<FormatException>('FormatException: Invalid character 103 at 1'));
  ```
  In a table of bad inputs, each row carries its own expected text. Pass a
  matcher instead of a string only for text that is not known in advance:
  text the platform writes, which differs between the VM and the web
  (`startsWith(...)`), or a fuzz rejection (a pattern of the messages the
  code writes). A reference package's rejection is checked by type alone:
  its text is not ours.

## Lay out the tests

Every repository uses the same folders; a folder exists only when it has
tests. The notes say what goes where in this repository.

```text
test/
  <feature>_test.dart   one per public feature (codec, algorithm, cipher,
                        class), named after its lib/src file
  core/                 the base classes and shared machinery
  compare/              differential tests against other packages or a
                        spec algorithm written out, <feature>_test.dart
  platform/             one platform's code against another: a 32-bit or
                        web version against the VM's, web-only behavior
  regression/           bugs that cut across features
  fixtures/             long vector tables, <feature>_vectors.dart
  utils.dart            shared helpers (random inputs, input-type checks,
                        the throwsWith matcher)
```

- **Groups** are named after the feature, then what they check:
  `'<Feature> known answers'`, `'<Feature> round trip'`,
  `'<Feature> paths agree'`, `'<Feature> rejection'`, plus named groups
  for rare branches. A test file is the logic; it reads as a list of
  claims.
- **Fixtures:** a vector table longer than a screen moves out of the test
  file into `test/fixtures/<feature>_vectors.dart`, as a public top-level
  `const` named after the feature (`utf16DecodeVectors`), its source
  cited above it. Prefer a list of records, one per vector:
  ```dart
  // RFC 4648, section 10.
  const base64Vectors = [
    ('', ''),
    ('f', 'Zg=='),
  ];
  ```
  The test file imports it and loops: one `test` per vector, its name
  built from the input, so a failure names the vector.
- **A file that imports `dart:io`** carries `@TestOn('vm')`; keep web-safe
  tests out of it so node and wasm run them too.

## Write the tests

- **Known answers** for every variant, parameter set, key or output size:
  the spec's own vectors, plus the edge lengths (empty, one byte, one
  block, one block ± 1, several blocks).
- **Differential** against an independent implementation, when one
  exists: byte-for-byte equal output for every variant both sides
  support, over every length from 0 to a few blocks past every threshold,
  random inputs from several seeds.
- **Every path agrees:** one-shot and streaming with chunk sizes 1, odd and
  large; convenience functions and the classes behind them; each input
  list type (`Uint8List`, views at offsets 1-7, plain `List<int>`, which
  can hold values a `Uint8List` would clip); and platform twins (a 32-bit
  or web path against the VM path).
- **Rejection:** invalid input throws the documented error type with the
  documented message: bad lengths, bad characters, out-of-range values, a
  changed tag or checksum. Authenticated data must fail closed.
- **Rare branches, hit on purpose:** a carry, a counter wrap, a partial
  final block, a fix-up. Random inputs seldom reach them: find an input by
  brute force in an instrumented scratch copy, and add it as a named test
  with an external expected value.
- **Names say what is checked,** often the input itself (`"0g" throws
  "Invalid character 103 at 1"`), so a failure reads as a bug report.
- **Platform tags only when needed:** tag a test VM-only only when it
  genuinely cannot run on the web (files, processes, 64-bit values). A
  tag does not help a 64-bit literal: dart2js rejects the whole file, so
  node runs none of its tests. Build such a value from bytes, or write
  2^63 - 1 as `-1 >>> 1`.
- **A 64-bit `int` against a hex vector:** a Dart `int` is signed, so a
  value with the top bit set prints negative, and `toUnsigned(64)` leaves
  it unchanged. Compare with
  `BigInt.parse(hex, radix: 16).toSigned(64).toInt()`, or compare the hex
  of the bytes.

## Run them everywhere

Run the full suites, not only the file you touched: shared code is tested
from many files.

```sh
dart test -p vm
dart test -p node
dart test -P wasm          # in its own command: chained, it has hung
```

Number handling differs between the VM, JavaScript and WebAssembly (53-bit
ints, 32-bit bitwise operations, stores through typed-data views that do not
truncate on wasm): a failure on one platform only is a real bug until shown
otherwise, in the test or in `lib/`.

CI also runs the lowest SDK the package supports, where an SDK routine
used for expected values can be wrong: `BigInt.modPow` on Dart 3.0.7 gave
wrong powers for 804 of 1,224 cases modulo a 384-bit prime, (p - 1)^(p - 2)
among them, and none on 3.14, so a test passed locally and failed only in
that job. Build expected values from the plainest operations (`*` and `%`
in a square-and-multiply loop). Run a failure seen only on an old SDK with
that SDK, downloaded from `storage.googleapis.com/dart-archive` into a
scratch folder.

## Close coverage

Coverage is collected on the VM only. Performance comes first: never slow
`lib/` code or reshape it to cover a line. If the fastest code leaves a
line no test can reach, ask the owner for an ignore (below).

```sh
sh scripts/globals.sh                 # once per machine
sh scripts/coverage.sh                # VM tests with coverage -> coverage/
dart run tool/check_coverage.dart     # lists uncovered lines; exits 1 below 100%
```

Each script has a `.bat` twin for Windows. CI may not run the check: run it
after every change to `lib/`. For each uncovered line, ask why no test
reaches it, and close it by its cause:

- **No test asks for it:** write one that reaches it *and* asserts what it
  did, with an outside expected value. A test that only calls the code
  proves nothing.
- **An error path:** test the throw with its type and message.
- **A rare branch:** find an input that reaches it (above).
- **Code for another platform** (a web twin, a 32-bit path): move it into
  its own file or class that the VM can import, and test it against the VM
  path. A platform check inline in a function cannot be covered; a
  separate twin can.
- **Dead code** (no caller, a condition that cannot hold): remove it. If
  it is public API, ask first.
- **Code no test process can reach** (a real terminal, a child process the
  test spawns, a web-only branch): shrink it to a line or two and inject
  the rest (parameters, zones) so tests reach it. Only then mark the
  remainder, with the reason in the comment:
  ```dart
  // coverage:ignore-start
  // Only on a real terminal; tests pass `columns`.
  ...
  // coverage:ignore-end
  ```
  A new ignore needs the owner's approval.

To see which tests reach a line, append `throw StateError('PROBE');` to it
in a scratch copy, run the suite, and read which tests fail.

Never: an ignore for code a test could reach, a test without an assertion,
excluding a file from the measurement, lowering the threshold, or making
code public or `@visibleForTesting` only to cover it.

## Proving a new algorithm or audit

For a new algorithm, a large refactor, an audit or "is this correct?",
everything above, plus:

- **Two independent references.** The differential tests compare with two
  implementations that agree with each other and with the spec's vectors.
  One reference can share your mistake. With fewer than two, the evidence
  table names it as a gap.
- **Mutation checks: do the tests bite?** In a separate copy
  (`git worktree add ../<repo>-mutant HEAD`), break the code on purpose:
  flip a constant, drop a mask, swap two rounds, change a boundary by one.
  Each mutation must fail at least one test. A survivor marks a gap: add
  the test that kills it. Never mutate the owner's working tree.
- **The evidence table,** one row per variant or path:

  | Variant | Known answers (source) | Differential (references, range) | Paths agree | Rejects | Rare branches | Platforms | Mutations killed |
  | ------- | ---------------------- | -------------------------------- | ----------- | ------- | ------------- | --------- | ---------------- |

  Then the gaps: what is unproven, why, and the test that would close it.
  Say "proven" only when every cell of every row is filled.

For a change to existing code whose output must not change, also run the
`optimize` skill's differential dump (section "Proving it") between the
baseline and the new build.

## Report

Tests added, by file, with the source of each expected value. The result on
each platform (PASS, FAIL, or SKIPPED with the reason). Coverage before and
after (`hit/total`), and for each line that was uncovered, the cause and
what closed it. Any new ignore, with its reason, for the owner to approve.
For a proof, the evidence table and its gaps.

## In this repository

Read `.claude/testing-notes.md` at the repository root when it exists. It
holds only what this file cannot know: the trusted references, which
folders it uses and what goes in each, and the repository's own traps. Where the two disagree,
the repository's notes win.
