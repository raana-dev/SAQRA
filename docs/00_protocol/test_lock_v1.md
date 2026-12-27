# SAQRA 测试锁定 v1（G4 作者已确认）

- 状态：**author_confirmed｜作者已于 2026-12-27T18:23:02+08:00 确认，G4 passed；尚未运行 locked_test，P5 未开始。**
- 创建时间：2026-12-27T17:33:09+08:00（Asia/Shanghai）。
- 对应机器可读锁定：docs/00_protocol/test_lock_v1.json（12,073 字节，SHA-256 2ab229e44bd347a4ce0f325a901fca6a8cac949c71c7cd99499649fc4a34381c）。
- 协议：docs/00_protocol/research_protocol.md v0.3（SHA-256 b004e43bd36abf1e0b0ef28e3b168d8caec7d65c39c659fc48e5b6bcb2e220f2），重点为 §4.3–§4.5、§5.1–§5.3、§7.4。
- 入口：作者 2026-12-27 17:10:40 明确批准进入 P4（“作者审核通过，确认进入 P4，按协议执行。”）。
- test_seen=false；locked_test 已完成 0 次，允许 1 次；P5 未开始。P4 仅用 Train 拟合、Val 评价；Validation 数值不是最终成绩。

## 1. 锁定对象与不可改项

作者于 2026-12-27T18:23:02+08:00 确认的这套规则把 **31 列特征矩阵、四方法、选中 RF 参数、拟合期、指标、稳定性方案与三档结论规则** 冻结。确认后只允许在固定的 Test 上执行一次锁定评分；不得看 Test 后回去换特征、换方法、换 RF 参数或换规则。四方法必须全部进入最终 Test，不能按 Val 结果删掉任一方法。普通 OLS 与选中 RF 在最终 Test 前用 **Train ∪ Val** 重拟；历史同月均值基线也只用 Train ∪ Val 的拟合期目标值（不是逐月扩张，不使用 Test 标签）。持续性基线不拟合，直接取同区上一个月实际观测。

## 2. 固定数据、切分与 Test 窗口

| 项目 | 固定内容 |
|---|---|
| 数据集 | data/processed/forecast_dataset.csv，1,296 行 × 35 列，SHA-256 00276f5ec56fd73cc11984967abb9808834fe41c9cb7405ce89915d0999f2483 |
| 数据版本 | dataset_version=saqra-forecast-dataset-v1；feature_version=saqra-forecast-features-v1；特征定义指纹 75a69f193277cb1c83ab497570baa7af7310b29aab550fc1faab664b01fa7910 |
| Train | 2019-01-01—2022-12-01，48 月 × 16 区 = 768 行；P4 验证唯一拟合期 |
| Val | 2023-01-01—2023-12-01，12 月 × 16 区 = 192 行；仅验证与 RF 选参 |
| Test | **2024-01-01—2025-09-01，21 月 × 16 区 = 336 行**；单次评分仅可在作者 G4 确认后执行 |
| 最终拟合期 | **Train ∪ Val：2019-01-01—2023-12-01，60 月 × 16 区 = 960 行** |
| 切分指纹 | split_version=forecast_split_manifest:0d3b6a0523761c42ea8252d98aca9c2b2adcfa1a37a0a658cfcd792e2ae922bb；清单 SHA-256 0d3b6a0523…（JSON）、589914c254…（CSV） |

## 3. 最终特征清单（恰好 31 列，顺序固定）

- 数值/派生 5 列：lag1、lag2、lag3、lag12、mean_lag1_3；其中 lag12 是同区去年同月目标值，不是尾随 12 月均值；mean_lag1_3=(lag1+lag2+lag3)/3，不含当期目标。
- 月份哑变量 11 列：month_02、month_03、month_04、month_05、month_06、month_07、month_08、month_09、month_10、month_11、month_12；参考类为 1 月（无 month_01）。
- 区县哑变量 15 列：district_Changning、district_Chongming、district_Fengxian、district_Hongkou、district_Huangpu、district_Jiading、district_Jingan、district_Jinshan、district_Minhang、district_Pudong、district_Putuo、district_Qingpu、district_Songjiang、district_Xuhui、district_Yangpu；参考类为 Baoshan（无 district_Baoshan）。
- 非特征列：target_date、district（身份）、y（目标）、split（仅元数据，不入模型）。不使用其他污染物、AQI、气象、computed S1/S2、年份、额外工业/人口/统计特征。
- 源日期严格早于目标月；所有区县同月同 split；行序不随机打乱。P4 泄漏复检 27/27 passed：对 81 cutoff×16区×31列=40,176 个特征格做未来扰动，变化 0 格；未来特征阳性对照 80 cutoff、242,176 格发生改变。

## 4. 四方法及拟合期

| 方法 | 验证期（Train→Val）规则 | 锁定 Test 最终拟合期 |
|---|---|---|
| persistence | 不拟合；同区 yhat[d,t]=lag1=y[d,t−1]，直接观测上月值 | 同左，仍不拟合；不重新调参 |
| historical_same_month_mean | 仅用 Train 的目标值计算 district×自然月的固定均值；不做逐月扩张 | 仅用 Train∪Val：2019-01-01—2023-12-01 的 district×自然月固定均值；不使用 Test 标签 |
| ols | scikit-learn LinearRegression(fit_intercept=True)，无额外正则化；同一 31 列矩阵 | 在 Train∪Val 重拟，同一公式与特征矩阵 |
| random_forest | 9 组候选全在 Train 拟合、Val 评价；n_estimators=500、random_state=42，其余为 scikit-learn 1.8.0 默认 | 用选中的 rf_d16_l1 参数在 Train∪Val 重拟；不重新筛选 |

**四方法全部进入最终 Test，不按验证结果删方法。** 选定 RF 参数：**max_depth=16，min_samples_leaf=1，n_estimators=500，random_state=42，其余 scikit-learn 1.8.0 默认参数**（候选 rf_d16_l1）。RF 选择只看 Val：主键 Val MAE 最小；并列先取较低 Val RMSE，再取较大 min_samples_leaf，再取较小 max_depth（None 当最深）。9 组候选与排名完整留在 docs/04_results/p4_rf_grid.csv 和 p4_validation.json，无删组。Val 结果：persistence MAE 5.723958 / RMSE 7.160002；historical_same_month_mean 3.900911 / 4.615248；ols 2.452512 / 3.031338；selected RF 4.609135 / 5.430030。以上仅为 Val-only 诊断，非 Test 成绩，不构成正式显著性结论。

## 5. 指标、比较对与报告口径

- 主指标 **MAE**；同时必须报告 RMSE。ΔMAE=MAE_baseline−MAE_model；ΔRMSE=RMSE_baseline−RMSE_model；相对改善=(baseline−model)/baseline×100%；baseline 为 0 时报告无法计算。
- 比较对固定：OLS 与选中 RF **各自**对 persistence、historical_same_month_mean，共 4 对。另报告四方法自身 Val 指标和全部 9 组 RF。
- 区县、自然月分组结果只作描述，不作显著性、因果、人口暴露或预测性能的过度解释。
- 现有 Val 诊断文本和表必须标 validation_only；此锁不放行把 Val 叫最终成绩。

## 6. 稳定性范围（只锁，未运行 Test）

对 Test 21 个月构造循环连续 3 月块（21 个可能起点，每块包含全 16 区）；以有放回等概率抽 7 个起点块，按抽到顺序拼接成 21 个月，重复 5,000 次，seed=42。每个重复重算模型与基线的 MAE/RMSE 及差值。报告 ΔMAE 的 2.5% 与 97.5% 分位数，称谓为 **95% 稳定性范围**，**不是正式显著性检验**，不写 p 值。

## 7. 三档结论（对每个 model—baseline 对分别判）

1. **有证据支持改善**：点估计 MAE 与 RMSE 均低于基线，且 ΔMAE 95% 稳定性范围下界（2.5% 分位）> 0。
2. **提示可能改善，但不确定**：MAE 与 RMSE 点估计均低于基线，但 ΔMAE 稳定性下界 ≤ 0。
3. **未显示改善**：其余情况（含一个指标变差）；若两指标方向相反，必须明说互相冲突，不得只挑好指标。

不得写“证明优于”或“统计显著”。指标自身与相对基线结果均按此表判定。

## 8. 作者确认、G4 通过与单次 Test 的门

- 作者于 2026-12-27T18:23:02+08:00 回复 confirmed：确认未看 Test 成绩、四方法均保留；31列特征、方法规则、选中 RF 参数/seed、验证期与最终拟合期、指标、稳定性与三档结论规则不改。
- 作者确认记录：docs/01_tracking/gates/G4.md；JSON 的 author_confirmation.status=confirmed、author_confirmed=true、confirmed_by=author。G4 已通过，P4 为 done/passed。
- 当前运行账本 12 条全是 stage=validation、status=success、worktree_dirty=1；无 locked_test；locked_test_runs_completed=0、test_seen=false。P5 仍 planned/pending，尚未开始。
- 仅在作者随后给出明确的 P5 启动指令，且 P5 准入提交后 worktree clean、全部冻结指纹不变时，才可对固定 Test 执行唯一一次 locked_test。不得重选特征/参数或重跑。
- G4 三条件：Test 答案未参与任何选择；p4_leakage_recheck 27/27 通过；协议/配置/参数/seed/特征/确认人齐全（作者已确认）。
## 9. 冻结指纹

全部文件的 sha256/bytes 以 JSON 的 file_fingerprints 为准；当前核心值：

- 研究协议 b004e43b…（33,258 B）｜study 配置 0e06dc67…｜P4 配置 f150f23d…（6,253 B）
- p4_validation.json b82e0b12…（30,796 B）｜泄漏复检 656cea3c…（22,207 B）｜RF grid fa3afe06…｜方法表 88bcd181…｜比较表 b6b9253e…｜报告 fef45c9e…
- registry.csv 0a8827b0…（14,863 B）｜modeling.py aa237364…｜experiment_log.py f7ac0fbc…｜script p04_validate_models.py 2b87764b…｜forecast_data.py d0affa78…｜data.py cde12c51…｜descriptive.py 1f644eb7…
- requirements.txt 当前 b9f43d80…（已 pin scikit-learn 1.8.0、scipy 1.18.1、joblib 1.6.0、threadpoolctl 3.8.0、cloudpickle 3.1.3）。P4 验证运行时的 requirements 快照是旧 686ea787…；这是验证后仅为锁定已安装版本而改的环境说明，模型/数据/特征/选参均未改，保留在 p4_validation.json 作历史快照。
- 数据切分与预测表指纹见 §2 及 p4_validation.json；所有验证券都可独立复算。
