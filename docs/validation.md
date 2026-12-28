# 验证记录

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
