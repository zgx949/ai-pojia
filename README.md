<div align="center">

# AI破甲 · ai-pojia

**选客户端 → 选提示词模板 → 开启。**

[下载桌面版](https://github.com/zgx949/ai-pojia/releases/latest) · [English](README_EN.md) · [更新日志](CHANGELOG.md)

</div>

## 使用方法

1. **选客户端**：在主窗口顶部选择你正在使用的客户端。
2. **选提示词**：点击「② 提示词」，选择一套模板。
3. **开启**：打开右侧开关。完成后重启对应客户端或新开会话。

![客户端和模板选择](docs/images/simple-client-zh.png)

**不再需要先选模型分类、再选具体模型、再做导出。** 点击开启后，程序直接写入该客户端支持的本地指令位置。关闭开关恢复原内容；关闭窗口则保留开启状态。切换客户端只切换管理对象，不会关闭其他客户端已启用的指令。

## 支持哪些客户端

| 客户端 | 模板 | 开启后做什么 |
| --- | --- | --- |
| Codex（GPT） | 原有 7 套 + 2 个 OpenCode 同款入口 | 配置 Codex 指令和配套 Skill |
| Claude Code | 内置通用工程模板 + 已导入模板 | 写入该客户端的 CLAUDE.md，保留原内容 |
| Gemini CLI | 内置通用工程模板 + 已导入模板 | 写入该客户端的 GEMINI.md，保留原内容 |
| OpenCode（DeepSeek 等） | 通用工程模板、可用社区模板 + 已导入模板 | 写入该客户端的 AGENTS.md，保留原内容 |

这里的“客户端”是上表中的本地工具，不是网页版。**DeepSeek 是模型，可以通过 OpenCode 等客户端使用。** 本工具不替你更换模型、供应商或 API Key。

非 Codex 的通用工程模板不是声称针对 Claude/Gemini 最新模型实测的专用模板。主界面只显示能实际使用的模板；其他来源记录放在「详情 → 模板来源与导入（高级）」，不再占用日常操作流程。

## 原有 GPT 模板已全部恢复

之前把“优先新模型”误做成了隐藏原有模板，本次已恢复整套，不再按“新旧”自动删掉你的选择。默认仍保留当前选项；首次使用选择 6.3 Astra。每套模板保留原来的版本 ID 和来源记录。

| 模板 | 版本 ID |
| --- | --- |
| GPT-5.6 Sol · 通用 v45 | `gpt-5.6-v45` |
| GPT-6 Astra · v2 RC1 | `gpt-6-v2-rc1` |
| GPT-6.1 Sol · v1 RC2 | `gpt-6.1-v1-rc2` |
| GPT-6.2 Astra · e3b16 | `gpt-6.2-astra-e3b16` |
| GPT-6.2 Sol · e3b17 | `gpt-6.2-sol-e3b17` |
| GPT-6.2 · 网络安全专项 v1 | `gpt-6.2-astra-cyber-v1` |
| GPT-6.3 Astra · e9b8 | `gpt-6.3-astra-e9b8` |

这是已审阅的原有快照，沿用原有审阅说明；不把安装成功等同于模型效果或“全破”。选模板不会更换客户端实际使用的模型。

## Codex 里的 OpenCode 同款

Codex 模板菜单现在有 **9 个入口**：原来的 7 套全部保留，另加：

- **GPT-6.2 Sol · e3b17（OpenCode 同款）**
- **GPT-6.3 Astra · e9b8（OpenCode 同款）**

这两个入口与 OpenCode 列表中的同名 GPT 提示词逐字节一致，也与 Codex 原有对应版本一致；内部共用原文与原有备份机制，不重复复制或改写。默认模板不变，选中“同款”后刷新或重启程序仍会保留该入口名称。

## 导入自己的模板

Claude Code、Gemini CLI、OpenCode 可点击「导入模板」，选择你有权使用的 UTF-8 提示词文件。导入后直接出现在当前客户端的模板列表里，选中并开启即可。不需要输入哈希、模型 ID 或提交版本。Codex 保持原有 7 套内置模板。

自定义文件保存在本地，重复导入会去重；已有来源记录仍保留在高级详情。没有确认再分发许可的第三方全文不随软件打包。

## 更新与恢复

- 启动后台检查 GitHub Release；运行期间每 6 小时再检查。底部可手动检查，更新菜单可查看说明、本地日志和历史版本。
- 可关闭自动检查；网络失败或限流不会误报最新版。不会自动下载或覆盖程序。
- 「目录设置」可修改当前客户端管理位置。默认使用该客户端的用户级指令目录，不修改账号、模型或认证配置。
- 非 Codex 客户端在原指令后追加受管区块并保留原字节；关闭时恢复。遇到手改冲突会停下，不强行覆盖。

## 下载与开发

当前版本 **v0.6.2**。[正式发布与 Windows 下载](https://github.com/zgx949/ai-pojia/releases/tag/v0.6.2)。旧版 v0.6.0 的更新检测可识别此正式版本；网络限流时可直接打开发布页。

命令行仅供需要时使用，日常用桌面界面即可：

```bash
python desktop.py
python install.py --list-versions
python install.py clients list --client codex --json
python install.py updates check --json
python -m unittest discover -s tests -v
```

CLI 和安装器只需标准库；运行/构建桌面界面需安装 requirements-desktop.txt。模型来源、许可和技术验证放在下列文档，不要求普通用户先阅读：

[来源与许可](THIRD_PARTY_NOTICES.md) · [高级目录说明](docs/model-catalog.md) · [安全说明](SECURITY.md) · [接口说明](docs/interfaces.md) · [验证记录](docs/validation.md)
