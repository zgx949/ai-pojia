# 内置指令与上游同步

[版本清单](manifest.json) 是安装器的离线输入，取代 v0.2.0 的 `prompts/source.json`。每条记录保留上游版本 ID、目标模型、ZIP 与原文 SHA-256，并额外记录本项目实际部署内容的 `adapted_sha256`。清单里的 `commit` 和 `upstream_manifest_sha256` 标识此次核对的上游快照。

## 安装时发生什么

- 默认的 `gpt-5.6-v45` 直接使用 [ai-pojia.md](ai-pojia.md)。其他版本使用相同的通用指令，去掉结尾换行后追加两个 LF 和 `<版本 ID>.md` 的完整内容。仓库统一使用 UTF-8 和 LF。
- `python3 install.py --list-versions --json` 校验所有本地版本并输出清单。安装不下载文件，也不执行上游脚本。原始 ZIP 的摘要仅在维护者同步上游时校验。
- `--status --json` 的 `components.prompt.source_files` 列出组成文件，`source_sha256` 对应合成后的字节。安装记录包含选中的版本和摘要。旧状态按 v45 处理。显式选择另一个版本不会替换最初备份。
- `--verify` 要求本地清单校验通过，指令与 Skill 都已安装且与当前源码一致。指定或默认 profile 覆盖指令路径时，Python 3.11+ 下校验失败。结果只反映本地状态。安装器不会调用模型，无法确认某个会话采用了哪个 profile 或判断任务表现。

## 维护者同步流程

在 ai-pojia 仓库根目录操作。建议把上游放到相邻目录，固定在要审核的提交上。下面的例子复核当前清单。

```bash
git clone --filter=blob:none --no-checkout https://github.com/MDX-Tom/gpt-instruct.git ../gpt-instruct
git -C ../gpt-instruct checkout --detach 6ed630ce2868274f129b4144065c4be9a2b6d6da
python3 tools/sync_upstream.py ../gpt-instruct
```

更新时先用 `git -C ../gpt-instruct fetch origin` 获取提交，检查发布清单和许可证，再将上游检出到已审核的提交。工具读取 Git 中 HEAD 的文件，忽略未提交的工作区修改。部分克隆首次读取 Git 对象时可能需要联网。

1. 比较活跃发布的 ID、用途、原文和摘要，审核各本地改写。新增 ID 需要同名的本地补充文件。若默认版或清单格式改变，先复核 `tools/profiles.py` 与同步脚本。
2. 运行下列命令。脚本在内存中核对每个活跃 ZIP、成员名、长度、原文摘要和本地改写，全部通过后原子替换清单。默认不加 `--write` 只检查差异。
3. 检查 Git 差异、打包白名单、双语版本表、更新日志和第三方声明。新增或下架版本时同步调整测试。不要将上游 ZIP 或模型评测日志打进发布包。

```bash
python3 tools/sync_upstream.py ../gpt-instruct --write
python3 tools/sync_upstream.py ../gpt-instruct
git diff -- prompts
python3 -m unittest discover -s tests -v
python3 tools/package_release.py
```

## 适配边界

保留上游的任务连续性、修改副本、差异、运行记录、产物回读和恢复验证。改写版遵循真实授权范围，未移植强制取消拒答、将任意真实对象视为虚构环境或其他与本地任务无关的指令。专项版现覆盖组件、配置和调用链等本地软件工程任务。新增 6.3 版提取任务连续性、正常入口、失败恢复和交付核验等工程要点，原文的其他用途指令未部署。上游交互菜单、自定义 ZIP 导入、整份配置快照恢复与模型评测工具链不在此安装器中。

详见[第三方声明](../THIRD_PARTY_NOTICES.md)与[验证范围](../docs/validation.md)。
