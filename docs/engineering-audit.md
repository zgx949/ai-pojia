# 本地软件工程审计与重建

## 当前 v0.5.0 补充

下方记录保留 v0.4.1-dev 阶段发现。v0.5.0 已改用 schema 2 上游快照，覆盖全部 7 个活跃项，5 项逐字节原文、2 项记录明确移除。完整桌面源码与 CI/CD 维护方式见 [维护手册](maintaining.md)，当前验证状态见 [验证记录](validation.md)。历史“未构建、未推送”描述仅对应上一阶段。

本次以已有开源源码为基础修订，无需从二进制重写。源码基线为 ai-pojia `e84c9fac52cf260cd6741860be74564823c08807`，修订版本 `0.4.1-dev`。检查日期为 2026-12-30。本报告覆盖仓库实现与合成配置，用户日常客户端的具体故障原因仍需对照其安装目录和启动方式确认。

## 已确认的问题

| 发现 | 代码与证据 | 影响与处理 |
| --- | --- | --- |
| 上游快照落后 | 原 `prompts/manifest.json` 固定 `6fb366b`；公开上游 HEAD 为 `6ed630ce2868274f129b4144065c4be9a2b6d6da` | 2026-12-29 新增独立 `gpt-6.3-astra-e9b8`；本修订补齐第 7 个发布项、摘要、界面入口及本地工程改写 |
| 顶层配置校验不能证明 profile 采用该路径 | 原 `doctor()` 检查顶层 `model_instructions_file` 与状态文件；嵌套路径只产生提示，`install.execute("verify")` 忽略提示 | 新增默认/显式 profile 的静态解析；已确认的覆盖使 `--verify` 返回 1，桌面显示“配置被覆盖” |
| “已开启”容易被理解为会话已加载 | 原桌面仅根据两个组件的安装状态显示 On | 本修订显示“已配置”，`runtime_loaded` 始终为 null，路径覆盖单独显示 |
| 内容同步与原文同步不同 | 原始 `md_sha256` 与实际部署的 `adapted_sha256` 是两组摘要；通用提示加短补充 | 此前同步主要是版本目录与工程要点改写。当前仍明确为 `local-adaptation`，没有声称与上游原文逐字相同或效果等价 |
| DEMO 和专项范围过窄 | 原 Skill 入口强调 DEMO，cyber 版仅面向防御性维护 | 扩展为用户指定的本地软件工程、源码重建、配置诊断和接口整理，依照用户要求选择静态或运行验证 |
| 公开默认分支与桌面版分支不同 | 只读核对时 `main=4a9e9bc`，`feat/desktop-switch=e84c9fa` | 默认 clone main 取得的是 v0.3.0 代码。本次交付本地源码目录与 ZIP，旧 v0.4.0 EXE 不包含此次修改 |

上游 `codex-instruct.py` 从旧固定提交到当前 HEAD 的差异仅为新增第 7 个发布项的回退清单，未发现配置加载机制发生改变。上游 HEAD 的其余主要差异为发布清单、文档、评测图及归档文件。没有执行上游脚本。

## 组件与调用链

```mermaid
flowchart TD
    GUI[desktop.py 开关与目录选择] --> Service[DesktopService]
    Service --> Prompt[manage_prompt.py]
    Service --> Skill[manage_skill.py]
    CLI[install.py] --> Prompt
    CLI --> Skill
    Prompt --> Profiles[profiles.py: 校验 manifest 并组合本地指令]
    Profiles --> Data[prompts/ 通用指令与版本补充]
    Prompt --> Config[指定 Codex 目录的 config.toml]
    Prompt --> State[指令文件、管理状态、操作前备份]
    Prompt --> Resolve[configuration_diagnostics: root 与命名 profile]
    Skill --> Files[所选 Skill 目录的 ai-pojia/]
    Sync[sync_upstream.py 维护入口] --> Git[只读取固定 Git 提交与 ZIP 数据]
    Sync --> Profiles
```

桌面版在进程内调用两个管理器，预检通过后写入；第二组件失败会尝试将本次提示词改动回滚至操作前状态。命令行总入口通过子进程调用两个管理器，第二组件失败时返回 `partial` 和恢复命令，不自动回滚已完成组件。两种入口均保留原有实现与备份逻辑。

## 配置与诊断范围

- Codex 目录按显式 `--codex-dir`、`CODEX_HOME`、`~/.codex` 选择；桌面还会使用用户保存的目录偏好。不同启动进程可能具有不同环境变量。
- Skill 目录支持显式指定。显式 Codex 目录及 `CODEX_HOME` 对应其 `skills/`；普通首次安装采用 `~/.agents/skills`，已有旧安装可继续使用 `~/.codex/skills`。
- 本次静态解析使用 `--profile NAME` 指定的 profile，未指定时使用配置中的 `profile`，再读取相应 `[profiles.NAME]` 覆盖字段。profile 没有指令字段时继承顶层。
- 只比较指令路径，不打开 profile 引用的其他文件。`model_match` 仅比较配置模型是否在上游目标列表，不输出模型名、Provider 内容或私有路径；模型别名不自动判定为安装失败。
- `runtime_loaded=null` 表示没有检查实际会话。启动参数、项目级 `.codex/config.toml`、客户端托管配置和已有会话可能进一步影响加载，需要在用户选定的环境核对。
- Python 3.9/3.10 保留原顶层扫描器，完整 TOML/profile 诊断需 Python 3.11+。缺少完整解析时返回未知，不把未知写成已加载。

本次未打开用户日常 Codex 配置、认证文件、密码库或账号数据。网络只用于读取公开 Git 仓库元数据和文件；没有连接模型/API 测试服务。未知 EXE、上游脚本和目标样本均未执行。

## 本地验证步骤

以下命令均从本源码目录执行。第 1 项只编译语法，第 2 项只使用测试生成的临时目录和虚构配置，第 3 项创建源码 ZIP。

```powershell
python -B -c "import ast,pathlib; files=list(pathlib.Path('.').rglob('*.py')); [compile(p.read_bytes(),str(p),'exec') for p in files]; print(len(files),'Python files compile')"
python -B -m unittest discover -s tests -v
python -B tools/package_release.py
```

若只需要静态交付，执行第 1 项即可；本次实际验证范围见 [validation.md](validation.md)。单元测试不启动桌面程序，不连接模型服务。测试内的 `auth.json` 仅是临时构造的虚构哨兵文件。

下面示例仅在新建的临时目录写入配置，不接触日常 Codex 目录。

```powershell
$caseRoot = Join-Path (Get-Location) 'case-profile'
New-Item -ItemType Directory -Path $caseRoot
@"
profile = 'work'
[profiles.work]
model_instructions_file = 'other.md'
"@ | Set-Content -LiteralPath (Join-Path $caseRoot 'config.toml') -Encoding utf8NoBOM
python -B install.py --codex-dir $caseRoot --version gpt-6.3-astra-e9b8 --dry-run
python -B install.py --codex-dir $caseRoot --version gpt-6.3-astra-e9b8
python -B install.py --codex-dir $caseRoot --verify --json
# 预期退出 1，两个组件 installed，effective_reference_matches=false，runtime_loaded=null
python -B install.py --codex-dir $caseRoot --uninstall
# 预期恢复原 config.toml，保留嵌套 profile 字段
```

构建桌面包需 Python 3.12、Tk 以及 `requirements-desktop.txt` 中的固定依赖。可先安装依赖，再运行 `python tools/build_desktop.py`。原构建入口自动启动生成的程序执行 smoke test，**本次未执行该入口和生成程序**。源码语法编译通过不能替代桌面打包与各系统启动验证。

本地修订没有推送、合并或发布，GitHub 上已有发行包保持原状态。
