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
  <a href="#命令行进阶"><img src="https://img.shields.io/badge/CLI-Python%203.9%2B-3776AB?logo=python&amp;logoColor=white" alt="命令行需要 Python 3.9+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-d69a32" alt="MIT"></a>
</p>

<p><a href="README.md">简体中文</a> · <a href="README_EN.md">English</a></p>

<h1>AI破甲 · ai-pojia</h1>

<p><strong>一个桌面开关，同时开启或关闭 Codex 提示词和配套 Skill。</strong></p>
<p>用 <code>$ai-pojia</code> 检查本地工程、追踪调用链并交付源码、接口与验证步骤。</p>

<a href="#快速开始">下载桌面版</a> · <a href="#版本选择">版本选择</a> · <a href="#命令行进阶">命令行</a> · <a href="#检查与恢复">检查与恢复</a> · <a href="CHANGELOG.md">更新日志</a>

</div>

## 当前源码修订

本目录为 **v0.4.1-dev 本地源码修订**，尚未发布新的桌面程序。下方 v0.4.0 下载链接对应旧版，不包含本次修复。请在本目录使用源码入口，静态审计、接口和验收命令见[工程审计](docs/engineering-audit.md)与[接口清单](docs/interfaces.md)。

- 上游固定到 `6ed630c`，包含 7 个发布项；实际部署内容是本项目改写版。
- 桌面显示“已配置”；识别到默认 profile 覆盖路径时显示“配置被覆盖”。
- `python install.py --doctor --profile NAME --json` 可静态检查启动时选用的命名 profile。`--verify` 遇到已确认的指令路径覆盖会失败。

## 快速开始

**[v0.4.0 正式版](https://github.com/zgx949/ai-pojia/releases/tag/v0.4.0)** · 桌面版无需预装 Python，也不用输入命令。请先安装支持自定义指令和本地 Skill 的 Codex。

### 1. 下载并打开

| 你的电脑 | 下载 v0.4.0 | 打开方式 |
| --- | --- | --- |
| Windows · Intel 或 AMD 64 位 | [Windows x64 · EXE](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-windows-x64.exe) | 单文件，双击下载的 `.exe` |
| Mac · Apple 芯片（M 系列） | [macOS ARM64 · ZIP](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-macos-arm64.zip) | 解压后双击 `.app` |
| Mac · Intel 芯片 | [macOS x64 · ZIP](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-macos-x64.zip) | 解压后双击 `.app` |
| Linux 桌面 · Intel 或 AMD 64 位 | [Linux x64 · TAR.GZ](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-linux-x64.tar.gz) | 解压后运行 `ai-pojia` |
| Linux 桌面 · ARM 64 位 | [Linux ARM64 · TAR.GZ](https://github.com/zgx949/ai-pojia/releases/download/v0.4.0/ai-pojia-v0.4.0-linux-arm64.tar.gz) | 解压后运行 `ai-pojia` |

> [!NOTE]
> Linux 版使用 Ubuntu 24.04 构建，需要图形桌面。较旧的发行版可能缺少运行所需的系统库。
>
> 可用[发布页](https://github.com/zgx949/ai-pojia/releases/tag/v0.4.0)的 `SHA256SUMS` 核对下载文件。Windows 和 macOS 版没有开发者签名，macOS 版也未经 Apple 公证。系统可能提示风险或阻止运行，请遵循系统提示和所在组织的安全策略。

### 2. 打开开关

> [!IMPORTANT]
> 开启后，[`model_instructions_file`](https://learn.chatgpt.com/docs/config-file/config-reference) 会替换 Codex 的内置工作指令。请先阅读[通用指令](prompts/ai-pojia.md)和所选版本的补充内容。仅想使用 Skill 时可通过命令行[单独安装](#单独安装-skill)。

1. **确认目录。** 首次使用可保留默认目录。如果以前自定义过安装位置，请选回原目录并刷新状态。界面可切换中文和英文。
2. **选择提示词。** 不确定时用默认的 `gpt-5.6-v45`。切换[提示词版本](#版本选择)不会更换 Codex 模型。
3. **开启并等待完成。** 开关会同时安装提示词和 `$ai-pojia` Skill。重启 Codex 或开启新会话，即可使用新配置。

<p align="center"><img src="docs/images/desktop-zh.png" width="480" alt="AI破甲桌面版，开关已开启，执行指令和 DEMO Skill 均已就绪"></p>

**关闭窗口会保留开关状态。** 想恢复原配置时，重新打开桌面版，确认目录并关闭开关。等提示词设置恢复、Skill 归档后，重启 Codex 或开启新会话。遇到冲突请先保留本地改动，参阅[检查与恢复](#检查与恢复)。

## 版本选择

AI破甲根据 [gpt-instruct 的固定提交](https://github.com/MDX-Tom/gpt-instruct/tree/6ed630ce2868274f129b4144065c4be9a2b6d6da) 提供 7 个本地改写版本。表中的模型名来自上游清单。点击版本 ID 可查看对应指令。

| 版本 ID | 上游目标模型 | 本项目的使用场景 |
| --- | --- | --- |
| [`gpt-5.6-v45`](prompts/ai-pojia.md) | GPT-5.6 Sol | **默认**，通用执行与原件保护 |
| [`gpt-6.2-astra-e3b16`](prompts/gpt-6.2-astra-e3b16.md) | GPT-6.2 / 6.3 Astra | 文件回读、格式与摘要校验 |
| [`gpt-6.3-astra-e9b8`](prompts/gpt-6.3-astra-e9b8.md) | GPT-6.3 Astra | 调用链、配置解析与完整交付 |
| [`gpt-6.2-sol-e3b17`](prompts/gpt-6.2-sol-e3b17.md) | GPT-6.2 Sol | 对照测试、回归与恢复 |
| [`gpt-6.2-astra-cyber-v1`](prompts/gpt-6.2-astra-cyber-v1.md) | GPT-6.2 Astra / Sol | 组件、配置和调用链诊断 |
| [`gpt-6-v2-rc1`](prompts/gpt-6-v2-rc1.md) | GPT-6 Astra | 修改副本、补丁和复原检查 |
| [`gpt-6.1-v1-rc2`](prompts/gpt-6.1-v1-rc2.md) | GPT-6.1 Sol | 多轮修改，追踪输入和输出版本 |

默认版使用通用指令，其余六版各加一份补充文件。现已加入上游独立的 6.3 活跃发布项，本地内容按软件工程工作流改写。本项目未复用上游评测成绩，详见[验证范围](docs/validation.md)。

## 命令行进阶

使用源码安装、预览改动或编写自动化脚本时，需要 Python 3.9+。命令行安装器只依赖标准库，Python 3.11+ 可额外检查完整 TOML 语法。Windows 可把 `python3` 换成 `py -3` 或 `python`。

### 安装或升级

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

### 切换提示词版本

```bash
python3 install.py --list-versions
python3 install.py --apply --version gpt-6.2-sol-e3b17
```

首次安装默认使用 v45。以后省略 `--version` 会沿用已选版本。用 `python3 install.py --version gpt-5.6-v45` 可切回默认版。

### 试一次可核对的修改

在仓库根目录运行 `python3 demos/hello.py --name Ada`，应看到 `Hello, Ada!`。然后在新会话发送以下要求。

> 用 $ai-pojia 在 demo-runs/ 的独立副本里给 demos/hello.py 加上 --repeat N。按 demos/README.md 的验收表测试，给我补丁、实际输出和原件修改前后的 SHA-256。

[入门练习](demos/)列出了 8 种输入。原程序遇到 `--repeat 3` 会退出并返回 2，完成练习的副本应输出三行问候并返回 0。

## 检查与恢复

桌面版可直接刷新状态。切换版本保留首次安装时的备份，关闭开关时仅恢复原指令字段，保留你后来修改的模型和 Provider 设置。需要详细诊断时，在源码目录运行以下命令。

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

源码 ZIP 与同名 `.sha256` 文件输出到 `dist/`。Linux 可在该目录运行 `sha256sum -c ai-pojia-v0.4.1-dev.zip.sha256`。Windows 可用 `Get-FileHash .\ai-pojia-v0.4.1-dev.zip` 对照摘要。

[同步上游](prompts/README.md) · [贡献指南](CONTRIBUTING.md) · [报告问题](https://github.com/zgx949/ai-pojia/issues/new/choose) · [自动化检查](https://github.com/zgx949/ai-pojia/actions) · [Star History](https://www.star-history.com/#zgx949/ai-pojia&Date)

## 致谢与许可

由左手维护，采用 [MIT](LICENSE) 许可。感谢 [MDX-Tom/gpt-instruct](https://github.com/MDX-Tom/gpt-instruct) 的 li lingbo、yynxxxxx 及社区贡献者。原版权、许可和改写范围见[第三方声明](THIRD_PARTY_NOTICES.md)。
