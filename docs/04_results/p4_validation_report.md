# P4 验证报告：Train → Val（非最终 Test 结果）

生成时间：2026-12-27T17:27:36+08:00（Asia/Shanghai）。本报告只提供 G4 待签证据；没有对 Test 评分或运行 P5。

## 范围与指纹

- 特征表固定 31 列；Train 为 768 行/48 月，Val 为 192 行/12 月；Test 行未用于拟合、选参或评分。
- 防泄漏复核：27/27 通过，outcome=G3_PASSED；扰动改动特征格 0/40,176。
- P4 config SHA-256：f150f23ddaa64e515bbe66837d761fbd3ce547a93e9436529e27426920cd6259
- 训练入口：python scripts/p04_validate_models.py。每个候选各有一个 experiments/runs/<run_id>/ 目录，12 个 success，0 failed。

## 四个方法的 Val 结果（等权 192 行）

| method_id | candidate_id | n | MAE | RMSE |
|---|---|---|---|---|
| persistence | persistence | 192 | 5.723958 | 7.160002 |
| historical_same_month_mean | historical_same_month_mean | 192 | 3.900911 | 4.615248 |
| ols | ols | 192 | 2.452512 | 3.031338 |
| random_forest | rf_d16_l1 | 192 | 4.609135 | 5.430030 |

随机森林先按预注册规则从以下九组中选一个；其余三方法仍固定保留进入最终 Test，不能因 Val 分数删掉。

## RF 九组及其选择

| 候选 | max_depth | min_samples_leaf | Val MAE | Val RMSE | rank | selected |
|---|---|---|---|---|---|---|
| rf_d8_l1 | 8 | 1 | 4.636702 | 5.436882 | 5 |  |
| rf_d8_l2 | 8 | 2 | 4.686049 | 5.545643 | 7 |  |
| rf_d8_l4 | 8 | 4 | 4.655426 | 5.547648 | 6 |  |
| rf_d16_l1 | 16 | 1 | 4.609135 | 5.430030 | 1 | YES |
| rf_d16_l2 | 16 | 2 | 4.690344 | 5.538652 | 8 |  |
| rf_d16_l4 | 16 | 4 | 4.613515 | 5.494042 | 2 |  |
| rf_dNone_l1 | None | 1 | 4.628955 | 5.447300 | 4 |  |
| rf_dNone_l2 | None | 2 | 4.692455 | 5.543287 | 9 |  |
| rf_dNone_l4 | None | 4 | 4.614571 | 5.494907 | 3 |  |

选中候选：rf_d16_l1；Val MAE=4.609135，Val RMSE=5.430030。选择规则固定为 Val MAE 最小，再以 RMSE、min_samples_leaf、max_depth 破平；这只是调参，不是测试结果。

## 模型与两个基线的 Val 差值（只是诊断，不是 Test 或显著性结论）

| model | baseline | MAE_model | MAE_baseline | delta_MAE | relative_MAE_pct | RMSE_model | RMSE_baseline | delta_RMSE | relative_RMSE_pct |
|---|---|---|---|---|---|---|---|---|---|
| ols | persistence | 2.452512 | 5.723958 | 3.271447 | 57.153572 | 3.031338 | 7.160002 | 4.128664 | 57.662888 |
| ols | historical_same_month_mean | 2.452512 | 3.900911 | 1.448400 | 37.129778 | 3.031338 | 4.615248 | 1.583910 | 34.319073 |
| random_forest（rf_d16_l1） | persistence | 4.609135 | 5.723958 | 1.114823 | 19.476442 | 5.430030 | 7.160002 | 1.729972 | 24.161617 |
| random_forest（rf_d16_l1） | historical_same_month_mean | 4.609135 | 3.900911 | -0.708223 | -18.155332 | 5.430030 | 4.615248 | -0.814781 | -17.654114 |

正值 delta 表示模型的误差更小。所有差值和相对改善仅是 Val 描述性诊断；最终三档结论只能在锁定 Test 上应用。

## 复现与待签

- 数值产物：p4_rf_grid.csv、p4_method_validation.csv、p4_validation_comparisons.csv、p4_validation.json；自动检查 21/21 通过。
- 失败检查：无。
- 作者 G4 签字仍为 pending；未运行 locked_test，未使用 Test 指标。
