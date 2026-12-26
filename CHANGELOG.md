# _next_

- 📝 **Documentation**
  - `optimize`: an `is Uint8List` branch does not fix the list class, so
    read blocks through a `ByteData`; and read big-endian words
    little-endian with a mask-and-shift swap.

# 0.7.6

The four largest skills are a third shorter, and `optimize` adds what
big-number work measured.

- 📝 **Documentation**
  - `optimize`, `security-audit`, `benchmark` and `testing` are a third
    shorter, to cost fewer tokens a session: each trick keeps its rule and
    one number, and no rule or section number changed.
  - `optimize`, big numbers: 28-bit limbs with late carries, four rows a
    pass, a square of its own and a masked table read a limb at a time (a
    2048-bit RSA private-key operation 3.7 to 2.4 ms), with what lost;
    limbs as doubles in a `Float64List` on the web (a 1024-bit product
    16.4 to 5.7 µs), and a shift cutting a carry sum at 32 bits there.
  - `optimize`, inlining: `vm:align-loops` with `vm:unsafe:no-interrupts`
    gain 3-8% together on a function of tight multiply-and-add loops, and
    nothing where a loop body does real work.
  - `optimize`: read the SDK's own sources when its routine is the one to
    beat; the costs of a missing multiply-high, of `double.toInt()` and of
    a loop the compiler does not unroll.

# 0.7.5

The skills add what elliptic-curve, key-agreement and AES-mode work
measured, compile both sides of every benchmark A/B with aligned loops,
and watch the CI run of the pushed commit itself.

- 🐛 **Fixes**
  - `release`: the CI watch takes the run of the pushed commit by its full
    SHA. The newest run of the branch, which it took before, can still be
    the previous commit's right after a push.
- 📝 **Documentation**
  - `optimize`, arithmetic: masked carries on non-negative limbs in an
    `Int64List` (9%), fused passes over the limbs (13-15%), a large
    multiply inlined into its loop (7% slower), passes as loops (1.1-2.9%
    slower), a one-step helper with constant indices compiling to the
    steps written out, the Montgomery arithmetic of a fixed modulus written
    out by a script (a 384-bit multiply 451 to 73 ns), a sliding window over
    a public exponent, a doubling formula of its own, and a reciprocal made
    once per call for a divisor fixed for the call (297 to 175 µs).
  - `optimize`, costs: a set literal outside `const` built per call (48 ns
    against 14 for a length check), a typed list costing by the bytes it
    zeroes, a `const` table of small integers 6.6% slower than an
    `Int64List`, and an element of a `List<Int64List>` growing a hot
    function's code for every caller; returning an OR instead of a
    caller's zero scan; plain lists for a shared block function; cold
    wipe code and throws out of line.
  - `optimize`, tables: fixed-base tables with signed digits (a key 0.85 to
    0.25 ms), timed by first calls in fresh processes and built with one
    shared inversion.
  - `optimize`: the `vm:unsafe:no-bounds-checks` measurements as one table,
    with ciphers, constant indices, written-out modular arithmetic behind
    one range check of its offsets, and a CBC-MAC loop that gained
    nothing. The benchmarking procedure moved to `benchmark`.
  - `benchmark`: both sides of an A/B compiled with `--align-all-loops`
    and run as exes, quick-run regressions confirmed by standard runs, a
    peer row's regression read as noise or placement, and what an
    `--update` may change.
  - `testing`, `bug-fix`, `preflight`: CI's lowest SDK can get a reference
    value wrong (`BigInt.modPow` on Dart 3.0.7, 804 of 1,224 powers), so
    expected values come from `*` and `%`, and a failure seen only there
    runs with that SDK.
  - `commit-and-changelog`: the status read again just before committing,
    part of the work committed through an index of its own, and a
    force-push with a lease.
  - `security-audit`: on JavaScript, refuse every input of the caller's
    length at 2^32, not only the message: unchecked associated data was
    MACed only in part, and a change to it still opened.

# 0.7.4

- 📝 **Documentation**
  - `optimize`: a loop function inlined into only some callers runs from
    several addresses; kept out of line with `vm:never-inline`, a timing
    loop needed `vm:align-loops` to keep its speed (1.54 ns a pass against
    1.36), and `vm:unsafe:no-interrupts` gained nothing.
  - `benchmark`: written for microbench 0.10: `microbench(args, ...)` and
    suites instead of `runMain` and groups, and web-only code measured on
    node in 6 pooled processes a side with `--baseline`
    (`--target=js --processes=6`, microbench 0.10.3), in place of
    `microbench pool`.
  - `optimize`: an empty closure benchmark costs ~1.3 ns a run in AOT code
    with microbench 0.10.3, not ~3 ns.
  - `optimize`: node's coarse clock was dart2js's `Stopwatch`, which falls
    back to `Date.now()` without a `window`; a wrapper that sets `window`
    gives 1 µs steps.
  - `security-audit`: streams cut short by a source error or a cancel
    under Dart's default `Converter.bind`; the tag computed to check a
    message, and a key copied before a call's checks, as secrets left
    behind; at `dart2js -O4` a read past a typed list gives `undefined`,
    which leaves plaintext unencrypted after a length wraps; and a review
    item for `vm:unsafe:no-bounds-checks` functions.
  - `optimize`: `vm:unsafe:no-bounds-checks` follows a marked function
    where it is inlined into a caller without the pragma, and covers a
    `List<int>` parameter that receives only one list class.

# 0.7.3

The optimize skill keeps a bit reader in locals, measures bounds-check
removal on entropy coders, makes input a contract excludes harmless
instead of checking it, and asks for a margin before a choice made on a
sample sends the whole input down a slower path.

- 📝 **Documentation**
  - `optimize`: entropy decoders reading their codes from a window in
    locals, refilled a byte at a time, ran 1.6-1.75x faster than through a
    reader object.
  - `optimize`: `@pragma('vm:unsafe:no-bounds-checks')` gave entropy
    decoders 1.04-1.21x and an entropy encoder 1.1x; tables sized for
    every value an index can take keep excluded input in bounds without a
    check.
  - `optimize`: a costlier candidate that won a sample by 0.2% doubled an
    encoder's time and lost on the whole input; require a margin.

# 0.7.2

The release and preflight skills say where CI runs pana.

- 📝 **Documentation**
  - `release`: a release counts only a passed push run of `test.yml`, not
    a manual one, and then adds just the beta SDK. pana runs on pushes and
    pull requests, so the push run is where it must pass.
  - `preflight`: CI runs pana on every push and pull request, not at
    release.

# 0.7.1

The optimize skill measures bounds-check removal on a loop that writes at a
running position, says where that pragma acts and when it is safe, moves
throws out of inlined helpers, trusts a safe generic cast on dart2js,
builds a large derived table on first use instead of keeping it `const`,
says where bounds-check removal and web inlining pay in hash code, and
tells code placement from a real change, in tighter wording throughout.
The benchmark skill pools node runs.

- 📝 **Documentation**
  - `optimize`: reworded tighter throughout, with the same rules,
    measurements and section numbers; wiping a typed list now sits in one
    place, in section 7.
  - `optimize`: `@pragma('vm:unsafe:no-bounds-checks')` made an encoder
    that writes 2 or 4 bytes per element at a running position 1.3-1.4x
    faster from 32 B to 1 MB; its in-range proof is the buffer's
    worst-case size.
  - `optimize`: the same pragma acts only in AOT code, and only on the
    marked function's own indexing, not on code inlined into it, so each
    function that indexes needs it and the tests also run AOT-compiled.
    Its proof must hold for any list a caller passes: no pragma on a loop
    that counts in one pass and writes in another, or that iterates the
    caller's list, and a caller's table is checked once per call. The old
    advice to also mark each caller is gone.
  - `optimize`: a throw moved out of a validator inlined several times per
    pass, into a `vm:never-inline` function, made a decode loop 8-22%
    faster.
  - `optimize`: on dart2js a cast of a typed list to a generic type costs
    15-30 ns on every call, even at -O4. A cast that cannot fail goes alone
    into a helper marked `dart2js:as:trust`, so input casts stay checked;
    that made a generic UTF-8 encode wrapper 1.9x faster.
  - `optimize`: in an AOT build a `const` table is in memory from program
    start whenever code that can read it is compiled in, about 24 bytes an
    entry of 32-bit values, while a top-level or static `final` costs
    nothing until its first read. A large table that follows from a few
    constants, such as a CRC table or one made from an S-box, is built
    once on first use into a typed list, from a builder that is not
    inlined. Over built tables CRC-64 ran 2.5x, Whirlpool 2.1x and
    Streebog 1.7x faster than over 32-bit pairs, CRC-16 up to 1.26x and
    CRC-32 up to 1.09x faster than over `const` lists, and CRC-64's tables
    stopped costing 188 KiB at startup. Small tables stay `const`. A
    library declares no other global (no `var`, no `late` without `final`,
    nothing that caches results or state between calls); a dev-only tool
    may keep global state.
  - `optimize`: wiping a buffer by `setRange` from a block of zeros made
    per call, at most 4 KiB, was 1.7x faster than a byte loop at 57 bytes,
    9x at 1 KiB and 27x at 64 KiB; below ~56 bytes, 8 stores a step win.
    Zeroing a `Uint32List` or `Uint64List` as words, without a byte view,
    was 4.4-5.4x faster at 8 words and 2.1x at 64, up to ~1 KiB (32-bit)
    or ~4 KiB (64-bit) words, past which the block wins.
  - `optimize`: in hash and checksum code the bounds-check pragma paid
    1.05-1.64x on reads at a running offset or a computed index (blocks
    read in place, S-box tables, a schedule read through a permutation,
    memory blocks at computed offsets), 0-7% on constant indices, and
    nothing on table lookups in a serial chain. A caller's offset, range
    or public position field is checked once per call, and touching the
    last element checks nothing under the pragma.
  - `optimize`: `dart2js:prefer-inline` made round helpers 1.1-9x and
    S-box lookups 3.4-3.8x faster on node where dart2js did not inline them
    on its own, changed nothing on one-line helpers, and made a large
    helper 8-10% slower: measure it.
  - `optimize`: code placement alone moved unchanged loops 7-90%; builds
    with `--align-all-loops` on both sides matched within 1.4%. Comparing
    `--print-instructions-sizes-to` output of the whole program proves a
    change leaves VM code alone, and lists the functions a change reaches;
    code the program never reaches is compiled away, so such a path is
    measured in a small program fed from its arguments.
  - `benchmark`: a node comparison runs the compiled program 6 times per
    side and pools them with `microbench pool`, since `--save` and
    `--processes` need a native runtime; a competitor that does not
    compile to JS leaves the program on both sides.

# 0.7.0

The library plugin is renamed `bitanon-dart` and moves to `plugins/dart/`,
a new `security-audit` skill reviews a library or app against an attacker
model and a checklist of the flaws that recur in crypto and parsing code,
the optimize skill zeroes a typed list with `setRange`, and speed comes
before coverage.

- 💥 **Breaking Changes**
  - The library plugin is renamed `bitanon-dart` and lives in
    `plugins/dart/` beside `plugins/brand/`, so every plugin has the same
    layout. In `.claude/settings.json`, `"bitanon@bitanon"` ->
    `"bitanon-dart@bitanon"`; then run
    `claude plugin install bitanon-dart@bitanon --scope project` and
    `claude plugin uninstall bitanon@bitanon --scope project` in each clone.
    Skills are invoked as `/bitanon-dart:<name>`. Paths and links
    `skills/<name>/SKILL.md` -> `plugins/dart/skills/<name>/SKILL.md`, and
    `claude --plugin-dir ../agent-skills` ->
    `claude --plugin-dir ../agent-skills/plugins/dart`. The marketplace
    keeps the name `bitanon`.
- ✨ **New**
  - `security-audit`: agree an attacker model, list the surfaces an
    attacker reaches, review each against a checklist (secrets in errors
    and memory, timing, nonce and counter misuse, unverified plaintext,
    64-bit values on JavaScript, byte stores on WebAssembly, hostile
    input, weak defaults and docs, the release pipeline), challenge every
    finding, and report one table the owner picks fixes from. A proposed
    wipe comes with its measured cost, and a memory scan shows whether it
    pays. Repository specifics go in `.claude/security-audit-notes.md`.
- 📝 **Documentation**
  - `optimize`: zero a typed list in use with `setRange` from a list of
    zeros, through a `Uint8List` view for a wider list: 7-8x faster than
    a loop or `fillRange` for 256 B to 1 KiB, and 60x faster than
    `fillRange` for 4 KiB.
  - `testing` and `optimize`: performance comes before coverage. Code is
    never slowed or reshaped to cover a line; if the fastest code leaves a
    line no test can reach, the owner is asked for an ignore. A web twin
    in its own file is there so a VM test can run both paths.
  - `testing`: a VM-only tag does not save a test file with a 64-bit
    literal, since dart2js rejects the whole file; build the value from
    bytes instead.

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
