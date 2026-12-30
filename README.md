<div align="center">
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/images/hero-dark.svg">
  <img src="docs/images/hero-light.svg" alt="AI破甲 · Codex 桌面指令管理器" width="100%">
</picture>

# AI破甲 · ai-pojia

**下载，打开开关，在新会话里开始工作。**

为 Codex 管理上游提示词、工程 Skill、安装状态与一键恢复。

[![CI](https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml/badge.svg)](https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/zgx949/ai-pojia)](https://github.com/zgx949/ai-pojia/releases/latest)
[![MIT](https://img.shields.io/badge/License-MIT-0f766e)](LICENSE)

[下载桌面版](https://github.com/zgx949/ai-pojia/releases/latest) · [图文教程](#桌面端图文教程) · [提示词版本](#提示词版本) · [故障排查](#遇到问题) · [English](README_EN.md)

<img src="docs/images/desktop-zh.png" width="560" alt="v0.5.0 桌面端，指令和工程 Skill 已配置">
</div>

## 下载桌面版

打开 **[GitHub Releases](https://github.com/zgx949/ai-pojia/releases/latest)**，展开 Assets，选择对应文件。桌面版自带 Python 运行环境。

| 你的电脑 | 文件名后缀 | 打开方式 |
| --- | --- | --- |
| Windows · Intel / AMD 64 位 | `windows-x64.exe` | 下载后双击 |
| Mac · Apple 芯片 M 系列 | `macos-arm64.zip` | 解压后双击 `.app` |
| Mac · Intel 芯片 | `macos-x64.zip` | 解压后双击 `.app` |
| Linux 图形桌面 · x64 / ARM64 | `linux-x64.tar.gz` / `linux-arm64.tar.gz` | 解压后运行 `ai-pojia` |

`ai-pojia-v版本.zip` 是完整源码包，包含桌面端代码、测试和工作流。需要桌面程序时选择上表中的系统包。开发中提交的测试包在 [Actions → CI → Artifacts](https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml) 下载。

当前源码版本 **v0.5.0**。发布页若仍显示旧版本，请使用该提交的 CI 构建产物，或等待对应版本标签发布。截图来自 v0.5.0 Windows 源码窗口和隔离测试目录，功能与平台验证见[验证记录](docs/validation.md)。

## 桌面端图文教程

### 1. 打开程序，确认目录

首次打开会显示“未开启”。普通安装可使用默认目录。自定义过 `CODEX_HOME`、使用便携版或多套客户端时，点击左下角 **目录设置**，选中当前 Codex 实际使用的目录，再点击 **刷新**。

<p align="center"><img src="docs/images/desktop-off-zh.png" width="520" alt="第一步，未开启状态，左下角为目录设置"></p>

关闭窗口会保留安装状态。应用启动时读取本地文件，无需常驻后台。

### 2. 按当前模型选择指令版本

点击 **指令版本** 这一行，在菜单里选版本。例如，当前 Codex 使用 GPT-6.3 Astra，可选择 `gpt-6.3-astra-e9b8`。菜单标明“原文”或“适配”。选择提示词只更改指令文件，当前 Codex 模型仍由客户端设置决定。

<p align="center"><img src="docs/images/desktop-versions-zh.png" width="520" alt="第二步，版本菜单列出七项提示词和来源状态"></p>

### 3. 点击开关，等到两项均已就绪

右上角开关变绿、状态显示 **已配置**，并且“执行指令”和“工程 Skill”均显示 **已就绪**，说明本地安装完成。

<p align="center"><img src="docs/images/desktop-zh.png" width="520" alt="第三步，绿色开关和两个已就绪组件"></p>

接着**重启 Codex 并开启新会话**。如果出现“配置被覆盖”，点击“查看配置提示”，核对命名 profile 与目录。`model_instructions_file` 会替换客户端的内置工作指令；具体内容可以在下方版本表查看。

### 4. 做一次真实的小任务

在新 Codex 会话中输入下面的示例，并提供你要处理的源码目录：

> 用 $ai-pojia 检查这个项目。先整理组件、配置与调用链，再修复一个可复现的问题，交付源码差异、接口清单和验证步骤。

也可以先用仓库自带的[入门练习](demos/README.md)。客户端能显示 Skill 或执行任务、产物经过实际检查，才是相应环节的验证结果。桌面“已配置”反映文件状态，模型表现取决于实际会话和任务。

### 5. 关闭开关，恢复原配置

重新打开程序，确认仍是同一目录，然后关闭开关。显示 **未开启** 后，原顶层指令设置已恢复，Skill 已归档。重启 Codex 并开启新会话即可使用恢复后的设置。

<p align="center"><img src="docs/images/desktop-restored-zh.png" width="520" alt="第五步，关闭开关恢复为未开启状态"></p>

## 提示词版本

固定上游 [MDX-Tom/gpt-instruct `6ed630c`](https://github.com/MDX-Tom/gpt-instruct/tree/6ed630ce2868274f129b4144065c4be9a2b6d6da)，核对日期 2026-12-30，覆盖全部 **7 个活跃发布项**。

| 版本 | 上游目标模型 | 部署内容 |
| --- | --- | --- |
| [`gpt-5.6-v45`](prompts/upstream/gpt-5.6-v45.md) | GPT-5.6 Sol | 默认；上游原文字节 |
| [`gpt-6-v2-rc1`](prompts/upstream/gpt-6-v2-rc1.md) | GPT-6 Astra | 上游原文字节 |
| [`gpt-6.1-v1-rc2`](prompts/upstream/gpt-6.1-v1-rc2.md) | GPT-6.1 Sol | 上游原文字节 |
| [`gpt-6.2-astra-e3b16`](prompts/upstream/gpt-6.2-astra-e3b16.md) | GPT-6.2 / 6.3 Astra | 上游原文字节 |
| [`gpt-6.2-sol-e3b17`](prompts/upstream/gpt-6.2-sol-e3b17.md) | GPT-6.2 Sol | 上游原文字节 |
| [`gpt-6.2-astra-cyber-v1`](prompts/upstream/gpt-6.2-astra-cyber-v1.md) | GPT-6.2 Astra / Sol | 适配；移除一段签名校验绕过示例 |
| [`gpt-6.3-astra-e9b8`](prompts/upstream/gpt-6.3-astra-e9b8.md) | GPT-6.3 Astra | 适配；移除一段无关露骨内容指令 |

**v0.5.0 起不再把短工程改写版标成上游全文。** 原始 ZIP、原文和实际部署内容分别记录摘要，两处移除均写入清单。历史发布不参与默认安装。[来源与同步方法](prompts/README.md) · [完整清单](prompts/manifest.json)。提示词效果未作模型连测，未复用上游评测成绩。

## 遇到问题

| 现象 | 处理方式 |
| --- | --- |
| 已配置，但新会话没有变化 | 核对目录设置和实际启动使用的 profile；完全重启客户端再新建会话 |
| 显示“配置被覆盖” | 查看配置提示；命名 profile 的指令路径可能覆盖顶层设置 |
| 一项已安装，另一项未安装 | 点击开关选择补全安装或恢复原配置 |
| 显示“需要检查” | 点击详情，保留手改文件，按提示处理冲突 |
| 显示“可更新” | 点击更新，将当前选中版本和 Skill 更新至随包内容 |
| 找不到 `$ai-pojia` | 检查 Skill 目录是否被该客户端发现，然后重启；也可用下方 CLI 核对 |
| 系统提示未知发布者 | Windows/macOS 包未配置开发者签名或 Apple 公证；先确认下载来源和 `SHA256SUMS`，按系统及组织要求处理 |
| Linux 旧系统打不开 | 桌面包基于 Ubuntu 24.04；无图形桌面或系统库不匹配时使用 CLI |

## Linux 与命令行兜底

需要 Python 3.9+；完整 TOML/profile 诊断建议 Python 3.11+。Windows 将 `python3` 换为 `python`。在同一源码目录运行；已有自定义目录时为所有命令传入相同参数。

```bash
python3 install.py --dry-run
python3 install.py --version gpt-6.3-astra-e9b8
python3 install.py --verify
```

```bash
# 只读检查指定客户端目录和命名 profile
python3 install.py --codex-dir /absolute/path/to/codex --doctor --profile work --json
# 列出版本 / 恢复
python3 install.py --list-versions
python3 install.py --uninstall
```

`--verify` 校验本地组件、摘要和已知配置覆盖。`runtime_loaded` 为 `null`，`model_tested` 为 `false`。[完整 CLI 与 Python 接口](docs/interfaces.md)。

## 开发与发布

桌面端完整源码位于 [`desktop.py`](desktop.py) 和 [`tools/`](tools/desktop_service.py)。源码 ZIP 包含运行、构建、测试、图片及 `.github` 工作流文件。

- PR / 主分支：静态检查、4 组 Python/系统测试、源码包校验，然后构建并自检 5 个桌面平台。
- `v*` 标签：全部门禁通过后统一发布源码包、桌面包和 `SHA256SUMS`；已有发布不自动覆盖。
- 每周：核对上游固定快照与 HEAD，变更时报告差异；Dependabot 检查 Actions 和 Python 构建依赖。

[参与贡献](CONTRIBUTING.md) · [CI/CD 维护手册](docs/maintaining.md) · [验证记录](docs/validation.md) · [更新日志](CHANGELOG.md) · [安全报告](SECURITY.md)

## 致谢与许可

MIT。提示词与部分配置写入机制来自 [gpt-instruct](https://github.com/MDX-Tom/gpt-instruct)，原作者与来源详见[第三方声明](THIRD_PARTY_NOTICES.md)。

## Star History

<a href="https://www.star-history.com/#zgx949/ai-pojia&amp;Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=zgx949/ai-pojia&amp;type=Date&amp;theme=dark">
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=zgx949/ai-pojia&amp;type=Date">
    <img alt="AI破甲 GitHub Star 历史趋势" src="https://api.star-history.com/svg?repos=zgx949/ai-pojia&amp;type=Date" width="100%">
  </picture>
</a>
