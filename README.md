# agent-skills

[![Check](https://github.com/bitanon/agent-skills/actions/workflows/check.yml/badge.svg)](https://github.com/bitanon/agent-skills/actions/workflows/check.yml)

The AI-agent skills shared by the bitanon Dart libraries
([convertlib](https://github.com/bitanon/convertlib),
[hashlib](https://github.com/bitanon/hashlib),
[cipherlib](https://github.com/bitanon/cipherlib) and
[microbench](https://github.com/bitanon/microbench)), kept in one place.
Change a skill here once, and every repository that uses it gets the change.
Nothing is copied between repositories.

A skill is one Markdown file, `skills/<name>/SKILL.md`, with portable
[Agent Skills](https://agentskills.io/specification) frontmatter.
Claude Code, OpenAI Codex, and agents with access to the Markdown can
all use the same files.

## Skills

| Skill                                                          | Use when                                                                                                                           |
| -------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| [`preflight`](skills/preflight/SKILL.md)                       | before committing or "is this ready?": every CI gate run locally, one report table                                                 |
| [`release`](skills/release/SKILL.md)                           | releasing to pub.dev: version, CHANGELOG, tag, CI watch, then the dependent bumps                                                  |
| [`bug-fix`](skills/bug-fix/SKILL.md)                           | any bug, wrong output or crash: minimal repro, a regression test that fails before, root cause, siblings                           |
| [`prove-correctness`](skills/prove-correctness/SKILL.md)       | a new algorithm, a refactor, an audit or "is this correct?": cited vectors, differential tests, every path and platform, mutations |
| [`commit-and-changelog`](skills/commit-and-changelog/SKILL.md) | a change is done: split it into commits, write the CHANGELOG entry, propose the titles                                             |
| [`integration`](skills/integration/SKILL.md)                   | any public API change: call it from the `test_integration/` consumer app, check API coverage                                       |
| [`benchmark`](skills/benchmark/SKILL.md)                       | adding a benchmark, measuring a change before and after with identical output, or regenerating BENCHMARK.md                        |
| [`optimize`](skills/optimize/SKILL.md)                         | before optimizing a hot path: what things cost, tricks that pay off, traps, how to prove identical output                          |

A shared skill covers what is true in every repository that uses it. Each
library can keep notes in `.claude/<skill>-notes.md`. These are ordinary
Markdown files that any agent can read. The notes give the library's own
files, commands and open leads and take precedence over the shared skill.

## Use it in a repository

### Any agent

The library's `AGENTS.md` lists the shared skills it uses. Open
`../agent-skills/skills/<name>/SKILL.md` if you have a sibling checkout.
You can also read the same file in the
[shared repository](https://github.com/bitanon/agent-skills/tree/main/skills).
Use the library root for commands and repository-specific notes. When a
skill refers to another shared skill by name, read it from the same source.

### OpenAI Codex

For automatic discovery and invocation such as `$preflight`, link each applicable
skill from the sibling checkout into the library's `.agents/skills/`.
On macOS or Linux, run this from the library root:

```sh
mkdir -p .agents/skills
ln -s ../../../agent-skills/skills/preflight .agents/skills/preflight
```

In PowerShell on Windows, use a directory junction:

```powershell
New-Item -ItemType Directory -Path .agents/skills -Force | Out-Null
$skillPath = (Resolve-Path ../agent-skills/skills/preflight).Path
New-Item -ItemType Junction -Path .agents/skills/preflight -Target $skillPath
```

Repeat for the skills the library uses. Each link points to the shared
source file's folder. See the [Codex skill discovery guide](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills).

### Claude Code

Claude Code loads the skills as the plugin `dart-libs`. Each one is invoked
as `/dart-libs:<name>`, and Claude also picks one when its description fits
the task. Commit this to the repository's `.claude/settings.json`:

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

Then, once per clone, after you trust the folder:

```sh
claude plugin install dart-libs@bitanon --scope project
```

The setting turns the plugin on, but only the install downloads it.

### Updates

With `autoUpdate`, Claude Code refreshes the marketplace at startup and picks
up a new plugin `version`. To update by hand:

```sh
claude plugin marketplace update bitanon
claude plugin update dart-libs@bitanon
```

Then run `/reload-plugins` in any open session.

### Troubleshooting

| Symptom                            | Fix                                                                                                                      |
| ---------------------------------- | ------------------------------------------------------------------------------------------------------------------------ |
| `/dart-libs:...` is unknown        | Run the install command above in this clone.                                                                             |
| An edit to a skill doesn't show up | Bump the plugin `version`. Claude Code keeps its cached copy until the version changes.                                  |
| Testing an unpublished edit        | Start Claude Code in the library with `claude --plugin-dir ../agent-skills`, then run `/reload-plugins` after each edit. |

## Contributing

[AGENTS.md](AGENTS.md) holds the rules for writing a skill and the steps for
changing one. In short:

1. Edit `skills/<name>/SKILL.md`. Keep it generic in two ways: true for every
   repository, and usable by any agent (plain Markdown, paths relative to the
   repository, no tool-specific variables). Use only `name` and
   `description` in the YAML frontmatter and write each value as a
   double-quoted string on one line.
2. Add a line to `CHANGELOG.md`.
3. Run the checks:

   ```sh
   python scripts/check.py
   claude plugin validate . --strict   # if Claude Code is installed
   ```

To add a skill, create `skills/<name>/SKILL.md` and add it to the table above
(`scripts/check.py` fails until you do). Then remove the copies from the
repositories and update their `AGENTS.md` skill tables.

## License

[BSD 3-Clause](LICENSE).
