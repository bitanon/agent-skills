---
name: "commit-and-changelog"
description: "Finish a change for the owner: split the diff into logical commits, write the CHANGELOG entry under `# _next_` in the shared shape, and propose each commit title. Use when a change is done, before \"commit this\", or when asked for a commit message or CHANGELOG entry."
---

# Commit and CHANGELOG

A finished change leaves the tree with three things the owner can review:
the CHANGELOG entry (when users can see the change), the files of each
commit, and a proposed title for each. The CHANGELOG shape below is the
same in every repository. First read the repository's notes (last
section): what counts as breaking there, and anything else this file
cannot know.

## Hard rules

- **Commit only when the owner's current message asks.** An earlier
  approval, or "finish the task", is not a request to commit. Otherwise
  leave the tree as it is and propose the titles.
- **Never edit a released section** of the CHANGELOG (`# X.Y.Z`). New
  entries go under `# _next_` at the top; create it if missing. The owner
  renames it at release (the `release` skill).
- **No attribution.** No `Co-Authored-By:` or other trailer, no
  "Generated with" footer in commits or pull requests.
- **Leave the owner's work alone.** Changes you did not make stay out of
  your commits and out of your CHANGELOG bullets; name them in the report.
- **Never** amend, rebase, force-push or skip hooks unless asked. A
  force-push names the commit it replaces,
  `git push --force-with-lease=<branch>:<old sha>`, so a push made
  meanwhile is refused, not lost.

## Steps

1. **Read the diff.**
   ```sh
   git status --short
   git diff --stat; git diff --cached --stat
   ```
   Note what was staged before you started, and which files you did not
   touch. Read it again just before committing: the owner may stage files
   while you work, and those stay out unless they say otherwise.
2. **Split it into logical commits.** One change per commit: a feature
   with its tests and docs is one; an unrelated fix, a tooling change or a
   regenerated benchmark is another. List the files of each. A change to
   public API carries its README, example and integration-app updates in
   the same commit.
3. **Decide whether users can see it.** A CHANGELOG entry for:
   - new, removed or renamed public API, options or executables;
   - changed output or behavior, including a fix users can observe;
   - performance, with the measured speedup and the platform;
   - the SDK floor or a runtime dependency constraint;
   - user-facing docs worth announcing.

   No entry for tests (`test/`, `test_integration/`), tooling (`tool/`,
   `scripts/`), CI, internal refactors with identical behavior, agent
   instructions and configuration, benchmark sources and results, or a
   dev-dependency bump, unless the notes say otherwise.
4. **Write the entry** under `# _next_`. Every repository uses the same
   shape, so the CHANGELOGs read alike:
   ```markdown
   # _next_

   One sentence that sums up the version for a user.

   - 💥 **Breaking Changes**
     - ...
   - ✨ **New**
     - ...
   ```
   - **The summary** is one plain line under the heading, no bullet: the
     version's main change in a user's words. Rewrite it whenever a new
     bullet changes what the version is about.
   - **The groups,** in this order, each an icon and a bold name:
     💥 **Breaking Changes**, ✨ **New**, 🔧 **Improvements**,
     ⚡ **Performance**, 🐛 **Fixes**, 📝 **Documentation**,
     📦 **Dependencies**. Use only the groups you need; the bullets go
     under them, indented 2 spaces.
   - **Improvements** holds a change to existing behavior or output that
     breaks nothing users rely on, such as an option that now ignores case
     or a table that shows more. It is not new API and not a fix.
   - Written for users: what changed for them, not how the code changed.
     Name who is affected and what they must do.
   - A breaking change gives the migration (`` `old` -> `new` ``).
   - Identifiers in backticks; issue numbers as `#NN`.
   - A performance claim gives the factor, the input size and the
     platform ("about 3x faster from 1 KB on the VM"), and only numbers you
     measured (the `benchmark` skill).
   - A fix says what was wrong and for which inputs.
   - Extend an existing `# _next_` bullet on the same topic instead of
     adding a near-duplicate. The `release` skill polishes and compacts
     the whole section before it ships.
5. **Write each title:**
   - imperative and capitalized ("Add", "Fix", "Speed up"), no trailing
     period, no `feat:`-style prefix;
   - one change, about 72 characters at most;
   - identifiers in backticks, issue numbers as `#NN`;
   - a body only when the reason is not obvious from the title and diff:
     wrapped at 72, saying why.

   A release commit is `Version X.Y.Z` and belongs to the `release` skill.
6. **Commit, if asked.** Stage the listed paths by name, never `git add -A`
   or `git add .`. Then `git status --short` to confirm that only the
   owner's untouched work remains.

   To commit part of the changes while the owner's other work stays staged
   or in the working tree, build the commit in an index of its own and
   leave the working tree alone:
   ```sh
   git diff --output=<scratch>/fix.patch -- <paths>     # against HEAD
   export GIT_INDEX_FILE=<scratch>/index
   git read-tree HEAD
   git apply --cached --check <scratch>/fix.patch && git apply --cached <scratch>/fix.patch
   git commit -F <scratch>/message.txt                  # --amend only when asked
   unset GIT_INDEX_FILE
   git reset -q HEAD -- <paths>                         # the real index follows HEAD there
   ```
   Write the patch with `git diff --output`, not a shell redirect, which
   can change its line endings, so that `git apply` refuses it. When the
   working tree mixes the change with other edits, make the patch in a
   worktree of `HEAD` that holds the change alone.

## Report

For each commit: its files, its title, and whether it carries a
CHANGELOG bullet (quote the bullet). Then the files left out and why: the
owner's own work, generated files, or anything you were unsure of. Say
whether you committed or only proposed.

## In this repository

Read `.claude/commit-and-changelog-notes.md` at the repository root when
it exists. It holds only what this file cannot know, such as what counts
as breaking there; it never changes the CHANGELOG shape. Where the two
disagree on anything else, the repository's notes win.
