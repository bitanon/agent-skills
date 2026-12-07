# agent-skills

[![Check](https://github.com/bitanon/agent-skills/actions/workflows/check.yml/badge.svg)](https://github.com/bitanon/agent-skills/actions/workflows/check.yml)

The AI-agent skills shared by the bitanon Dart libraries
([convertlib](https://github.com/bitanon/convertlib),
[hashlib](https://github.com/bitanon/hashlib),
[cipherlib](https://github.com/bitanon/cipherlib) and
[microbench](https://github.com/bitanon/microbench)), kept in one place.
Change a skill here once, and every repository that uses it gets the change.
Nothing is copied between repositories.

A skill is one Markdown file, `skills/<name>/SKILL.md`, with `name` and
`description` frontmatter. Any coding agent can follow one, because no skill
depends on a particular tool. The repository is also a Claude Code plugin
marketplace, so Claude Code can load the skills itself.

## Skills

| Skill                                  | Use when                                                                                                  |
| -------------------------------------- | --------------------------------------------------------------------------------------------------------- |
| [`preflight`](skills/preflight/SKILL.md) | before committing or "is this ready?": every CI gate run locally, one report table |
| [`release`](skills/release/SKILL.md) | releasing to pub.dev: version, CHANGELOG, tag, CI watch, then the dependent bumps |
| [`bug-fix`](skills/bug-fix/SKILL.md) | any bug, wrong output or crash: minimal repro, a regression test that fails before, root cause, siblings |
| [`prove-correctness`](skills/prove-correctness/SKILL.md) | a new algorithm, a refactor, an audit or "is this correct?": cited vectors, differential tests, every path and platform, mutations |
| [`commit-and-changelog`](skills/commit-and-changelog/SKILL.md) | a change is done: split it into commits, write the CHANGELOG entry, propose the titles |
| [`integration`](skills/integration/SKILL.md) | any public API change: call it from the `test_integration/` consumer app, check API coverage |
| [`benchmark`](skills/benchmark/SKILL.md) | adding a benchmark, measuring a change before and after with identical output, or regenerating BENCHMARK.md |
| [`optimize`](skills/optimize/SKILL.md) | before optimizing a hot path: what things cost, tricks that pay off, traps, how to prove identical output |

A shared skill covers only what is true in every repository. Each repository
keeps a notes file with its own files, commands and open leads, such as
`.claude/optimize-notes.md` for `optimize`. The skill tells the agent to read
it, and where the two disagree, the notes win.

## Use it in a repository

### Any agent

List the skills in the repository's `AGENTS.md` and say where to read them:

- at <https://github.com/bitanon/agent-skills>, as `skills/<name>/SKILL.md`;
- or in a checkout next to the library, as
  `../agent-skills/skills/<name>/SKILL.md`.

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
   repository, no tool-specific variables).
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
