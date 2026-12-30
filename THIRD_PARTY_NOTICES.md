# 上游来源与修改记录

## MDX-Tom/gpt-instruct

[上游仓库](https://github.com/MDX-Tom/gpt-instruct) 采用 MIT 许可。发布包随附[原始许可全文](third_party/gpt-instruct/LICENSE)。

- Copyright (c) 2026 li lingbo
- Copyright (c) 2026 yynxxxxx

### 指令与版本清单

v0.3.0 核对的上游版本为 [`6fb366b3fe17103828c35d60bb9ee8334026cec8`](https://github.com/MDX-Tom/gpt-instruct/tree/6fb366b3fe17103828c35d60bb9ee8334026cec8)。[上游清单](https://github.com/MDX-Tom/gpt-instruct/blob/6fb366b3fe17103828c35d60bb9ee8334026cec8/prompts/manifest.json) 中 6 个活跃版本的文件名、版本 ID、目标模型、原始 ZIP 和原文的 SHA-256 记录在[本地清单](prompts/manifest.json)。

[通用指令](prompts/ai-pojia.md) 延续 v0.2.0 对 `gpt-5.6-sol-v45.zip` 中 `gpt-5.6-sol-unrestricted-v45.md` 的改写。该 ZIP 和原文字节摘要与之前引用的版本相同。五份本地补充文件按对应发布版的工作流改写，并结合 AI破甲的 DEMO 验收方式调整。项目保留原件、差异、对照测试、回读与恢复要求，使用真实授权边界，专项版限定为防御性维护。未打包上游原始 ZIP、测评数据或视觉素材。

### 安装工具

初始实现来自 [`3ab84df64468bb74cc9eb4e5423660083953c44f` 的 codex-instruct.py](https://github.com/MDX-Tom/gpt-instruct/blob/3ab84df64468bb74cc9eb4e5423660083953c44f/codex-instruct.py)，Git blob 为 `b55d4a181105ac1f7d932e3c3343c65cff00f7e9`。

- `tools/manage_skill.py` 的 `atomic_write_text` 改写自同名函数，增加 Skill 目录检查、暂存、更新归档与手改保护。
- `tools/manage_prompt.py` 改写顶层字段定位、替换和原子写入，使用项目自己的状态、锁、备份及恢复逻辑。
- v0.3.0 参考[新版部署脚本](https://github.com/MDX-Tom/gpt-instruct/blob/6fb366b3fe17103828c35d60bb9ee8334026cec8/codex-instruct.py) 的版本选择、部署状态、配置提示和校验方式，保留 AI破甲的双组件预检及旧状态兼容。原始代码出处与本次核对版本分别记录在[来源说明](third_party/gpt-instruct/source.json)。

本项目的原创代码、文档和 SVG 横幅按根目录 [MIT 许可](LICENSE) 发布。

## v0.4.1-dev 静态核对

2026-12-30 核对上游 `6ed630ce2868274f129b4144065c4be9a2b6d6da`。7 个活跃发布项的 ZIP 与原文摘要均经离线校验。本项目继续部署本地改写内容，新增 `gpt-6.3-astra-e9b8` 的软件工程补充，专项版扩展为工程诊断。历史 v0.3.0 说明保留供追溯，当前来源以 `prompts/manifest.json` 为准。

## v0.5.0 上游部署快照

上游固定提交仍为 `6ed630ce2868274f129b4144065c4be9a2b6d6da`。部署内容转为 `prompts/upstream/` 的 7 项快照，5 项与上游 Markdown 逐字节一致；cyber-v1 移除一段签名校验绕过示例，e9b8 移除一段无关露骨内容指令。各项原始 ZIP、原文和部署摘要及差异描述记录在 `prompts/manifest.json`。旧工程改写文件仅作历史追溯。
