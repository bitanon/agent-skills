#!/usr/bin/env python3
"""Check the repository's invariants. Run from the repository root:

    python scripts/check.py

Exits 1 and lists every problem when any check fails. Standard library only.
"""

import json
import re
import sys
from pathlib import Path

problems = []
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
SEMVER = re.compile(r"^\d+\.\d+\.\d+$")
SKILL_FIELDS = {"name", "description"}

# Text that ties a skill to one agent or one machine.
FORBIDDEN = {
    re.compile(r"\$\{CLAUDE_"): "tool-specific variable `${CLAUDE_...}`",
    re.compile(r"[A-Za-z]:\\"): "absolute Windows path",
    re.compile(r"(^|[\s`(])/(Users|home)/"): "absolute home path",
    re.compile(r"\bbitanon(-[a-z0-9]+)*:"): "plugin-qualified skill name; use the bare name",
}


def fail(where, what):
    problems.append(f"{where}: {what}")


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        fail(path, "missing")
    except json.JSONDecodeError as e:
        fail(path, f"invalid JSON: {e}")
    return None


def frontmatter(path, text):
    """Parse our YAML frontmatter with JSON-style quoted strings."""
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        fail(path, "must start with `---` frontmatter, closed by `---`")
        return None
    meta = {}
    for number, line in enumerate(match.group(1).splitlines(), start=2):
        where = f"{path}:{number}"
        key, separator, value = line.rstrip(" ").partition(": ")
        if not separator or key not in SKILL_FIELDS:
            fail(where, "frontmatter allows only `name` and `description`")
            return None
        if key in meta:
            fail(where, f"duplicate frontmatter field `{key}`")
            return None
        if not value.startswith('"') or not value.endswith('"'):
            fail(where, f"`{key}` must be a double-quoted string")
            return None
        try:
            meta[key] = json.loads(value)
        except json.JSONDecodeError:
            fail(where, f"`{key}` must be a valid double-quoted string")
            return None
    return meta


def plugin_roots():
    """Each plugin's folder under plugins/."""
    return sorted(p for p in Path("plugins").glob("*") if p.is_dir())


def check_layout():
    """Every plugin lives in plugins/<folder>/; the root holds only the
    marketplace."""
    for path in (".claude-plugin/plugin.json", "skills"):
        if Path(path).exists():
            fail(path, "belongs in a plugin folder under plugins/")


def check_skills():
    """Check every SKILL.md of every plugin and return the skill names."""
    names = []
    for plugin in plugin_roots():
        root = plugin / "skills"
        if not root.is_dir():
            fail(f"{root.as_posix()}/", "missing")
            continue
        names += check_plugin_skills(root)
    if not names:
        fail("plugins/", "no skills found")
    if len(names) != len(set(names)):
        fail("plugins/", "two plugins have a skill with the same name")
    return names


def check_plugin_skills(root):
    """Check each <root>/<name>/SKILL.md and return the skill names."""
    names = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir()):
        name = folder.name
        path = f"{root.as_posix()}/{name}/SKILL.md"
        file = folder / "SKILL.md"
        if not file.is_file():
            fail(path, "missing")
            continue
        names.append(name)
        text = file.read_text(encoding="utf-8").replace("\r\n", "\n")
        meta = frontmatter(path, text)
        if meta is None:
            continue
        if not NAME.match(name) or len(name) > 64:
            fail(
                path,
                "folder name must be lowercase words joined by `-`, "
                "at most 64 characters",
            )
        if meta.get("name") != name:
            fail(
                path, f"`name: {meta.get('name')}` must equal the folder name `{name}`"
            )
        description = meta.get("description", "")
        if not description.strip():
            fail(path, "`description` is missing or empty")
        elif len(description) > 1024:
            fail(
                path,
                f"`description` is {len(description)} characters; the limit is 1024",
            )
        for number, line in enumerate(text.split("\n"), 1):
            for pattern, what in FORBIDDEN.items():
                if pattern.search(line):
                    fail(f"{path}:{number}", what)
    return names


def check_manifests():
    """Check every plugin manifest and its marketplace entry. All plugins
    share one version, released together. Returns that version."""
    marketplace = read_json(".claude-plugin/marketplace.json")
    entries = (marketplace or {}).get("plugins", [])
    names = [p.get("name") for p in entries]
    listed = dict(zip(names, entries))
    for name in sorted({n for n in names if names.count(n) > 1}, key=str):
        fail(".claude-plugin/marketplace.json", f"lists `{name}` more than once")
    versions = {}
    found = set()
    for root in plugin_roots():
        path = (root / ".claude-plugin/plugin.json").as_posix()
        plugin = read_json(path)
        if plugin is None:
            continue
        name = str(plugin.get("name", ""))
        if not NAME.match(name):
            fail(path, "`name` must be lowercase words joined by `-`")
        elif name != f"bitanon-{root.name}":
            fail(path, f"`name` must be `bitanon-{root.name}`, after its folder")
        if not SEMVER.match(str(plugin.get("version", ""))):
            fail(path, "`version` must be X.Y.Z")
        if not plugin.get("description"):
            fail(path, "`description` is missing")
        versions[path] = plugin.get("version")
        found.add(name)
        if marketplace is None:
            continue
        source = f"./{root.as_posix()}"
        if name not in listed:
            fail(".claude-plugin/marketplace.json", f"does not list the plugin `{name}`")
        elif listed[name].get("source") != source:
            fail(
                ".claude-plugin/marketplace.json",
                f"the plugin `{name}` needs `source` `{source}`",
            )
    for name in sorted(set(listed) - found, key=str):
        fail(
            ".claude-plugin/marketplace.json",
            f"lists `{name}`, which no plugin.json names",
        )
    shared = set(versions.values())
    if len(shared) > 1:
        fail("plugins/", f"plugins differ in version: {versions}")
    return shared.pop() if len(shared) == 1 else None


def check_readme(skills):
    """The README's skill tables list exactly the skills in
    plugins/*/skills/."""
    try:
        text = Path("README.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        fail("README.md", "missing")
        return
    rows = set(re.findall(r"^\| \[?`([a-z0-9-]+)`", text, re.MULTILINE))
    for skill in skills:
        if skill not in rows:
            fail("README.md", f"skill table misses `{skill}`")
    for row in sorted(rows - set(skills)):
        fail(
            "README.md",
            f"skill table lists `{row}`, which has no SKILL.md in "
            "plugins/*/skills/",
        )


def check_changelog(version):
    """CHANGELOG.md has a section for the plugins' version."""
    try:
        text = Path("CHANGELOG.md").read_text(encoding="utf-8")
    except FileNotFoundError:
        fail("CHANGELOG.md", "missing")
        return
    if version and version not in re.findall(r"^# (\S+)\s*$", text, re.MULTILINE):
        fail("CHANGELOG.md", f"has no `# {version}` section for the plugin version")


def main():
    check_layout()
    skills = check_skills()
    version = check_manifests()
    check_readme(skills)
    check_changelog(version)
    if problems:
        for problem in problems:
            print(f"FAIL {problem}", file=sys.stderr)
        return 1
    print(f"OK: {len(skills)} skill(s): {', '.join(skills)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
