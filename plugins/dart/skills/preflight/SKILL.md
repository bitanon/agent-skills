---
name: "preflight"
description: "Run every CI gate of a Dart package locally (format, analyze, vm/node/wasm tests, integration, coverage, plus the repository's own gates) and report one table. Use before committing, \"is this ready?\", \"check\", \"verify\", \"run the checks\", after any code change, or a release."
---

# Preflight: mirror CI locally

Run from the repository root. **Run every gate that applies, even after a
failure**, so the report shows everything at once; then fix and re-run until
green. First read the repository's notes (last section): they give the exact
commands, add gates, and win where they disagree with this file.

## Gates

| # | Gate | Command | When |
|---|---|---|---|
| 0 | deps | `dart pub get` | `pubspec.yaml` changed, or first run |
| 1 | format | `dart format --output=none --set-exit-if-changed .` | always |
| 2 | analyze | `dart analyze --fatal-infos` | always |
| 3 | vm | `dart test -p vm` | always |
| 4 | node | `dart test -p node` | always |
| 5 | wasm | `dart test -P wasm` | always if Chrome is installed; else SKIPPED with reason |
| 6 | integration | from the notes | the repository has `test_integration/` |
| 7 | coverage | `sh scripts/coverage.sh`, then `dart run tool/check_coverage.dart` | `lib/` changed |
| 8 | repository gates | from the notes | as the notes say |
| 9 | publish | `dart pub publish --dry-run` | release preflight requested or a release is underway |

- **Run the full suites,** never only the touched test file: shared code is
  tested from many files. Iterating mid-task with one file is fine;
  preflight is not.
- **Run gate 5 as its own command,** never chained after others: chained, it
  has hung.
- **pana is not a local gate.** CI runs it on every push and pull request;
  don't install or run it here.
- **Scripts:** each `scripts/*.sh` has a `.bat` twin; on Windows use the
  `.bat` or Git Bash. Before the first coverage run on a machine, run
  `sh scripts/globals.sh` once.

## On failure

- **format:** run `dart format .` and check the diff. This is the only
  failure fixed automatically.
- **vm passes, node or wasm fails:** suspect web integer semantics (53-bit
  ints, 32-bit bitwise ops, `1 << 31` and up), in the test as well as in
  `lib/`, or a store through a typed-data view on wasm, which does not
  truncate. Fix the code; tag a test VM-only only when it genuinely is.
- **Fails only on the lowest SDK in CI:** run that test file with that SDK
  in a scratch folder, as the `testing` skill describes.
- **coverage:** `lib/` stays at 100% line coverage. `check_coverage.dart`
  lists every uncovered line; close each one as the `testing` skill
  describes.
- **Never "fix" a failure** with `// ignore:`, a skipped test, a changed
  expected value, a loosened `expect`, or a raised SDK constraint. Report it.
- **A tool is missing** (Node.js, Chrome, a global package): report the gate
  as SKIPPED with the reason and how to install it; never as passed.
- **Pre-existing failure:** re-run it on a clean baseline in a separate
  `git worktree add ../<repo>-baseline HEAD`, never `git stash` or
  `checkout` in the working tree. If it fails there too, say so and leave it.

## Report

One table: gate, PASS / FAIL / SKIPPED (with reason), and for failures the
trimmed output, the `file:line` it points at and a one-line hypothesis. If
you fixed anything, say what and show the final green run. Never report
"tests pass" from a VM-only run. A `pubspec.yaml` version or `BENCHMARK.md`
change the task didn't call for is itself a failure: flag it. Preflight
never commits, tags or pushes.

## In this repository

Read `.claude/preflight-notes.md` at the repository root when it exists: the
integration command, the repository's own gates, and failure hints specific
to it. Where it and this file disagree, the repository's notes win.
