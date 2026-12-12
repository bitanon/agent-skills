# AGENTS.md

This repository holds the AI-agent skills shared by Bitanon projects.
Every project that uses a skill reads it from here, so an edit here reaches
all of them.

```text
.claude-plugin/             the marketplace of all plugins
plugins/<folder>/           one plugin: `bitanon-<folder>`
  .claude-plugin/           its plugin.json
  skills/<name>/SKILL.md    one of its skills
  skills/<name>/scripts/    scripts a skill runs, beside its SKILL.md
CHANGELOG.md                one section per version, shared by all plugins
```

The plugins are `bitanon-dart` (the Dart libraries) and `bitanon-brand`
(the brand kit).

Run `python scripts/check.py` after every change; it must print `OK`.

## Rules for a skill

- **Any agent can follow it.** Plain Markdown, no `${CLAUDE_*}` variables,
  no tool names, no plugin prefixes such as `bitanon-dart:`. Claude Code
  specifics go only in the `.claude-plugin/` folders and the README.
- **True for every repository.** Repository specifics go in that
  repository's `.claude/<skill>-notes.md`, which the skill asks the agent to
  read. Notes hold only what differs from the skill or adds to it; they
  never restate its rules.
- **No provenance or machine names.** State the trick and its measured
  effect, not where it came from or which computer measured it.
- **Use portable Agent Skills frontmatter.** Put only `name` and
  `description` in the YAML header, with each value on one line as a
  double-quoted string. The name equals the folder name, and the
  description says when to use the skill.

## Changing a skill

1. Edit the skill's `SKILL.md`. For a new skill, also add a row to the
   README table. A new plugin needs its folder `plugins/<folder>/`, with
   `.claude-plugin/plugin.json` and `skills/`, and an entry in
   `.claude-plugin/marketplace.json`.
2. Add a bullet under `# _next_` in `CHANGELOG.md`.
3. To release, rename `# _next_` to the new version and set the same
   `version` in every `plugin.json` in the same commit. After
   checks pass on `main`, GitHub Actions tags that commit as `vX.Y.Z`.
   Claude Code keeps its cached copy until the version changes.

Never commit or push unless the owner asks in the current message. Ask
before adding, removing or renaming a skill.
