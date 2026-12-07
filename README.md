# claude-skills

One source for the [Claude Code](https://code.claude.com) skills shared by the
bitanon Dart libraries: `convertlib`, `hashlib`, `cipherlib` and
`microbench`. Edit a shared skill here once; every repository that enables
the plugin picks it up, with nothing to copy between repositories.

This repository is both a plugin marketplace (`bitanon`) and its one plugin
(`dart-libs`):

```text
.claude-plugin/
  marketplace.json    the marketplace "bitanon", listing the plugin at "./"
  plugin.json         the plugin "dart-libs"
skills/
  optimize/SKILL.md   /dart-libs:optimize
```

## Skills

| Skill | Use when |
|---|---|
| `dart-libs:optimize` | before optimizing a hot path: what things cost, tricks that pay off, traps, how to prove identical output |

A shared skill holds only what is true for every repository. Each repository
keeps its own files, commands and open leads in a notes file that the skill
reads, such as `.claude/optimize-notes.md` for `optimize`.

## Use it in a repository

Commit this to the repository's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "bitanon": {
      "source": { "source": "github", "repo": "bitanon/claude-skills" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": {
    "dart-libs@bitanon": true
  }
}
```

Then, once per clone, after trusting the folder:

```sh
claude plugin install dart-libs@bitanon --scope project
```

The committed setting turns the plugin on but does not download it; the
install does. `autoUpdate` keeps the marketplace current at startup; to
update by hand, run `claude plugin marketplace update bitanon`, then
`claude plugin update dart-libs@bitanon`, and `/reload-plugins` in an open
session.

## Change a skill

1. Edit `skills/<name>/SKILL.md`. Keep it generic: anything that holds for
   only one repository belongs in that repository's notes file.
2. Try it in a library checkout without publishing:
   `claude --plugin-dir ../claude-skills`, then `/reload-plugins` after each
   edit.
3. Validate: `claude plugin validate . --strict`.
4. Bump `version` in `.claude-plugin/plugin.json` (installed copies stay on
   the cached version until it changes), commit and push.

To add a skill, create `skills/<name>/SKILL.md` with `name` and
`description` frontmatter, list it in the table above, remove the copies in
the repositories, and point their `AGENTS.md` skill tables at
`dart-libs:<name>`.
