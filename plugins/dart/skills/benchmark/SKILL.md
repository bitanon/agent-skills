---
name: "benchmark"
description: "Add microbench benchmarks for Dart algorithms or competing packages, measure performance before and after a change while verifying identical output, or regenerate BENCHMARK.md on a reference machine. Use for a new algorithm or competing package, \"add benchmarks\", any speed-motivated change, \"is this faster?\", or refreshing benchmark tables."
---

# Benchmark: add one, or measure a change

The harness is [microbench](https://bitanon.dev/microbench/), a dev
dependency. Each `benchmark/<name>.dart` has its own `main()`;
`benchmark/benchmark.dart` is the suite that writes BENCHMARK.md. First read
the repository's notes (last section); they win where they disagree.

Adding a benchmark: part A. Measuring a change: part B (after A if no file
covers the touched code). Refreshing BENCHMARK.md: part C.

## Rules

- **Correctness first:** the touched code's tests pass before any number
  counts. A faster change with different output is a bug.
- **One benchmark at a time; the full suite only when asked.** While one
  runs, even in the background, start no other benchmark, compile or test
  run. Queue the before and after runs in one command.
- **The VM comes first.** A VM win (native and JIT) ships even when node or
  wasm get slower, as long as their tests pass. Benchmark node or wasm only
  for web-only code; there the web numbers decide.
- **Never touch the working tree for a baseline** (`git stash`, `checkout`,
  `restore`): use a separate worktree, and ask before removing a stale one.
- **Output goes to `build/`** or a scratch directory. BENCHMARK.md changes
  only under part C.
- **Options** every file takes: `--quick` while iterating, `--full` for a
  close call, `--verify` (the rows of a suite return the same output),
  `--filter='<Title> / <Suite> /'` (a regex over `title / suite / row`),
  `--save` and `--baseline`.

## A. Add a benchmark

Done when it runs on its own **and** appears in the suite.

### A1. `benchmark/<name>.dart`

Copy the closest file the notes list, then:

- **Peers are optional.** A file with only this package's row is fine. A
  new dev dependency needs the maintainer's approval.
- **Imports:** the package; each compared package with a short prefix
  (`as pc`); `package:microbench/microbench.dart`; and `'_common.dart'`
  (the standard sizes, `measureSizes`, `measureTable`).
- **One class per library** (and per direction or operation), named for
  `super` as the table shows it (`'pointycastle'`, `'dart:convert'`).
  `AsyncBenchmark` for every row if any library is async, otherwise
  `SyncBenchmark`.
- **Identical input, built in the constructor:** a `Uint8List` for every
  library. Where a library takes only a `String`, this package does the
  same conversion inside `run()`.
- **`run()` does exactly a user's call,** constructing the object inside
  when users make one per call, and **returns the result** as comparable
  bytes, so nothing is optimized away and `--verify` can compare. Where
  two libraries differ in a default that costs the same, pass the other
  value so the outputs match.
- **`main`** measures one table, named as in the README, with **this
  package's row first** (the baseline of every ratio):
  ```dart
  Future<void> main(List<String> args) => microbench(args, () async {
        await measureSizes('<Display Name>', {
          '<Display Name>': (size) => [
                PackageBenchmark(size),
                OtherBenchmark(size),
              ],
        });
      });
  ```
  Every size lists the same rows; one that cannot run at a size returns
  `const SkippedBenchmark('<name>', '<reason>')`.
- **Not throughput** (a key derivation, a key exchange, one value per
  run): `measureTable` with its own columns and `Metric.runtime` or
  `Metric.rate`.

### A2. Register it in `benchmark/benchmark.dart`

- `import '<name>.dart' as <name>;`, and a
  `"<Display Name>": (size) => [...]` suite in the matching map, next to
  its family, this package's row first. Keep the closures: a suite is
  built only when its column is measured.
- A new package: a `- **Name** : https://pub.dev/packages/...` line in
  `writeHeaders()` and a `dev_dependencies` entry. If it doesn't support
  the lowest SDK, CI needs a step that removes it there.

### A3. Check

```sh
dart analyze --fatal-infos                       # benchmark/ is analyzed too
dart run benchmark/<name>.dart --quick --verify  # the file on its own, JIT
dart run microbench benchmark/<name>.dart        # the same, compiled to native
dart run benchmark/benchmark.dart --quick --filter='<Display Name> /'
```

Every library should produce a number, with ratios plausible next to the
neighbouring rows. A competitor several times faster usually skipped work
(another input type, setup outside `run()`, an unfinished buffered call, a
missing direction or tag); `--verify` catches most of it, so skip it only
where outputs legitimately differ. Or this package's public call pays for
objects the competitor's doesn't: time the public call against the
internal function before calling the algorithm slower. A new public fast
path is the maintainer's decision.

## B. Measure a change

A performance change ships only with **both numbers** and **identical
output**, from the same machine, session and power source, **native, not
JIT** (JIT only ranks ideas).

### B1. Pick the file

The file for the code you touched; for shared code, two or three files
that exercise it differently, as the notes suggest; for suite rows,
`benchmark/benchmark.dart` with `--filter`.

### B2. Baseline, then candidate

The baseline is `HEAD` unless the owner names another ref. Compile both
sides with aligned loops: placement alone moved unchanged loops by 7-90%,
and aligned they matched within 1.4%.

```sh
mkdir -p build/ab
git worktree add ../<repo>-baseline HEAD
(cd ../<repo>-baseline && dart pub get && dart compile exe --extra-gen-snapshot-options=--align-all-loops benchmark/<name>.dart -o ../<repo>/build/ab/before.exe)
git worktree remove --force ../<repo>-baseline
dart compile exe --extra-gen-snapshot-options=--align-all-loops benchmark/<name>.dart -o build/ab/after.exe
build/ab/before.exe --quick --save=build/ab/before.jsonl
build/ab/after.exe --quick --baseline=build/ab/before.jsonl --save=build/ab/after.jsonl
```

Compile both before measuring, then run one after the other on a quiet
machine. The second prints Before/After/Change/Verdict; a `regression` is
a significant change past `--threshold` (5%) and sets exit code 1, even in
a row the change cannot reach. Confirm a quick result in standard runs (no
`--quick`) before calling it, and use `--full` (3 pooled processes) only
for a close call: a quick A/B once read 7-23% slower what standard runs
read 4-11% faster. `dart run microbench diff <before> <after>` compares
saved runs again. `dart run microbench <file>` compiles and runs in one
step, without aligned loops.

**Web-only code** (a 32-bit twin, a JS branch) is measured on node, with
at least 6 processes a side, since V8 can put a whole process in a slow
mode: `dart run microbench benchmark/<name>.dart --target=js --processes=6`
with `--save` in the baseline worktree and `--baseline` in the candidate
(`--target=wasm` for dart2wasm; microbench 0.10.3 or later). A competitor
that does not compile to JS goes out of the program on both sides.

A scratch harness only ranks ideas; the before/after table comes from the
repository's files. The `optimize` skill lists more traps.

### B3. Prove the output is unchanged

Run the touched code's known-answer and differential tests on the VM and
node. If the changed path has no known-answer coverage, dump outputs from
the baseline worktree for lengths 0, 1, block−1, block, block+1, 1000 and
random data, diff them against the candidate, and add the case as a test.
Expected values come from the baseline or an outside reference.

### B4. Report

One table per benchmark, row × size with before, after and Δ%, plus the
machine, `dart --version` and the target. Then:

- **Noise:** not significant, or within ±3%, is not a win.
- **Regressions:** past 3% at any size on the VM, called out, not averaged
  away. A web slowdown in shared code is reported, not a reason to drop a
  VM win. Faster on large inputs but slower on small is the maintainer's
  trade-off. A row the change cannot reach that moves is noise or
  placement: say so.
- **Competitors:** say if the package lost a `[best]` mark it held.
- The test run proving identical output, and a proposed commit message
  with the numbers.

Report a failed optimization honestly and recommend reverting it.

## C. Regenerate BENCHMARK.md (only when the maintainer asks)

BENCHMARK.md is generated, and the README embeds it. Its numbers count
only from the maintainer's reference machines; its last line,
`> Measured on <processor>, ...`, names the one that made it. This
machine's CPU:

```sh
sysctl -n machdep.cpu.brand_string                          # macOS
powershell -c "(Get-CimInstance Win32_Processor).Name"      # Windows
lscpu | grep 'Model name'                                   # Linux
```

- **Asked:** on the machine named, run the regenerate script the notes
  name; it rewrites BENCHMARK.md and re-embeds it in the README.
- **Asked, only some benchmarks changed, and this CPU matches the
  `> Measured on` line:** compile the suite as the script does and run it
  with the script's options plus `--filter=REGEX --update=<the run it
  saved>`: microbench measures the matching suites whole, keeps the other
  cells and saves the merged run. Then re-embed. If it refuses, run the
  full script.
- **Anything else:** measurement only. Never commit BENCHMARK.md or the
  README's benchmark section; revert them if your diff touches them.

Then check the diff of BENCHMARK.md:

- A cell that moved more than about 2× with no change to its algorithm is
  suspect: rerun that file, and read its `run()` against part A (an API
  change can make one row do more work).
- With `--update`, only the measured cells and the peak memory of the
  `> Measured on` line should change.
- Judge a move against the peer rows of its suite: when the SDK changed
  between runs, a move no bigger than theirs is the SDK or the machine.
- Rerun a suite for a reason, never to turn losses into wins: measure
  whole suites and keep what they give.
- Bars, marks and ratios are generated: never hand-edit them, re-embed
  only with the tool the notes name, and never mix machines in one file.

## In this repository

Read `.claude/benchmark-notes.md` at the repository root when it exists:
the files to copy, class names, inputs, the suite's maps, review traps,
web-only paths, extra proof tests, and how BENCHMARK.md is regenerated.
Where it and this file disagree, the notes win.
