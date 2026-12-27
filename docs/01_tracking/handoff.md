# 换班条（handoff）｜2026-12-27｜P1 数据体检 → G1 未通过（blocked）

> 换班先读本文件，再读 state.json、gates/G1.md 与 docs/05_data/data_quality_report.md；不依赖聊天记忆。

## 已确认

- P0 已闭环：作者 2026-12-27 13:10:04 原话「确认G0。进入phase1」；G0 passed，research_protocol.md v0.1 生效，规则未改。
- **当前 current_phase=P1，P1 status=blocked，G1 gate_status=pending（未通过，尚未取得作者裁断）。** 不进入 P2，不得建模、插值、删区、换表或把候选面板用作正式分析表。
- 状态已更正 protocol_version=0.1（此前残留 0.1-draft），协议内容未改；D-20261227-010 记录。G0 原确认不变。
- P1 的官方月报审计发现 **3 个阻塞**，已在 G1.md 变成 G1-Q1/Q2/Q3；state.awaiting_student 有 3 条。

## 目前证据

- 原件：`data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx`；327,296 bytes；SHA-256 `693a3d5d12de250ea000493727d6fa9f5e7cd01f1673a8b6c74c848618d5cdf2`；MD5 `487b070ae4892854bee198e6e50af2e5`。只读 `District-level_Data(original)` 的 PM2.5_mean；未用 computed。
- 候选面板：`data/processed/pm25_panel.csv`，2,160 行 × 5 列；SHA-256 `37d19a34e74014efe6892cd566cfebfb423d99c4fa65025cd3df62121e3539d9`；由 `scripts/p01_data_qc.py` 生成；38/38 个自动检查通过。**候选，不是已获 G1 批准。**
- 结构：135 个连续月 2014-07—2025-09，16 区，每月 16 行，每区 135 行，date×district 无重复，无数值缺失；PM2.5 min 11.8 / max 99.0 / mean 35.99615740740741 / median 34.0，单位 µg/m³。窗口计数：D_all 2160、D_full 1920、Train 768、Val 192、Test 336（算术计数，不治愈 G1-B1）。
- 逐月官方月报审计：134 月可读官方主源/同部门替代页，2,139 个官方给值全部匹配、0 不符；2015-01 官方 URL 404，只用次要镜像另核 16 值全符；**5 格官方月报未报告而 original 有值**。4 个月表头列序不同已按表头重解析，2020-03 用同部门官方替代页。2014-10 Yangpu Sources 错标 [133] 而非 [132]，数值仍与官方相符。
- 证据文件：`docs/05_data/data_quality_report.md`、`docs/05_data/provenance.md`、`docs/05_data/qc_results.json`、`docs/05_data/official_report_audit.json`；配置 `configs/study.json`，代码 `src/saqra/data.py`、`scripts/p01_data_qc.py`，测试 `tests/test_p1_data_contract.py`（尚未最终记录测试结果）。
- 追踪：decisions.jsonl 追加 D-20261227-008/009/010；state 已 blocked；本交接已重写。

## G1 三个阻塞（详见 docs/01_tracking/gates/G1.md）

1. **G1-B1 行政区划断点**：2014-07—2015-12（18 月=288 行）官方是旧静安/闸北 17 统计单位；original 只 16 行、无闸北，Jing'an 等于旧静安单列值。2016-01 起才 16 区。不得把所有行称现行 16 区或“按现行 16 区回溯”。**G1-Q1**：推荐主分析从 2016-01 起 → D_all 117 月/1,872 行、D_full 108 月/1,728 行，Train/Val/Test 不变；改动 G0 窗口须作者批准协议升版。
2. **G1-B2 官方未报的 5 格**：2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7。官方 2022-04 说三区有效天数不足未评价，2022-06/07 虹口表内“- -”。这 5 格 source 含 [136]，但 [136] 只有主页、无具体查询/快照，未独立取得；不能称官方月报直接值。**G1-Q2**：接受 original 原值并显著披露；或设缺失并按不插值原则预指定处理（需升版）；或索取 [136] 证据。
3. **G1-B3 许可**：NESDC 页面标签 CC BY-NC 4.0、链接 CC BY 4.0、页脚未经书面许可不得复制；Zenodo 记录 cc-by-4.0；论文文章 CC BY-NC-ND 4.0 不自动等于数据许可。当前保守：原件与候选面板只本地、.gitignore 排除、不公开分发。**G1-Q3**：作者确认许可依据与可否再分发范围/引用写法。

## 下一步（等作者）

1. 请作者逐项回答 gates/G1.md 的 G1-Q1、G1-Q2、G1-Q3。把其原话/时间记 decisions.jsonl（approved_by=author）；若改已确认口径，先落实协议新版本并记 protocol_change=true。
2. 按作者选择更新 config/脚本重跑 QC、逐条重核 G1，再写新的 gate 事件/state/handoff。未得裁断前不进入 P2。
3. 需要时清理 scripts/ 中 P1 临时文件并校验/提交 P1 checkpoint；保留 LICENSE、README 的会话前未提交改动不动。

## 读文件顺序

handoff.md → state.json → gates/G1.md → docs/05_data/data_quality_report.md → docs/05_data/provenance.md → trace.jsonl 末尾。
