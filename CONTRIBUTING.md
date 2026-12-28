# 参与 AI破甲

欢迎提交可复现的问题、补充测试和改进文档。先查看[已有 Issue](https://github.com/zgx949/ai-pojia/issues)，也可以直接[报告故障或提出建议](https://github.com/zgx949/ai-pojia/issues/new/choose)。涉及敏感信息时请按[安全报告指南](SECURITY.md)处理。

## 本地验证

在仓库根目录运行测试。安装器和测试使用 Python 标准库，Windows 上可将 `python3` 换成 `py -3` 或 `python`。

```bash
python3 -m unittest discover -s tests -v
```

调试安装或卸载时，给每条命令传入同一个临时目录，避免改动日常使用的 Codex 配置。以下示例适用于 Bash。

```bash
demo_home="$(mktemp -d)" || exit 1
python3 install.py --codex-dir "$demo_home" --dry-run
python3 install.py --codex-dir "$demo_home"
python3 install.py --codex-dir "$demo_home" --doctor
python3 install.py --codex-dir "$demo_home" --uninstall
```

检查时应看到提示词已启用、Skill 已安装。`--doctor` 只验证本地状态。模型表现需要单独记录任务、版本与实际结果。

## 提交改动

- 修复故障时，用临时目录和虚构配置补充回归测试。涉及升级时，检查旧状态能否读取、手改文件是否保留，以及卸载后其他配置是否仍在。
- 修改命令或默认行为时，同步更新中英文 README。更新上游内容时，记录固定提交、来源摘要和本项目改动，保留原许可与署名。
- 增删发布文件时，检查 [打包清单](tools/package_release.py) 并运行 `python3 tools/package_release.py`，确认生成的 ZIP 包含运行所需文件。
- 在 PR 中写明改动原因、验证命令、结果和未覆盖的环境。请勿提交真实配置、凭据、备份或个人测试数据。
