# agent-skills

[![Check](https://github.com/bitanon/agent-skills/actions/workflows/check.yml/badge.svg)](https://github.com/bitanon/agent-skills/actions/workflows/check.yml)

Shared coding-agent skills for Bitanon projects: the Dart libraries and
the Bitanon brand.

[convertlib](https://github.com/bitanon/convertlib) ·
[hashlib](https://github.com/bitanon/hashlib) ·
[cipherlib](https://github.com/bitanon/cipherlib) ·
[microbench](https://github.com/bitanon/microbench)

Each workflow lives in `skills/<name>/SKILL.md`, or in
`plugins/<plugin>/skills/<name>/SKILL.md` for a plugin of its own. Claude
Code, OpenAI Codex, and other agents can use the same Markdown files.
[Agent Skills specification](https://agentskills.io/specification)

## Skills

| Skill                                                          | What it does                                                                                                 |
| -------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| [`preflight`](skills/preflight/SKILL.md)                       | Run every applicable CI gate locally and report the results in one table.                                    |
| [`bug-fix`](skills/bug-fix/SKILL.md)                           | Build a minimal reproduction and a regression test, fix the root cause, and check related code paths.        |
| [`testing`](skills/testing/SKILL.md)                           | Write tests with outside expected values, run them on every platform, close coverage, and prove new algorithms. |
| [`integration`](skills/integration/SKILL.md)                   | Exercise public API changes from the `test_integration/` consumer app and check API coverage.                |
| [`benchmark`](skills/benchmark/SKILL.md)                       | Add benchmarks, compare before and after with identical output, or regenerate `BENCHMARK.md`.                |
| [`optimize`](skills/optimize/SKILL.md)                         | Improve hot paths using measured Dart techniques and verify that output stays identical.                     |
| [`commit-and-changelog`](skills/commit-and-changelog/SKILL.md) | Group a finished change into logical commits, propose titles, and write the changelog entry.                 |
| [`release`](skills/release/SKILL.md)                           | Publish a Dart package to pub.dev, verify the release, and update dependent packages.                        |

### Brand

The `bitanon-brand` plugin, for any Bitanon product with a brand kit. Its
skill carries the scripts that draw the kit.

| Skill                                                                  | What it does                                                                     |
| ---------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| [`brand-assets`](plugins/brand/skills/brand-assets/SKILL.md)           | Draw, change or check the icons, logos, banners and store images from `brand/brand.json`. |

## Use the skills

### Read a skill directly

Use the skill list in the library's `AGENTS.md`. With a sibling checkout, open
`../agent-skills/skills/<name>/SKILL.md`, or
`../agent-skills/plugins/<plugin>/skills/<name>/SKILL.md` for a skill in a
plugin of its own. Follow any references to other shared skills from the same
checkout. The files are also on GitHub, in
[skills](https://github.com/bitanon/agent-skills/tree/main/skills) and
[plugins](https://github.com/bitanon/agent-skills/tree/main/plugins).

Run commands from the library root. If the library has
`.claude/<skill>-notes.md`, read it for local paths, commands, and conventions.
Those notes take precedence where they differ from the shared skill.

### Claude Code

Claude Code loads the library skills through the `bitanon` plugin, and
the brand skill through `bitanon-brand`. A project enables the ones it
uses. It can select a skill automatically, and you can invoke one with
`/bitanon:<name>`, or `/bitanon-brand:<name>` for the brand skill.
The library's `.claude/settings.json` declares the marketplace and enables
the plugin.

```json
{
  "extraKnownMarketplaces": {
    "bitanon": {
      "source": { "source": "github", "repo": "bitanon/agent-skills" },
      "autoUpdate": true
    }
  },
  "enabledPlugins": {
    "bitanon@bitanon": true
  }
}
```

A project with a brand kit enables `"bitanon-brand@bitanon": true` the
same way; an app that is not a Dart library enables only that one.

After trusting the library folder, install the plugin once per clone from
the library root. The shared settings enable the plugin and each clone
downloads its own copy.

```sh
claude plugin install bitanon@bitanon --scope project
claude plugin install bitanon-brand@bitanon --scope project   # brand kit
```

With `autoUpdate` enabled, Claude Code refreshes the marketplace after
startup. To refresh it and update the plugin manually, run these commands.

```sh
claude plugin marketplace update bitanon
claude plugin update bitanon@bitanon
claude plugin update bitanon-brand@bitanon   # brand kit
```

Run `/reload-plugins` in an open session after installing or updating the plugin.
To test unpublished changes, start Claude Code from the library root with
`claude --plugin-dir ../agent-skills`, or `../agent-skills/plugins/brand` for
the brand skill, and reload after each edit.
[Claude Code plugin installation](https://code.claude.com/docs/en/plugins/install)

### OpenAI Codex

Link skills from the sibling checkout into the library's `.agents/skills/`
directory for automatic discovery and invocation by name, such as `$preflight`.
[Codex skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)

From the library root on macOS or Linux, link `preflight` as follows.

```sh
mkdir -p .agents/skills
ln -s ../../../agent-skills/skills/preflight .agents/skills/preflight
```

On Windows, create a directory junction from the library root in PowerShell.

```powershell
New-Item -ItemType Directory -Path .agents/skills -Force | Out-Null
$skillPath = (Resolve-Path ../agent-skills/skills/preflight).Path
New-Item -ItemType Junction -Path .agents/skills/preflight -Target $skillPath
```

Repeat for each skill the library uses.

## Contributing

Follow the skill authoring and release rules in [AGENTS.md](AGENTS.md).

1. Edit `skills/<name>/SKILL.md`, or
   `plugins/<plugin>/skills/<name>/SKILL.md`. Use `name` and `description`
   as one-line, double-quoted YAML strings. Keep the instructions in plain
   Markdown and put library-specific details in the library's notes.
2. Add an entry under `# _next_` in `CHANGELOG.md`.
3. Run the repository check, plus plugin validation if Claude Code is installed.

   ```sh
   python scripts/check.py
   claude plugin validate . --strict   # if Claude Code is installed
   ```

When adding a shared skill, add it to the table above. Update the
`AGENTS.md` files in the libraries that use it and replace any local
copies with a reference to the shared file.

### Release the plugin

Rename `# _next_` in `CHANGELOG.md` to the new version and set the same
version in `.claude-plugin/plugin.json` and every
`plugins/<plugin>/.claude-plugin/plugin.json` in one commit. GitHub Actions tags
that commit as `vX.Y.Z` after checks pass on `main`. The version bump lets
Claude Code refresh its cached copy.

## License

[BSD 3-Clause](LICENSE).
