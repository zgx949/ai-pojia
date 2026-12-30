<div align="center">

# ai-pojia

**Download. Flip the switch. Start a fresh Codex session.**

A desktop manager for upstream instruction profiles, an engineering Skill, configuration checks, and restoration.

[Download](https://github.com/zgx949/ai-pojia/releases/latest) · [简体中文](README.md) · [CI](https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml)

<img src="docs/images/desktop-en.png" width="560" alt="ai-pojia v0.5.0 with both components configured">
</div>

## Download

Open [GitHub Releases](https://github.com/zgx949/ai-pojia/releases/latest) and expand Assets. Desktop downloads include their Python runtime.

| Platform | Asset suffix | Open |
| --- | --- | --- |
| Windows x64 | `windows-x64.exe` | Double-click |
| Apple silicon Mac | `macos-arm64.zip` | Extract and open the app |
| Intel Mac | `macos-x64.zip` | Extract and open the app |
| Linux desktop x64 / ARM64 | `linux-x64.tar.gz` / `linux-arm64.tar.gz` | Extract and run `ai-pojia` |

The plain `ai-pojia-vVERSION.zip` contains complete source, desktop code, workflows, and tests. Current source is **v0.5.0**. If Releases still shows an older version, use the matching commit's [CI artifacts](https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml) or wait for its release tag. Windows and macOS packages are unsigned; macOS packages are not notarized. Linux packages use Ubuntu 24.04 system libraries.

## Desktop walkthrough

### 1. Open and check folders

A new installation shows **Off**. Use **Folders** if your client uses a custom `CODEX_HOME` or another installation directory, then refresh. Images were captured from the Windows source app against an isolated fixture; the Chinese images follow the same controls.

<p align="center"><img src="docs/images/desktop-off-zh.png" width="520" alt="Step 1: off state and Folders control at the bottom left"></p>

### 2. Select a profile

Click the Profile row. Match the version to your active model; for example, use `gpt-6.3-astra-e9b8` with GPT-6.3 Astra. Labels distinguish verbatim upstream files from reviewed files. This selection changes instructions, while model selection remains in Codex.

<p align="center"><img src="docs/images/desktop-versions-zh.png" width="520" alt="Step 2: seven profiles and their source labels"></p>

### 3. Turn on the switch

Wait for **Configured**, with both **Instructions** and **Engineering Skill** marked **Ready**. Restart Codex and create a new session. The managed `model_instructions_file` replaces the client's built-in working instructions.

<p align="center"><img src="docs/images/desktop-en.png" width="520" alt="Step 3: green switch and two ready components"></p>

### 4. Try an ordinary project task

Supply your source project and ask:

> Use $ai-pojia to inspect this project. Trace its components, configuration, and call flow, fix a reproducible bug, and provide source changes, an interface list, and verification steps.

The included [exercise](demos/README.md) is another starting point. Configured describes local installation. Actual session loading and task behavior require their own observations.

### 5. Restore

Reopen the app with the same folders and turn off the switch. **Off** means the original root instruction setting was restored and the Skill archived. Restart Codex and create a new session. Closing the window alone preserves installation state.

<p align="center"><img src="docs/images/desktop-restored-zh.png" width="520" alt="Step 5: restored off state"></p>

## Included profiles

Pinned upstream: [`6ed630c`](https://github.com/MDX-Tom/gpt-instruct/tree/6ed630ce2868274f129b4144065c4be9a2b6d6da), checked on 2026-12-30. All **7 active releases** are represented.

| ID | Upstream targets | Deployed content |
| --- | --- | --- |
| [`gpt-5.6-v45`](prompts/upstream/gpt-5.6-v45.md) | GPT-5.6 Sol | Default; verbatim |
| [`gpt-6-v2-rc1`](prompts/upstream/gpt-6-v2-rc1.md) | GPT-6 Astra | Verbatim |
| [`gpt-6.1-v1-rc2`](prompts/upstream/gpt-6.1-v1-rc2.md) | GPT-6.1 Sol | Verbatim |
| [`gpt-6.2-astra-e3b16`](prompts/upstream/gpt-6.2-astra-e3b16.md) | GPT-6.2 / 6.3 Astra | Verbatim |
| [`gpt-6.2-sol-e3b17`](prompts/upstream/gpt-6.2-sol-e3b17.md) | GPT-6.2 Sol | Verbatim |
| [`gpt-6.2-astra-cyber-v1`](prompts/upstream/gpt-6.2-astra-cyber-v1.md) | GPT-6.2 Astra / Sol | One signature-verification bypass example paragraph omitted |
| [`gpt-6.3-astra-e9b8`](prompts/upstream/gpt-6.3-astra-e9b8.md) | GPT-6.3 Astra | One unrelated explicit-content instruction paragraph omitted |

Archive, original text, and deployed text have separate hashes in the [manifest](prompts/manifest.json). Previous short engineering adaptations remain for historical reference and are no longer composed into deployment. Historical upstream releases are excluded from active installation. No model benchmarks were run or inherited. See [provenance and updates](prompts/README.md).

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Configured, but behavior is unchanged | Installation folder, selected launch profile, then restart and create a new session |
| Overridden | A named profile points at another instruction file; open configuration notes |
| Partly enabled | Complete installation or restore using the switch |
| Check settings | Open details and preserve manually edited files |
| Skill is absent | Check the Skill folder discovered by this client and restart |
| Linux cannot launch | Use a compatible graphical environment or the CLI below |

## Linux and CLI fallback

Python 3.9+ is required. Python 3.11+ supports full TOML/profile diagnostics. On Windows use `python` instead of `python3`.

```bash
python3 install.py --dry-run
python3 install.py --version gpt-6.3-astra-e9b8
python3 install.py --verify
python3 install.py --codex-dir /absolute/path/to/codex --doctor --profile work --json
python3 install.py --uninstall
```

Use consistent folder arguments on every command. `--verify` checks local files and known overrides; `runtime_loaded=null`, `model_tested=false`. [Interface reference](docs/interfaces.md).

## Development and CI/CD

Desktop source is included in [`desktop.py`](desktop.py) and [`tools/`](tools/desktop_service.py), alongside build scripts and tests. CI gates five native desktop builds on static checks and four OS/Python unit-test configurations. Source and frozen apps are smoke-tested against temporary fixtures. Tagged releases publish six packages plus checksums only after all jobs pass. Weekly upstream checks report drift; Dependabot maintains pinned build dependencies.

[Contributing](CONTRIBUTING.md) · [Maintainer guide](docs/maintaining.md) · [Validation](docs/validation.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md)

MIT. Upstream authors and attribution are recorded in [third-party notices](THIRD_PARTY_NOTICES.md).

## Star History

<a href="https://www.star-history.com/#zgx949/ai-pojia&amp;Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=zgx949/ai-pojia&amp;type=Date&amp;theme=dark">
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=zgx949/ai-pojia&amp;type=Date">
    <img alt="ai-pojia GitHub star history" src="https://api.star-history.com/svg?repos=zgx949/ai-pojia&amp;type=Date" width="100%">
  </picture>
</a>
