# 更新日志

## 0.3.0 · 待发布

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
