---
name: "testing"
description: "Write tests whose expected values come from outside the code, in the shared test/ layout with long vectors in fixtures/, run them on the VM, node and wasm, and keep lib/ at 100% line coverage by closing each uncovered line by its cause. For a new algorithm, a large refactor, an audit or \"is this correct?\", add two independent references, mutation checks and an evidence table. Use when writing or fixing tests, when the coverage check fails, or when new lib/ code lands."
---

# Testing

A test is evidence only when its expected value comes from outside the
code, it runs on every platform the code runs on, and every line of `lib/`
is reached by a test that checks what the line did. First read the
repository's notes (last section): its references, where each kind of test
lives, and its traps.

## Hard rules

- **The expected value comes from outside the code under test:** a spec, a
  published vector or an independent implementation, with its source
  cited. Never the code's own output, never an invented vector. If no
  vector exists, generate one with an independent implementation and
  record the command in a comment.
- **A round trip proves nothing alone:** a wrong transform can still
  round-trip.
- **A skipped test is not a passing one.** A test that runs only on the VM
  leaves the web unproven; say so.
- **Don't change a test to make it pass.** A test that disagrees with a
  cited source is a finding: report it and ask. Never loosen an `expect`,
  change an expected value, or skip a test to get green.
- **A throw is checked by its type and its text.** A bare
  `throwsArgumentError` also passes when an earlier check throws the same
  type. Match the whole `'$e'` with the matcher in `test/utils.dart`:
  ```dart
  /// Matches a call that throws a [T] whose `toString()` matches [message].
  Matcher throwsWith<T>(Object message) =>
      throwsA(isA<T>().having((e) => '$e', 'toString()', message));
  ```
  ```dart
  expect(() => fromHex('0g'),
      throwsWith<FormatException>('FormatException: Invalid character 103 at 1'));
  ```
  Pass a matcher instead of a string only for text not known in advance:
  text the platform writes (`startsWith(...)`), or a fuzz rejection. A
  reference package's rejection is checked by type alone.

## Lay out the tests

A folder exists only when it has tests. The notes say what goes where.

```text
test/
  <feature>_test.dart   one per public feature, named after its lib/src file
  core/                 the base classes and shared machinery
  compare/              differential tests against other packages or a
                        spec algorithm written out
  platform/             one platform's code against another's
  regression/           bugs that cut across features
  fixtures/             long vector tables, <feature>_vectors.dart
  utils.dart            shared helpers (random inputs, throwsWith)
```

- **Groups** are named after the feature, then what they check:
  `'<Feature> known answers'`, `'<Feature> round trip'`,
  `'<Feature> paths agree'`, `'<Feature> rejection'`, plus named groups
  for rare branches.
- **Fixtures:** a vector table longer than a screen moves to
  `test/fixtures/<feature>_vectors.dart` as a public top-level `const`
  named after the feature, its source cited above it, preferably a list
  of records. The test loops, one `test` per vector, named from the input.
  ```dart
  // RFC 4648, section 10.
  const base64Vectors = [
    ('', ''),
    ('f', 'Zg=='),
  ];
  ```
- **A file that imports `dart:io`** carries `@TestOn('vm')`; keep web-safe
  tests out of it.

## Write the tests

- **Known answers** for every variant, parameter set and size: the spec's
  vectors, plus the edge lengths (empty, one byte, one block ± 1, several
  blocks).
- **Differential** against an independent implementation: equal output
  for every variant both support, over every length from 0 to a few
  blocks past every threshold, random inputs from several seeds.
- **Every path agrees:** one-shot and streaming with chunk sizes 1, odd
  and large; convenience functions and their classes; each input list
  type (`Uint8List`, views at offsets 1-7, plain `List<int>` with values
  a `Uint8List` would clip); platform twins.
- **Rejection:** invalid input throws the documented type and message. A
  changed tag or checksum fails closed.
- **Rare branches, hit on purpose** (a carry, a counter wrap, a partial
  final block, a fix-up): find an input by brute force in an instrumented
  scratch copy, and add it as a named test with an external expected
  value.
- **Names say what is checked,** often the input itself, so a failure
  reads as a bug report.
- **Tag a test VM-only only when it cannot run on the web.** A tag does
  not help a 64-bit literal: dart2js rejects the whole file. Build such a
  value from bytes, or write 2^63 - 1 as `-1 >>> 1`.
- **A 64-bit `int` against a hex vector** is signed: compare with
  `BigInt.parse(hex, radix: 16).toSigned(64).toInt()`, or compare the hex
  of the bytes.

## Run them everywhere

Run the full suites, not only the file you touched.

```sh
dart test -p vm
dart test -p node
dart test -P wasm          # in its own command: chained, it has hung
```

Numbers differ between the VM, JavaScript and WebAssembly (53-bit ints,
32-bit bitwise operations, untruncated stores through views on wasm): a
failure on one platform only is a real bug until shown otherwise.

CI also runs the lowest SDK the package supports, where an SDK routine
used for expected values can be wrong (`BigInt.modPow` on Dart 3.0.7, for
a 384-bit modulus). Build expected values from the plainest operations
(`*` and `%` in a square-and-multiply loop), and reproduce such a failure
with that SDK, from `storage.googleapis.com/dart-archive`, in a scratch
folder.

## Close coverage

Coverage is collected on the VM only. Performance comes first: never slow
or reshape `lib/` code to cover a line.

```sh
sh scripts/globals.sh                 # once per machine
sh scripts/coverage.sh                # VM tests with coverage -> coverage/
dart run tool/check_coverage.dart     # lists uncovered lines; exits 1 below 100%
```

Each script has a `.bat` twin. Run the check after every change to
`lib/`, and close each uncovered line by its cause:

- **No test asks for it:** write one that reaches it *and* asserts what
  it did, with an outside expected value.
- **An error path:** test the throw with its type and message.
- **A rare branch:** find an input that reaches it (above).
- **Code for another platform:** move it into its own file or class that
  the VM can import, and test it against the VM path.
- **Dead code:** remove it. If it is public API, ask first.
- **Code no test process can reach** (a real terminal, a spawned child):
  shrink it to a line or two and inject the rest. Only then mark the
  remainder, with the reason; a new ignore needs the owner's approval.
  ```dart
  // coverage:ignore-start
  // Only on a real terminal; tests pass `columns`.
  ...
  // coverage:ignore-end
  ```

To see which tests reach a line, add `throw StateError('PROBE');` to it
in a scratch copy and read which tests fail.

Never: an ignore for code a test could reach, a test without an
assertion, a file excluded from the measurement, a lower threshold, or
code made public or `@visibleForTesting` only to cover it.

## Proving a new algorithm or audit

For a new algorithm, a large refactor, an audit or "is this correct?",
everything above, plus:

- **Two independent references** that agree with each other and with the
  spec's vectors: one can share your mistake. With fewer, the evidence
  table names the gap.
- **Mutation checks,** in a separate copy
  (`git worktree add ../<repo>-mutant HEAD`), never the owner's tree:
  flip a constant, drop a mask, swap two rounds, move a boundary by one.
  Each must fail a test; a survivor gets the test that kills it.
- **The evidence table,** one row per variant or path, then the gaps:
  what is unproven, why, and the test that would close it. Say "proven"
  only when every cell is filled.

  | Variant | Known answers (source) | Differential (references, range) | Paths agree | Rejects | Rare branches | Platforms | Mutations killed |
  | ------- | ---------------------- | -------------------------------- | ----------- | ------- | ------------- | --------- | ---------------- |

For a change whose output must not change, also run the `optimize`
skill's differential dump (section "Proving it").

## Report

Tests added, by file, with the source of each expected value. The result
on each platform (PASS, FAIL, or SKIPPED with the reason). Coverage before
and after, and for each uncovered line its cause and what closed it. Any
new ignore, for the owner to approve. For a proof, the evidence table.

## In this repository

Read `.claude/testing-notes.md` at the repository root when it exists: the
trusted references, which folders it uses and what goes in each, and the
repository's own traps. Where the two disagree, the notes win.
