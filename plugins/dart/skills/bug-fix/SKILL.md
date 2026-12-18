---
name: "bug-fix"
description: "Fix a bug the proven way: minimal repro, expected value from an outside source, a regression test that fails before and passes after, root-cause fix, the same bug hunted in sibling code, every platform checked. Use for any reported or found bug, wrong output, crash or failing test."
---

# Bug fix

A fix is done when a test that failed before now passes, the expected value
comes from outside the code, and the same mistake is gone from every
sibling path. First read the repository's notes (last section): where
regression tests go, which references to trust, and its known traps.

## Hard rules

- **The expected value comes from outside the code under test:** a spec,
  a published test vector, or an independent implementation. Never from
  the code's own output, and never from a round trip alone.
- **Prove "fails before" in a separate copy,** never by `git stash`,
  `checkout` or `restore` in the working tree: the owner edits and stages
  files while you work.
  ```sh
  git worktree add ../<repo>-baseline HEAD
  # copy the new test in, run it, see it fail
  git worktree remove ../<repo>-baseline
  ```
- **Fix the cause, not the symptom.** No retry until green, no widened
  tolerance, no skip tag, no special case for the reported input.
- **Ask before changing observable output** (output bytes, error types or
  messages, defaults), with the failing input, our output, the reference
  output and its source. Other code may depend on the wrong output.
- **A bug in a dependency is fixed there.** Report it with file and line;
  don't work around it here.
- **A bug outside the task:** leave it, and report it with file, line and
  a suggested fix.

## Steps

1. **Reproduce it minimally.** Reduce to the smallest input that fails:
   the call, our result, the expected result. If it does not reproduce,
   stop and report what you tried, with commands and output.
2. **Find the expected value** from an outside source and cite it. If the
   sources disagree, or the code follows the spec and the report does not,
   stop and ask, with the evidence.
3. **Write the regression test** as the `testing` skill describes: named
   for the failing value, with the citation next to the expected value.
   Put it where the notes say.
4. **See it fail before the fix** in the separate copy (above). A test
   that passes on the old code does not cover the bug: make it sharper.
5. **Find the root cause.** Say in one sentence why the code was wrong.
   Then fix that, in the smallest change that removes it.
6. **Hunt the siblings.** The same mistake usually lives next door: the
   other widths and variants (2-byte path → 3- and 4-byte), the other
   direction (encode and decode), one-shot and streaming, and the twin
   implementation for another platform. Test each place you check, and
   fix the ones that fail.
7. **Check every platform the bug could live on.** Number handling
   differs between the VM, JavaScript and WebAssembly: run the regression
   test on each, and on the SDK it failed on when that is not the current
   one (the `testing` skill says how).
8. **Finish:** the `preflight` skill, all green. Then the
   `commit-and-changelog` skill: a fix users can observe gets a 🐛 **Fixes**
   bullet saying what was wrong and for which inputs; a change of output is
   a 💥 **Breaking Changes** bullet.

## Report

- **Repro:** the call, the wrong result and the expected one, with its
  source.
- **Root cause:** one sentence, with file and line.
- **Fix:** what changed.
- **Regression test:** its name and file, and the proof that it failed
  before (the baseline command and its output).
- **Siblings:** the paths checked, and which were also broken.
- **Platforms:** which ones ran the test.
- **Output change:** none, or approved by the owner.
- **Left alone:** other bugs you saw, with file, line and a suggested fix.

## In this repository

Read `.claude/bug-fix-notes.md` at the repository root when it exists. It
holds only what this file cannot know: where regression tests go, which
references to trust, and the repository's own traps. Where the two
disagree, the repository's notes win.
