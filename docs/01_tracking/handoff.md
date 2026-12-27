# 换班条（handoff）｜2026-12-27｜P0 闭环 → P1 数据体检

> 换班先读本文件，再读 state.json、gates/G0.md 与 research_protocol.md；不依赖聊天记忆。

## 已确认

- 作者 2026-12-27 13:10:04 在会话中回复：**「确认G0。进入phase1」**。G0 六项边界全部确认（依据：gates/G0.md §4）。
- G0 passed → P0 done → **current_phase=P1，P1 in_progress**；awaiting_student 已清空。
- `docs/00_protocol/research_protocol.md` 已从 0.1-draft 生效为 **v0.1 生效版**；任何口径变化必须新增版本并写 decisions.jsonl。
- 决策 D-20261227-007 记录本次确认；trace 追加 E-20261227-0013（kind=gate）；P0 通过后的版本已提交。
- P0 未取数、未写分析代码、未拟合模型；未改 proposal.md；未动会话前已有的 LICENSE、README.md 未提交改动。

## 目前证据

- research_protocol.md v0.1 生效版：10 节（RQ、数据边界、描述公式、预测设计、指标三档、角色、阶段卡、停止条件、引用、未核实事项）；sha256 63a9a3b7fb0516a6ec6f126e8773f683e59d8ee2409e65a6ca351cb904126607。
- state.json：P1 in_progress / G1 pending；P0 done/gate passed；P2–P7 planned；effort_pct 合计 100%。
- gates/G0.md：passed，含六项确认与作者原话。
- 三份规范 SHA-256 记在 protocol §9.1。

## 下一步（P1 数据体检）

1. 找 NESDC 官方数据页、DOI 与配套说明；登记网址、数据版本、下载日期、许可、署名/引用要求。
2. 原件只读保存 data/raw/ 并记 SHA-256；核验区县 original 表、PM2.5 月均单位、字段、16 区名、2014-07—2025-09 连续 135 月；查清行政区划是否按现行 16 区回溯、original 是否被重建或补齐。
3. 完整性与合理性检查（2,160 行、16×135、主键唯一、缺失/非数值/负值/异常量级/区划不一致）；异常只标记追查，不自动删。
4. 生成 data/processed/pm25_panel.csv（第 3.1 节标准列，固定类型排序单位；不覆盖原件、不填补缺失）。
5. 写 docs/05_data/data_quality_report.md、provenance.md、机器可读检查结果，并提交 G1。G1 不过就停，不插值/不删区/不换表/不先跑模型。

## 读文件顺序

handoff.md → state.json → gates/G0.md → research_protocol.md → 最近 trace.jsonl。
