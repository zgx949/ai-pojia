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

## 桌面版开发与打包

使用带 Tk 的 Python 3.12，在独立虚拟环境中执行下列命令。桌面界面使用 Pillow 绘制图标与控件，打包使用 PyInstaller。通过 Releases 下载的应用自带运行环境。命令行安装器仍只依赖标准库。

```bash
python -m pip install -r requirements-desktop.txt
python desktop.py --smoke-test
python tools/build_desktop.py
```

运行 `python desktop.py` 可打开窗口。默认使用当前用户的 Codex 目录，调试时请先设置临时 `CODEX_HOME`，并检查窗口中的「目录设置」。`--smoke-test` 忽略个人偏好，在临时目录内开启、切换版本并关闭，检查原配置是否恢复。Linux 需要图形桌面或 Xvfb。

打包脚本只生成当前系统和 CPU 架构的文件，并启动打包后的程序自检。macOS 与 Linux 会先解压再自检。PR 上的 [Desktop 工作流](https://github.com/zgx949/ai-pojia/actions/workflows/desktop.yml) 生成五个平台的测试包。推送与 `plugin.json` 版本一致的 `v*` 标签会在静态检查、四组单测、源码包和五个桌面构建成功后发布统一 Release，并附 `SHA256SUMS`。已有发布不会覆盖。

## 提交改动

- 修复故障时，用临时目录和虚构配置补充回归测试。涉及升级时，检查旧状态能否读取、手改文件是否保留，以及卸载后其他配置是否仍在。
- 修改命令或默认行为时，同步更新中英文 README。更新上游内容时，记录固定提交、来源摘要和本项目改动，保留原许可与署名。
- 增删发布文件时，检查 [打包清单](tools/package_release.py) 并运行 `python3 tools/package_release.py`，确认生成的 ZIP 包含运行所需文件。
- 在 PR 中写明改动原因、验证命令、结果和未覆盖的环境。请勿提交真实配置、凭据、备份或个人测试数据。

## 自动化维护

完整源码布局、检查命令、发布门禁和上游更新流程见 [维护手册](docs/maintaining.md)。静态检查依赖在 `requirements-dev.txt`，运行 `python -m ruff check .` 与 `python tools/check_project.py`。
