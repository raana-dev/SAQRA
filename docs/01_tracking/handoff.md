# 换班条｜2026-12-27｜协议 v0.3；P0–P6 / G0–G6 已通过；**Phase7 准入就绪，P7 未启动**

> 先读 \`docs/01_tracking/state.json\`，再读本文件、\`docs/00_protocol/research_protocol.md\` v0.3、\`docs/01_tracking/gates/G6.md\`、\`docs/03_reviews/g6_author_confirmation.md\`、\`docs/06_environment/p7_entry_readiness.md\` 与 \`docs/07_delivery/p7_baseline_manifest.json\`；不依赖聊天记忆。Phase7 详细方案在仓库外只读输入 \`C:\Academic\DSCI_2a\phase7_preparation_plan.md\`（8a124c6c…）。

## 当前状态（唯一事实源：docs/01_tracking/state.json）

- **current_phase=P6；P6 done / gate_status=passed；G6-repro-review=confirmed，author_signed=true，confirmed_at=2026-12-27T21:54:37+08:00，confirmed_by=author。** 作者在 m05366 回复 confirmed，确认 G6 签字，并明确本轮只授权 Phase7 准入环境准备，**不进入 Phase7**。
- **P7 仍 planned / gate_status=pending，p7_started=false；** P7.entry_readiness=\`ready_not_started\`、\`P7_ENTRY_READY\`、\`entry_ready=true\`。本轮没有任何 Phase7 写作/交付（论文、README、tag 均未改/未建）。state.current_task 与 next_action 已固定为“准入完成；暂停等作者明确 Phase7 启动指令”。
- state 更新：updated_at=2026-12-27T21:58:43+08:00，24,932 B，SHA-256 \`e17fae26b272a1d02e24b9649aecbc166b498f9dba14d33f2799182e48a30fd9\`；P6 evidence 27 项；P7 evidence 6 项；blocked_by=[]、awaiting_student=[]；P0–P6 全部 done/passed，P7 planned/pending。
- 本日 G6 收尾：作者签字确认见 [g6_author_confirmation.md](../03_reviews/g6_author_confirmation.md)（SHA-256 \`7bc62eb1264e18976d4c9869b9f561965697cc84784772476d477e0e7021489b\`）；[G6.md](gates/G6.md) 已写 G6 PASSED / P6 done，保留签前历史文字未代勾。P6.2 的两处文书小更正已闭合；DOC-P6-05-01 披露缺口已由 P6.2 修订关闭。

## 本轮 Phase7 准入（仅环境/依赖/路径/冻结基线检查；未执行 Phase7）

- 入口脚本 [scripts/p07_admission_check.py](../../scripts/p07_admission_check.py)（33,834 B，SHA-256 \`d398e4728ae7de4fc458b4471812f9094cb64c898cfb9d866fda9693d5ab61ff\`）只做只读核验并生成三件准入件；它不训练、不预测、不评分、不改科学输出。
- [p7_entry_readiness.json](../06_environment/p7_entry_readiness.json) 32,986 B，SHA-256 \`e4482dae5b4e3c28011cf94193f689759415fde6913350eb0a101a2d5e0ed94e\`：outcome \`P7_ENTRY_READY\`，entry_ready=true，**p7_started=false**，test_seen=true（历史 P5 已评分一次），**28/28 检查通过，failed=[]**。
- [p7_entry_readiness.md](../06_environment/p7_entry_readiness.md) 1,553 B，SHA-256 \`1ba555d1273890eaeb4bfe95af1b23826a819f4240b366869ccc609c6018124c\`：可读摘要，含 28/28、环境/路径/基线指纹及停止线。
- [p7_baseline_manifest.json](../07_delivery/p7_baseline_manifest.json) 16,293 B，SHA-256 \`8c97c9455401cb6df29623ceca6670bda8ef1cdcc4b7ad94a52baece4caa50fb\`：baseline commit \`014228e028047ce951d0fd4334945478783e75a5\`，冻结 17 表 + 10 图 + 1 预测 = 28 个结果文件、16 个控制文件、9 个 source inputs（均 path/SHA/bytes 逐项记录）；claims 64 数据行；registry/signed-lock 状态快照。
- 32,986/1,553/16,293 B 与 SHA-256 均为本轮准入文件终版。该基线把 phase 7 admission 前的 HEAD 014228e 与 28 个科学结果固定；P7 准入提交本身是 report 的 \`git\` 字段中记录的 expected precommit worktree 状态，不改变 baseline commit。

### 28 项检查（详见 readiness JSON 的 checks）

- **AUTH01–06**：作者 G6 确认记录、P6 done/G6 passed、current_phase=P6、P7 planned/pending、P7.entry_readiness=ready_not_started、G7 pending。
- **ENV01–05**：CPython 3.12.14（\`C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe\`）；requirements 9 个精确 pin（pandas 3.0.1、numpy 2.3.5、openpyxl 3.1.5、pillow 12.3.0、scikit-learn 1.8.0、scipy 1.18.1、joblib 1.6.0、threadpoolctl 3.8.0、cloudpickle 3.1.3），全部 import 成功、origin 在环境 site-packages；pip check exit 0/no broken requirements；扫描 29 个 py，compile_errors=[]、unknown_nonstdlib_roots=[]。
- **PATH01–03**：12 个公共路径常量全部 ok/exist；所需目录存在；CJK 字体 \`C:\Windows\Fonts\msyh.ttc\` / \`msyhbd.ttc\` 存在、Pillow 可载。
- **INT01–13**：P2 validation 36/36；P4 validation 21/21（当时历史 state snapshot）+ P4 leakage 27/27；P5 results 27/27 G5_PASSED（execution_index=1、scoring_passes=1、locked_test_runs_completed=1、test_seen=true）；P6 clean rerun 19/19 reproduction_only，不第二次评分；P6 artifact 26/26 P6_ARTIFACT_RECOMPUTE_PASS；P6 env 8/8；registry 16 行 = 12 validation + 4 locked_test（全 success，locked_test worktree_dirty=0）且 16 个 run 目录；signed lock 22 项指纹中 21 一致，**唯一预期漂移 experiments/registry.csv**（signed lock 是历史快照，现有 21,008 B，SHA-256 \`4c5f70137e93fde80a7409a9ba0bca4292e7036fd62481c64642e95f46be89ba\`；expected_registry_drift_only=true）；protocol v0.3 SHA \`b004e43b…\`、plan v1.1 SHA \`8a124c6c…\` 一致；signed test lock SHA \`2ab229e4…\`；9 source inputs 哈希与 manifest 一致；claims 64 行/12 列全部非空、evidence token 全部存在；P5 单一锁定 Test 未被重跑。
- **GIT01**：baseline commit \`014228e028047ce951d0fd4334945478783e75a5\`，branch main；报告生成时有本轮的未提交准入修改（这是预期，不是把未提交状态说成 clean）。提交后须用 \`git status --porcelain\` 确认 clean。

## 测试与追踪（本轮已做）

- 新增 [tests/test_p7_admission_contract.py](../../tests/test_p7_admission_contract.py)（12,201 B，SHA-256 \`6098df8048a3a904ae265c27efd6c8a08f3a5feceb2371e0deb1e478e0903d95\`，7 项），断言 28/28、9 deps、12 路径、28 冻结结果+16 控制+9 源、registry 16、22 指纹唯一 drift、claims 64 字段完整且证据存在、G6 confirmed/P6 done/P7 planned/pending/p7_started=false、无 Phase7/无新评分边界。
- 同时把旧 P1–P6 状态断言从“P6 in_progress / G6 pending”更新为“P6 done / G6 passed”，仅改状态契约；未改数值断言、未改旧结果。**全量 unittest：72/72 OK（13.464 s，exit 0）**。
- [claims.csv](claims.csv) 由 60 数据行增至 **64 数据行**（52,600 B，SHA-256 \`260dfe616f86f5599f469e2c4c61d3754d24174f8c7181a2c0e1c52064dda0e1\`）：新增 C-P7-001..004（作者 G6 确认/仅准入不 P7；准入 28/28/环境；冻结 28 结果与指纹；G6 passed/P6 done/P7 未启动）；全部 12 字段非空。C-P7 是 SCOPE 元数据记录。
- [decisions.jsonl](decisions.jsonl) 追加 D-20261227-030（G6 作者确认→记 confirmed/P6 done，仅准入）与 D-20261227-031（Phase7 准入 28/28 后冻结基线、仍不启动）；当前 31 行，SHA-256 \`046a0ff3a68d770786a08bbe063dd49b0e8e0b178421b98d18fde03d437ef4d6\`（本文件之后写 trace，不再改本文件）。
- [trace.jsonl](trace.jsonl) 追加本轮 E-20261227-0092 起的 G6 signoff / P7 admission / tests / handoff / review 事件并刷新全部活动 path+sha（终态见 trace 最后事件的 audit；当前预期 9x events、0 stale）。**state/claims/G6/baseline 已冻结，不再改**；本轮只在本文件/decisions/trace 做题录，避免让 manifest 的控制 SHA 过期。

## 主要结果指针（P5 唯一一次 Test，未重评分）

- Test=2024-01—2025-09，21 月×16 区=336 区—月，四方法全保留。MAE/RMSE：持续性 6.497619/8.486999；历史同月均值 5.199881/6.222588；OLS 5.212253/6.136438；RF 5.453116/7.054693。
- 预注册三档：OLS/RF 对持续性 = possible_improvement_uncertain（2）；OLS 对历史同月均值（MAE/RMSE 方向冲突）、RF 对历史同月均值 = no_improvement_shown（2）；evidence_supports_improvement=0。2.5%—97.5% 稳定性范围不是正式显著性检验。不得写“证明”“显著优于”。
- 见 [p5_validation_report.md](../04_results/p5_validation_report.md)、[rq3_findings.md](../04_results/rq3_findings.md)、[gates/G5.md](gates/G5.md)、[p5_locked_test_results.json](../04_results/p5_locked_test_results.json)、[p5_postcheck_recovery.json](../04_results/p5_postcheck_recovery.json)。

## 下一步与边界

- **已暂停。等待作者明确 Phase7 启动指令。** 当前只是 Phase7 准入就绪/环境基线核验完成，**不是 P7 in_progress**，不得开始论文写作、README、复现包最终交付、tag 或任何 Phase7 交付。收到明确启动指令后按 \`phase7_preparation_plan.md\` 执行。
- 不得重跑 locked Test、不得改锁/协议/选参/结果或数字；G6 确认不是 P7 启动授权。任何进一步分析都超出本轮范围。
- 持续披露：主窗 2016-01—2025-09 117月/1,872行；2014-07—2015-12 18月/288行旧区划排除；5 个 official-silent 原值仅 [136] 标引、非官方月报直接值；16区等权非人口暴露；computed 仅 S1/S2 描述，不进特征/模型/选参/Test。

阅读顺序：handoff.md → state.json → gates/G6.md → docs/03_reviews/g6_author_confirmation.md → docs/06_environment/p7_entry_readiness.md → docs/07_delivery/p7_baseline_manifest.json → tests/test_p7_admission_contract.py → gates/G5.md。
