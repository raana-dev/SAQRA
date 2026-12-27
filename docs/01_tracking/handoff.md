# 换班条（handoff）｜2026-12-27｜P1 数据体检闭环，G1 通过，等待进入 P2 的指示

> 换班先读本文件，再读 state.json、gates/G1.md、research_protocol.md v0.2 与 docs/05_data/data_quality_report.md；不依赖聊天记忆。

## 已确认

- P0 已闭环：作者 2026-12-27 13:10:04 原话「确认G0。进入phase1」；G0 passed。
- **作者 2026-12-27 14:50:26 裁断 G1-Q1/Q2/Q3（m00886）后，协议 v0.2 生效，P1 status=done、G1 gate_status=passed。** state.current_phase=P1，current_task=P1 完成/G1 passed，next_action=向作者报告并等待是否进入 P2。**P2 仍 planned/pending；未获作者明确指示前不开始 P2。**
- 原话：`Q1: 主分析从 2016-01 起`；`Q2: 保留 original 原值，持续披露来源限制`；`Q3: 本地分析继续，已确认公开共享，CC BY-NC 4.0`。已记 D-20261227-011/012/013、config.author_rulings、G1.md、protocol v0.2。
- 已按 v0.2 重跑 QC（46/46 通过）和 P1 契约测试（10/10 通过）；未做 P2 描述性分析、预测数据集或任何模型拟合，无插值、无删区、无换表。

## 目前数据与检查

- 原件：`data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx`；327,296 bytes；SHA-256 `693a3d5d12de250ea000493727d6fa9f5e7cd01f1673a8b6c74c848618d5cdf2`；MD5 `487b070ae4892854bee198e6e50af2e5`。只读 `District-level_Data(original)` 的 PM2.5_mean；未用 computed。
- **主分析面板** `data/processed/pm25_panel.csv`：1,872 行数据，5 列（date, year, month, district, pm25_ugm3）；SHA-256 `8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208`；2016-01-01—2025-09-01，117 个连续月×16 区；每区 117、每月 16、date×district 重复 0；PM2.5 缺失 0、min 11.8、max 78.0、mean 33.20176282051282、median 31.0、std 12.764236017187024。无 2014–2015 行。
- **原表来源审计副本** `data/processed/pm25_panel_source_audit.csv`：2,160 行（2014-07—2025-09 的 135 月×16 标签），SHA-256 `37d19a34e74014efe6892cd566cfebfb423d99c4fa65025cd3df62121e3539d9`。仅审计；前 18 月/288 行不得用于任何分析。
- v0.2 窗口实测：D_all 117/1,872；D_full 2016-01—2024-12 108/1,728；Train 2019–2022 48/768；Val 2023 12/192；Test 2024-01—2025-09 21/336。完整年 2016–2024；2025 不完整年；2016–2018 不在训练目标。
- 机器 QC `docs/05_data/qc_results.json`：46/46 passed、failed=[]；gate_assessment.outcome=G1_PASSED、state_gate_status=passed、phase_status=done、must_not_start_P2=false、blockers=[]。QC 输出与主面板/source-audit 两个 SHA 已匹配。配置 `configs/study.json` v0.2；代码 `src/saqra/data.py`、`scripts/p01_data_qc.py`；测试 `tests/test_p1_data_contract.py`。

## 必须持续披露（下游每一产物）

1. **G1-Q1 排除**：2014-07—2015-12 共 18 月/288 行官方是旧静安/闸北 17 统计单位，original 的 Jing'an 是旧静安单列不是现行 16 区。已退出全部分析窗；原件和源审计副本保留，不删、不补闸北、不插值。
2. **G1-Q2 5 格**：2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7。original 有值但可读官方月报未报告（2022-04 三区有效天数不足未评价；2022-06/07 虹口为 - -）；Sources 另列 [136]（仅平台主页，无具体查询/快照）。按 Q2 保留原值，持续写 **“仅 [136] 标引，非官方月报直接值”**，不得称全部官方月报逐值核实。
3. **G1-Q3 许可**：作者确认公开共享，以 CC BY-NC 4.0 为再利用依据；本地分析继续。原件与派生 CSV 仍仅本地，.gitignore 排除；不得扩大为无条件再分发。保留原页标签/链接/页脚冲突与 Zenodo cc-by-4.0 的历史记录，不解释成更宽许可。按 provenance 引用署名并限非商业使用。
4. **官方对照**：主窗 117 月有 1,867 个官方给值全匹配、0 不符，另有 5 个官方未报，合计 1,872。原全表 135 月为 2,139 匹配、0 不符；2015-01 官方 URL 404，仅次要镜像另核 16；2020-03 用同部门官方替代页，4 个月按表头重解析；2014-10 Yangpu Sources 标签异常仅在排除段。主窗依据 112 直接月报 + 4 表头重解析 + 1 官方替代页。
5. 2016–2024 为完整年，2025 部分年（1–9 月）不得当完整年；P1 未形成 RQ 结论，开题其余引用未全部独立复核。

## 关键追踪文件与哈希

- 协议 v0.2：`docs/00_protocol/research_protocol.md`，sha `b440bee32f038e90e62c152694678688f050f7ef69ffcb02cf54687ee3f024eb`；v0.1 原文归档 `docs/00_protocol/archive/research_protocol_v0.1.md`，sha `63a9a3b7fb0516a6ec6f126e8773f683e59d8ee2409e65a6ca351cb904126607`。G0 原确认不被改写。
- `docs/01_tracking/gates/G1.md`：passed 记录、作者原话、五项 G1 核对、历史 blocked checkpoint 汇总。`docs/05_data/data_quality_report.md`、`provenance.md` 已按 G1 passed/v0.2 重写。
- `docs/01_tracking/decisions.jsonl` 现有 13 条（末 D-20261227-013）；`state.json` 的 blocked_by/awaiting_student 均空；`docs/01_tracking/trace.jsonl` 为 append-only，且文件引用按 current-reference 约定保持当前 SHA。
- 尚未提交 Git；提交时只 stage 本次 P1 文件，**不要** stage 会话前已有改动的 LICENSE、README.md；raw xlsx 与派生 CSV 被 .gitignore 排除（原件/主面板/源审计副本只本地）。

## 下一步

向作者报告：G1 passed、P1 done、主/源审计两种行数与强制披露，等待作者指示是否进入 P2。未获明确指示前保持 P2 planned/pending。之后各阶段读 plan.md 对应段与协议 v0.2；先输出下一阶段预期的 gate 任务。

## 读文件顺序

handoff.md → state.json → gates/G1.md → research_protocol.md v0.2 → docs/05_data/data_quality_report.md → docs/05_data/provenance.md → trace.jsonl 末尾。
