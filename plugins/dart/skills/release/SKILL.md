---
name: "release"
description: "Release a Dart package to pub.dev through its tag-driven CI: upstream check, version, CHANGELOG, Version X.Y.Z commit, tag, CI watch, pub.dev check, then the bumps in dependent packages. Use ONLY when the owner explicitly asks to release, publish, ship, cut a version, or tag."
---

# Release: tag-driven publish to pub.dev

Pushing tag `vX.Y.Z` runs `.github/workflows/release.yml`:

1. checks that the tag equals `pubspec.yaml`'s version;
2. runs `test.yml` with `release: true`: if a push run of `test.yml`
   already passed on the tagged commit, only what a release adds (the beta
   SDK); otherwise the usual matrix plus the beta SDK. Only push runs
   count, not manual ones. `pana --exit-code-threshold 0` runs on pushes
   and pull requests, so the push run is where it must pass;
3. publishes to pub.dev via OIDC (irreversible: pub.dev versions are
   immutable);
4. creates a GitHub release whose notes are the **top CHANGELOG section**.

Your job: make tag, pubspec and CHANGELOG agree, and push nothing CI will
reject. First read the repository's notes (last section): the release
branch, the version rules, the CHANGELOG style, and which packages sit
upstream and downstream.

## Hard rules

- **The owner picks the version.** Propose one with a reason and wait.
- **Tag, `version:` and the top `# X.Y.Z` heading are identical, on one
  commit.** A mismatch fails CI or, worse, never publishes and burns the
  version.
- **Never move, reuse or delete a tag.** A botched release gets a new patch
  version.
- **Never run `dart pub publish`** (only `--dry-run`); CI publishes.
- **Commit, push and tag only on the owner's go-ahead in the current
  message.** Ask once, covering commit + push + tag together.
- **Release only from a clean release branch** that is in sync with its
  `origin` counterpart. Never touch maintenance branches unless asked.

## Steps

0. **Upstream check.** If the package depends on a sibling package (the notes
   say which), list the sibling's commits since its last tag:
   ```sh
   git -C ../<sibling> log --oneline "$(git -C ../<sibling> describe --tags --abbrev=0)..HEAD"
   ```
   Locate the checkout; don't assume the path. If this release needs an
   unreleased upstream change, the upstream package releases first (its own
   release run), then bump its constraint here and `dart pub get`. Confirm
   with the owner before touching a sibling repository.
1. **Preflight.** Follow the `preflight` skill, including its publish dry
   run. Every applicable gate must pass.
2. **Propose the version.** Read what changed since the last tag:
   ```sh
   last=$(git describe --tags --abbrev=0)
   git log --oneline $last..HEAD
   git diff --stat $last..HEAD -- lib/ bin/
   ```
   From 1.0.0:
   - **major:** a removed or renamed public symbol, changed output of an
     existing function, or an SDK floor change;
   - **minor:** a new public class, method, parameter or option;
   - **patch:** a fix with unchanged output, a dependency bump, docs, perf.

   Before 1.0.0, a breaking change or new API bumps the minor, anything else
   the patch.
3. **CHANGELOG:** rename `# _next_` to `# X.Y.Z`. If there is no `# _next_`,
   write the section from the log above, as the `commit-and-changelog`
   skill describes. Then polish and compact it: readers see it verbatim as
   the release notes, so it says exactly what a user needs to know, and
   nothing more.
   - **Merge** bullets that grew one commit at a time: one bullet per
     user-visible change, not per commit. A change made and then undone
     before the release goes.
   - **Cut** what users cannot see or act on: internal refactors, tests,
     tooling, how the code changed, and steps on the way.
   - **Keep** what they need: what is new, what behaves differently and for
     which inputs, what to change in their code, the measured speedups.
   - **Tighten** each bullet to its shortest clear form: lead with the
     user-facing name, drop filler, and repeat no detail.
   - **Check the shape:** a one-line summary that fits the polished
     bullets, each group with its icon, breaking changes first.

   Show the owner the polished section along with the release go-ahead
   request.
4. **`pubspec.yaml`:** `version: X.Y.Z`. Update the README install snippet if
   it has one.
5. **Verify and commit:**
   ```sh
   grep '^version:' pubspec.yaml; head -1 CHANGELOG.md   # both say X.Y.Z
   git add CHANGELOG.md pubspec.yaml README.md
   git commit -m "Version X.Y.Z"
   ```
6. **Push and wait for green** before tagging, so a CI failure costs a fix
   commit instead of a burned version, and the release reuses that run
   instead of repeating the matrix:
   ```sh
   git push origin <branch>
   sha=$(git rev-parse HEAD)
   run=$(gh run list --workflow=test.yml --commit "$sha" --limit 1 --json databaseId -q '.[0].databaseId')
   gh run watch "$run" --exit-status
   ```
   A push's run is listed a few seconds after the push: repeat the
   `gh run list` until it gives an id. Never take the newest run of the
   branch, which can still be the previous commit's. `--commit` needs the
   full SHA; a short one matches nothing.
7. **Tag and watch the release:**
   ```sh
   git tag vX.Y.Z && git push origin vX.Y.Z
   run=$(gh run list --workflow=release.yml --commit "$sha" --limit 1 --json databaseId -q '.[0].databaseId')
   gh run watch "$run" --exit-status
   ```
   - Fails **before** publish: fix on the branch and release a new patch
     version. Don't re-tag.
   - Fails **after** publish: the release is live; fix the leftover (e.g. the
     GitHub release) and say so.
8. **Verify pub.dev** (can take a few minutes):
   ```sh
   curl -s https://pub.dev/api/packages/<package> | python -c "import json,sys; print(json.load(sys.stdin)['latest']['version'])"
   ```
9. **Bump the dependent packages** the notes list. In each checkout (locate
   it, don't assume):
   - set `<package>: ^X.Y.Z` in its `pubspec.yaml`, run `dart pub get`;
   - run its `preflight` (vm and node at least);
   - add a CHANGELOG bullet under its `# _next_` when the notes say so;
   - leave its own version alone: releasing it is its own release run, on
     the owner's request;
   - commit (`Bump \`<package>\` to \`^X.Y.Z\``) only with the owner's
     go-ahead.

## Report

Released version, both workflow run URLs and statuses, the pub.dev latest
version, which upstream releases (if any) preceded it, and the state of each
dependent bump (done, uncommitted, not needed, or why it was skipped).

## In this repository

Read `.claude/release-notes.md` at the repository root when it exists: the
release branch, version and CHANGELOG rules, and the upstream and downstream
packages. Where it and this file disagree, the repository's notes win.
