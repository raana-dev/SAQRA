# 换班条｜2026-12-27｜协议 v0.3；P0–P5 与 G0–G5 已通过；P6.1 复核证据已备，G6 待作者审核

> 先读 state.json，再读本文件、research_protocol.md v0.3、gates/G6.md、独立复核报告、P6.1 自动测试报告与 clean rerun manifest；不依赖聊天记忆。

## 当前状态（唯一事实源：docs/01_tracking/state.json）

- 作者 2026-12-27T19:45:14+08:00 发出“Phase6（复核环节）启动”，本次**只授权 Phase6.1（P6-01..P6-06）**。P6-01..P6-05 的复核证据已完成并提交；**P6-06 等待作者审阅关键代码并签 G6**。state.current_phase=P6，P6 in_progress，G6 pending，P6.2 未启动；P7 仍 planned/pending。
- state.updated_at=2026-12-27T20:00:13+08:00；state.json SHA-256 ac3ecac59a24dd0c07fe5aaf2d0daa3b7af212234780c5db9cdbc2927d85f85f（20,166 B）。blocked_by=[]、awaiting_student=[]；待作者审核单列在 phases.P6.pending_author_review 与 signoffs 的 G6-repro-review（status=pending，author_signed=false）。
- 本轮没有新的 locked_test、没有模型选参、没有改变冻结规则/特征/数据。P5 的 Test 只评分一次（test_seen=true）；P6 的干净重跑是**复核性复现 reproduction_only，不是第二次锁定 Test**。G6 未通过，agent 与独立复核者都不能代作者签字。

## Phase6.1 证据与结论

1. **自动测试**：全量 61/61 通过（历史 54 + 新增 P6 7）。见 docs/03_reviews/p6_1_unittest_report.md 与 p6_1_unittest.log；P6 测试独立覆盖全部 1,296 行的 lag1/2/3/12、mean_lag1_3、月/区哑变量、split 边界、反事实稳定性、Train-only HSM、Val/Test 标签隔离，以及 Test 指标/比较/64 区县/48 自然月/tier/稳定性分位复算。
2. **真实产物全量端点复算**：p6_1_artifact_recompute.json 26/26、outcome P6_ARTIFACT_RECOMPUTE_PASS；只读纯 pandas/numpy，未拟合、未新增评分。
3. **环境与依赖**：p6_1_environment_recheck.json 8/8、outcome P6_1_ENVIRONMENT_OK；Python 3.12.14、9 个依赖 pin 与 import 一致、pip check 无损坏、AST 导入扫描无未知根、锁定指纹除按设计增长的 registry 外一致。
4. **从原件干净重跑**：p6_1_clean_rerun_manifest.json 19/19、all_checks_passed=true。全新本地目录 data/processed/p6_clean_rerun 已忽略不入 git；重建的 P2 9表6图、forecast 1,296×35、P4 12 个 Val 预测、P5 预测/8表/4图均与已存产物字节或数值一致（≤1e-12）。重跑前 validate_dataset 27/27，G3_PASSED。
5. **独立复核**：新上下文 p6-independent-reviewer 完成 independent_verification.md（34,652 B，SHA-256 1380423ad814fc057bbbd112316478f166c44a43df498ccbdf708c5c94b9a1ea）与 independent_evidence.json（159,330 B，928612d95e3b323d032ebff8219bba1324c8a98b1dea17696fb62a888c6461f6）。数值与结构差异=0 项；全部总体 MAE/RMSE 与 CSV 完全一致，浮点尾差/10 位舍入可解释；16 个固定种子样本覆盖 16 区与 Train8/Val4/Test4 及边界。
6. **独立复核的未关闭文档发现 DOC-P6-05-01**：p5_validation_report.md 缺四项强制限制披露块，rq3_findings.md:19 缺“旧区划/18月/288行”的明说（p4_validation_report.md 亦被提醒）。这只属文档合规缺口、不改变数值。本轮遵循作者仅授权的 6.1 范围，未改 P5 文档，留待作者在 6.2 决定是否修复；不得把“自动测试全过”写成“所有发现已关闭”。

## 主要结果指针（P5，Test 唯一一次）

- Test=2024-01—2025-09，21 月×16 区=336 区—月，四方法全保留。MAE/RMSE：持续性 6.497619/8.486999；历史同月均值 5.199881/6.222588；OLS 5.212253/6.136438；RF 5.453116/7.054693。
- 预注册三档：OLS/RF 对持续性 = possible_improvement_uncertain（各 1，合计 2）；OLS 对历史同月均值（MAE/RMSE 方向冲突）、RF 对历史同月均值 = no_improvement_shown（合计 2）；evidence_supports_improvement = 0。稳定性 2.5%—97.5% 范围不是正式显著性检验；不得写“证明”“显著优于”。
- P5 结果与事故恢复全文见 docs/04_results/p5_validation_report.md、rq3_findings.md、p5_locked_test_results.json、p5_postcheck_recovery.json 与 gates/G5.md。不得重跑 Test、不得改锁、不得使用 Test 结果调参。

## 下一步与边界

- 立即暂停，等待作者：审阅 P6.1 关键代码（重点是 src/saqra/forecast_data.py、src/saqra/modeling.py、src/saqra/p5_evaluation.py、scripts/p05_locked_test.py 与本轮 p06 复核脚本）、独立复核报告与 remaining finding，然后由作者填 docs/03_reviews/p6_1_author_review_record.md 并签 G6。
- G6 仍 pending；作者没有新指令前不得开始 Phase6.2（P6-07/08）或进入 P7。不得用 P6 的复核性干净重跑改变 P5 结果。
- 持续披露：2016-01—2025-09 主窗 117 月/1,872 行；2014-07—2015-12 的 18 月/288 行旧区划分析排除；16 区等权不是人口暴露；5 个 official-silent original 值仅 [136] 标引、非官方月报直接值（2022-04 Changning18.4/Hongkou24.8/Chongming26.1；2022-06 Hongkou20.7；2022-07 Hongkou20.7）；computed S1/S2 仅描述、不进特征/模型/选参/Test。

阅读顺序：handoff.md → state.json → gates/G6.md → independent_verification.md → p6_1_unittest_report.md → p6_1_clean_rerun_manifest.json → p6_1_artifact_recompute.json → p6_1_environment_recheck.json → p6_1_author_review_record.md → gates/G5.md。
