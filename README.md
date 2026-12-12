# agent-skills

[![Check](https://github.com/bitanon/agent-skills/actions/workflows/check.yml/badge.svg)](https://github.com/bitanon/agent-skills/actions/workflows/check.yml)

Shared coding-agent skills for Bitanon projects. Each skill is one Markdown
file that walks an agent through one job: run the CI gates, fix a bug, write
tests, audit security, benchmark, optimize, commit, release, or draw a brand
kit. Claude Code, OpenAI Codex, and other agents read the same files, written
to the [Agent Skills specification](https://agentskills.io/specification).

The repository is the Claude Code marketplace `bitanon`. Every plugin lives
in `plugins/<folder>/`, with its manifest in `.claude-plugin/plugin.json` and
one `skills/<name>/SKILL.md` per skill.

| Folder                            | Plugin          | For                                                                                                                                                                                                                            |
| --------------------------------- | --------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [`plugins/dart/`](plugins/dart)   | `bitanon-dart`  | The Dart libraries: [convertlib](https://github.com/bitanon/convertlib), [hashlib](https://github.com/bitanon/hashlib), [cipherlib](https://github.com/bitanon/cipherlib), [microbench](https://github.com/bitanon/microbench) |
| [`plugins/brand/`](plugins/brand) | `bitanon-brand` | Any Bitanon product with a brand kit                                                                                                                                                                                           |

## Skills

### Dart libraries: `bitanon-dart`

| Skill                                                                       | What it does                                                                                                    |
| --------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------- |
| [`preflight`](plugins/dart/skills/preflight/SKILL.md)                       | Run every applicable CI gate locally and report the results in one table.                                       |
| [`bug-fix`](plugins/dart/skills/bug-fix/SKILL.md)                           | Build a minimal reproduction and a regression test, fix the root cause, and check related code paths.           |
| [`testing`](plugins/dart/skills/testing/SKILL.md)                           | Write tests with outside expected values, run them on every platform, close coverage, and prove new algorithms. |
| [`security-audit`](plugins/dart/skills/security-audit/SKILL.md)             | Audit code against an attacker model and a checklist of recurring flaws, and report verified findings.          |
| [`integration`](plugins/dart/skills/integration/SKILL.md)                   | Exercise public API changes from the `test_integration/` consumer app and check API coverage.                   |
| [`benchmark`](plugins/dart/skills/benchmark/SKILL.md)                       | Add benchmarks, compare before and after with identical output, or regenerate `BENCHMARK.md`.                   |
| [`optimize`](plugins/dart/skills/optimize/SKILL.md)                         | Improve hot paths using measured Dart techniques and verify that output stays identical.                        |
| [`commit-and-changelog`](plugins/dart/skills/commit-and-changelog/SKILL.md) | Group a finished change into logical commits, propose titles, and write the changelog entry.                    |
| [`release`](plugins/dart/skills/release/SKILL.md)                           | Publish a Dart package to pub.dev, verify the release, and update dependent packages.                           |

### Brand: `bitanon-brand`

For any Bitanon product with a brand kit. The skill carries the scripts that
draw the kit.

| Skill                                                        | What it does                                                                              |
| ------------------------------------------------------------ | ----------------------------------------------------------------------------------------- |
| [`brand-assets`](plugins/brand/skills/brand-assets/SKILL.md) | Draw, change or check the icons, logos, banners and store images from `brand/brand.json`. |

## Use the skills

A project lists the shared skills it uses in its `AGENTS.md`. Run the
commands a skill gives from the project root.

### Repository notes

A skill holds only what is true in every repository. What one repository
adds or does differently, such as its paths, commands and conventions, goes
in its `.claude/<skill>-notes.md`, which the skill tells the agent to read.
Where the notes and the skill differ, the notes win.

### Any agent

With this repository checked out beside the project, open
`../agent-skills/plugins/<folder>/skills/<name>/SKILL.md`, and follow any
reference to another shared skill in the same checkout. The skills are also
on [GitHub](https://github.com/bitanon/agent-skills/tree/main/plugins).

### Claude Code

1. In the project's `.claude/settings.json`, declare the marketplace and
   enable the plugins the project uses. A Dart library enables
   `bitanon-dart`, as below. A product with a brand kit also enables
   `"bitanon-brand@bitanon": true`; an app that is not a Dart library
   enables only that one.

   ```json
   {
     "extraKnownMarketplaces": {
       "bitanon": {
         "source": { "source": "github", "repo": "bitanon/agent-skills" },
         "autoUpdate": true
       }
     },
     "enabledPlugins": {
       "bitanon-dart@bitanon": true
     }
   }
   ```

2. After trusting the project folder, install each enabled plugin once per
   clone, from the project root. The settings are shared; each clone
   downloads its own copy.

   ```sh
   claude plugin install bitanon-dart@bitanon --scope project
   claude plugin install bitanon-brand@bitanon --scope project   # brand kit
   ```

3. Claude Code picks a skill when a task calls for it. To run one yourself,
   type `/bitanon-dart:<name>`, or `/bitanon-brand:<name>` for the brand kit.

With `autoUpdate` on, Claude Code refreshes the marketplace at startup. To
update by hand:

```sh
claude plugin marketplace update bitanon
claude plugin update bitanon-dart@bitanon
claude plugin update bitanon-brand@bitanon   # brand kit
```

Run `/reload-plugins` in an open session after installing or updating. To
try unpublished changes, start Claude Code from the project root with
`claude --plugin-dir ../agent-skills/plugins/dart`, or
`../agent-skills/plugins/brand` for the brand kit, and reload after each
edit. See [Claude Code plugin installation](https://code.claude.com/docs/en/plugins/install).

A project set up before 0.7.0 enables the library plugin by its old name,
`bitanon`. The [0.7.0 changelog](CHANGELOG.md#070) shows how to move it to
`bitanon-dart`.

### OpenAI Codex

Codex finds skills in the project's `.agents/skills/` folder and runs one by
name, such as `$preflight`
([skill discovery](https://learn.chatgpt.com/docs/build-skills#where-codex-loads-local-skills)).
Link the skills the project uses from the sibling checkout. From the project
root on macOS or Linux:

```sh
mkdir -p .agents/skills
for skill in preflight bug-fix testing; do
  ln -s "../../../agent-skills/plugins/dart/skills/$skill" ".agents/skills/$skill"
done
```

On Windows, make directory junctions in PowerShell:

```powershell
New-Item -ItemType Directory -Path .agents/skills -Force | Out-Null
foreach ($skill in 'preflight', 'bug-fix', 'testing') {
  $target = (Resolve-Path "../agent-skills/plugins/dart/skills/$skill").Path
  New-Item -ItemType Junction -Path ".agents/skills/$skill" -Target $target | Out-Null
}
```

List the skills the project uses; link `brand-assets` from
`plugins/brand/skills/`.

## Contributing

[AGENTS.md](AGENTS.md) holds the rules every skill follows; read it first.

1. Edit `plugins/<folder>/skills/<name>/SKILL.md`. The frontmatter holds
   only `name` and `description`, each a one-line, double-quoted string.
   Keep the instructions in plain Markdown and true for every repository;
   a repository's specifics go in its notes.
2. Add an entry under `# _next_` in `CHANGELOG.md`.
3. Run the checks:

   ```sh
   python scripts/check.py
   ```

   It checks the layout, each skill's frontmatter and text, the manifests
   and the marketplace, the skill tables in this README, and the CHANGELOG.
   With Claude Code installed, also validate the marketplace and each
   plugin:

   ```sh
   claude plugin validate . --strict
   claude plugin validate plugins/dart --strict
   claude plugin validate plugins/brand --strict
   ```

A new skill needs a row in its plugin's table above. List it in the
`AGENTS.md` of each project that uses it, and replace any local copy there
with a link to the shared file.

A new plugin needs a folder `plugins/<folder>/` holding
`.claude-plugin/plugin.json`, which names it `bitanon-<folder>`, and
`skills/`. Add it to `.claude-plugin/marketplace.json` and give it a table
above.

### Release

Rename `# _next_` in `CHANGELOG.md` to the new version and set the same
`version` in every `plugins/<folder>/.claude-plugin/plugin.json`, in one
commit. After checks pass on `main`, GitHub Actions tags that commit as
`vX.Y.Z`. Claude Code keeps its cached copy of a plugin until the version
changes.

## License

[BSD 3-Clause](LICENSE).
