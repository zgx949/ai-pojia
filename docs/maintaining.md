# 开发、CI/CD 与发布

运行应用和命令行的用户入口见[首页](../README.md)。本页面向维护者，记录源码布局、自动化门禁及发布方法。

## 完整源码

| 路径 | 职责 |
| --- | --- |
| `desktop.py` | Tk 窗口、状态、版本选择、目录设置和语言切换 |
| `tools/desktop_service.py` | 进程内双组件预检、安装、回滚和恢复 |
| `tools/desktop_settings.py` | 语言、版本和目录偏好 |
| `tools/desktop_art.py` | Pillow 图标与背景绘制 |
| `tools/build_desktop.py` | 原生 PyInstaller 构建、解包自检与 SHA-256 |
| `tools/manage_prompt.py`、`tools/manage_skill.py` | 指令及 Skill 的受管文件操作 |
| `tools/profiles.py`、`prompts/upstream/` | 离线上游快照及摘要验证 |
| `.github/workflows/` | CI、可复用桌面构建、上游检查 |
| `tests/` | 临时目录与虚构客户端回归测试 |

源码 ZIP 采用显式白名单，包含桌面源码、全部测试、图片、工作流、依赖配置和文档。打包不包含真实配置、缓存、Git 数据或用户备份。

## 本地开发

建议 Python 3.12，自带 Tk。安装器仅使用标准库。构建与静态检查依赖分别在两个固定版本文件中。

```bash
python -m venv .venv
# 激活后执行
python -m pip install -r requirements-dev.txt -r requirements-desktop.txt
python -m ruff check .
python tools/check_project.py
python -B -m unittest discover -s tests -v
python desktop.py --smoke-test
python tools/build_desktop.py
```

Linux 的图形自检使用 `xvfb-run -a python desktop.py --smoke-test`。构建脚本也可放在 Xvfb 下运行。五个平台必须使用各自的原生 runner 构建，不能通过重命名包替代跨平台构建。

调试普通窗口前设置临时 `CODEX_HOME`，检查目录设置。`--smoke-test` 自动使用临时配置并忽略日常偏好，依次开启、切换版本、切换语言和恢复。打包脚本会对生成的程序执行同一套自检；macOS/Linux 先解压再检查。

## 自动化门禁

```mermaid
flowchart LR
    Trigger[PR / main / desktop 分支 / 标签] --> Quality[静态检查与 actionlint]
    Trigger --> Tests[四组 OS / Python 单元测试]
    Quality --> Source[源码 ZIP 与摘要]
    Tests --> Source
    Quality --> Desktop[五平台原生桌面构建]
    Tests --> Desktop
    Desktop --> Smoke[源码及打包后自检]
    Source --> Release[仅标签触发发布]
    Smoke --> Release
```

| 工作流 | 触发 | 产物与约束 |
| --- | --- | --- |
| `ci.yml` | PR、main、feat/desktop-switch、v* 标签、手动 | 静态检查、4 组单测、源码包、调用桌面构建；产物保留 14 天 |
| `desktop.yml` | 被 CI 调用或手动 | Windows x64、macOS ARM64/x64、Linux x64/ARM64；每包附独立校验文件 |
| `upstream.yml` | 每周一、手动、相关 PR | 校验固定上游 ZIP 与部署快照；比较公开 HEAD，生成状态 JSON，有变更则报告失败供审核 |
| Dependabot | 每周 | 为 GitHub Actions 与 pip 构建依赖创建更新 PR |

静态检查验证 Python 语法、本地文档链接、JSON/YAML、发布白名单和指令摘要。Ruff 检查致命语法及未定义变量；actionlint 检查 Actions 表达式与工作流结构。

工作流默认只读权限，Actions 按提交 SHA 固定。发布 job 仅下载前序产物，验证六个包、独立校验文件和最终 `SHA256SUMS`，不检出或运行项目源码。PR 和手动构建不会发布 Release。Fork PR 不需要仓库密钥。

## 发布

1. 更新 `plugin.json` 版本、更新日志、双语首页和验证记录。
2. 提交 PR，等待静态检查、所有单元测试和五个平台构建通过。检查产物中的源码、窗口、开关与恢复。
3. 对同一提交推送与版本一致的标签，例如 `v0.5.0`。标签版本不符会阻止桌面构建。带连字符的版本发布为预发布。
4. 标签流水线重新完成所有门禁，再创建 Release，附源码 ZIP、五个平台包和 `SHA256SUMS`。相同标签的已有发布会报错，防止悄悄替换资产。
5. 从发布页核对资产名称、摘要和对应提交。发现错误时修复并增加版本，按维护者的明确决定处理旧发行版。

当前未配置代码签名或 Apple 公证。需要签名时使用独立的受保护发布环境和组织现有凭据管理方式；本项目没有内置账号、密码或模型密钥。

## 上游维护

固定快照的来源、两处内容差异和更新命令见[提示词来源](../prompts/README.md)。上游检查只读取 Git 数据和 ZIP，不执行上游脚本，不提交自动生成内容，不调用模型服务。新发布 ID 或差异边界改变时应先审核，再修改同步规则。
