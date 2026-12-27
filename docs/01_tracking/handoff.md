# 换班条（handoff）｜2026-12-27｜协议 v0.3，P0–P3 与 G0–G3 通过；P4 验证完成，G4 待作者签字

> 换班先读本文件，再读 state.json、research_protocol.md v0.3 §4–§5、gates/G4.md、docs/04_results/p4_validation_report.md、docs/00_protocol/test_lock_v1.md；不依赖聊天记忆。

## 当前状态

- 作者 2026-12-27 17:10:40 原话“作者审核通过，确认进入 P4，按协议执行。” P4 validation 与测试锁定材料已经生成；**P4 status=in_progress、gate_status=pending；G4 待作者确认，尚未通过 G4**。P5 仍 planned/pending。
- P1 done/G1 passed，P2 done/G2 passed，P3 done/G3 passed。到 P3 为止没有拟合模型；P4 只做了 Train 拟合、Val 评价的验证，**没有运行 locked_test，也没有读取或计算任何 Test 指标**（test_seen=false、test_metrics_computed=false）。
- awaiting_student 有 G4-test-lock-author-signoff，blocked_by 有 G4-TEST-LOCK-AUTHOR-PENDING。作者必须逐项确认未看 Test、四方法全保留、test_lock_v1 冻结不改、允许唯一一次 locked_test；**agent 不得自签 G4**。作者确认前不得运行 Test、拟合最终 Test 模型或开始 P5。

## P4 产物与关键证据（路径相对仓库根）

- configs/p4_validation.json（6,253 B；SHA-256 f150f23ddaa64e515bbe66837d761fbd3ce547a93e9436529e27426920cd6259）：固定 Train fit / Val evaluate、四方法全保留、RF 9 组与并列规则；test_seen=false。
- src/saqra/modeling.py（10,994 B；aa237364…）、src/saqra/experiment_log.py（14,028 B；f7ac0fbc…）、scripts/p04_validate_models.py（33,181 B；2b87764b…）：模型定义、运行目录/账本记录器与 Validate 入口。
- docs/04_results/p4_validation.json（30,796 B；b82e0b120b7b22ea55437df17adab69fa5539e3c1d1a7518a2abfc78a8d76687）：21/21 checks passed、P4_VALIDATION_PASSED、validation_assessment；gate_assessment=G4_AWAITING_AUTHOR_SIGNOFF、agent_can_sign=false、blocked=true。
- docs/04_results/p4_leakage_recheck.json（22,207 B；656cea3c…）：G3 validate_dataset 27/27 passed、G3_PASSED；81 cutoff×16区×31列=40,176 特征格扰动 changed=0（容差 1e-12），未来扰动阳性对照有变化。
- docs/04_results/p4_method_validation.csv（446 B；88bcd181…，4方法×192 Val 行）；p4_rf_grid.csv（1,116 B；fa3afe06…，9/9 RF 候选与排序）；p4_validation_comparisons.csv（1,270 B；b6b9253e…，预注册的4对模型×基线比较）；p4_validation_report.md（3,220 B；fef45c9e…，可读表）。
- experiments/registry.csv（14,863 B；0a8827b0…）+ experiments/runs/ 的 12 个不可覆盖目录：persistence、historical_same_month_mean、ols 与9组RF，各一 run；stage=validation、status=success，每 run 有参数/seed/fingerprint/命令/日志/指标/192行 Val预测。validation runs 在未提交工作树上执行并如实标 worktree_dirty=1（wip）；最终 locked_test 必须用 clean commit。
- tests/test_p4_validation_contract.py（24,896 B；0022978a…）：10 个独立契约测试（12 runs、预测、指标与选参复算、lock/state/G4待签）。
- requirements.txt（256 B；b9f43d80…）已 pin scikit-learn==1.8.0、scipy==1.18.1、joblib==1.6.0、threadpoolctl==3.8.0、cloudpickle==3.1.3，并保留既有 pandas/numpy/openpyxl/pillow。validation 的代码快照里 requirements 为 138 B 旧快照（686ea787…，只有原4项）；这是安装依赖后的记录性 pin 变更，未改模型/特征/配置/选参。

## Val-only 结果（不是最终 Test 成绩）

| 方法 | Val MAE | Val RMSE |
|---|---:|---:|
| persistence | 5.723958 | 7.160002 |
| historical_same_month_mean | 3.900911 | 4.615248 |
| ols | 2.452512 | 3.031338 |
| random_forest（rf_d16_l1） | 4.609135 | 5.430030 |

- 预注册 4 对比较（Validation-only）：OLS vs persistence ΔMAE +3.271447（相对 +57.15%）；OLS vs historical_same_month_mean +1.448400（+37.13%）；RF vs persistence +1.114823（+19.48%）；RF vs historical_same_month_mean −0.708223（−18.16%）。高于0=比基线误差低；只是 Val 诊断，不是 Test 估计，不作显著性结论。
- 9 组 RF 固定 n_estimators=500、max_depth∈{8,16,None}、min_samples_leaf∈{1,2,4}、random_state=42，其余 scikit-learn 1.8.0 默认；全记录。按 Val MAE 最小→RMSE 较低→min_samples_leaf 较大→max_depth 较小（None当最深）的规则选中 rf_d16_l1（max_depth16、leaf1、500、seed42）。四方法（含两基线）全部保留进入最终 Test，不能按 Val 分数删方法。

## 测试锁定与下一步

- docs/00_protocol/test_lock_v1.md（8,960 B；a8e03eee…）与 test_lock_v1.json（11,785 B；4b6593c7…）已完整制备，状态 **awaiting_author_confirmation**，author_confirmed=false。冻结：31 特征顺序、四方法、RF选中参数/seed、Train-only 的 Val历史同月均值拟合期、Train∪Val 的最终拟合期、主 MAE/次 RMSE 与相对改善、21月连续3月块/7起点有放回5000次 seed42 稳定性范围（不是正式显著性）、三档结论及 Test 2024-01—2025-09 336行。
- docs/01_tracking/gates/G4.md（6,822 B；a027f5b8…）为 PENDING awaiting author；包含四项请作者确认清单、三项 G4 条件、Val表与证据。G4条件1（Test答案未参与选择）与2（泄漏检查通过）已有证据；3（版本/配置/参数/seed/确认人）前四项齐、**确认人待作者**，因此 G4 仍 pending。
- state.json（13,000 B；ae06da6aa9dda1b8ccf5fa68a4d0796b328dc4f0075287ba4b16a97bfe987cba）：P4 in_progress/gate pending、evidence16项；P5 planned/pending；awaiting_student 与 blocked_by 非空，等待作者 G4；updated_at 2026-12-27T17:34:18+08:00。
- 下一步：向作者提交 P4 证据、Val-only 结果与 test_lock_v1，并**等待作者 G4 确认**。作者确认前：不得写 author_confirmed=true，不得运行 locked_test，不得读/评分 Test，不得开始 P5。作者确认后才在 lock JSON 与 G4.md 写入作者确认时间/确认人并开始唯一一次 locked_test。

## 持续不变口径与披露

- 主面板 1,872 行（2016-01—2025-09，117月×16区），SHA-256 8bc20265…；2014-07—2015-12 的 18月/288行旧区划排除。2014–2015 不进入任何分析。
- 5 个 official-silent original 值仅 [136] 标引、非官方月报直接值：2022-04 Changning 18.4/Hongkou 24.8/Chongming 26.1、2022-06 Hongkou 20.7、2022-07 Hongkou 20.7（µg/m³）；保留原值不插值，所有下游继续披露。
- 预测表只有 31 个允许特征（5个同区滞后派生、11个月哑变量、15个区县哑变量），目标 y 与 split 不入模；无其他污染物/AQI/气象/computed。v0.3 S1/S2 computed仅P2描述，未进入特征、模型选择或Test。16区等权不是人口暴露；描述不称因果/显著；computed非实测。
- 原 PM2.5 面板、窗口、16区等权、两基线与 OLS/RF 设计未改。P4 输出一律是 Validation-only；不得称最终表现或已通过 G4。

阅读顺序：handoff.md → state.json → research_protocol.md v0.3 §4–§5 → gates/G4.md → docs/04_results/p4_validation_report.md → docs/00_protocol/test_lock_v1.md → p4_validation.json → experiments/registry.csv → trace.jsonl 末尾。
