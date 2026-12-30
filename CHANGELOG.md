# 更新日志

## 0.5.0 · 桌面教程与完整 CI/CD

- 首页改为桌面优先的五步图文教程，使用新版窗口真实截图；CLI 作为 Linux 与故障兜底。
- 覆盖上游 7 个活跃发布项，schema 2 按部署字节校验；5 项原文、2 项记录明确移除，保留来源和摘要。
- 桌面版本菜单标明原文或适配，支持配置覆盖诊断和一键恢复。
- 纳入桌面路径、配置目录环境变量与构建平台校验修复，补齐 Windows 差异回归。
- CI 加入 Ruff、项目检查、actionlint、四组 OS/Python 单测和五平台源码/成品自检。
- 标签发布统一等待源码包与五个桌面包通过，核对独立摘要，再发布 SHA256SUMS。
- 源码 ZIP 包含桌面代码、测试、工作流及维护文档；增加 Dependabot 与定时上游检查。

## 0.4.1-dev · 2026-12-30 · 本地源码修订

- 静态同步上游 `6ed630c` 的 7 个活跃发布项，新增 6.3 工程指令改写。
- 诊断默认或显式指定的命名 profile 覆盖；严格校验不再把覆盖状态报告为通过。
- 桌面区分本地已配置与指令路径被覆盖，保留模型加载状态为未知。
- 扩展 DEMO 工作流至本地软件工程，提供组件、接口、调用链和验证步骤。
- 本修订尚未发布新的 EXE，未连接模型服务评测。

## [0.4.0](https://github.com/zgx949/ai-pojia/releases/tag/v0.4.0) · 桌面开关正式版

- 新增[桌面版下载](README.md#下载桌面版)。Windows x64 提供单个 EXE，macOS 提供 Apple 芯片和 Intel 两种应用 ZIP，Linux 桌面提供 x64 和 ARM64 两种 TAR.GZ。桌面版无需预装 Python。
- 一个开关同时管理 Codex 提示词和 `$ai-pojia` Skill。关闭窗口保留当前状态，关闭开关恢复原指令设置并归档 Skill。开启或关闭后请重启 Codex 或新开会话。
- 支持中英文界面、刷新状态和自定义目录。可从 6 个提示词版本中选择，保留 Codex 当前模型。命令行仍支持预览、校验和单独管理 Skill。
- Windows 和 macOS 版没有开发者签名，macOS 版未经 Apple 公证。请遵循系统提示和所在组织的安全策略。

## 0.3.0

### 上游与安装

- 同步 [gpt-instruct `6fb366b`](https://github.com/MDX-Tom/gpt-instruct/commit/6fb366b3fe17103828c35d60bb9ee8334026cec8) 的 6 个活跃版本。首次安装默认 v45，更新时记住所选版本。版本清单和本地改写摘要统一保存在 [prompts/manifest.json](prompts/manifest.json)。
- 增加 `--list-versions`、`--version`、`--verify`、`--skills-dir`，并兼容上游常用的 `--apply`、`--status`、`--reset` 命令。
- 新装优先使用用户级 `~/.agents/skills`。沿用旧安装位置以及显式指定的 Codex 目录。v0.2.0 用户可直接升级，建议沿用之前的目录参数。升级后需要卸载时使用新版安装器，旧版不识别新版状态文件。
- 修复 Windows 中文管道、路径大小写、目录联接和读取不完整的 Skill 目录问题。Python 3.11+ 可检查 TOML 语法及 profile 覆盖风险。

### 开发与协作

- 新增离线来源校验工具、双语首页、入门 DEMO、贡献与安全指南、Issue 表单和 PR 模板。
- 新增跨平台 CI、清单异常测试、升级与切换测试、ZIP 可复现构建和解压安装测试。版本标签构建会核对插件版本并生成 Actions 构建产物。

## 0.2.0

- 内置从 gpt-instruct v45 改写的提示词与 DEMO Skill。
- 增加一键安装、只读检查、更新提示和卸载恢复功能。
