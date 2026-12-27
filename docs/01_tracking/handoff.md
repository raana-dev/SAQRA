# 换班条（handoff）｜2026-12-27｜协议 v0.3，P0–P5 与 G0–G5 已通过；P6 等待作者明确指令

> 换班先读本文件，再读 state.json、research_protocol.md v0.3 §4–§5、docs/01_tracking/gates/G5.md、docs/04_results/p5_validation_report.md、docs/04_results/rq3_findings.md、docs/00_protocol/test_lock_v1.json、experiments/registry.csv、trace.jsonl 末尾；不依赖聊天记忆。

## 当前状态（唯一事实源：docs/01_tracking/state.json）

- 作者 2026-12-27T18:46:31+08:00 明确授权“准许进入Phase5，按协议执行”。本轮只执行 P5：**P5 done / G5 PASSED，current_phase=P5；P6 planned / pending，未启动。** blocked_by=[]、awaiting_student=[]。
- P5 的锁定 Test 已经恰好评分 **一次**，test_seen=true、locked_test_runs_completed=1；**不得重跑 locked_test、重拟合、重算 bootstrap，也不得依据 Test 结果调参或改口径**。下一个向作者汇报的里程碑是 P5 收口；P6 必须另等作者明确启动指令。
- state.updated_at=2026-12-27T19:04:48+08:00；state.json SHA-256 ea3d493920feb227d282c36a165b02b389bfff59a4c1bbda8bd89e6d083c6f09（16,155 B）。
- 主结果：docs/04_results/p5_validation_report.md（10,301 B；2b69922022062bad28b197056777877750e0ea7b48ab29f6150afdc9ba0cfc93）、docs/04_results/rq3_findings.md（9,036 B；e761bfe6fb8f4a5340ef333030e27499b715c23d0b00bfdfa06c802b6cc34096）、docs/01_tracking/gates/G5.md（5,960 B；86c622e77e344e529256142a3b5bb4cc007de86d4a2ddd3f6d176e633f8d3a24）。

## P5 唯一一次锁定 Test 结果（Test=2024-01—2025-09，21月×16区=336行）

| 方法 | MAE（主） | RMSE | n |
|---|---:|---:|---:|
| 持续性（lag1） | 6.497619 | 8.486999 | 336 |
| 历史同月均值 | 5.199881 | 6.222588 | 336 |
| OLS（带截距） | 5.212253 | 6.136438 | 336 |
| 随机森林 rf_d16_l1 | 5.453116 | 7.054693 | 336 |

- 点估计 MAE 最低是历史同月均值基线；RMSE 最低是 OLS。四方法按预注册全部保留，未因 Test 结果删去任何方法。最终重拟用 Train∪Val=2019-01—2023-12（60月/960行），31 个固定特征、seed42、sklearn1.8.0；Test 不改模型选择。
- 四组比较的 Δ=基线误差−模型误差（正=模型点估计误差更低），括号为 ΔMAE 的 2.5%/97.5% 稳定性范围；稳定性为 21起点连续3月环块、每重复有放回抽7起点拼21月×5000次 seed42。**这是稳定性范围，不是显著性检验或正式置信区间。**

| 比较 | ΔMAE（相对%） | ΔMAE 95%范围 | ΔRMSE（相对%） | ΔRMSE 95%范围 | 预注册三档 |
|---|---:|---:|---:|---:|---|
| OLS 对 持续性 | +1.285（+19.78%） | [−0.486, 3.259] | +2.351（+27.70%） | [−0.362, 5.026] | possible_improvement_uncertain：提示可能改善，但不确定 |
| OLS 对 历史同月均值 | −0.012（−0.24%） | [−1.518, 1.526] | +0.086（+1.38%） | [−1.624, 1.906] | no_improvement_shown：未显示改善（MAE/RMSE 方向冲突） |
| 随机森林 对 持续性 | +1.045（+16.08%） | [−0.836, 2.981] | +1.432（+16.88%） | [−1.201, 4.278] | possible_improvement_uncertain：提示可能改善，但不确定 |
| 随机森林 对 历史同月均值 | −0.253（−4.87%） | [−2.090, 1.323] | −0.832（−13.37%） | [−2.731, 1.172] | no_improvement_shown：未显示改善 |

- **没有一组达到 evidence_supports_improvement**；tier_counts=2 possible_improvement_uncertain + 2 no_improvement_shown。不得写“证明”“显著优于”“最终胜出”。
- 分组只作描述：p5_metrics_by_district.csv 64行（16区×4方法，每区 Test 21行）；p5_metrics_by_natural_month.csv 48行（4方法×12自然月）。1–9月各32行（2024+2025各一年），10–12月各16行（仅2024）；不要拿跨年度样本不等的月际差当模型优劣或显著性结论。区县/自然月/稳定性均不构成因果或人口暴露结论。
- 输出：结果清单 docs/04_results/p5_locked_test_results.json（44,533 B；671eb84d06f833f88acf4b1dc011b1981abdef247bf82ec5a9014dddbb847543）；预测 results/predictions/locked_test_predictions.csv 1,344行（739c39a866d0c9818267ad07a555960ae7c0ff4dfcae93cbc3967b6b34eafeef；133,364 B）；8张表在 results/rq3/tables/，4张1800×1300图在 results/rq3/figures/。8表含总体4行、比较4行、区县64行、自然月48行、稳定性摘要4行、方法重复20,000行、比较重复20,000行、block starts5,000行。

## 事故与只读恢复（务必如实保留）

- 一次性评分从 2026-12-27T18:57:40+08:00 开始（experiments/p5_locked_test_attempt.json 先独占 claim；allowed_locked_test_scoring_passes=1），完成最终重拟、四方法预测、指标、5,000次 bootstrap、8表4图与4个 locked_test run（18:57:43），execution_index=1、scoring_passes=1。随后 scripts/p05_locked_test.py 的 _post_checks 在 POST08 发生 `TypeError: 'bool' object is not iterable`（把整数比较布尔值误交给 all(...)）；原进程退出码1，没写出结果 JSON。原始18项 live preflight 只通过、逐项对象未持久化，不能声称45/45。
- 未重跑模型/预测/bootstrap。修两个整数比较后，只新增/运行只读脚本 scripts/p05_recover_postcheck.py（7d5d02f7821b42ec7ba6dd24af95e91263998d4173323fc033fc0f2225b51d83）：读取既有预测、8表、4图、execution/registry/run记录，用既有block_starts重建索引，重新执行27项后验检查（**27/27**）。恢复记录 docs/04_results/p5_postcheck_recovery.json（4,468 B；de8288dd59b4482e8b8e0d808e11da585b595fe962c58d4fde91ae904aa3db3f）status=RECOVERED_ARTIFACT_ONLY_VALIDATION；最终 docs/04_results/p5_locked_test_results.json 的 check_totals=27/27（明确不计未持久化的18项 preflight）、gate_assessment.outcome=G5_PASSED、all_conditions_passed=true。原命令 exit1 不改写成 exit0。
- 评分后仅审图发现两处呈现问题：区县图静安区名重复、稳定性数字压点/压零线；只改 src/saqra/p5_plots.py 的显示/标签位置，并用已存表重绘。分析模块 src/saqra/p5_evaluation.py 未改（a02d24448732113c7e6276fd390c3e665d440339c84c00ff645622cf03298c5b），表/预测逐字节未变。p5_plots.py 现 SHA ad68147602a5bf7f5c658ac3b1da41302323fb9041172985a0eef5899f892929；原/新图哈希已在恢复记录 post_scoring_presentation_repair 与结果 JSON 披露。
- 评分前已重跑防泄漏 dataset 检查：docs/04_results/p5_leakage_recheck.json（23,230 B；9301cd30018ef38722490d7ea8864b58f7e4c52ed22d1f55538dbaff060986e5）27/27 G3_PASSED。registry 16行=12 validation（P4）+4 locked_test success（P5）；签名 lock 的基准/选中 RF/特征/阈值均未改。scripts/p05_locked_test.py 29bb9abc… 与 src/saqra/p5_plots.py ad681… 的当前字节哈希已在 results JSON post-run fingerprint 审计说明。

## 本轮收口验证

- 全量 unittest 54/54 OK（P1 11 + P2 9 + P3 10 + P4 10 + P5准入7 + P5锁定7），历时约6秒。旧 P1–P5 契约测试只更新了已过期的 state 相态与 registry16行快照（12validation+4locked），没有修改旧数据、模型、指标或分析代码。p05_locked_test.py 后验POST08/POST09的修复只是修正验证谓词。
- 其他不可变事实：主面板1872行 sha8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208；forecast_dataset 1296×35 sha00276f5ec56fd73cc11984967abb9808834fe41c9cb7405ce89915d0999f2483；protocol b004e43b…；签名锁2ab229e4…（test_seen=false为签名时快照，不回写）；当前test_seen=true只在执行/state中体现。
- 试次与追溯：experiments/p5_locked_test_attempt.json 独占 claim、execution JSON、4个新 run目录（p5test-…-locked-test-*）和 registry 都在；不能覆盖/清理。P5 completion 后 27/27 只读恢复；G5原文见 docs/01_tracking/gates/G5.md；评审主数字回查 predictions CSV 即可从 y、pred 重算。

## 下一步与边界

- 未开始 P6、G6：current_phase=P5，P6=planned/pending、evidence=[]。等待作者审阅 P5 / 明确 P6 启动指令后，才可执行 P6 最终图表与成稿；不得重开 locked_test。
- 论文口径：RQ1/RQ2描述性（等权，非人口暴露）；RQ3是锁定 Test 的一次预测评估，稳定范围非显著、不得因果。5个 official-silent original 值（2022-04 Changning18.4/Hongkou24.8/Chongming26.1；2022-06 Hongkou20.7；2022-07 Hongkou20.7）仅[136]标引，非官方月报直接值；保留原值不插值。computed S1/S2仅P2描述补充，不进特征/模型/Test。

阅读顺序：handoff.md → state.json → research_protocol.md v0.3 §4–§5 → gates/G5.md → p5_validation_report.md → rq3_findings.md → p5_locked_test_results.json → experiments/registry.csv → trace.jsonl 末尾。
