# P5 锁定 Test 验证报告：唯一一次评分与只读恢复

生成时间：2026-12-27T19:02:40+08:00（Asia/Shanghai）；P6.2 强制限制披露补写时间：2026-12-27T21:07:04+08:00。状态：**P5 完成，G5 PASSED**；当前 P6 复核中，未进入 P7。本报告原有数字、预测与结果文件未改；P6.2 只按作者授权补写披露与措辞，修订登记见 [P6.2 修订记录](../03_reviews/p6_2_disclosure_revision.md)。

## 0. 结论先行

- 唯一一次锁定 Test 评分为 2024-01—2025-09 的 21 个月 × 16 区 = **336 个区—月**，四方法均按预注册进入；最终重拟仅用 Train∪Val（60 月/960 行）与固定 31 列特征。没有因 Test 结果删方法、换参或改口径。
- 四方法 Test 点估计（MAE 主指标 / RMSE，µg/m³；n=336）：持续性 **6.497619 / 8.486999**；历史同月均值 **5.199881 / 6.222588**；OLS **5.212253 / 6.136438**；随机森林 **5.453116 / 7.054693**。MAE 点估计最低是历史同月均值基线，RMSE 点估计最低是 OLS。
- 预注册的 4 组比较中：**没有一组达到 `evidence_supports_improvement`**；OLS 对持续性、随机森林对持续性均为 `possible_improvement_uncertain`（提示可能改善，但不确定）；OLS 对历史同月均值、随机森林对历史同月均值均为 `no_improvement_shown`（未显示改善），其中 OLS 对历史同月均值的 MAE 与 RMSE 方向冲突。
- 稳定性范围是预注册的 circular block bootstrap 2.5%—97.5% 分位范围，**不是正式显著性检验或置信区间**；以上不构成因果结论。

## 1. 锁定输入与执行口径

- 生效协议 v0.3 SHA-256 `b004e43bd36abf1e0b0ef28e3b168d8caec7d65c39c659fc48e5b6bcb2e220f2`；作者 2026-12-27T18:46:31+08:00 以“准许进入Phase5，按协议执行”授权。
- 作者确认的 [test_lock_v1.json](../../docs/00_protocol/test_lock_v1.json) SHA-256 `2ab229e44bd347a4ce0f325a901fca6a8cac949c71c7cd99499649fc4a34381c`；[test_lock_v1.md](../../docs/00_protocol/test_lock_v1.md) 为其可读镜像。锁定配置 [p5_locked_test.json](../../configs/p5_locked_test.json) SHA-256 `e12e4f654ef9c5c61416b1f55058a53722758d9340b549de4e50d86d0ffb63f9`。
- 数据固定：[forecast_dataset.csv](../../data/processed/forecast_dataset.csv) SHA-256 `00276f5ec56fd73cc11984967abb9808834fe41c9cb7405ce89915d0999f2483`；特征定义 `75a69f193277cb1c83ab497570baa7af7310b29aab550fc1faab664b01fa7910`，31 列。
- 四方法：持续性（`yhat=lag1`，无拟合）；历史同月均值（同区×自然月的最终拟合期目标均值，非扩张窗口）；带截距普通最小二乘（无额外正则）；随机森林（Val 选中的 `rf_d16_l1`：500 树、max_depth=16、min_samples_leaf=1、random_state=42、其余 scikit-learn 1.8.0 默认）。
- 指标：MAE 主，RMSE 同时报告；`Δ = 基线误差 − 模型误差`，正数表示模型点估计误差较低；相对改善 = `Δ / 基线 × 100%`。稳定性：Test 21 个月的环形连续 3 月块，21 个起点，按固定 seed=42 有放回抽 7 个起点拼接 21 月，重复 5,000 次，重算 MAE/RMSE 与差。三档规则严格照锁：只有两指标都低于基线且 ΔMAE 的 2.5% 分位 >0 才是“有证据支持改善”；两指标都较低但下界≤0 为“提示可能改善，但不确定”；其余为“未显示改善”（方向冲突须明示）。
- 一次性证据链：experiments/p5_locked_test_attempt.json 记录 `allowed_locked_test_scoring_passes=1`、claim 时间 18:57:40；[p5_locked_test_execution.json](./p5_locked_test_execution.json) 记录 `execution_index=1`、`scoring_passes=1`、四个 `locked_test` run、`test_seen=true`、clean commit `203c940072133320e6a4672757c544a6db49ca54`。registry 共 16 行 = 12 个 validation + 4 个 locked_test success；无第二次评分。

### 1.1 强制限制披露（P6.2 按作者授权补写；适用于本报告全部结果）

以下四项限制必须与本报告的 Test 数字一并阅读；补写不改数字、预测、参数、模型或结果文件。

- **旧区划断点（已排除）**：原表 2014-07—2015-12 的 18 月/288 行是旧静安与闸北分列的 17 个统计单位口径（`original` 无闸北，`Jing'an` 为旧静安单列值），已从所有主分析中排除。现行主分析为 2016-01—2025-09 的 117 月/1,872 行；不得使用旧段，也不得把原表 2,160 行当作现行 16 区。
- **5 个官方静默值**：2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7（µg/m³）保留 `original` 原值，不插补。这些值仅 [136] 标引，非官方月报直接值；主窗 1,872 个值中 1,867 个与官方月报匹配、另 5 个为官方静默值，不能称全部值都经官方月报逐值核实。
- **16 区等权**：全市月均为每月 16 区 `original` PM2.5 的等权算术平均；不是人口、面积或经济量加权，也不是人口暴露或官方全市统计指标。
- **computed 限制**：发布方 `computed` 是重建/补齐的时空连续数据，非直接实测；仅用于 v0.3 批准的 S1/S2 描述性补充，不替换 `original` 主目标，不进入任何特征、模型、选参或 Test。S1 差值不是预测误差；S2 的 CV 不代表监测质量、因果或预测性能。

## 2. 总体 Test 点估计

| 方法 | method_id | n | MAE | RMSE |
|---|---|---:|---:|---:|
| 持续性（lag1） | persistence | 336 | 6.497619 | 8.486999 |
| 历史同月均值 | historical_same_month_mean | 336 | 5.199881 | 6.222588 |
| OLS | ols | 336 | 5.212253 | 6.136438 |
| 随机森林 rf_d16_l1 | random_forest | 336 | 5.453116 | 7.054693 |

来源：[p5_overall_metrics.csv](../../results/rq3/tables/p5_overall_metrics.csv)，由 [locked_test_predictions.csv](../../results/predictions/locked_test_predictions.csv) 的 1,344 行（4×336）重算。图：[p5_overall_error.png](../../results/rq3/figures/p5_overall_error.png)。MAE 与 RMSE 的低点属于不同方法；不据此在事后重选模型。

## 3. 四组比较、稳定性范围与三档结论

| 比较（基线→模型） | ΔMAE | 相对 MAE % | ΔRMSE | 相对 RMSE % | ΔMAE 95%稳定性范围 | ΔRMSE 95%稳定性范围 | 三档 |
|---|---:|---:|---:|---:|---|---|---|
| 持续性 → OLS | +1.285 | +19.78 | +2.351 | +27.70 | [−0.486, 3.259] | [−0.362, 5.026] | 提示可能改善，但不确定 |
| 历史同月均值 → OLS | −0.012 | −0.24 | +0.086 | +1.38 | [−1.518, 1.526] | [−1.624, 1.906] | 未显示改善（指标冲突） |
| 持续性 → 随机森林 | +1.045 | +16.08 | +1.432 | +16.88 | [−0.836, 2.981] | [−1.201, 4.278] | 提示可能改善，但不确定 |
| 历史同月均值 → 随机森林 | −0.253 | −4.87 | −0.832 | −13.37 | [−2.090, 1.323] | [−2.731, 1.172] | 未显示改善 |

- 来源：[p5_comparisons.csv](../../results/rq3/tables/p5_comparisons.csv)、[p5_stability_summary.csv](../../results/rq3/tables/p5_stability_summary.csv)、[p5_stability_comparison_replicates.csv](../../results/rq3/tables/p5_stability_comparison_replicates.csv)（20,000 行 = 4 比较×5,000）与 [p5_stability_block_starts.csv](../../results/rq3/tables/p5_stability_block_starts.csv)（5,000 行）。图：[p5_stability_ranges.png](../../results/rq3/figures/p5_stability_ranges.png)。
- OLS 对持续性：两指标点估计都更低，但 ΔMAE 与 ΔRMSE 的 2.5% 分位分别 −0.486/−0.362，≤0，故只列“提示可能改善，但不确定”。随机森林对持续性同理（下界 −0.836/−1.201）。
- OLS 对历史同月均值：ΔMAE=−0.012（相对 −0.24%，点估计略差）而 ΔRMSE=+0.086（相对 +1.38%，点估计略好），`metrics_directions_conflict=true`，按规则为“未显示改善”。随机森林对历史同月均值：两指标点估计都更差，且范围跨 0。两组均非“有证据支持改善”。
- 这与 P4 的 Val-only 排名/诊断不同，不能混用；Test 结论只来自上述一次锁定评分。表中负数区间/未达第一档不应被写成“证实改善”或“统计显著”。

## 4. 按区县、自然月的描述性分组

- 区县表 [p5_metrics_by_district.csv](../../results/rq3/tables/p5_metrics_by_district.csv) 为 16 区×4 方法 = 64 行，每组 n=21（每区全部 21 个 Test 月）。各组 MAE 的区县端点（仅描述）：持续性 6.138（Qingpu）—7.362（Songjiang）；历史同月均值 4.679（Hongkou）—5.971（Baoshan）；OLS 4.839（Hongkou）—5.607（Baoshan）；随机森林 4.787（Chongming）—6.609（Baoshan）。图：[p5_district_errors.png](../../results/rq3/figures/p5_district_errors.png)。
- 自然月表 [p5_metrics_by_natural_month.csv](../../results/rq3/tables/p5_metrics_by_natural_month.csv) 为 12 月×4 方法 = 48 行。Test 的 1—9 月各有 32 个区—月（2024、2025 两年，n_months=2），10—12 月各 16 个区—月（仅 2024，n_months=1）；不能把这些不同样本量的月直接比作模型优劣。图：[p5_month_errors.png](../../results/rq3/figures/p5_month_errors.png)。
- 分组只作描述，不预设区县/月份调参、选择或显著性检验；未用分组结果替换总体结论，不作因果或人口暴露推断。

## 5. 防泄漏、自动检查与一次性执行事故

- 评分前重新调用防泄漏检查，结果 27/27、`G3_PASSED`：见 [p5_leakage_recheck.json](./p5_leakage_recheck.json)。最终四方法在此之后才读取/评分 Test。
- **事故如实披露**：18:57:40 起的唯一评分已越过 18 项 live preflight、完成拟合/预测/5,000 次 bootstrap/表图/4 个 run 记录，并在 execution record 完成时间 18:57:43；随后 `scripts/p05_locked_test.py` 的 `_post_checks` 在 POST08 把布尔值传给 `all(...)` 引发 `TypeError: 'bool' object is not iterable`，原进程退出码 1，未写出 `p5_locked_test_results.json`。这 18 项 preflight 的逐个检查对象**没有持久化**，不能补造，也不计入 `check_totals`。
- 失败后**没有重跑模型、预测、指标或 bootstrap**。修正只把 POST08/POST09 的整数数量比较去掉误加的 `all(...)`，并新增只读恢复脚本 [p05_recover_postcheck.py](../../scripts/p05_recover_postcheck.py)：仅读取已持久化 predictions、8 张表、4 图、execution/registry/run records，用已持久化 block_starts 重建索引并复跑 27 项验证。
- [p5_postcheck_recovery.json](./p5_postcheck_recovery.json)（4,468 B，SHA-256 `de8288dd59b4482e8b8e0d808e11da585b595fe962c58d4fde91ae904aa3db3f`）记 `RECOVERED_ARTIFACT_ONLY_VALIDATION`；[p5_locked_test_results.json](./p5_locked_test_results.json)（44,533 B，SHA-256 `671eb84d06f833f88acf4b1dc011b1981abdef247bf82ec5a9014dddbb847543`）的 `verification_mode` 为 artifact-only post-check recovery，`check_totals` 为 **27/27**（27 项 recovered artifact-only postchecks，failed=[]），不是虚构的 45/45。门禁还逐条判定 `G5_PASSED`（四条件的布尔值全 true）。
- 评分后做图件审阅时修了两处纯呈现问题（Jing'an 中文标签重复、稳定性数字压线/压点），由已存表重绘；`src/saqra/p5_plots.py` SHA-256 由 `a0fb4307…` 改为 `ad681476…`，`p5_evaluation.py` 未改（`a02d2444…`），表/预测逐字节未变。恢复记录和结果 JSON 已作 `post_scoring_presentation_repair` 披露；分析逻辑未改。

## 6. 产物与边界

- 核心 manifest 在 [p5_locked_test_results.json](./p5_locked_test_results.json) 的 `outputs`：预测 1,344 行，8 表（总体 4、比较 4、区县 64、自然月 48、稳定性摘要 4、方法重复 20,000、比较重复 20,000、block_starts 5,000），4 张 1800×1300 PNG，以及 execution/attempt/recovery 指针。
- 另见 [rq3_findings.md](./rq3_findings.md) 与 [G5.md](../01_tracking/gates/G5.md)。本次之后 Test 已用过且只一次，不能再次评分或以 Test 调参；P6 必须另等作者明确指令，本报告不宣称任何最终总体研究结论或因果效果。
