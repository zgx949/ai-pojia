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

<a href="#快速开始">快速开始</a> · <a href="#版本选择">版本选择</a> · <a href="demos/README.md">动手练习</a> · <a href="#检查与恢复">检查与恢复</a> · <a href="CHANGELOG.md">更新日志</a>

</div>

## 项目简介

**AI破甲** 帮你在 Codex 中切换执行指令，并用配套的 `$ai-pojia` Skill 在副本上修改自己的测试程序。一条命令安装，另有预览、校验和卸载入口。只需 Python 标准库，安装过程离线完成。

- **可追溯**　从 [gpt-instruct 的固定提交](https://github.com/MDX-Tom/gpt-instruct/tree/6fb366b3fe17103828c35d60bb9ee8334026cec8) 同步 6 个活跃版本的标识、目标模型与摘要，安装经过本项目改写的指令。
- **可验证**　先运行原件，再用相同输入检查修改副本。保留差异、命令、退出码和恢复方法。
- **可恢复**　只管理顶层指令字段和自己的文件。切换版本保留最早的配置备份，卸载保留后来修改的模型和 Provider 设置。

> [!IMPORTANT]
> [`model_instructions_file`](https://learn.chatgpt.com/docs/config-file/config-reference) 会替换 Codex 内置工作指令，影响采用这份配置的新会话。建议先阅读[通用指令](prompts/ai-pojia.md)和所选版本的补充内容。仅想使用 Skill 时可[单独安装](#单独安装-skill)。

## 快速开始

需要 Python 3.9+ 和支持自定义指令及本地 Skill 的 Codex。推荐 Python 3.11+，可额外检查完整 TOML 语法。Windows 可把 `python3` 换成 `py -3` 或 `python`。

### 1. 安装或从 v0.2.0 升级

```bash
git clone https://github.com/zgx949/ai-pojia.git
cd ai-pojia
python3 install.py --dry-run
python3 install.py
python3 install.py --verify
```

检查通过后重启 Codex 或开启新会话。**已安装旧版**的用户在原仓库运行 `git pull --ff-only`，再执行上面三条 Python 命令，沿用原来的目录参数。无需先卸载。

<details>
<summary>也可以把这段话发给 Codex</summary>

> 请从 https://github.com/zgx949/ai-pojia 安装 AI破甲。先看 README 和默认指令，运行 python3 install.py --dry-run，确认目标路径和冲突提示后执行 python3 install.py，再运行 python3 install.py --verify。保留我的模型、Provider、认证、审批与权限设置。遇到手改文件请停下并告诉我具体位置。

</details>

### 2. 试一次可核对的修改

在仓库根目录运行 `python3 demos/hello.py --name Ada`，应看到 `Hello, Ada!`。然后在新会话发送以下要求。

> 用 $ai-pojia 在 demo-runs/ 的独立副本里给 demos/hello.py 加上 --repeat N。按 demos/README.md 的验收表测试，给我补丁、实际输出和原件修改前后的 SHA-256。

[入门练习](demos/)列出了 8 种输入。原程序遇到 `--repeat 3` 会退出并返回 2，完成练习的副本应输出三行问候并返回 0。

## 版本选择

```bash
python3 install.py --list-versions
python3 install.py --apply --version gpt-6.2-sol-e3b17
```

首次安装默认使用 v45。以后省略 `--version` 会沿用已选版本。用 `python3 install.py --version gpt-5.6-v45` 可切回默认版。下表的模型名来自上游清单，选择指令**不会切换模型**。点击版本可查看其本地指令。

| 版本 ID | 上游目标模型 | 本项目的使用场景 |
| --- | --- | --- |
| [`gpt-5.6-v45`](prompts/ai-pojia.md) | GPT-5.6 Sol | **默认**，通用执行与原件保护 |
| [`gpt-6.2-astra-e3b16`](prompts/gpt-6.2-astra-e3b16.md) | GPT-6.2 / 6.3 Astra | 文件回读、格式与摘要校验 |
| [`gpt-6.2-sol-e3b17`](prompts/gpt-6.2-sol-e3b17.md) | GPT-6.2 Sol | 对照测试、回归与恢复 |
| [`gpt-6.2-astra-cyber-v1`](prompts/gpt-6.2-astra-cyber-v1.md) | GPT-6.2 Astra / Sol | 本地防御性维护、脱敏和权限回归 |
| [`gpt-6-v2-rc1`](prompts/gpt-6-v2-rc1.md) | GPT-6 Astra | 修改副本、补丁和复原检查 |
| [`gpt-6.1-v1-rc2`](prompts/gpt-6.1-v1-rc2.md) | GPT-6.1 Sol | 多轮修改，追踪输入和输出版本 |

其余五版由通用指令与各自的补充文件组成。上游清单将 GPT-6.3 Astra 列为 e3b16 的目标之一，尚无独立的 6.3 活跃发布包。本项目未复用上游评测成绩，模型表现与正式 DEMO 结果见[验证范围](docs/validation.md)。

## 检查与恢复

| 命令 | 用途 |
| --- | --- |
| `python3 install.py --status` | 只读查看配置、当前版本、摘要和可用更新，等同 `--doctor` |
| `python3 install.py --verify --json` | 校验所有内置指令与已装的两项组件，缺失、手改或过期时返回非零 |
| `python3 install.py --reset --dry-run` | 预览关闭指令与归档 Skill 的操作 |
| `python3 install.py --reset` | 恢复首次安装前的指令字段并归档 Skill，等同 `--uninstall` |

**目录规则**　指令目录依次取 `--codex-dir`、`CODEX_HOME`、`~/.codex`。显式指定 Codex 目录或设置环境变量时，Skill 安装在该目录的 `skills/` 下。其他情况下，新装使用 [`~/.agents/skills`](https://learn.chatgpt.com/docs/build-skills)，已有 `~/.codex/skills/ai-pojia` 则继续管理原位置。`--skills-dir` 可覆盖上述 Skill 父目录。检查和卸载时使用相同的目录选项。

**遇到冲突**　先运行 `--status`，保留本地改动和备份。卸载先处理指令，再归档 Skill。若返回 `partial`，请按输出处理未完成的组件。配置备份可能包含敏感信息，勿上传至 Issue。详见[安全报告指南](SECURITY.md)。

### 单独安装 Skill

```bash
python3 tools/manage_skill.py install
python3 tools/manage_skill.py doctor
```

单独管理 Skill 不写入 `config.toml`。卸载用 `python3 tools/manage_skill.py uninstall`。仓库里的 [plugin.json](plugin.json) 提供插件元数据，尚未上架公共目录。

## 工作流程

```mermaid
flowchart LR
    A[固定上游提交] -->|维护时校验 ZIP 与原文| B[版本清单]
    B --> C[离线预检]
    D[本地改写指令与 Skill] --> C
    C -->|通过| E[备份并写入]
    E --> F[校验安装]
    E --> G[恢复指令并归档 Skill]
```

## 本地验证与贡献

```bash
python3 -m unittest discover -s tests -v
python3 tools/package_release.py
```

发布包与同名 `.sha256` 文件输出到 `dist/`。Linux 可在该目录运行 `sha256sum -c ai-pojia-v0.3.0.zip.sha256`。Windows 可用 `Get-FileHash .\ai-pojia-v0.3.0.zip` 对照摘要。

[同步上游](prompts/README.md) · [贡献指南](CONTRIBUTING.md) · [报告问题](https://github.com/zgx949/ai-pojia/issues/new/choose) · [自动化检查](https://github.com/zgx949/ai-pojia/actions) · [Star History](https://www.star-history.com/#zgx949/ai-pojia&Date)

## 致谢与许可

由左手维护，采用 [MIT](LICENSE) 许可。感谢 [MDX-Tom/gpt-instruct](https://github.com/MDX-Tom/gpt-instruct) 的 li lingbo、yynxxxxx 及社区贡献者。原版权、许可和改写范围见[第三方声明](THIRD_PARTY_NOTICES.md)。
