# 安全报告指南

如果安装器写入目标目录外的文件、泄露配置或凭据、覆盖未受管文件，或发布包包含异常内容，请先私下联系维护者。普通安装错误可以通过[故障报告](https://github.com/zgx949/ai-pojia/issues/new/choose)反馈。

## 如何联系

1. 打开仓库的 [Security 页面](https://github.com/zgx949/ai-pojia/security)。如果能看到 **Report a vulnerability**，请通过该入口私下提交。
2. 如果没有这个入口，可在[公开 Issue](https://github.com/zgx949/ai-pojia/issues/new) 中只询问维护者的安全联系方式。请等到确认私密渠道后再发送细节。

私下报告时，请注明受影响的版本或提交、操作系统、Python 版本、影响范围，以及用临时目录和虚构数据复现问题的最少步骤。无需发送真实凭据或用户文件。

## 保护本地数据

- 桌面版仅保存语言、版本、自定义路径和自动检查更新偏好，不缓存开关状态。偏好文件分别在 Windows 的 `%LOCALAPPDATA%\ai-pojia\desktop.json`、macOS 的 `~/Library/Application Support/ai-pojia/desktop.json` 和 Linux 的 `$XDG_CONFIG_HOME/ai-pojia/desktop.json`（默认 `~/.config/ai-pojia/desktop.json`）。这些文件也可能含有用户名和工作目录。
- 安装器可能将完整的 `config.toml` 保存到 Codex 目录下的 `.ai-pojia-prompt-backups/`。Skill 归档位于 `skills/.ai-pojia-backups/`。卸载后仍可能留有备份，请按原文件的敏感程度保管。
- `--doctor --json` 的输出可能包含绝对路径。公开反馈时只摘录必要的状态和已脱敏的报错，不要上传整个 Codex 目录。
- 若密钥已经公开，请先在对应服务中撤销或轮换，再移除公开内容。

## 应用更新检测

更新检查仅访问固定仓库 zgx949/ai-pojia 的 GitHub 公共 Release API，不读取或发送认证、Codex 配置或提示词。默认验证 HTTPS 证书，拒绝 HTTP 重定向，限制响应大小、设置网络超时。发布说明作为普通文本显示，不执行 Markdown、HTML 或脚本。发布页地址从已验证版本号与固定仓库路径重建。

检查为提示功能，不下载、执行或自动替换可执行文件。遇到限流、超时或无公开 Release 时，更新状态保持未知而非误报最新。可关闭自动检查，手动入口仍保留。

## 原生客户端指令

除 Codex 原有管理器外，新增客户端适配器只写其固定指令文件及同目录的 ai-pojia 恢复记录，不读取或写入 API Key、Provider 和模型配置。原内容备份可能包含私人规则，应留在本地；公开问题反馈不要上传整个备份。手改文件或链接路径会中止写入，目录锁冲突不强行移除。导入的模板只是文本，不执行其中脚本；导入人应确认文件使用权限。
