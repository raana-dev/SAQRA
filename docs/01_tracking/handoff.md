# 换班条｜2026-12-27｜协议 v0.3；P0–P5 与 G0–G5 已通过；P6.1 证据与 P6.2 文档整改完成，**G6 待作者签**

> 先读 state.json，再读本文件、research_protocol.md v0.3、gates/G6.md、P6.2 修订登记、独立复核报告、P6.2 测试报告与 P6.1 clean rerun manifest；不依赖聊天记忆。

## 当前状态（唯一事实源：docs/01_tracking/state.json）

- state.current_phase=P6，P6 in_progress，G6 pending，P7 仍 planned/pending；**G6 未通过，agent/独立复核者都不能代签**。author_signed=false，P6.2 作者审阅记录 checkbox 空白。
- state.updated_at=2026-12-27T21:29:36+08:00；state.json 22,603 B，SHA-256 `153fdb41b2ef473a98806547a1f333beac1523857661e0d4fd82d223958cb8d1`；P6 evidence 26 项；blocked_by=[]、awaiting_student=[]。待作者审核在 phases.P6.pending_author_review 与 signoffs 的 G6-repro-review（status=pending，author_signed=false）。
- 授权沿革：2026-12-27T19:45:14+08:00 作者授权 Phase6.1；Phase6.1 证据已备并提交。2026-12-27T21:04:08+08:00 作者确认 Phase6.1 进度，并**仅授权 Phase6.2 文档整改**：补写统一强制限制披露、重登修订；不改数字/预测/参数/结果，不重新评分、调参或新增模型；不是 G6 签字。
- 没有新的 locked_test；P5 的 Test 只评分一次（test_seen=true）；P6 的干净重跑是复核性复现 reproduction_only，不是第二次锁定 Test。不得重跑唯一 Test 或调参。

## Phase6.2 整改（作者 m04739，21:04:08）

- 新 [P6.2 修订登记](../03_reviews/p6_2_disclosure_revision.md) / [机读 JSON](../03_reviews/p6_2_disclosure_revision.json)：revision P6.2-DOC-001，status remediation_completed_pending_author_G6_review；四项披露检查通过，17/17 P5 输出 SHA 未变；G6 pending、author_signed=false、p7_started=false。
- [P5 报告](../04_results/p5_validation_report.md) 新增 §1.1 强制限制披露（适用于全报告）：旧区划/5 official-silent/16区等权/computed 四项。原报告 SHA-256 `2b699220…` → `8764bced…`，10,301 → 12,014 B。
- [RQ3](../04_results/rq3_findings.md) 第19行补齐“2014-07—2015-12 的 18 月/288 行、17 个旧统计单位口径已排除；主窗 2016-01—2025-09 的 117 月/1,872 行”的明说，并统一四项限制披露。`e761bfe6…` → `3dbffc2e…`，9,036 → 9,689 B。
- **P4 原报告因 signed lock 指纹冻结，未直接改**：[p4_validation_report.md](../04_results/p4_validation_report.md)（`fef45c9e…`）和 [p4_validation.json](../04_results/p4_validation.json)（`b82e0b12…`）仍在 [test_lock_v1.json](../00_protocol/test_lock_v1.json) 的 22 项指纹内。新增 [p4_validation_report_addendum.md](../04_results/p4_validation_report_addendum.md)（3,250 B，`c1b0221c…`）与原报告一起阅读，补齐同一四项，重申原报告是 G4 confirmed 前历史快照。
- 统一披露全文要点：① 2014-07—2015-12 的 18 月×16=288 行旧静安/闸北 17 统计单位口径不得用于分析，主窗 117 月/1,872 行；② 5 个 official-silent original 原值保留不插补，仅 [136] 标引、非官方月报直接值（2022-04 Changning 18.4/Hongkou 24.8/Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7 µg/m³）；③ 16 区等权，非人口/面积/经济量加权，非人口暴露或官方全市统计；④ computed 为发布方重建/补齐、非直接实测，仅 v0.3 的 S1/S2 描述性补充，不替换 original，不进特征/模型/选参/Test，S1 差非预测误差、S2 CV 非监测质量/因果/预测性能。
- 不变性：无拟合、预测、bootstrap、再评分。P5 results manifest 的 17 项输出逐项 SHA 一致；P4 原报告/validation JSON、锁、协议、prediction/8表/4图均未改；唯一 Test 仍 execution_index=1、scoring_passes=1、4 个 locked_test runs。
- 自动测试：**65/65 OK**（61 个 P6.1 既有 + 4 个新 P6.2 契约；13.687 s）；见 [p6_2_unittest_report.md](../03_reviews/p6_2_unittest_report.md)。新契约 `tests/test_p6_2_disclosure_revision_contract.py`（SHA-256 `363d6215…`）。
- 签字前文书更正（作者 2026-12-27T21:27:39+08:00，m04995）：`state.notes` 的“unittest新增2项”为笔误，已改“4项”；`claims.csv` 的 C-P6-008..015 八条 SCOPE 记录补全 location（原为空；其余字段未改，核心 RQ1–RQ3 不受影响）。详见 [p6_2_minor_record_correction.md](../03_reviews/p6_2_minor_record_correction.md)。两项质疑均成立；G6 仍 pending。
- 待作者：[P6.2 审阅记录](../03_reviews/p6_2_author_review_record.md) 未填写、未代签。作者需确认四项限制披露完整、本轮只改文档、没有改数字/预测/参数/结果，并签 G6（通过／补充／不通过）。

## Phase6.1 证据摘要（保留；历史发现 DOC-P6-05-01 已由上述 P6.2 修订回应，待作者验收关闭）

1. 独立复核 [independent_verification.md](../03_reviews/independent_verification.md)（34,652 B，`1380423a…`）与 [independent_evidence.json](../03_reviews/independent_evidence.json)（159,330 B，`928612d9…`）数值/结构差异 0 项；总体 MAE/RMSE 与 CSV 完全一致，舍入/分位差已解释；16 固定种子样本覆盖 16 区及 Train8/Val4/Test4 与 6 边界。原发现 DOC-P6-05-01 是 P6.1 当时未关闭的文档缺口，已由 6.2 整改，不是数值问题。
2. 真实产物只读复算 26/26（`p6_1_artifact_recompute.json`，outcome P6_ARTIFACT_RECOMPUTE_PASS）；环境 8/8（`p6_1_environment_recheck.json`）。
3. 从原件干净重跑 manifest 19/19（`p6_1_clean_rerun_manifest.json`，all_checks_passed=true）；重跑前 validate_dataset 27/27 G3_PASSED；重建 P2 9表6图、forecast 1,296×35、P4 12 Val 预测、P5 预测/8表/4图与已存产物字节或数值一致（≤1e-12）。产物在已忽略的 data/processed/p6_clean_rerun（本地不入 git）。
4. P6.1 原 61/61 自动测试（历史 54 + P6 7）现在含在 65/65 全量运行中；P6 测试覆盖 1,296 行特征、split、反事实、HSM Train-only、Val/Test 隔离、Test 指标/比较/64 区县/48 自然月/tier/稳定性分位复算。

## 主要结果指针（P5，Test 唯一一次）

- Test=2024-01—2025-09，21 月×16 区=336 区—月，四方法全保留。MAE/RMSE：持续性 6.497619/8.486999；历史同月均值 5.199881/6.222588；OLS 5.212253/6.136438；RF 5.453116/7.054693。
- 预注册三档：OLS/RF 对持续性 = possible_improvement_uncertain（2）；OLS 对历史同月均值（MAE/RMSE 方向冲突）、RF 对历史同月均值 = no_improvement_shown（2）；evidence_supports_improvement=0。2.5%—97.5% 是稳定性范围、不是正式显著性检验；不得写“证明”“显著优于”。
- P5 结果与 POST08 事故/只读恢复详见 [p5_validation_report.md](../04_results/p5_validation_report.md)、[rq3_findings.md](../04_results/rq3_findings.md)、[p5_locked_test_results.json](../04_results/p5_locked_test_results.json)、[p5_postcheck_recovery.json](../04_results/p5_postcheck_recovery.json)、[gates/G5.md](gates/G5.md)。

## 下一步与边界

- 立即暂停，等待作者审阅 P6.2 修订与三份报告/补遗，填 [p6_2_author_review_record.md](../03_reviews/p6_2_author_review_record.md) 并签 G6。作者确认前 G6 仍 pending，不开始 P7。
- 不得重跑 locked Test、不得改锁、不得用 Test 结果调参；不得为了“过门”改写结果或数字。P6.2 无任何新模型/新评分。
- 持续披露主窗 2016-01—2025-09 117月/1,872行；2014-07—2015-12 18月/288行旧区划排除；5 静默值仅 [136] 标引非官方月报直接值；16区等权非人口暴露；computed S1/S2 描述、不进预测。

阅读顺序：handoff.md → state.json → gates/G6.md → p6_2_disclosure_revision.md → p6_2_author_review_record.md → p6_2_unittest_report.md → independent_verification.md → p6_1_clean_rerun_manifest.json → p6_1_artifact_recompute.json → p6_1_environment_recheck.json → gates/G5.md。
