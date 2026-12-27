# P6.1 自动测试报告（全量回归 + Phase 6.1 独立复核测试）

- 运行时间：2026-12-27 20:01（Asia/Shanghai）；工作树测试于本轮 P6.1 提交前。
- 起点：HEAD ba0d8ccb5f4b31d8dd838df3daf03f1440f3b47a（P5 完成、G5 PASSED，clean）。
- 解释器：C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe（Python 3.12.14），工作目录 C:\Academic\dsci_SAQRA。
- 命令：
  - python -m unittest discover -s tests -p "test_*.py" -v
- 结果：**Ran 61 tests in 13.808s — OK；退出码 0，失败 0、错误 0。**
- 原始输出：docs/03_reviews/p6_1_unittest.log（10,632 字符、67 行；SHA-256 1ca40a8a6118bf05316df02e7eddf6b9792943162828db0e5af6682109823fa0）。本报告只把该日志的全部 ok/计数读回；未重写测试日志。

## 1. 测试计数

| 测试模块 | 通过 | 说明 |
|---|---:|---|
| tests/test_p1_data_contract.py | 11 | 数据/G1 原断言不变；只更新 state 相态契约 |
| tests/test_p2_descriptive.py | 9 | P2 数值原断言不变；只更新 state 相态契约 |
| tests/test_p3_forecast_contract.py | 10 | 特征/切分原断言不变；只更新 state 相态契约 |
| tests/test_p4_validation_contract.py | 10 | 原 Val/选参/锁断言不变；合法更新 state 相态和 registry 16 行快照 |
| tests/test_p5_admission_contract.py | 7 | 原准入快照不变；只更新 state 相态/锁定 registry |
| tests/test_p5_locked_test_contract.py | 7 | 唯一评分结果、恢复/呈现披露不变；只更新 state 相态 |
| tests/test_p6_review_contract.py | 7 | 新增 P6-01..03 的独立契约测试 |
| **合计** | **61** | **失败 0、错误 0、skipped 0** |

## 2. 新增 P6 测试的实质覆盖

- 全 1,296 行独立从主面板重查 lag1/lag2/lag3/lag12、mean_lag1_3、目标 y、11 个月份哑变量（1 月参考）与 15 个区县哑变量（Baoshan 参考；Jing'an 列 district_Jingan），共 31 特征且键唯一。
- 三段边界：Train 768 行/48 月（2019-01—2022-12）；Val 192/12（2023）；Test 336/21（2024-01—2025-09）；16 区每区 81 行。
- 反事实：改 cutoff 后 ≤ cutoff 的行特征仍相同（≤1e-12）；改 2024-07 Huangpu 的 target y 不改变其特征或更早行。
- 隔离：HSM 独立按 Train 区×月均值与 Val 预测一致；Val/Test 标签大扰动后 P4 的 12 个候选预测不变，Train 768 行不受影响。
- 独立手算：从 1,344 行锁定预测重算 4 方法总体 MAE/RMSE、4 个 comparison 的 delta/relative、64 个区×法（n=21）、48 个自然月×法（1–9 月 n=32；10–12 月 n=16）、tiers（possible 2、no_improvement 2、evidence_supports 0）。
- 稳定性：从 20,000 行 comparison replicates 重算 numpy.quantile linear 2.5%/97.5% 与 tier；确认 audit 26/26、clean rerun manifest 19/19、复核性 reproduction_only 边界。
- 状态：current_phase=P6、P6 in_progress、G6 pending、evidence 非空；P5 done/G5 passed；state 含 6.1 与 6.2 的边界文字；G6 未自签。

## 3. 并行的复核检查（分别见各自 JSON；本报告不重复解释为测试）

| 检查 | 结果 | 证据 |
|---|---|---|
| P6-02 真实产物只读复算 | 26/26，P6_ARTIFACT_RECOMPUTE_PASS | docs/03_reviews/p6_1_artifact_recompute.json |
| P6-04 从原件干净重跑 | 19/19，all_checks_passed=true；reproduction_only，非第二次锁定 Test | docs/03_reviews/p6_1_clean_rerun_manifest.json |
| 重跑前泄漏校验 | 27/27，G3_PASSED | docs/03_reviews/p6_1_leakage_recheck.json |
| P6-03 环境/依赖/路径复核 | 8/8，P6_1_ENVIRONMENT_OK | docs/06_environment/p6_1_environment_recheck.json |
| P6-05 独立复核 | 数值/结构差异 0 项；DOC-P6-05-01 文档发现未关闭 | docs/03_reviews/independent_verification.md |

## 4. 解释与停止线

- 全量 61/61 证明的是本轮自动化检查通过，不宣布 G6 通过。独立复核的文档合规发现 DOC-P6-05-01（p5_validation_report.md 缺四项强制限制披露块；rq3_findings.md:19 缺旧区划/18月/288行明说）**不是自动测试失败，本轮未修复**，留 Phase6.2 由作者决定。
- 工作树是提交前状态；未执行新的 locked_test、未重新拟合/改写 P5 预测或计分、未改锁定/分析口径。P6 的 clean rerun 只在本地 data/processed/p6_clean_rerun（gitignored）内作复核性复现。
- 完整复跑命令同上；无网络依赖。测试结果 JSON 报告和 G6 待签记录：docs/01_tracking/gates/G6.md。
