#!/usr/bin/env python3
"""Push version tags for plugin release commits in a main-branch update."""

import json
import subprocess
import sys

from check import SEMVER

MANIFEST = ".claude-plugin/plugin.json"


def git(*args):
    return subprocess.check_output(["git", *args], encoding="utf-8")


def plugin_version(commit):
    if not git("ls-tree", "--name-only", commit, "--", MANIFEST):
        return None
    return json.loads(git("show", f"{commit}:{MANIFEST}"))["version"]


def release_base(before, after):
    history = git("rev-list", "--first-parent", after).splitlines()
    if before in history:
        return before

    # A force push can leave the previous branch tip outside this checkout.
    tagged_commits = {}
    refs = git(
        "for-each-ref",
        "--format=%(refname:lstrip=2) %(objectname) %(*objectname)",
        "refs/tags/v*",
    )
    for line in refs.splitlines():
        tag, sha, peeled_sha = line.split(" ", 2)
        if SEMVER.fullmatch(tag[1:]):
            tagged_commits[peeled_sha or sha] = tag

    for commit in history:
        if commit in tagged_commits:
            print(
                f"Previous tip {before} is outside the first-parent history. "
                f"Starting from {tagged_commits[commit]}."
            )
            return commit
    raise SystemExit(
        f"Previous tip {before} is outside the first-parent history and "
        "that history has no release tag to use as a starting point."
    )


def tag_release(commit, version):
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise SystemExit(f"{commit}: invalid plugin version {version!r}")
    changelog = git("show", f"{commit}:CHANGELOG.md")
    if not changelog.startswith(f"# {version}\n"):
        raise SystemExit(f"{commit}: the top CHANGELOG heading must be # {version}")

    tag = f"v{version}"
    ref = f"refs/tags/{tag}"
    peeled_ref = f"{ref}^{{}}"
    remote_refs = {}
    for line in git("ls-remote", "--tags", "origin", ref, peeled_ref).splitlines():
        sha, remote_ref = line.split("\t", 1)
        remote_refs[remote_ref] = sha
    tagged_commit = remote_refs.get(peeled_ref, remote_refs.get(ref))
    if tagged_commit == commit:
        print(f"{tag} already points to {commit}")
        return
    if tagged_commit is not None:
        raise SystemExit(f"{tag} already points to {tagged_commit}")

    git("push", "origin", f"{commit}:{ref}")
    print(f"Tagged {commit} as {tag}")


def main(before, after):
    base = release_base(before, after)
    commits = git(
        "rev-list", "--first-parent", "--reverse", f"{base}..{after}", "--", MANIFEST
    )
    for commit in commits.splitlines():
        version = plugin_version(commit)
        if version is not None and version != plugin_version(f"{commit}^1"):
            tag_release(commit, version)


if __name__ == "__main__":
    main(*sys.argv[1:])
