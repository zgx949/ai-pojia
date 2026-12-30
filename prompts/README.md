# 提示词模板

Codex 原有 7 套模板已全部恢复到 `upstream/` 和 manifest.json。默认仍为 6.3 Astra；既有选择不变，不再为了“只留新模型”隐藏原模板。字节、来源与原有审阅移除记录沿用已保存的 gpt-instruct 固定快照。

普通用户在主窗口选择客户端、模板并开启即可。来源、哈希和模型映射只在「详情」中展示。高级 catalog.json 是额外来源索引，不再代替 Codex 的完整模板列表，也不要求普通用户先使用目录再导出。

维护时，sync_upstream.py 校验上游所有活跃发布项；sync_catalog.py 继续核对额外来源记录。只读取 Git 对象，不执行上游脚本或 AGENTS.md。Windows 可使用 --no-checkout。

[部署清单](manifest.json) · [额外来源索引](catalog.json) · [使用说明](../README.md) · [许可](../THIRD_PARTY_NOTICES.md)
