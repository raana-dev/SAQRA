# P5 事实备忘｜RQ3：锁定 Test 的下一月预测表现

| 字段 | 值 |
|---|---|
| 状态 | P5 完成，G5 通过（agent evidence gate）；P6.2 依作者授权补写强制披露（2026-12-27T21:07:04+08:00），未进入 P7 |
| 协议 / 锁定 | v0.3；[test_lock_v1.json](../00_protocol/test_lock_v1.json)（作者 2026-12-27T18:23:02+08:00 confirmed；P5 授权 18:46:31） |
| Test | 2024-01—2025-09，21 月 × 16 区 = 336 个区—月；唯一一次评分，`test_seen=true` |
| 最终拟合 | Train∪Val，2019-01—2023-12，60 月 / 960 行；31 列冻结特征；四方法全留 |
| 证据 | [p5_locked_test_results.json](./p5_locked_test_results.json)（27/27 recovered postchecks，G5_PASSED）；[p5_locked_test_execution.json](./p5_locked_test_execution.json) |

> **一句话。** 在唯一一次锁定的 336 个 Test 区—月上，持续性基线的 MAE 最高；历史同月均值基线有最低的 MAE 点估计，OLS 有最低的 RMSE 点估计。按预注册三档，对持续性的 OLS 与随机森林仅属“提示可能改善，但不确定”，对历史同月均值的两组为“未显示改善”；**没有一组达到“有证据支持改善”**。这不是正式显著性检验，也不是因果结论。

## 0. 口径与不能越过的边界

- 目标是上海 16 区下一月 `PM2.5_mean` 月均。所有指标基于同一份冻结 Test 的 336 行预测（16 区各 21 个月，等权区—月），单位为 µg/m³。Test 与 Val 的结果不得混用。
- MAE 是主指标，RMSE 同时报告；`Δ = 基线 − 模型`，正值表示模型误差更低；相对改善 = `Δ / 基线 × 100%`。MAE/RMSE 越低越好。
- 稳定性是预注册的 circular block bootstrap：21 个月起点，连续 3 月块；seed=42 有放回抽 7 个起点拼 21 月，重复 5,000 次。报告的是 Δ 的 2.5%/97.5% 分位范围，**不是正式置信区间或显著性检验**。
- 三档规则：两指标点估计都低于基线且 ΔMAE 的 2.5% 分位 >0 → `evidence_supports_improvement`；两指标都较低但此下界≤0 → `possible_improvement_uncertain`；其余 → `no_improvement_shown`（指标方向相反须明示）。
- 固定口径：31 个特征仅为同区历史 lag1/lag2/lag3/lag12/mean_lag1_3、月份 11 哑变量和 15 区县哑变量；不使用其他污染物/AQI/气象/computed，不插值。**旧区划断点**：原表 2014-07—2015-12 的 18 月/288 行是旧静安与闸北分列的 17 个统计单位口径（`original` 无闸北，`Jing'an` 为旧静安单列值），已排除且不补算，不得进入任何主分析或预测；现行主分析为 2016-01—2025-09 的 117 月/1,872 行。5 个 official-silent original 值（2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7）保留原值、不插补；这些值仅 [136] 标引，非官方月报直接值。16 区等权不是人口、面积或经济量加权，也不是人口暴露或官方全市统计指标；computed 是发布方重建/补齐的时空连续数据，非直接实测，仅用于 v0.3 的 S1/S2 描述性补充，不替换 original 主目标，不进入特征、模型、选参或 Test。所有误差结果仍是该样本这一口径下的描述性预测评估，不作因果、人口暴露、显著性或监测质量解释。

## 1. 四方法 Test 总分（点估计）

| 方法 | method_id | n | MAE | RMSE |
|---|---|---:|---:|---:|
| 持续性（lag1） | persistence | 336 | 6.497619 | 8.486999 |
| 历史同月均值 | historical_same_month_mean | 336 | 5.199881 | 6.222588 |
| 普通线性回归（OLS，带截距） | ols | 336 | 5.212253 | 6.136438 |
| 随机森林（rf_d16_l1） | random_forest | 336 | 5.453116 | 7.054693 |

来源：[p5_overall_metrics.csv](../../results/rq3/tables/p5_overall_metrics.csv)（4 行，n=336）；图：[p5_overall_error.png](../../results/rq3/figures/p5_overall_error.png)。按 MAE 点估计：历史同月均值 < OLS < 随机森林 < 持续性；历史同月均值与 OLS 的 MAE 差只有 0.012372。按 RMSE 点估计：OLS < 历史同月均值 < 随机森林 < 持续性。不能因 Test 点估计排名做事后换模型或重选参；四方法按锁定全部报告。

## 2. 四组与基线比较、稳定性范围与三档判定

| 比较（基线 → 模型） | ΔMAE | 相对 MAE % | ΔRMSE | 相对 RMSE % | ΔMAE 95%稳定性范围 | ΔRMSE 95%稳定性范围 | 三档判定 |
|---|---:|---:|---:|---:|---|---|---|
| 持续性 → OLS | +1.285 | +19.78 | +2.351 | +27.70 | [−0.486, 3.259] | [−0.362, 5.026] | `possible_improvement_uncertain`：提示可能改善，但不确定 |
| 历史同月均值 → OLS | −0.012 | −0.24 | +0.086 | +1.38 | [−1.518, 1.526] | [−1.624, 1.906] | `no_improvement_shown`：未显示改善（`metrics_directions_conflict=true`） |
| 持续性 → 随机森林 | +1.045 | +16.08 | +1.432 | +16.88 | [−0.836, 2.981] | [−1.201, 4.278] | `possible_improvement_uncertain`：提示可能改善，但不确定 |
| 历史同月均值 → 随机森林 | −0.253 | −4.87 | −0.832 | −13.37 | [−2.090, 1.323] | [−2.731, 1.172] | `no_improvement_shown`：未显示改善 |

- 数值来源：[p5_comparisons.csv](../../results/rq3/tables/p5_comparisons.csv)、[p5_stability_summary.csv](../../results/rq3/tables/p5_stability_summary.csv)。重复样本见 [p5_stability_method_replicates.csv](../../results/rq3/tables/p5_stability_method_replicates.csv)（20,000 行）与 [p5_stability_comparison_replicates.csv](../../results/rq3/tables/p5_stability_comparison_replicates.csv)（20,000 行）；抽样块起点见 [p5_stability_block_starts.csv](../../results/rq3/tables/p5_stability_block_starts.csv)（5,000 行）。图：[p5_stability_ranges.png](../../results/rq3/figures/p5_stability_ranges.png)。
- **OLS 对持续性**：MAE 与 RMSE 的点估计都较低（相对改善 +19.78%/+27.70%），但 ΔMAE 与 ΔRMSE 的 2.5% 分位分别为 −0.486/−0.362（均≤0），所以只是“提示可能改善，但不确定”，不得写成已经证实改善或显著改善。**随机森林对持续性**同理：ΔMAE/RMSE 的下界为 −0.836/−1.201。
- **OLS 对历史同月均值**：MAE 点估计略差（−0.012，−0.24%），RMSE 点估计略好（+0.086，+1.38%）；方向冲突，按锁定规则为未显示改善，两个稳定性范围都跨 0。**随机森林对历史同月均值**：两个点估计均更差（−0.253/−0.832），范围也跨 0，为未显示改善。
- 因此四组比较中没有 `evidence_supports_improvement`。该门禁结论不是说“所有模型都差”：点估计上三组对持续性/混合方向有好有差，但没有任何一组通过预注册的证据门槛；“未显示改善”也不等于证明无效。

## 3. 按区县与自然月的描述性分组（不是总体结论）

区县表 [p5_metrics_by_district.csv](../../results/rq3/tables/p5_metrics_by_district.csv) 为 16 区×4 方法 = 64 行，组内 n_rows=21、n_months=21。每方法的区县 MAE 最小/最大端点（仅描述）：

| 方法 | 区县 MAE 最低（区，MAE） | 区县 MAE 最高（区，MAE） |
|---|---|---|---|
| persistence | Qingpu，6.138 | Songjiang，7.362 |
| historical_same_month_mean | Hongkou，4.679 | Baoshan，5.971 |
| OLS | Hongkou，4.839 | Baoshan，5.607 |
| random_forest | Chongming，4.787 | Baoshan，6.609 |

来源：[p5_metrics_by_district.csv](../../results/rq3/tables/p5_metrics_by_district.csv)，图 [p5_district_errors.png](../../results/rq3/figures/p5_district_errors.png)。这些是同一区 21 个月误差的描述性汇总，不作显著性或优劣区裁断。

自然月表 [p5_metrics_by_natural_month.csv](../../results/rq3/tables/p5_metrics_by_natural_month.csv)（目标月份分组）为 12 月×4 方法 = 48 行：1—9 月各 n_rows=32（2024、2025 两年；n_months=2），10—12 月各 n_rows=16（仅 2024；n_months=1）。样本覆盖不同，不能把月误差直接当模型优劣或显著性比较。方法各自 MAE 的最小—最大自然月为：持续性 2.153（8 月）—21.000（12 月）；历史同月均值 1.200（12 月）—8.000（1 月）；OLS 2.886（10 月）—8.365（5 月）；随机森林 1.239（10 月）—9.625（1 月）。图：[p5_month_errors.png](../../results/rq3/figures/p5_month_errors.png)。

## 4. 验证、事故与复现指针

- 评分前防泄漏 [p5_leakage_recheck.json](./p5_leakage_recheck.json) 为 27/27、G3_PASSED；[p5_locked_test_results.json](./p5_locked_test_results.json) 的 27/27 是唯一评分完成后的 artifact-only 恢复后验检查。
- **必须保留事故披露**：一次性评分完成并已落盘预测、表图和 run 记录后，原进程在 POST08 因布尔值误传 `all(...)` 发生 `TypeError: 'bool' object is not iterable` 而退出 1；原始 18 项 preflight 未逐项持久化，真实保存的 `check_totals` 只有 27/27 postchecks，不能写成 45/45。没有重跑 fit/predict/bootstrap；只修正验证谓词并由 [p05_recover_postcheck.py](../../scripts/p05_recover_postcheck.py) 只读重算 verifier。详见 [p5_validation_report.md](./p5_validation_report.md) 和 [p5_postcheck_recovery.json](./p5_postcheck_recovery.json)。
- 评分后仅做呈现层 QA：修复 Jing'an 名称重复和稳定性标签布局，由已存表重绘 4 图；表/预测未改，分析逻辑 `p5_evaluation.py` 未改。该修复已写入恢复/结果 JSON，不能冒充评分前设计。
- 预算与停止边界：P5 唯一一次 Test 已用；不得再次评分或据 Test 调参。P6 需作者另行明确指令；本轮未开始 P6，本文件不作最终研究总体结论。
