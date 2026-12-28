# 安全报告指南

如果安装器写入目标目录外的文件、泄露配置或凭据、覆盖未受管文件，或发布包包含异常内容，请先私下联系维护者。普通安装错误可以通过[故障报告](https://github.com/zgx949/ai-pojia/issues/new/choose)反馈。

## 如何联系

1. 打开仓库的 [Security 页面](https://github.com/zgx949/ai-pojia/security)。如果能看到 **Report a vulnerability**，请通过该入口私下提交。
2. 如果没有这个入口，可在[公开 Issue](https://github.com/zgx949/ai-pojia/issues/new) 中只询问维护者的安全联系方式。请等到确认私密渠道后再发送细节。

私下报告时，请注明受影响的版本或提交、操作系统、Python 版本、影响范围，以及用临时目录和虚构数据复现问题的最少步骤。无需发送真实凭据或用户文件。

## 保护本地数据

- 桌面版仅保存语言、版本和自定义路径，不缓存开关状态。偏好文件分别在 Windows 的 `%LOCALAPPDATA%\ai-pojia\desktop.json`、macOS 的 `~/Library/Application Support/ai-pojia/desktop.json` 和 Linux 的 `$XDG_CONFIG_HOME/ai-pojia/desktop.json`（默认 `~/.config/ai-pojia/desktop.json`）。这些文件也可能含有用户名和工作目录。
- 安装器可能将完整的 `config.toml` 保存到 Codex 目录下的 `.ai-pojia-prompt-backups/`。Skill 归档位于 `skills/.ai-pojia-backups/`。卸载后仍可能留有备份，请按原文件的敏感程度保管。
- `--doctor --json` 的输出可能包含绝对路径。公开反馈时只摘录必要的状态和已脱敏的报错，不要上传整个 Codex 目录。
- 若密钥已经公开，请先在对应服务中撤销或轮换，再移除公开内容。
