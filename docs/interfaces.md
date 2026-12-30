# 接口清单

项目提供本地 CLI、Python 服务和文件接口，没有运行时 HTTP 服务或模型请求接口。接口位置均相对仓库根目录。

## 命令行

| 入口 | 参数或操作 | 输入输出及副作用 |
| --- | --- | --- |
| `install.py` | 无操作参数 / `--install` / `--apply` | 安装或更新提示词和 Skill；先预检两个组件，后顺序写入 |
| `install.py` | `--uninstall` / `--reset` | 先恢复原顶层指令，再归档受管 Skill |
| `install.py` | `--doctor` / `--status` | 只读返回状态，缺失组件仍可返回检查成功 |
| `install.py` | `--verify` | 要求两个组件完整、与当前源码一致；Python 3.11+ 下已确认的 profile 路径覆盖使校验失败 |
| `install.py` | `--list-versions` | 校验并列出离线版本清单 |
| `install.py` | `--version ID` | 仅安装时有效，首次省略用默认版，后续沿用已安装版本 |
| `install.py` | `--profile NAME` | 新增，只允许 doctor/verify，静态解析启动时选用的 profile，不更改选择、不启动客户端 |
| `install.py` | `--codex-dir DIR`、`--skills-dir DIR` | 显式指定读写位置；验收时应使用临时目录 |
| `install.py` | `--dry-run` | 仅用于安装或卸载，不创建目标目录或写文件 |
| `install.py` | `--json` | 输出机器可读 JSON；普通成功 0，错误或校验失败 1，参数错误 2 |
| `tools/manage_prompt.py` | `list`、`doctor [--profile NAME]`、`install [--version ID]`、`uninstall` | 只管理提示词；目录参数 `--codex-dir`，支持 `--json` 和写入操作的 `--dry-run` |
| `tools/manage_skill.py` | `doctor`、`install`、`uninstall` | 只管理 Skill；目录参数 `--skills-dir`，支持 `--json`、`--dry-run` |
| `tools/sync_upstream.py` | `CHECKOUT [--write]` | 维护接口，读取 Git HEAD 已提交数据，校验 ZIP 与改写摘要；默认只比较，加 write 才原子更新清单 |
| `tools/package_release.py` | `[--output-dir DIR]` | 校验清单并按白名单生成确定性源码 ZIP 和 SHA-256 |
| `tools/build_desktop.py` | 无参数 | 使用 PyInstaller 打包并启动生成程序执行 smoke test；本次未运行 |
| `desktop.py` | 无参数 / `--smoke-test` | 桌面 UI / 临时目录打包自检；本次未启动 |

## Python 服务

| 接口 | 结果及约定 |
| --- | --- |
| `DesktopService(codex_dir=None, skills_dir=None)` | 确定两个组件的目录，不代表已安装 |
| `DesktopService.status()` | 返回 `{prompt, skill, state, version, update_available}`；每组件错误独立处理 |
| `DesktopService.enable(version)` | 两组件预检、安装与校验；Skill 失败时按写入快照回滚本次提示词改动 |
| `DesktopService.disable()` | 恢复配置并归档 Skill，返回当前状态 |
| `manage_prompt.doctor(root, profile=None)` | 校验管理状态与源文件，返回配置诊断 |
| `manage_prompt.configuration_diagnostics(text, root, target_models, profile=None)` | 解析调用方提供的 TOML 文本，只比较路径和模型；不打开引用文件 |
| `profiles.load_profiles()` | 返回 `(manifest, {version: deployed_bytes})`，验证每个活跃部署快照的 SHA-256 |
| `profiles.compose(version)` | schema 2 直接读取对应 upstream 文件；兼容 schema 1 的通用文件与版本补充组合 |

桌面 `state` 为 `off`（组件均缺失）、`on`（组件已配置）、`partial`（单组件）、`conflict`（文件或管理错误）、`attention`（组件已安装但静态发现 profile 路径覆盖）。`on` 不表示实际会话加载已验证。

## 诊断 JSON 字段

| 字段 | 取值与含义 |
| --- | --- |
| `components.prompt.status` | `installed/missing/modified/error` 等文件状态 |
| `components.prompt.configured`、`prompt_enabled` | 历史兼容字段，说明受管顶层设置存在；解读时需同时检查有效引用字段 |
| `components.prompt.instruction_resolution` | `root/profile/unknown`，静态推导的字段来源 |
| `effective_reference_matches` | doctor/verify 总结果及 prompt 子结果中为 true/false/null；实际静态路径是否指向受管指令，未知为 null |
| `components.prompt.model_match` | true/false/null；是否与上游目标模型名相符，模型别名可能产生 false，作为提示 |
| `runtime_loaded` | 始终 null，本地工具没有检查正在运行的会话 |
| `model_tested` | 总入口固定 false，没有模型效果测试 |
| `components.prompt.warnings` | 泛化配置诊断，不输出 Provider、模型值或 profile 私有路径 |
| `components.prompt.target_models` | 来自公开上游清单的目标列表 |
| `ok` | 仅 verify 返回的布尔校验结果；不能解读为模型任务成功率 |

## 文件接口与外部来源

| 路径 | 作用 |
| --- | --- |
| `prompts/manifest.json` | 离线版本、固定上游提交、原始和部署快照摘要 |
| `prompts/upstream/<ID>.md` | 实际安装的上游快照文本，来源差异记录在清单 |
| `<codex-dir>/config.toml` | 只管理顶层 `model_instructions_file`；保留其他字段 |
| `<codex-dir>/ai-pojia-instructions.md` | 最终部署的提示词 |
| `<codex-dir>/.ai-pojia-prompt-state.json` | 版本、摘要、原字段与恢复信息 |
| `<codex-dir>/.ai-pojia-prompt-backups/` | 操作前备份 |
| `<skills-dir>/ai-pojia/` | 安装后的 Skill 文件与管理状态 |
| `<skills-dir>/.ai-pojia-backups/` | Skill 原件或卸载归档 |
| 系统应用配置目录 `ai-pojia/desktop.json` | 界面语言、选中版本、显式目录偏好，不存储启用状态 |

公开 Git 来源为 `https://github.com/MDX-Tom/gpt-instruct` 与 `https://github.com/zgx949/ai-pojia`。安装和诊断本身不发起网络请求；维护者执行 Git 获取公开源码可能联网。源码没有实现模型 HTTP 请求、登录或密码读取接口。
