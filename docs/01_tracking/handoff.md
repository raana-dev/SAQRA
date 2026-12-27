# 换班条（handoff）｜2026-12-27｜协议 v0.3，P0–P4 与 G0–G4 通过；P5 仅准入就绪，尚未启动

> 换班先读本文件，再读 state.json、research_protocol.md v0.3 §4–§5、gates/G4.md、docs/06_environment/p5_entry_readiness.md、docs/00_protocol/test_lock_v1.md、docs/04_results/p4_validation_report.md；不依赖聊天记忆。

## 当前状态

- 作者 2026-12-27T18:23:02+08:00 回复 **confirmed**，确认 G4：**G4 PASSED、P4 done/gate passed，author_confirmed=true**。P0–P4 的 G0–G4 均已通过，G4 的确认人是作者（agent 没有自签）。
- **current_phase=P4，P5 仍 planned/pending、尚未启动。** state 的 P5.entry_readiness.entry_ready=true、outcome=P5_ENTRY_READY、p5_started=false、test_seen=false。blocked_by=[]、awaiting_student=[]；P5 正等待作者明确启动指令。本轮按作者“不进入 P5…提交 commit 后暂停”的指令停在 P5 入口。
- 作者最新要求：先确认程序运行环境、依赖与路径正确性，无风险后完成 P5 准入，**不进入 P5**；提交 message 必须为 **docs: record phase 5 entry**，然后暂停并输出、等待 P5 启动指令。
- 本轮只做了准入核验与文档/测试/追踪更新：没有重新拟合最终模型，**没有运行 locked_test、没有读取或计算任何 Test 指标**。experiments registry 仍只有 12 个 validation run、全 stage=validation/status=success，无 locked_test；lock 的 locked_test_runs_completed=0、allowed=1、test_seen=false。

## P5 准入结果（34/34 项通过，环境就绪）

- docs/06_environment/p5_entry_readiness.json（21,914 B；SHA-256 5b264ee1251bc2bb88108d6b2ea536eb06b84d554fbc94a48208279a31e5826a）：outcome P5_ENTRY_READY、entry_ready=true、p5_started=false、test_seen=false；check_totals 34/34、failed=[]；generated_at 2026-12-27T18:30:31+08:00。
- docs/06_environment/p5_entry_readiness.md（5,840 B；00961a287a9767407b0ec70f79b1af4fd1e7552c36e6f68f0aadc69e488fafcf）：可读报告，嵌入 JSON 的 SHA-256 及边界声明。
- 环境：使用 C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe，CPython 3.12.14（Windows 64bit）；sys.prefix 与纯库路径即该依赖环境，9 个 requirements pin 的 installed 版本、import 与 metadata 全一致，import origin 均在 site-packages。pip check 退出 0（No broken requirements found）；扫描 src/scripts/tests 共18个 .py，第三方 roots 仅 PIL/numpy/openpyxl/pandas/sklearn，unknown_nonstdlib_roots=[]。
- 9 个 pinned 包：pandas==3.0.1、numpy==2.3.5、openpyxl==3.1.5、pillow==12.3.0、scikit-learn==1.8.0、scipy==1.18.1、joblib==1.6.0、threadpoolctl==3.8.0、cloudpickle==3.1.3。requirements.txt 未改（256 B；b9f43d80d03891e4c71978e47fd6e69e79db9a8423764e5620fcc1024f2fa619）。
- 12 个路径常量精确指向仓库内位置且存在（主面板、P2 表/图、forecast dataset/metadata/leakage report/split manifest、registry/runs 等），所需目录和 CJK 字体存在。22 个 test_lock_v1 冻结文件的 hash 与 bytes 全部匹配（mismatches=[]），证明准入没有改数据、特征、模型或锁定设计。
- 新脚本 scripts/p05_admission_check.py（25,440 B；1056c8433c125eee929923582e75806f4f01dc3f337094b26719c9ead2e5ab90），只读检查后生成上述报告；新契约测试 tests/test_p5_admission_contract.py（8,071 B；d3e3ea7ffd804b86ba5436656f15e78aa8d66170ff146a4c23a541bcf65a1ac5）。全量 unittest **47/47 OK**（P1 11 + P2 9 + P3 10 + P4 10 + P5 7），其仅更新 P1–P4 的 state/G4 相态断言，未动任何历史数值。
- G4 作者确认已同步：docs/01_tracking/gates/G4.md（7,354 B；bc0ef8294a4c4c7c629e510be8081e9090e27d96fa95923fe730ac86790faabe）记 G4 PASSED/作者 confirmed。test_lock_v1.json（12,073 B；2ab229e44bd347a4ce0f325a901fca6a8cac949c71c7cd99499649fc4a34381c）状态 **author_confirmed**，author_confirmed=true、confirmed_by=author、confirmed_at=2026-12-27T18:23:02+08:00；test_lock_v1.md（9,231 B；c39a00c583b3424612d336a481abe9cb6adf52e726b8ebede1c42969eb36ee5b）同步。只改确认元数据，**31 特征/四方法/选中RF/指标/稳定性/三档规则/Test窗口全部未改**。
- state.json（13,113 B；57b889de758b5337f7bb2082a5d82c73e31c1b096c74e94f4fb85fb8754f0587；updated_at 2026-12-27T18:29:19+08:00）：P4 done/gate passed、G4 signoff confirmed、P5 planned/gate pending；P5 evidence 含准入 JSON/MD、p05 脚本与 P5 测试；P5.entry_readiness 写明 awaiting="explicit author P5 start instruction"。旧 claim C-P4-006/007 已更新为作者确认后的当前状态，新增 C-P5-001..004。

## P4 关闭与锁定的关键事实（仍然有效）

- P4 的 Val-only 证据未改：p4_validation 21/21、泄漏复检 27/27（81 cutoff×16区×31列=40,176 特征格 changed=0）、12 个 validation runs。Val MAE/RMSE：persistence 5.723958/7.160002；historical_same_month_mean 3.900911/4.615248；ols 2.452512/3.031338；RF(rf_d16_l1) 4.609135/5.430030；仅 Val 诊断，**不是最终 Test 成绩**。
- 四方法全保留；RF 9组全记录，按预注册规则选 rf_d16_l1（500树、max_depth=16、min_samples_leaf=1、seed=42）。最终拟合期为 Train∪Val（2019-01—2023-12，60月/960行）；Test 固定 2024-01—2025-09（21月/336行）。正式锁定的 22 个文件指纹仍全部一致。
- 唯一下一步所需的完整设计：docs/00_protocol/test_lock_v1.md（作者已确认）与 docs/00_protocol/test_lock_v1.json。不得修改 lock；Test 唯一一次、MAE主/RMSE次、21月连续3月块 7起点有放回 5000次 seed42 稳定性范围、三档结论均以 lock 为准。
- 下一步（现在不做）：**等待作者明确 P5 启动指令**。收到后先确认干净提交且锁指纹未变，再按协议 P5 以 Train∪Val 重拟四方法，对 Test 评分一次并做稳定性与 G5；当前未开始 P5，不得运行 locked_test，不得报告 Test 表现或宣称最终改善。

## 持续不变口径与披露

- 主面板 1,872 行（2016-01—2025-09，117月×16区），SHA-256 8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208；2014-07—2015-12 的18月/288行旧区划排除，不进入任何分析。16区等权不是人口暴露。
- 5 个 official-silent original 值仅 [136] 标引、非官方月报直接值：2022-04 Changning 18.4/Hongkou 24.8/Chongming 26.1、2022-06 Hongkou 20.7、2022-07 Hongkou 20.7（µg/m³）；保留原值不插值，所有下游继续披露。
- 预测特征固定 31 个（5个同区滞后派生、11个月哑变量、15个区县哑变量），目标 y 与 split 不入模；无其他污染物/AQI/气象/computed。v0.3 S1/S2 computed 仅 P2 描述，未进入特征、选择或 Test；computed 非实测。
- 当前未发生新模型拟合或 Test 评分；G4 作者确认只关闭 P4 并允许在满足上述条件后执行唯一一次 locked_test，不等于 P5 已启动或已完成。

阅读顺序：handoff.md → state.json → research_protocol.md v0.3 §4–§5 → gates/G4.md → docs/06_environment/p5_entry_readiness.md → docs/00_protocol/test_lock_v1.md → docs/04_results/p4_validation_report.md → experiments/registry.csv → trace.jsonl 末尾。
