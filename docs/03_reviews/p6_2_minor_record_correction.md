# P6.2 签字前文书瑕疵：最小更正登记

- 记录时间：2026-12-27T21:29:36+08:00（Asia/Shanghai）
- 提出者：作者（m04995，2026-12-27T21:27:39+08:00，签字前复核）
- 状态：**两项质疑成立，已最小更正；G6 仍 PENDING，author_signed=false，未进入 P7。**

## 1. state.notes 的 unittest 新增计数笔误

质疑成立。`state.json` 的 `notes` 末尾曾写“unittest新增2项”，但同一 state 的 `phases.P6.phase_6_2.unittest_new=4`、`unittest_tests_total=65`，且 [P6.2 测试报告](p6_2_unittest_report.md) 记载 65 = 61 个既有测试 + 4 个新 P6.2 契约（13.687 s，OK）。逐词更正为“unittest新增4项”；没有改任何测试计数、结果或文件时间。

## 2. claims.csv 八条 SCOPE 记录的 location 为空

质疑成立。逐行解析确认恰有 8 条 `location` 为空：`C-P6-008` 至 `C-P6-015`，且 8 条均为 `rq=SCOPE` 的过程性记录；`claim_text`、`evidence_path`、`evidence_locator`、`result_value`、`scope_and_limit` 及验证字段均非空。没有 RQ1/RQ2/RQ3 或 S1/S2 结论记录的空 location，故核心结论不依赖这些空字段。

最小修复：仅对 8 条 `location` 补可定位的文档/章节，不改 `claim_text`、结果值、范围、证据路径、核验人或验证状态。

| claim_id | location（补写后） |
|---|---|
| C-P6-008 | docs/03_reviews/p6_2_disclosure_revision.md 首表授权、状态; docs/03_reviews/p6_2_author_review_record.md §1 |
| C-P6-009 | docs/04_results/p5_validation_report.md §1.1 |
| C-P6-010 | docs/04_results/rq3_findings.md 第19行 |
| C-P6-011 | docs/04_results/p4_validation_report_addendum.md §1–§2; docs/03_reviews/p6_2_disclosure_revision.md §1 |
| C-P6-012 | docs/03_reviews/p6_2_disclosure_revision.md §3 |
| C-P6-013 | docs/03_reviews/p6_2_unittest_report.md 结果行、§覆盖 |
| C-P6-014 | docs/03_reviews/p6_2_disclosure_revision.md 首表状态; docs/01_tracking/gates/G6.md §4 |
| C-P6-015 | docs/03_reviews/p6_2_disclosure_revision.md 首表 Finding、状态; §2 |

复核：60 条 claim（不含表头）的全部 12 列均非空；按 `;` 拆分 `evidence_path` 后为 40 个去重路径 token（含 2 个 glob 模式）。所有非 glob 路径实际存在，glob `results/tables/*.csv` 展开 9 件、`results/figures/*.png` 展开 6 件。核验前后 `claim_id` 次序不变，仅 8 个 location 单元格改变。

## 3. 哈希变化与不变边界

| 文件 | 更正前 | 更正后 |
|---|---|---|
| docs/01_tracking/state.json | 22,298 B；`866310e1b760f2727fb4a1b9fc2c397ef342339cbc34e2143e5ce533b7157d75` | 22,603 B；`153fdb41b2ef473a98806547a1f333beac1523857661e0d4fd82d223958cb8d1` |
| docs/01_tracking/claims.csv | 48,889 B；`7510973140e1af652c1c97954f3fcaf3c9d3d48ed209a1becf073f34b73cbf19` | 49,465 B；`b2111a1249053d26772f71c31beecefc0d2b7a7ebc3d6ccdab3cad41366a803b` |

本次仅改上述两项文书字段并同步 handoff/决定/追踪；未改锁、协议、参数、预测、8 表、4 图或 P5 数值证据。P5 results manifest 的 17/17 项输出 SHA 仍相同，未重新评分或重跑模型。全量 unittest 仍为 65/65。G6 仍需作者本人签字。

关联：修订登记 [p6_2_disclosure_revision.md](p6_2_disclosure_revision.md)；作者审阅表 [p6_2_author_review_record.md](p6_2_author_review_record.md)。
