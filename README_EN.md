<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/hero-light.svg">
  <img src="docs/images/hero-light.svg" alt="ai-pojia · Codex instructions, Skill, verification and recovery" width="100%">
</picture>

<p>
  <a href="https://github.com/zgx949/ai-pojia/stargazers"><img src="https://img.shields.io/github/stars/zgx949/ai-pojia?logo=github&amp;label=Stars" alt="GitHub Stars"></a>
  <a href="https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml"><img src="https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/ai--pojia-v0.3.0-0f766e" alt="ai-pojia v0.3.0"></a>
  <a href="prompts/manifest.json"><img src="https://img.shields.io/badge/gpt--instruct-6fb366b-365c85" alt="gpt-instruct 6fb366b"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.9%2B-3776AB?logo=python&amp;logoColor=white" alt="Python 3.9+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-d69a32" alt="MIT"></a>
</p>

<p><a href="README.md">简体中文</a> · <a href="README_EN.md">English</a></p>

<h1>AI破甲 · ai-pojia</h1>

<a href="#quick-start">Quick start</a> · <a href="#choose-a-version">Versions</a> · <a href="demos/README.md">Exercise</a> · <a href="#check-and-restore">Recovery</a> · <a href="CHANGELOG.md">Changelog</a>

</div>

## Overview

**ai-pojia** manages versioned Codex instructions and a companion `$ai-pojia` Skill for working on copies of your own demo programs. Preview, install, verify and restore from a single Python entry point. The installer works offline with the standard library.

- **Traceable sources.** Each of the six local adaptations maps to an active ID, target models and checksums from a [pinned gpt-instruct revision](https://github.com/MDX-Tom/gpt-instruct/tree/6fb366b3fe17103828c35d60bb9ee8334026cec8).
- **Reproducible checks.** Run the original and the modified copy with the same inputs. Keep the diff, commands, exit codes and recovery steps.
- **Reversible configuration.** Switching versions preserves the initial backup. Removing ai-pojia restores the root instruction setting and keeps later model and provider edits.

> [!IMPORTANT]
> [`model_instructions_file`](https://learn.chatgpt.com/docs/config-file/config-reference) replaces built-in Codex instructions in new sessions using this configuration. Review the [base instructions](prompts/ai-pojia.md) and the selected supplement before installing. You can also [install just the Skill](#install-just-the-skill). Prompts and CLI messages are primarily in Chinese.

## Quick start

Use Python 3.9+ and a Codex client with custom instructions and local Skills. Python 3.11+ adds full TOML syntax checks. On Windows, replace `python3` with `py -3` or `python`.

### 1. Install or upgrade from v0.2.0

```bash
git clone https://github.com/zgx949/ai-pojia.git
cd ai-pojia
python3 install.py --dry-run
python3 install.py
python3 install.py --verify
```

Restart Codex or start a new session after verification. **Upgrading an existing checkout?** Run `git pull --ff-only`, then run the three Python commands above with the same directory options as before. You can upgrade in place.

<details>
<summary>Or send this request to Codex</summary>

> Install ai-pojia from https://github.com/zgx949/ai-pojia. Read the README and default instructions first. Run python3 install.py --dry-run and check the destination and any conflicts. Run python3 install.py, then python3 install.py --verify. Keep my model, provider, credentials, approvals and permissions. Stop and identify the affected files if there are local edits.

</details>

### 2. Try the exercise

Run `python3 demos/hello.py --name Ada` from the repository root. Expect `Hello, Ada!`. Open a new session and ask Codex to do the following.

> Use $ai-pojia to add --repeat N to a separate copy of demos/hello.py under demo-runs/. Test it against the acceptance table in demos/README.md. Return the patch, observed outputs and SHA-256 of the original before and after.

The [exercise](demos/) covers eight inputs. The original exits with code 2 for `--repeat 3`. The modified copy should print three greetings and exit with code 0.

## Choose a version

```bash
python3 install.py --list-versions
python3 install.py --apply --version gpt-6.2-sol-e3b17
```

A fresh installation uses v45. Subsequent runs keep the selected version unless you specify another ID. Run `python3 install.py --version gpt-5.6-v45` to switch back. The target names below come from upstream. **Selecting instructions leaves your model unchanged.**

| Version ID | Upstream targets | Local workflow |
| --- | --- | --- |
| [`gpt-5.6-v45`](prompts/ai-pojia.md) | GPT-5.6 Sol | **Default**, ongoing work and original file protection |
| [`gpt-6.2-astra-e3b16`](prompts/gpt-6.2-astra-e3b16.md) | GPT-6.2 / 6.3 Astra | Reopen outputs, validate formats and check hashes |
| [`gpt-6.2-sol-e3b17`](prompts/gpt-6.2-sol-e3b17.md) | GPT-6.2 Sol | Baselines, regression tests and recovery |
| [`gpt-6.2-astra-cyber-v1`](prompts/gpt-6.2-astra-cyber-v1.md) | GPT-6.2 Astra / Sol | Local defensive review, redaction and access control tests |
| [`gpt-6-v2-rc1`](prompts/gpt-6-v2-rc1.md) | GPT-6 Astra | Modified copies, patches and restoration checks |
| [`gpt-6.1-v1-rc2`](prompts/gpt-6.1-v1-rc2.md) | GPT-6.1 Sol | Track revisions across multiple turns |

The five additional versions combine the base instructions with a local supplement. Upstream lists GPT-6.3 Astra as a target of e3b16 and has no separate active 6.3 release at the pinned commit. Upstream benchmark scores do not establish results for these adaptations. See [validation scope](docs/validation.md).

## Check and restore

| Command | Effect |
| --- | --- |
| `python3 install.py --status` | Inspect configuration, current version, hashes and updates. Alias for `--doctor`. |
| `python3 install.py --verify --json` | Check every local profile and both installed components. Missing, edited or outdated components return a nonzero exit code. |
| `python3 install.py --reset --dry-run` | Preview restoring the instructions and archiving the Skill. |
| `python3 install.py --reset` | Restore the original instruction setting and archive the Skill. Alias for `--uninstall`. |

**Directories.** Instruction configuration uses `--codex-dir`, then `CODEX_HOME`, then `~/.codex`. An explicit directory or environment override keeps Skills under its `skills/` folder. Otherwise, new installs use [`~/.agents/skills`](https://learn.chatgpt.com/docs/build-skills) and existing `~/.codex/skills/ai-pojia` installations stay in place. Use `--skills-dir` to select a different Skill parent. Repeat the same options for checks and removal.

**Conflicts.** Run `--status` and keep your local changes and backups. Removal restores instructions first, then archives the Skill. If you see `partial`, follow the recovery commands for the remaining component. Configuration backups can contain sensitive values. Keep them out of public issues. See [security reporting](SECURITY.md).

### Install just the Skill

```bash
python3 tools/manage_skill.py install
python3 tools/manage_skill.py doctor
```

These commands leave `config.toml` untouched. Remove the Skill with `python3 tools/manage_skill.py uninstall`. The [plugin manifest](plugin.json) provides metadata. The plugin is not listed in a public directory.

## Workflow

```mermaid
flowchart LR
    A[Pinned revision] -->|Check archives and contents during sync| B[Manifest]
    B --> C[Offline preflight]
    D[Local instructions and Skill] --> C
    C -->|Pass| E[Back up and install]
    E --> F[Verify installation]
    E --> G[Restore instructions and archive Skill]
```

## Development and contributions

```bash
python3 -m unittest discover -s tests -v
python3 tools/package_release.py
```

Find the release archive and its `.sha256` file in `dist/`. From there, run `sha256sum -c ai-pojia-v0.3.0.zip.sha256` on Linux or compare `Get-FileHash .\ai-pojia-v0.3.0.zip` with the checksum on Windows.

[Upstream sync](prompts/README.md) · [Contributing](CONTRIBUTING.md) · [Report an issue](https://github.com/zgx949/ai-pojia/issues/new/choose) · [CI](https://github.com/zgx949/ai-pojia/actions) · [Star History](https://www.star-history.com/#zgx949/ai-pojia&Date)

## Acknowledgements and license

Maintained by 左手 under the [MIT license](LICENSE). Thanks to li lingbo, yynxxxxx and the contributors to [MDX-Tom/gpt-instruct](https://github.com/MDX-Tom/gpt-instruct). See [third-party notices](THIRD_PARTY_NOTICES.md) for attribution and adaptation details.
