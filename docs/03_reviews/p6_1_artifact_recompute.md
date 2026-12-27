# P6.1 真实产物独立复算报告（只读审计）

- 生成：2026-12-27T19:54:27+08:00；purpose_tag：**reproduction_only**。
- 结果：**26/26** 通过，失败：无。
- 输入：已保存的真实 P1/P2/P3/P4/P5 产物；本脚本不调用生产 saqra 运算函数、不拟合模型、不重评分、不改文件。
- 可机读：'docs/03_reviews/p6_1_artifact_recompute.json'（其中逐项记录 observed 数值与检查结果）。

## 检查摘要

- PASS **AR01_PANEL_STRUCTURE** — main panel 1872 unique rows, 117 months, 16 districts, no missing
- PASS **AR02_PANEL_HASH** — frozen main panel hash unchanged
- PASS **AR03_CITY_MEAN_RECALC** — 117 city monthly means recomputed as equal-weight mean across 16 districts
- PASS **AR04_TRAILING12_RECALC** — trailing 12-month means are rolling 12-month means; first 11 are blank, 106 are defined
- PASS **AR05_ANNUAL_MEANS_RECALC** — nine complete-year means recomputed from 2016-2024 only
- PASS **AR06_NATURAL_MONTH_STATS_RECALC** — 12 natural-month distributions: 144 obs each, min/max/quartiles/median/mean recomputed from 2016-2024
- PASS **AR07_DISTRICT_LONGTERM_RECALC** — 16 district long-term means use 108 months each (2016-2024), sorted by unrounded value; top/bottom recomputed
- PASS **AR08_DISPERSION_RECALC** — all 117 monthly range=max-min, population SD(ddof=0), CV=SD/mean independently recomputed
- PASS **AR09_S1_RECALC** — S1 117-month computed-vs-equal-weight delta and four summary measures independently recomputed; described as descriptive not forecast error
- PASS **AR10_S2_RECALC** — all 63 S2 CV cells and 7 units recomputed from district computed 2016-2024: district-year 12-month mean then 16-district SD(ddof=0)/mean
- PASS **AR11_DATASET_KEYS_SPLITS** — forecast dataset 1296 unique target_date x district rows: Train768/Val192/Test336, 16 districts each
- PASS **AR12_ALL_LAG_RECONSTRUCTION** — all 1,296 rows: lag1/2/3/12 independently matched to same-district PM2.5 1/2/3/12 calendar months earlier (no cross-district or target-month use)
- PASS **AR13_MEAN_AND_TARGET** — all rows: mean_lag1_3=(lag1+lag2+lag3)/3 matches, y matches original same district/month exactly; no imputed target
- PASS **AR14_P4_VALIDATION_METRICS** — four saved Val-only method metrics independently recomputed from saved 192 rows per method (Train fit only); all match
- PASS **AR15_P4_RF_RULE** — all nine RF candidates scored; Val-MAE/RMSE->larger leaf->smaller depth rule picks rf_d16_l1
- PASS **AR16_P5_PREDICTION_GRID** — P5 saved predictions: exactly 4x336, 21 months x 16 districts x four methods; Test only
- PASS **AR17_P5_OVERALL_METRICS** — all four Test MAE/RMSE independently from 3,024 y_true-y_pred rows match saved P5 overall table (n=336 each)
- PASS **AR18_P5_COMPARISONS_DELTA** — four pre-registered delta=baseline-model, relative percentages and point-direction flags independently recomputed
- PASS **AR19_P5_DISTRICT_GROUPS** — all 64 district x method group metrics (16 districts x 4) independently recomputed from saved Test predictions; n=21 each
- PASS **AR20_P5_NATURAL_MONTH_GROUPS** — all 48 natural-month x method groups independently recomputed; Jan-Sep n=32 (2 years), Oct-Dec n=16 (1 year) and not directly comparable as model superiority
- PASS **AR21_P5_STABILITY_REPLICATES** — 5,000-replicate x four-method and four-comparison tables: each comparison delta equals baseline minus model MAE/RMSE in the same replicate
- PASS **AR22_P5_STABILITY_QUANTILES_TIERS** — 2.5/97.5 percentiles via linear quantile and 5.3 tier classification independently recomputed for all four comparisons
- PASS **AR23_P5_BLOCK_STARTS_SEED** — saved 5,000x7 block start indices equal NumPy default_rng(42).integers(0,21,size=(5000,7))
- PASS **AR24_P5_OUTPUT_MANIFEST_HASHES** — saved P5 result manifest hashes for all eight tables and four figures verify against bytes on disk
- PASS **AR25_CLAIMS_EVIDENCE_AND_LIMITS** — all current claims link to an existing artifact (including semicolon/glob lists) and carry non-empty scope/limit; wording strength retained
- PASS **AR26_NO_NEW_TEST_SELECTION** — this audit reads already-saved P4/P5 results only and creates no new model, parameter choice, feature or second scoring claim

## 边界
- 本审计确认的是已保存真实产物内的一致性和可复算性；不构成第二次锁定 Test，也不以 Test 结果改变模型、特征、阈值或三档标签。
- 唯一评分的两档 2 possible_improvement_uncertain + 2 no_improvement_shown 与 0 evidence_supports_improvement 未改。稳定性范围不是显著性检验。
- 本报告不能代替作者（学生）关键代码审查和 G6 签字；G6 仍 pending，Phase6.2 未启动。

