# agent-skills

One source for the AI-agent skills shared by the bitanon Dart libraries:
`convertlib`, `hashlib`, `cipherlib` and `microbench`. Edit a shared skill
here once; every repository that uses it picks it up, with nothing to copy
between repositories.

A skill is a plain Markdown file, `skills/<name>/SKILL.md`, with `name` and
`description` frontmatter. Any coding agent can follow it: nothing in a
skill depends on one tool. The same repository is also a Claude Code plugin
marketplace, so Claude Code can load the skills natively.

```text
skills/
  optimize/SKILL.md   measured tricks for making a Dart hot path faster
.claude-plugin/
  marketplace.json    Claude Code marketplace "bitanon", listing the plugin at "./"
  plugin.json         Claude Code plugin "dart-libs"
```

## Skills

| Skill | Use when |
|---|---|
| `optimize` | before optimizing a hot path: what things cost, tricks that pay off, traps, how to prove identical output |

A shared skill holds only what is true for every repository. Each repository
keeps its own files, commands and open leads in a notes file that the skill
asks the agent to read, such as `.claude/optimize-notes.md` for `optimize`.

## Use it in a repository

**Any agent.** List the skills in the repository's `AGENTS.md` with where to
read them: `skills/<name>/SKILL.md` in this repository, at
`https://github.com/bitanon/agent-skills`, or in a checkout next to the
library (`../agent-skills/skills/<name>/SKILL.md`).

**Claude Code** loads them as the plugin `dart-libs`, invoked as
`/dart-libs:<name>`. Commit this to the repository's `.claude/settings.json`:

```json
{
  "extraKnownMarketplaces": {
    "bitanon": {
      "source": { "source": "github", "repo": "bitanon/agent-skills" },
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

1. Edit `skills/<name>/SKILL.md`. Keep it generic in two ways: true for
   every repository (anything else belongs in that repository's notes
   file), and usable by any agent (plain Markdown, repository-relative
   paths, no tool-specific variables or commands).
2. With Claude Code, try it in a library checkout before publishing:
   `claude --plugin-dir ../agent-skills`, then `/reload-plugins` after each
   edit.
3. Validate the manifests: `claude plugin validate . --strict`.
4. Bump `version` in `.claude-plugin/plugin.json` (Claude Code keeps the
   cached copy until it changes), commit and push.

To add a skill, create `skills/<name>/SKILL.md` with `name` and
`description` frontmatter, list it in the table above, remove the copies in
the repositories, and update their `AGENTS.md` skill tables.
