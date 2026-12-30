# 验证记录

## v0.4.1-dev · 2026-12-30 · 本地源码修订

| 核对项 | 实际结果 |
| --- | --- |
| 源码基线 | ai-pojia `e84c9fa`，修订留在本地分支 `fix/static-configuration-diagnostics` |
| 上游快照 | `6ed630ce2868274f129b4144065c4be9a2b6d6da`，7 个活跃 ZIP、成员名、长度及原文摘要校验通过 |
| 本地指令 | 7 个组合改写版 SHA-256 校验通过，新增 6.3 工程补充 |
| 语法编译 | Python 3.12，23 个 Python 文件全部通过，未启动桌面程序 |
| 离线单元测试 | Windows / Python 3.12，108 项全部通过，27.146 秒 |
| 新增回归 | 默认 profile 覆盖、显式 profile 只读检查、继承与相同路径、未知 profile、诊断不打开引用文件、路径解析失败 |
| 源码分发 | 单元测试内验证确定性打包、解压安装与恢复；白名单包含新源码、测试及工程文档 |
| 未执行项 | 新桌面 EXE 构建及启动、模型/API 连测、真实用户配置检查、模型效果比较 |

本次只使用已审阅的项目代码、临时目录和虚构配置。测试中的认证文件是自动构造的哨兵数据。没有读取日常账号密码、运行未知样本、执行上游脚本或连接模型服务。公开 Git 仓库的只读获取用于核对上游版本。

```powershell
python -B -m unittest discover -s tests -v
python -B tools/sync_upstream.py <固定在上述提交的上游检出目录>
python -B tools/package_release.py
```

复现步骤与配置覆盖用例见 [工程审计](engineering-audit.md)，CLI 参数、JSON 字段及文件写入范围见 [接口清单](interfaces.md)。历史版本记录保留在下方，不能作为本次桌面包或模型效果的验证结果。

## v0.4.0 · 桌面开关

- 桌面服务测试覆盖开启、切换版本、恢复、缺失文件、手动修改、部分安装、写入失败和并发变动。偏好测试覆盖首次只读、中文目录、异常设置和开关状态不落入偏好文件。
- Windows 实际通过窗口的开关切换临时配置，检查中文、英文和高分屏布局。README 展示测试目录中的窗口截图。
- [Desktop 构建](https://github.com/zgx949/ai-pojia/actions/workflows/desktop.yml) 在对应原生环境打包。每个构建都会用打包后的程序创建 Tk 窗口、开启两个组件、切换指令、切换界面语言、关闭并逐字节核对原配置。macOS 和 Linux 验证解压后的文件。该检查不会模拟操作系统的下载隔离、签名或公证流程，也不会调用模型。
- Linux 构建环境为 Ubuntu 24.04，使用 Xvfb 提供图形显示。更早发行版的系统库兼容性与各文件管理器的双击行为尚未逐项验证。使用说明见[贡献指南](../CONTRIBUTING.md)。

## v0.3.0 · 2026-12-28

在临时 Codex 目录和独立的测试配置中验证。未改变日常使用的客户端配置，也没有调用模型服务。

| 本地环境 | 运行结果 |
| --- | --- |
| Windows，Python 3.12.10 | 87 项通过 |
| Ubuntu（WSL），Python 3.14.4 | 86 项通过，跳过 1 项 Windows NTFS 联接测试 |

```bash
python3 -B -m unittest discover -s tests -v
python3 tools/package_release.py
```

跨平台 CI 的实际结果以 [GitHub Actions](https://github.com/zgx949/ai-pojia/actions/workflows/ci.yml) 对相应提交的记录为准。

### 本次实测

- **上游来源**　对 [`6fb366b`](https://github.com/MDX-Tom/gpt-instruct/commit/6fb366b3fe17103828c35d60bb9ee8334026cec8) 执行 [同步检查](../prompts/README.md)。6 个活跃版本的 ZIP 摘要、包内成员名、原文字节数和原文摘要均与上游清单相符。额外检查 6 份本地组合指令的摘要。
- **升级与恢复**　从 [v0.2.0 代码 `0f86076`](https://github.com/zgx949/ai-pojia/commit/0f8607619a2d20a9b8f020f0a912080add47675d) 在临时目录安装，使用新版检查、原地升级、切换至 `gpt-6.2-sol-e3b17`、校验和卸载。分别测试无额外编辑和安装后编辑 Provider 两条路径，恢复结果均与预期逐字节一致，包括 CRLF、注释及末行无换行。
- **版本选择**　逐一切换和校验 6 种指令，比较落盘 SHA-256。无参数重装保留所选版本，卸载恢复首次安装前的顶层字段。初次安装、旧目录复用和自定义 Skill 目录均在隔离环境测试。
- **冲突处理**　覆盖未知版本、清单损坏、手改目标、符号链接、目录联接、不可读子目录、旧状态兼容、配置覆盖警告和第二个组件失败。预览和检查不更改目标内容。
- **分发**　验证发布文件白名单、ZIP 完整性、同一环境重复构建的逐字节一致性和校验文件。解压生成的 ZIP，在包含中文和空格的临时路径完成安装、检查、修改 Provider、卸载，确认认证文件不变。
- **入门练习**　检查 [hello.py](../demos/hello.py) 的默认问候、指定姓名、原件拒绝未知参数的行为。练习要求和验收用例见 [demos/README.md](../demos/README.md)。

### 如何解读结果

`--doctor` 报告本地状态，未安装也可以成功完成检查。`--verify` 还要求两个组件已安装、未被手改且与本地源文件一致。JSON 中的 `model_tested` 固定为 `false`。Python 3.9 和 3.10 使用顶层字段扫描器，3.11 起额外使用标准库 `tomllib`。

以上检查无法确认客户端实际加载的会话指令、模型接受任务的概率或不同版本的模型表现。尚无正式 DEMO 结果、跨模型对照数据或公共插件目录上架验证。请勿将上游评测分数用于本项目。

## 过往版本

[v0.2.0 验证记录](https://github.com/zgx949/ai-pojia/blob/0f8607619a2d20a9b8f020f0a912080add47675d/docs/validation.md) 保留首版安装测试、Skill 结构验证及小型源码练习结果。
