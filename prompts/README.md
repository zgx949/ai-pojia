# 上游提示词快照

v0.5.0 使用清单 schema 2，实际部署 `upstream/<版本ID>.md` 的完整字节。固定上游提交为 `6ed630ce2868274f129b4144065c4be9a2b6d6da`，核对日期 2026-12-30，覆盖 7 个活跃发布项。上游 9 个历史发布项保留其上游历史身份，不加入活跃安装列表。

## 来源与差异

| 字段 | 含义 |
| --- | --- |
| `zip_sha256` | 上游原始 ZIP 摘要 |
| `md_sha256` | 包内原始 Markdown 摘要 |
| `deployed_sha256` | 本项目实际安装字节摘要 |
| `content_kind=upstream` | 部署字节与上游原文一致，5 项 |
| `content_kind=reviewed-upstream` | 存在明确记录的移除，2 项 |
| `review_omissions` | 对应移除说明；原文项为空列表 |

两处差异分别为 cyber-v1 的一段签名校验绕过示例、e9b8 的一段与工程任务无关的露骨内容指令。其余字节保留，包括上游原始换行和文本编码。同步工具校验 ZIP、成员名、大小和原文摘要后，按明确规则形成部署文件。新 ID 或上述段落边界变化会报错，要求先检查源文件。

旧的 `ai-pojia.md` 及根目录 `<版本ID>.md` 是早期本地工程改写，保留用于追溯。schema 2 不会把它们拼接到上游快照中。schema 1 读取兼容仍保留用于旧测试包和升级验证。

## 同步方法

只读取公开 Git 对象和 ZIP 数据，不执行上游 Python、安装器或评测脚本。固定在审核过的提交后执行：

```bash
git clone --filter=blob:none --no-checkout https://github.com/MDX-Tom/gpt-instruct.git ../gpt-instruct
git -C ../gpt-instruct checkout --detach 6ed630ce2868274f129b4144065c4be9a2b6d6da
python tools/sync_upstream.py ../gpt-instruct
```

更新到新的已审核提交时：

```bash
git -C ../gpt-instruct fetch origin
# 检出已审核的新提交，阅读发布清单、许可与内容差异
python tools/sync_upstream.py ../gpt-instruct --write
python tools/sync_upstream.py ../gpt-instruct
python -B -m unittest discover -s tests -v
python tools/package_release.py
```

`--write` 先校验所有来源数据，再更新快照文件，最后提交清单文件。后续校验失败时恢复本次写入前的快照。发布包包含部署文本、许可、来源和摘要，不包含上游脚本或原始 ZIP。`.gitattributes` 为 `prompts/upstream/*.md` 禁用换行转换，避免 Windows checkout 改变摘要。

安装、版本列表和状态检查离线执行。`--verify` 只验证文件和已知配置覆盖；客户端会话加载和模型任务效果需分别实测。这里不继承上游评测分数。

[版本清单](manifest.json) · [第三方声明](../THIRD_PARTY_NOTICES.md) · [自动化维护](../docs/maintaining.md)
