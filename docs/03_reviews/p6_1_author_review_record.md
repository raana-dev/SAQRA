# P6.1 作者审核记录（待作者本人填写；不是签字）

- 准备人：lead_agent
- 准备时间：2026-12-27T20:00+08:00（Asia/Shanghai）
- 状态：**等待作者审阅（awaiting author review）**。author_reviewed=false；G6_signoff=pending；author_confirmed_at=null。
- 本文件只提供作者审阅入口；其中任何 checkbox 未勾选，不构成作者确认；实现 agent 和独立复核者不能代签。

## 1. 指引

先读 docs/01_tracking/handoff.md 与 state.json，再按需阅读下列关键代码/证据。对疑问请直接指出，不以“已审阅”口头记录替代。作者是签字人，独立复核者不是签字人。

## 2. 关键代码清单（供作者审阅）

| 关键文件 | 审阅关注 |
|---|---|
| src/saqra/forecast_data.py | 31 特征定义与顺序、split 时点、lag1/2/3/12 与 mean_lag1_3；无未来/跨区信息 |
| src/saqra/modeling.py | 四方法公式、历史同月均值只用拟合期、OLS 带截距、RF 固定参数与选择规则 |
| src/saqra/p5_evaluation.py | 最终拟合、误差/比较、64 区县/48 自然月、3 月环块 bootstrap（21起点/7抽/5000次/seed42）、三档规则 |
| scripts/p05_locked_test.py | 唯一评分保护、测试一次边界、指标与结果写出、后验检查 |
| scripts/p06_clean_rerun.py | 从原件到 P2/P3/P4/P5 的只读复核性重现；不写 registry/attempt、不改锁 |
| scripts/p06_artifact_audit.py, scripts/p06_environment_recheck.py | 独立算术复算与环境/依赖/路径复核 |
| tests/test_p6_review_contract.py | P6-01..03 的自动测试、反事实、标签隔离与全量复算 |

## 3. 证据入口

- docs/03_reviews/p6_1_unittest_report.md；p6_1_unittest.log
- docs/03_reviews/p6_1_clean_rerun_manifest.json；p6_1_clean_rerun_log.md；p6_1_leakage_recheck.json
- docs/03_reviews/p6_1_artifact_recompute.json/.md
- docs/06_environment/p6_1_environment_recheck.json/.md
- docs/03_reviews/independent_verification.md；independent_evidence.json
- docs/01_tracking/gates/G6.md（pending）

## 4. 作者确认事项（请作者本人勾选/填写）

- [ ] 关键代码已阅：________________（范围/疑问）
- [ ] 已理解独立复核数值/结构差异 0 项，并知道未关闭 DOC-P6-05-01。
- [ ] 对 DOC-P6-05-01 的处置意见：________________（本轮未修任何 P5 文档）。
- [ ] 是否同意继续 Phase6.2 / 是否签 G6：________________
- [ ] 其他意见：________________

作者：________________    日期时间：________________
（以上留白为待作者填写；lead_agent 未代填，G6 仍 pending。）
