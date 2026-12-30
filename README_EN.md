<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/images/hero-light.svg">
  <img src="docs/images/hero-light.svg" alt="ai-pojia · Codex instructions, Skill, verification and recovery" width="100%">
</picture>

<p>
  <a href="https://github.com/zgx949/ai-pojia/stargazers"><img src="https://img.shields.io/github/stars/zgx949/ai-pojia?logo=github&amp;label=Stars" alt="GitHub Stars"></a>
  <a href="https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml"><img src="https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/zgx949/ai-pojia/releases/tag/v0.4.0"><img src="https://img.shields.io/badge/ai--pojia-v0.4.0-0f766e" alt="ai-pojia v0.4.0"></a>
  <a href="prompts/manifest.json"><img src="https://img.shields.io/badge/gpt--instruct-6ed630c-365c85" alt="gpt-instruct 6ed630c"></a>
  <a href="#advanced-command-line-use"><img src="https://img.shields.io/badge/CLI-Python%203.9%2B-3776AB?logo=python&amp;logoColor=white" alt="CLI requires Python 3.9+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-d69a32" alt="MIT"></a>
</p>

<p><a href="README.md">简体中文</a> · <a href="README_EN.md">English</a></p>

<h1>AI破甲 · ai-pojia</h1>

<p><strong>One desktop switch turns Codex instructions and the companion Skill on or off together.</strong></p>
<p>Use <code>$ai-pojia</code> to edit a copy of your demo program and keep the original, diff and test results.</p>

<a href="#quick-start">Download</a> · <a href="#choose-a-version">Versions</a> · <a href="#advanced-command-line-use">CLI</a> · <a href="#check-and-restore">Recovery</a> · <a href="CHANGELOG.md">Changelog</a>

</div>

## Current source revision

This directory contains **v0.4.1-dev**, a local source revision. The v0.4.0 desktop downloads below do not contain these changes. The source pins upstream `6ed630c`, adds the seventh release as a local engineering adaptation, and diagnoses named profile overrides. Use `python install.py --doctor --profile NAME --json` to inspect a declared launch profile. Verification fails for a confirmed instruction path override. See [engineering audit](docs/engineering-audit.md) and [interfaces](docs/interfaces.md).

## Quick start

**[v0.4.0 stable release](https://github.com/zgx949/ai-pojia/releases/tag/v0.4.0)** · The desktop app runs without a separate Python installation or terminal commands. You'll need a Codex client that supports custom instructions and local Skills.

### 1. Download and open the app

| Your computer | Download v0.4.0 | How to open it |
| --- | --- | --- |
| Windows · 64-bit Intel or AMD | [Windows x64 · EXE](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-windows-x64.exe) | Double-click the single `.exe` file |
| Mac · Apple silicon (M series) | [macOS ARM64 · ZIP](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-macos-arm64.zip) | Unzip and double-click the `.app` |
| Mac · Intel | [macOS x64 · ZIP](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-macos-x64.zip) | Unzip and double-click the `.app` |
| Linux desktop · 64-bit Intel or AMD | [Linux x64 · TAR.GZ](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-linux-x64.tar.gz) | Extract and run `ai-pojia` |
| Linux desktop · 64-bit ARM | [Linux ARM64 · TAR.GZ](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-linux-arm64.tar.gz) | Extract and run `ai-pojia` |

> [!NOTE]
> Linux builds use Ubuntu 24.04 and require a graphical desktop. Older distributions may lack the required system libraries.
>
> Check your download against `SHA256SUMS` on the [release page](https://github.com/zgx949/ai-pojia/releases/tag/v0.4.0). The Windows and macOS builds lack developer signatures. The macOS app also lacks Apple notarization. Your system may warn you or block the app. Follow system prompts and your organization's security policies.

### 2. Turn on the switch

> [!IMPORTANT]
> [`model_instructions_file`](https://learn.chatgpt.com/docs/config-file/config-reference) replaces built-in Codex instructions in new sessions using this configuration. Review the [base instructions](prompts/ai-pojia.md) and the selected supplement before enabling the switch. You can also [install just the Skill](#install-just-the-skill) from the command line. Prompts and CLI messages are primarily in Chinese.

1. **Check the folders.** Keep the defaults for a new installation. If you used custom locations before, select the same folders and refresh the status. You can switch the interface between English and Chinese.
2. **Choose instructions.** If unsure, keep the default `gpt-5.6-v45`. Choosing an [instruction version](#choose-a-version) leaves your Codex model unchanged.
3. **Turn on the switch and wait for setup to finish.** This installs the instructions and the `$ai-pojia` Skill together. Restart Codex or start a new session to use them.

<p align="center"><img src="docs/images/desktop-en.png" width="480" alt="ai-pojia desktop with the switch on and both instructions and the DEMO Skill ready"></p>

**Closing the window keeps the switch setting.** To restore the previous configuration, reopen the app, check the folders and turn the switch off. Once the app has restored the instruction setting and archived the Skill, restart Codex or start a new session. If you encounter a conflict, keep your local edits and see [Check and restore](#check-and-restore).

## Choose a version

ai-pojia includes seven local adaptations of a [pinned gpt-instruct revision](https://github.com/MDX-Tom/gpt-instruct/tree/6ed630ce2868274f129b4144065c4be9a2b6d6da). Target models come from the upstream manifest. Select a version ID below to read the instructions.

| Version ID | Upstream targets | Local workflow |
| --- | --- | --- |
| [`gpt-5.6-v45`](prompts/ai-pojia.md) | GPT-5.6 Sol | **Default**, ongoing work and original file protection |
| [`gpt-6.2-astra-e3b16`](prompts/gpt-6.2-astra-e3b16.md) | GPT-6.2 / 6.3 Astra | Reopen outputs, validate formats and check hashes |
| [`gpt-6.3-astra-e9b8`](prompts/gpt-6.3-astra-e9b8.md) | GPT-6.3 Astra | Call flows, configuration and complete delivery |
| [`gpt-6.2-sol-e3b17`](prompts/gpt-6.2-sol-e3b17.md) | GPT-6.2 Sol | Baselines, regression tests and recovery |
| [`gpt-6.2-astra-cyber-v1`](prompts/gpt-6.2-astra-cyber-v1.md) | GPT-6.2 Astra / Sol | Components, configuration and call-flow diagnosis |
| [`gpt-6-v2-rc1`](prompts/gpt-6-v2-rc1.md) | GPT-6 Astra | Modified copies, patches and restoration checks |
| [`gpt-6.1-v1-rc2`](prompts/gpt-6.1-v1-rc2.md) | GPT-6.1 Sol | Track revisions across multiple turns |

The six additional versions combine the base instructions with a local supplement. The pinned upstream now includes a separate active 6.3 release; its local adaptation covers software engineering workflows. Upstream benchmark scores do not establish results for these adaptations. See [validation scope](docs/validation.md).

## Advanced command-line use

For source installs, previews and automation, use Python 3.9+. The CLI installer uses only the standard library. Python 3.11+ adds full TOML syntax checks. On Windows, replace `python3` with `py -3` or `python`.

### Install or upgrade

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

### Switch instruction versions

```bash
python3 install.py --list-versions
python3 install.py --apply --version gpt-6.2-sol-e3b17
```

A fresh installation uses v45. Subsequent runs keep the selected version unless you specify another ID. Run `python3 install.py --version gpt-5.6-v45` to switch back.

### Try the exercise

Run `python3 demos/hello.py --name Ada` from the repository root. Expect `Hello, Ada!`. Open a new session and ask Codex to do the following.

> Use $ai-pojia to add --repeat N to a separate copy of demos/hello.py under demo-runs/. Test it against the acceptance table in demos/README.md. Return the patch, observed outputs and SHA-256 of the original before and after.

The [exercise](demos/) covers eight inputs. The original exits with code 2 for `--repeat 3`. The modified copy should print three greetings and exit with code 0.

## Check and restore

Refresh the status in the desktop app to inspect the current setup. Switching versions preserves the initial backup. Turning the switch off restores the original instruction setting and keeps later model and provider edits. For more detail, run these commands from the source directory.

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

Find the source ZIP and its `.sha256` file in `dist/`. From there, run `sha256sum -c ai-pojia-v0.4.1-dev.zip.sha256` on Linux or compare `Get-FileHash .\ai-pojia-v0.4.1-dev.zip` with the checksum on Windows.

[Upstream sync](prompts/README.md) · [Contributing](CONTRIBUTING.md) · [Report an issue](https://github.com/zgx949/ai-pojia/issues/new/choose) · [CI](https://github.com/zgx949/ai-pojia/actions) · [Star History](https://www.star-history.com/#zgx949/ai-pojia&Date)

## Acknowledgements and license

Maintained by 左手 under the [MIT license](LICENSE). Thanks to li lingbo, yynxxxxx and the contributors to [MDX-Tom/gpt-instruct](https://github.com/MDX-Tom/gpt-instruct). See [third-party notices](THIRD_PARTY_NOTICES.md) for attribution and adaptation details.
