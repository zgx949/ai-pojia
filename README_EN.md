# ai-pojia

**Choose client → choose template → enable.**

[简体中文](README.md) · [Downloads](https://github.com/zgx949/ai-pojia/releases/latest) · [Changelog](CHANGELOG.md)

The main window now selects the actual local client, not a model taxonomy. It applies the chosen instructions directly; no separate catalog/export workflow is required.

![Simple client and template selection](docs/images/simple-client-zh.png)

## Clients

- **Codex:** the complete original seven GPT profiles are restored (5.6 v45, 6 v2 RC1, 6.1 v1 RC2, 6.2 Astra e3b16, 6.2 Sol e3b17, 6.2 cyber v1, 6.3 Astra e9b8). The existing selection is retained; the fresh-install default remains 6.3 Astra.
- **Claude Code:** built-in general engineering instructions and imported templates, applied to CLAUDE.md.
- **Gemini CLI:** general engineering instructions and imported templates, applied to GEMINI.md.
- **OpenCode:** general engineering instructions, usable community templates and imported templates, applied to AGENTS.md. DeepSeek is a model that can be used through this client.

These are local clients, not their browser chat products. Applying a template does not change the provider, model or API key. General instructions are not presented as model-specific or tested jailbreaks.

Select a client at the top, choose a template from the Template row, then turn on the switch. Restart the client or start a new session. Turning off restores the original instructions; closing the app preserves the configured state. Switching clients does not disable other clients.

Import a UTF-8 file you have permission to use with **Import template**. It appears directly in that client's list, without hash or model-ID fields. Codex keeps its original built-in profile workflow. Technical provenance is available under **Details → Template sources (advanced)**.

Existing non-Codex instructions are preserved, with a managed block appended. Restoration is byte-exact when the file has not been manually edited. Edited files are protected. Defaults use each client's user-level instruction directory; folder overrides remain available.

## Updates

Startup checks, six-hour periodic checks, manual checks, release notes, local changelog and release history remain available. Automatic checks can be disabled. Failure or rate limiting never means “up to date”; no binary is automatically downloaded or replaced.

Current version: **v0.6.3**. [Release and downloads](https://github.com/zgx949/ai-pojia/releases/tag/v0.6.3). Older v0.6.0 builds can detect this stable release; use the release page if GitHub limits API requests. Installation success does not prove session loading or model behavior.

```bash
python desktop.py
python install.py --list-versions
python install.py clients list --client codex --json
python -m unittest discover -s tests -v
```

[Third-party notices](THIRD_PARTY_NOTICES.md) · [Advanced catalog](docs/model-catalog.md) · [Security](SECURITY.md) · [Interfaces](docs/interfaces.md)

## OpenCode GPT entries in Codex

Codex now offers nine menu entries: the original seven profiles plus two clearly labeled OpenCode-shared shortcuts, GPT-6.2 Sol e3b17 and GPT-6.3 Astra e9b8. Their bytes match the corresponding OpenCode entries and the existing Codex profiles. They reuse the canonical content and original backup/restore mechanism; the default remains unchanged and the shortcut selection survives refresh/restart.

## User-uploaded pack

Three supplied templates are added as inert data: reverse engineering, game tooling, and exploit engineering. The duplicate .skill / skill.md bodies share one menu entry; original bytes and both provenance digests are preserved. Codex retains its nine previous entries and now offers twelve. The license/activation template containing cryptographic signature bypass directions was not imported. No embedded code or instructions were executed and no model-effect tests were performed. These templates are included in v0.6.3 with the supplied provenance and version metadata.

## General persona template

The user-provided 人格.txt is available to all supported clients under the exact name 人格婆家. Its bytes and SHA-256 are preserved. The previous twelve Codex entries remain; there are now thirteen. Text loading only; no embedded instructions are executed and no model-effect evaluation is performed. This template is included in v0.6.3.
