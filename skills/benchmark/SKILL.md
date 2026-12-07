---
name: benchmark
description: Benchmarks for a Dart package on microbench. Add one (a benchmark/<name>.dart file plus its group in the suite that writes BENCHMARK.md), measure a performance change before and after on the same machine with identical output, or regenerate BENCHMARK.md on a reference machine. Use for a new algorithm or competing package, "add benchmarks", any speed-motivated change, "is this faster?", or refreshing benchmark tables.
argument-hint: "add <name> [competing package] | <name> [baseline-git-ref]"
---

# Benchmark: add one, or measure a change

The harness is [microbench](https://bitanon.dev/microbench/), a dev
dependency. Each `benchmark/<name>.dart` has its own `main()`, and
`benchmark/benchmark.dart` is the suite that writes BENCHMARK.md. First
read the repository's notes (last section): they name the files to copy,
the sizes, how inputs are made, the suite's maps and the extra proof tests,
and win where they disagree with this file.

- **Adding** a benchmark: part A.
- **Measuring** a change: part B. If no file covers the touched code, do
  part A first.
- **Refreshing** BENCHMARK.md: part C.

## Rules

- **Correctness first.** The touched code's tests pass before any number
  counts. A faster change with different output is a bug.
- **Benchmarks load the machine** and can take minutes. Run the full suite
  only when asked; otherwise run one file or a filter.
- **One benchmark at a time.** Concurrent runs skew each other. While one
  runs, even in the background, start no other benchmark and no heavy
  compile or test run; queue the before and after runs in one command.
- **The VM comes first.** A change that makes the VM (native and JIT)
  faster ships even when node or wasm get slower; their tests must still
  pass. Benchmark node or wasm only for code that runs only on the web, and
  there the web numbers decide.
- **Never touch the working tree for a baseline.** No `git stash`,
  `checkout` or `restore`: the maintainer edits and stages files while you
  work. Use a separate worktree; if its path already exists as a stale
  worktree, ask before removing it.
- **Output goes to `build/`** (gitignored) or a scratch directory, never to
  tracked files.
- **Never commit a regenerated BENCHMARK.md** except under part C.
- Every file takes microbench's options: `--quick` while iterating, `--full`
  for numbers to compare, `--verify` to check that the rows of each group
  return the same output, `--filter='<Title> / <Name> /'` (a regex over
  `title / name / library`), `--save` and `--baseline`.

## A. Add a benchmark

A benchmark is done when it runs on its own **and** appears in the suite.

### A1. `benchmark/<name>.dart`

Copy the closest existing file the notes list, then:

- **A comparison is not mandatory.** Compare against other packages when
  they implement the same thing. When none does, a benchmark with only this
  package's row is fine. Never add a dependency just to have a peer; a new
  dev dependency needs the maintainer's approval first.
- **Header:** the copyright lines every other file has.
- **Imports:** the package itself, each compared package with a short
  prefix (`as pc`), `package:microbench/microbench.dart` (`SyncBenchmark`,
  `AsyncBenchmark`, `runMain`, `Metric`) and `'_common.dart'` (the standard
  sizes and the table helpers such as `measureSizes` and `measureTable`).
- **One class per library** (and per direction or operation when there are
  several). The name passed to `super` is the library as the table shows
  it, such as `'pointycastle'` or `'dart:convert'`.
- **Same base class for every row.** If any compared library is async, make
  every class in the file an `AsyncBenchmark`, so all rows pay the same
  `await` overhead. Otherwise `SyncBenchmark`.
- **Identical input for every library,** built in the constructor, never in
  `run()`. Use a `Uint8List` for every library: a plain `List<int>` makes
  every byte read an interface call, and mixing types skews a row. A library
  whose API takes only a `String` gets one, and then this package does the
  same conversion inside `run()`. The notes say how the bytes are made.
- **`run()` does exactly the work a user's call does,** and nothing else.
  Construct the object inside `run()` when users construct one per call, so
  setup is measured for every library alike. `setup()` and `teardown()` run
  outside the timing.
- **`run()` returns the result,** so it is not optimized away and
  `--verify` can check that the rows of a group did the same work. Return
  comparable bytes. When two libraries differ only in a default that costs
  the same (a start counter, a padding flag), pass the other value
  explicitly so the outputs match.
- **`main`** measures one table with `measureSizes` over the standard
  sizes, in a group named as in the README, **this package's row first**:
  it is the baseline of every ratio. Use the same rows, in the same order,
  as the group in `benchmark.dart`:
  ```dart
  void main(List<String> args) => runMain(args, () async {
        await measureSizes('<Display Name>', {
          '<Display Name>': (size) => [
                PackageBenchmark(size),
                OtherBenchmark(size),
              ],
        });
      });
  ```
  Every group lists the same rows for every size. For a row that cannot run
  at one size, return `const SkippedBenchmark('<name>', '<reason>')` there.
- **Not every benchmark is throughput.** Work with no payload size (a key
  derivation at a security level, a key exchange, a generator that makes
  one value per run) uses `measureTable` with its own columns and
  `metric: Metric.runtime` or `Metric.rate`. The notes list which.

### A2. Register it in `benchmark/benchmark.dart`

- Import the file with a prefix, `import '<name>.dart' as <name>;`, next to
  the others.
- Add a `"<Display Name>": (size) => [...]` group to the matching map, next
  to its family, using the README's name, **this package's row first**.
  Keep the `(size) => [...]` closures: a group is built only when its column
  is measured, so other groups' inputs do not stay alive.
- A new package needs a `- **Name** : https://pub.dev/packages/...` line in
  `writeHeaders()` and an entry under `dev_dependencies` only, never
  `dependencies`, with a version range like the others. If it does not
  support the package's lowest SDK, CI needs a step that removes it there.

### A3. Check

```sh
dart analyze --fatal-infos                       # benchmark/ is analyzed too
dart run benchmark/<name>.dart --quick --verify  # the file on its own, JIT
dart run microbench benchmark/<name>.dart        # the same, compiled to native
dart run benchmark/benchmark.dart --quick --filter='<Display Name> /'
                                                 # its rows in the suite
```

Every library should produce a number, and the ratios should be plausible
next to the neighbouring rows in BENCHMARK.md. A competitor several times
faster usually skipped work: different input type or content, setup outside
`run()`, a buffered call that never finished, a missing direction or tag.
`--verify` catches most of it; skip it only where outputs legitimately
differ (time-based or random values).

## B. Measure a change

A performance change ships only with **both numbers** and **identical
output**. JIT warm-up, machine load and differences between machines all
produce numbers that lie.

- **Same machine, same session** for before and after. Numbers from
  different machines, or from a laptop on battery and on power, are not
  comparable.
- **Compile to native.** Committed tables come from AOT-compiled code, and
  JIT numbers can differ a lot. Never compare a JIT run with a native one.
  JIT runs are fine for ranking ideas while iterating.
- **Let microbench compare.** It alternates the rows of a table in rounds,
  and with `--baseline` it tests every cell for a significant change. Still
  run each side at least twice and check the runs agree within a few
  percent.

### B1. Pick the file

Use the file for the code you touched. If the touched code is shared (a
base class, a block loop, a table), pick two or three files that exercise
it in different ways, as the notes suggest. For suite rows, run
`benchmark/benchmark.dart` with `--filter`.

### B2. Baseline, then candidate

The baseline is `HEAD` unless the arguments give another ref:

```sh
mkdir -p build
git worktree add ../<repo>-baseline HEAD
(cd ../<repo>-baseline && dart pub get && dart run microbench benchmark/<name>.dart --save=../<repo>/build/before.jsonl)
git worktree remove --force ../<repo>-baseline
dart run microbench benchmark/<name>.dart --baseline=build/before.jsonl --save=build/after.jsonl
```

`dart run microbench <file>` compiles the file to a native executable and
runs it (`--target=jit` for the JIT). The second run prints a
Before/After/Change/Verdict table; a `regression` verdict is a change past
`--threshold` (default 5%) that is also significant. To compare saved runs
again without measuring: `dart run microbench diff build/before.jsonl
build/after.jsonl`.

**Web-only code.** If the change touched code that runs only on the web (a
32-bit twin, a JS-specific branch), the VM numbers say nothing about it.
Measure it compiled to JS on node; otherwise skip node:

```sh
dart run microbench --target=js --format=text benchmark/<name>.dart
```

(`--target=wasm` for dart2wasm.) `--save` and `--baseline` need a native
runtime, so compare the two printed tables. Ignore competitor rows that
crash on node.

Numbers from a standalone scratch harness only rank ideas: the full AOT
build inlines differently. The before/after table comes from the
repository's benchmark files. The `optimize` skill lists more traps (input
types, small sizes, constant data).

### B3. Prove the output is unchanged

Run the touched code's known-answer tests and its differential tests
against other packages, on the VM and on node (`dart test -p node`): web
ints are doubles, and a fast VM trick can break there. If the changed path
has no known-answer coverage (a block boundary, a partial last block, a long
input), dump outputs for varied inputs from the baseline worktree (lengths
0, 1, block−1, block, block+1, 1000, random data) and diff them against the
candidate. Expected values come from the baseline or an outside reference,
never from the new code. Add the case as a test.

### B4. Report

One table per benchmark: row × size with before, after and Δ%, plus the
machine, `dart --version` and the target (native, JIT, JS, wasm). Then:

- **Noise:** a change microbench does not call significant, or within ±3%,
  is noise, not a win.
- **Regressions:** one past 3% at any size on the VM gets called out, not
  averaged away. A node or wasm slowdown in shared code is reported, not a
  reason to drop a VM win. A change that speeds up large inputs but slows small ones is a
  trade-off for the maintainer to decide.
- **Competitors:** if the package lost a `[best]` mark it held before, say
  so.
- **Small inputs are noisy:** say so when reporting them.
- The test run that proves identical output, and a proposed commit message
  with the numbers.

Report a failed optimization honestly and recommend reverting it: "it
should be faster in theory" does not survive the measurement.

## C. Regenerate BENCHMARK.md (only on a reference machine)

BENCHMARK.md is generated, and the README embeds it verbatim. Its numbers
mean something only from a reference machine: the ones `scripts/benchmark.sh`
(macOS) and `scripts\benchmark.bat` (Windows) name in the footer they write.
Check this machine's CPU against that name:

```sh
sysctl -n machdep.cpu.brand_string                          # macOS
powershell -c "(Get-CimInstance Win32_Processor).Name"      # Windows
```

- **Match, and the maintainer asked:** run the script for this platform. It
  runs the VM tests, compiles `benchmark/benchmark.dart`, rewrites
  BENCHMARK.md with the machine and SDK footer, and re-embeds it in the
  README. Close other heavy programs first; microbench warns when a table's
  samples varied too much to trust.
- **Anything else:** measurement only. Never commit BENCHMARK.md or the
  README's benchmark section, and revert them if your diff touches them.

Then sanity-check the diff of BENCHMARK.md:

- A cell that moved more than about 2× with no code change touching that
  algorithm is suspect: rerun that file before accepting it.
- Bars, winner marks and ratios are generated by `benchmark/benchmark.dart`;
  never hand-edit them.
- If BENCHMARK.md changed any other way, re-embed it with
  `dart run tool/sync_benchmark_readme.dart`; never splice the README by
  hand. Other embeds (`<!-- file: example/... -->`) are separate.
- Never mix runs from different machines in one BENCHMARK.md.

## In this repository

Read `.claude/benchmark-notes.md` at the repository root when it exists:
the files to copy, class names, how inputs are made, the suite's maps,
review traps, representative files for shared code, web-only paths and the
extra proof tests. Where it and this file disagree, the repository's notes
win.
