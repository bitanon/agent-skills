# 0.6.3

The benchmark skill checks why a row moved before trusting it, the optimize
skill builds a derived table once, the testing skill compares 64-bit
values the signed way, and CHANGELOGs gain an Improvements group.

- 📝 **Documentation**
  - `commit-and-changelog`: a new 🔧 **Improvements** group, between
    **New** and **Performance**, for a change to existing behavior or
    output that breaks nothing users rely on.
  - `benchmark`: when this package loses at small inputs, part A times its
    public call against the internal function before calling the algorithm
    slower. Part C rereads the `run()` of a row that moved while its
    algorithm didn't, judges a move against the group's unchanged peer
    rows, notes that an untracked `pubspec.lock` hides a peer's version
    change, and reruns whole groups for a reason, never just lost cells.
  - `optimize`: a table derived at run time is built once, on first use,
    in a `static final` field of a private class, so it pays at every input
    length; only a global that a call writes stays ruled out. Below a few
    KB, words read with `asByteData(...).getUint64` beat a typed view.
  - `testing`: a 64-bit expected value from hex is compared as
    `BigInt.parse(hex, radix: 16).toSigned(64).toInt()`; `toUnsigned(64)`
    changes nothing on a Dart `int`.

# 0.6.2

The benchmark skill refreshes BENCHMARK.md for just the benchmarks that
changed, and reads the machine that made it from the report itself.

- 📝 **Documentation**
  - `benchmark`: part C finds the machine that made BENCHMARK.md in its
    last line, `> Measured on ...`, which microbench 0.9 writes in place of
    the footer the benchmark scripts hardcoded. A full regeneration runs
    when the maintainer asks; when only some benchmarks changed and this
    machine's CPU matches that line, microbench's `--filter` and `--update`
    measure just their groups and keep the last full run's other cells.
    The repository's notes name its regenerate script and README sync tool.
  - `benchmark`: shorter, with the same rules.

# 0.6.1

The brand-assets skill frames store screenshots, and the testing skill
checks each throw by its text.

- ✨ **New**
  - `brand-assets`: a `screenshots` output frames a product's captures of
    its app as store screenshots, each in a device frame under a caption,
    in the shapes Google Play asks for. `--only` builds just the groups it
    names.

- 📝 **Documentation**
  - `testing`: a throw is checked by its type and its text, with one
    `throwsWith<T>(message)` matcher in `test/utils.dart`; a bare
    `throwsFormatException` passes when an earlier check throws first.

# 0.6.0

A second plugin, `bitanon-brand`, draws the brand kit of any Bitanon
product.

- ✨ **New**
  - The `bitanon-brand` plugin, with the `brand-assets` skill: the Bitanon
    brand identity and the scripts that draw a product's icons, logos,
    banners and store images from its `brand/brand.json`.
  - `scripts/check.py` checks every plugin under `plugins/`, that all
    plugins share one version, and that each marketplace entry names a
    plugin.

# 0.5.1

The release skill describes how a release reuses a passed push run.

- 📝 **Documentation**
  - `release`: the release workflow skips the test matrix a push run
    already passed on the tagged commit, and runs only the beta SDK and
    `pana`.

# 0.5.0

The `testing` skill gives every repository the same test layout, and
`optimize` gains this round's measured tricks.

- ✨ **New**
  - `testing` describes the shared `test/` layout (`core/`, `compare/`,
    `platform/`, `regression/`, `fixtures/`), group names, and where long
    vector tables go (`test/fixtures/<feature>_vectors.dart`). Repository
    notes now say only which folders they use and what goes in each.
- 📝 **Documentation**
  - `benchmark` and `optimize` measure each side of an A/B once over
    pooled processes (`--full` or `--processes=N`) instead of repeating
    runs.
  - `optimize` adds measured tricks and traps:
    - `vm:unsafe:no-bounds-checks` (+9-49% in a decode loop) and the
      in-range proof it needs;
    - a wrapper around an inlined, type-branched loop must inline too
      (2.6-4.4x slower without);
    - `Uint8List.fromList` copies a plain `List<int>` 1.7-1.9x slower than
      a loop;
    - what `String.fromCharCodes` costs per list type;
    - rarely taken branches cost almost nothing, so folding or
      accumulating checks does not pay;
    - dart2js's unsigned shifts, and which file of a conditional import
      the analyzer reads;
    - realistic input mixes, and exhaustive step-function proofs on the
      VM and node.

# 0.4.0

One `testing` skill now covers writing tests, running them everywhere and closing coverage.

- 💥 **Breaking Changes**
  - `prove-correctness` is folded into the new `testing` skill: use
    `/bitanon:testing`, whose last section, "Proving a new algorithm or
    audit", keeps the two references, mutation checks and evidence table.
    Repositories rename `.claude/prove-correctness-notes.md` to
    `.claude/testing-notes.md`.
- ✨ **New**
  - Add the `testing` skill: test-writing rules, the full suite on the VM,
    node and wasm, and closing each uncovered line by its cause.
- 🐛 **Fixes**
  - `bug-fix`, `preflight` and `optimize` point to `testing` for how to
    write tests and close coverage.

# 0.3.0

The Claude Code plugin is now called `bitanon`.

- 💥 **Breaking Changes**
  - The plugin `dart-libs` is renamed to `bitanon`: skills are invoked as
    `/bitanon:<skill>`. In each library, enable `bitanon@bitanon` in
    `.claude/settings.json`, then run
    `claude plugin install bitanon@bitanon --scope project`.
- 🐛 **Fixes**
  - `commit-and-changelog` no longer says each repository has its own
    changelog style: the shape is the same everywhere, and the notes only
    say what counts as breaking.
  - `benchmark` says again when to use it, so agents pick it for "is this
    faster?" and other speed work.

# 0.2.0

Shared skills for developing and releasing Dart libraries now work across coding agents.

- ✨ **New**
  - Add the `preflight` skill: run every CI gate locally and report one
    table. Repositories add their own gates in `.claude/preflight-notes.md`.
  - Add the `release` skill: tag-driven publish to pub.dev. Repositories
    give their branch, version rules and sibling packages in
    `.claude/release-notes.md`.
  - Add the `benchmark` skill: add a benchmark on microbench, measure a
    change before and after with identical output, and regenerate
    `BENCHMARK.md` only on a reference machine. Repositories give their
    files, inputs and traps in `.claude/benchmark-notes.md`.
  - Add the `integration` skill: keep the `test_integration/` consumer app
    calling every public API element. Repositories give their layout and
    traps in `.claude/integration-notes.md`.
  - Add the `commit-and-changelog` skill: split a finished change into
    logical commits, write its changelog entry under `# _next_` (a one-line
    summary, then groups with icons), and propose the titles.
    Repositories give their changelog style and title examples in
    `.claude/commit-and-changelog-notes.md`.
  - Add the `bug-fix` skill: a minimal repro, an expected value from an
    outside source, a regression test proven to fail before the fix, the
    root cause, and the same bug hunted in sibling code.
  - Add the `prove-correctness` skill: cited known-answer vectors,
    differential tests, agreement between every path, rare branches hit on
    purpose, every platform, and a mutation spot-check, reported as one
    evidence table.
- 🐛 **Fixes**
  - Use portable Agent Skills frontmatter and validate it locally.
- 📝 **Documentation**
  - Document how Codex and other agents can use the shared skill files.

# 0.1.0

- Add the `optimize` skill: measured tricks for making a Dart hot path
  faster, VM first, with the traps and how to prove identical output.
- Publish the repository as the Claude Code marketplace `bitanon` with the
  plugin `dart-libs`.
