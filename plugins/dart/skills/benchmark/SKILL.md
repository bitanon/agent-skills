---
name: "benchmark"
description: "Add microbench benchmarks for Dart algorithms or competing packages, measure performance before and after a change while verifying identical output, or regenerate BENCHMARK.md on a reference machine. Use for a new algorithm or competing package, \"add benchmarks\", any speed-motivated change, \"is this faster?\", or refreshing benchmark tables."
---

# Benchmark: add one, or measure a change

The harness is [microbench](https://bitanon.dev/microbench/), a dev
dependency. Each `benchmark/<name>.dart` has its own `main()`;
`benchmark/benchmark.dart` is the suite that writes BENCHMARK.md. First read
the repository's notes (last section); they win where they disagree with
this file.

Adding a benchmark: part A. Measuring a change: part B, after part A if no
file covers the touched code. Refreshing BENCHMARK.md: part C.

## Rules

- **Correctness first.** The touched code's tests pass before any number
  counts; a faster change with different output is a bug.
- **One benchmark at a time; the full suite only when asked.** Benchmarks
  load the machine and skew each other: while one runs, even in the
  background, start no other benchmark, compile or test run. Queue the
  before and after runs in one command.
- **The VM comes first.** A VM win (native and JIT) ships even when node or
  wasm get slower, as long as their tests pass. Benchmark node or wasm only
  for web-only code; there the web numbers decide.
- **Never touch the working tree for a baseline** (`git stash`, `checkout`,
  `restore`): the maintainer edits and stages files while you work. Use a
  separate worktree; ask before removing a stale one at that path.
- **Output goes to `build/`** or a scratch directory, never to tracked
  files. BENCHMARK.md changes only under part C.
- **Options** every file takes: `--quick` while iterating, `--full` for
  numbers to compare, `--verify` (the rows of each suite return the same
  output), `--filter='<Title> / <Suite> /'` (a regex over
  `title / suite / row`), `--save` and `--baseline`.

## A. Add a benchmark

Done when it runs on its own **and** appears in the suite.

### A1. `benchmark/<name>.dart`

Copy the closest file the notes list, then:

- **Peers are optional.** Compare with other packages that implement the
  same thing; a file with only this package's row is fine. A new dev
  dependency needs the maintainer's approval, and never just for a peer.
- **Header and imports:** the copyright lines; the package; each compared
  package with a short prefix (`as pc`); `package:microbench/microbench.dart`;
  and `'_common.dart'` (the standard sizes, `measureSizes`, `measureTable`).
- **One class per library** (and per direction or operation). The name
  passed to `super` is the library as the table shows it (`'pointycastle'`,
  `'dart:convert'`).
- **One base class for every row:** `AsyncBenchmark` for all if any library
  is async, so all pay the same `await`; otherwise `SyncBenchmark`.
- **Identical input, built in the constructor:** a `Uint8List` for every
  library (a `List<int>` makes each byte read an interface call). A library
  that takes only a `String` gets one, and this package then does the same
  conversion inside `run()`. The notes say how the bytes are made.
- **`run()` does exactly a user's call,** constructing the object inside
  when users make one per call; `setup()` and `teardown()` are not timed. It
  **returns the result** as comparable bytes, so nothing is optimized away
  and `--verify` can compare rows. Where two libraries differ only in a
  default that costs the same (a start counter, a padding flag), pass the
  other value so the outputs match.
- **`main`** measures one table with `measureSizes`, in a suite named as in
  the README, with the rows of its suite in `benchmark.dart` in the same
  order, **this package's row first** (the baseline of every ratio):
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
  `const SkippedBenchmark('<name>', '<reason>')` there.
- **Not throughput:** work with no payload size (a key derivation level, a
  key exchange, one generated value per run) uses `measureTable` with its
  own columns and `Metric.runtime` or `Metric.rate`. The notes list which.

### A2. Register it in `benchmark/benchmark.dart`

- `import '<name>.dart' as <name>;` next to the others.
- A `"<Display Name>": (size) => [...]` suite in the matching map, next to
  its family, **this package's row first**. Keep the closures: a suite is
  built only when its column is measured, so other inputs don't stay alive.
- A new package: a `- **Name** : https://pub.dev/packages/...` line in
  `writeHeaders()`, and a `dev_dependencies` entry (never `dependencies`)
  with a range like the others. If it doesn't support the lowest SDK, CI
  needs a step that removes it there.

### A3. Check

```sh
dart analyze --fatal-infos                       # benchmark/ is analyzed too
dart run benchmark/<name>.dart --quick --verify  # the file on its own, JIT
dart run microbench benchmark/<name>.dart        # the same, compiled to native
dart run benchmark/benchmark.dart --quick --filter='<Display Name> /'
                                                 # its rows in the suite
```

Every library should produce a number, with ratios plausible next to the
neighbouring rows in BENCHMARK.md. A competitor several times faster
usually skipped work (another input type or content, setup outside
`run()`, an unfinished buffered call, a missing direction or tag, a padded
stream mode, an 8-bit counter).
`--verify` catches most of it; skip it only where outputs legitimately
differ (time-based or random values).

Or this package's public call pays for objects the competitor's doesn't
(a sink and a digest for an `int` checksum: 2.6-3.5x at 10 bytes). Before
calling the algorithm slower, time the public call against the internal
function in a scratch file; a new public fast path is the maintainer's
API decision.

## B. Measure a change

A performance change ships only with **both numbers** and **identical
output**.

- **Same machine, session and power source** for before and after.
- **Native, not JIT.** Committed tables are AOT; never compare a JIT run
  with a native one. JIT is fine for ranking ideas while iterating.
- **Let microbench compare.** It alternates rows in rounds, and `--baseline`
  tests every cell for a significant change. For close calls, measure each
  side once with `--full` (3 pooled processes; `--processes=N` for more)
  instead of repeating runs by hand.

### B1. Pick the file

The file for the code you touched. For shared code (a base class, a block
loop, a table), two or three files that exercise it differently, as the
notes suggest. For suite rows, `benchmark/benchmark.dart` with `--filter`.

### B2. Baseline, then candidate

The baseline is `HEAD` unless the owner names another ref. Compile both
sides with aligned loops: code placement alone moved table loops whose
code did not change by 7-90%, and aligned on both sides they matched
within 1.4%. A benchmark file is a program of its own, so its exe takes
microbench's options:

```sh
mkdir -p build/ab
git worktree add ../<repo>-baseline HEAD
(cd ../<repo>-baseline && dart pub get && dart compile exe --extra-gen-snapshot-options=--align-all-loops benchmark/<name>.dart -o ../<repo>/build/ab/before.exe)
git worktree remove --force ../<repo>-baseline
dart compile exe --extra-gen-snapshot-options=--align-all-loops benchmark/<name>.dart -o build/ab/after.exe
build/ab/before.exe --quick --save=build/ab/before.jsonl
build/ab/after.exe --quick --baseline=build/ab/before.jsonl --save=build/ab/after.jsonl
```

Compile both before measuring; the two runs then go one after the other on
a quiet machine. The second prints Before/After/Change/Verdict; a
`regression` is a significant change past `--threshold` (5%), and any
regression sets exit code 1, even in a row the change cannot reach, such
as a peer library's. Confirm one in standard runs (no `--quick`) of both
sides before calling it, and go to `--full` only for a close call: two
modes read 7-23% slower once in a quick A/B and 4-11% faster in standard
runs. `dart run microbench diff build/ab/before.jsonl build/ab/after.jsonl`
compares saved runs again without measuring. `dart run microbench <file>`
compiles and runs in one step, without aligned loops (`--target=jit` for
the JIT).

**Web-only code** (a 32-bit twin, a JS-specific branch): the VM numbers say
nothing about it, so measure it on node (`--target=wasm` for dart2wasm);
otherwise skip node. V8 can put a whole process in a slow mode, so pool at
least 6 processes a side: measure both sides with `dart run microbench
benchmark/<name>.dart --target=js --processes=6`, with `--save` in the
baseline worktree and `--baseline` in the candidate. The runner runs the
program once per process and pools their samples, and `--baseline`
compares as on the VM. This needs microbench 0.10.3 or later
(`dart pub upgrade microbench`); before it, a web program measured in one
process and refused `--baseline`.

A competitor whose package does not compile to JS goes out of the program,
on both sides.

A standalone scratch harness only ranks ideas (the full AOT build inlines
differently); the before/after table comes from the repository's files. The
`optimize` skill lists more traps (input types, small sizes, constant data).

### B3. Prove the output is unchanged

Run the touched code's known-answer and differential tests on the VM and
node (`dart test -p node`): web ints are doubles, and a VM trick can break
there. If the changed path has no known-answer coverage (a block boundary,
a partial last block, a long input), dump outputs from the baseline
worktree for lengths 0, 1, block−1, block, block+1, 1000 and random data,
diff them against the candidate, and add the case as a test. Expected
values come from the baseline or an outside reference, never the new code.

### B4. Report

One table per benchmark, row × size with before, after and Δ%, plus the
machine, `dart --version` and the target (native, JIT, JS, wasm). Then:

- **Noise:** not significant, or within ±3%, is not a win. Say when small
  inputs are noisy.
- **Regressions:** past 3% at any size on the VM, called out, not averaged
  away. A node or wasm slowdown in shared code is reported, not a reason to
  drop a VM win. Faster on large inputs but slower on small ones is the
  maintainer's trade-off. A row the change cannot reach, such as a peer
  library's, that moves is noise or placement: say so, and judge the
  change's rows against it.
- **Competitors:** say if the package lost a `[best]` mark it held.
- The test run proving identical output, and a proposed commit message with
  the numbers.

Report a failed optimization honestly and recommend reverting it: "faster
in theory" does not survive the measurement.

## C. Regenerate BENCHMARK.md (only when the maintainer asks)

BENCHMARK.md is generated, and the README embeds it verbatim. Its numbers
count only from one of the maintainer's reference machines; its last line,
`> Measured on <processor>, ...`, written by microbench, names the one that
made it. This machine's CPU:

```sh
sysctl -n machdep.cpu.brand_string                          # macOS
powershell -c "(Get-CimInstance Win32_Processor).Name"      # Windows
lscpu | grep 'Model name'                                   # Linux
```

- **Asked:** on the machine named, run the regenerate script the notes name
  for this platform; it rewrites BENCHMARK.md and re-embeds it in the
  README. Close heavy programs first; microbench warns when a table's
  samples varied too much to trust.
- **Asked, only some benchmarks changed, and this CPU matches the
  `> Measured on` line** (the kept cells come from it): measure just those.
  Compile the suite as the script does and run it with the script's options
  plus `--filter=REGEX --update=<the run it saved>`: microbench measures the
  matching suites whole, keeps the other cells, writes the whole
  BENCHMARK.md and saves the merged run back. Then re-embed it. If
  microbench refuses or cannot read the saved run, run the full script.
- **Anything else:** measurement only. Never commit BENCHMARK.md or the
  README's benchmark section; revert them if your diff touches them.

Then check the diff of BENCHMARK.md:

- A cell that moved more than about 2× with no change to that algorithm is
  suspect: rerun that file first.
- With `--update`, only the measured cells and the peak memory of the
  `> Measured on` line, which comes from the runs just made, should
  change.
- A row that moved while its algorithm didn't: read its `run()` against
  part A again. An API change can make one row do more work (a wrapper
  that now encodes its `String`), and rows that read a `String`'s
  `codeUnits` time the reads more than the algorithm (checksums ran 7-17x
  slower than on a `Uint8List`).
- Judge a move against the peer rows of its suite, whose code did not
  change: when the SDK changed between the runs (microbench `diff` warns),
  a move no bigger than theirs is the SDK or the machine.
- Rerun a suite for a reason (its benchmark changed, a cell is suspect),
  never to turn losses into wins: rerunning only lost cells and keeping
  the flips biases the table. Measure whole suites and keep what they give.
- Bars, winner marks and ratios are generated; never hand-edit them.
- Re-embed only with the tool the notes name, never by hand.
- Never mix runs from different machines in one BENCHMARK.md.

## In this repository

Read `.claude/benchmark-notes.md` at the repository root when it exists:
the files to copy, class names, inputs, the suite's maps, review traps,
representative files for shared code, web-only paths, extra proof tests,
and how BENCHMARK.md is regenerated and re-embedded.
Where it and this file disagree, the notes win.
