# P5 准入就绪报告（未进入 P5）

- 判定：**P5_ENTRY_READY**；entry_ready=true；34/34 checks passed；failed=[]。
- 生成时间：2026-12-27T18:30:31+08:00（Asia/Shanghai）。
- 阶段边界：G4 已由作者确认、P4 done；P5 仍 planned/pending，**未执行 locked_test、未评分 Test、未重拟模型**。等待作者明确的 P5 启动指令。
- 本报告 JSON 的 SHA-256：5b264ee1251bc2bb88108d6b2ea536eb06b84d554fbc94a48208279a31e5826a。

## 1. 作者确认与环境边界

- 作者于 2026-12-27T18:23:02+08:00 回复 confirmed，确认 test_lock_v1 的冻结设计及唯一一次 locked_test 的许可；完整签字记录见 docs/01_tracking/gates/G4.md。
- 基线 git HEAD：0af3f80956e9d6e8a64eab2e072242005aa3d9df（main，准入开始时干净）。此报告生成时还未做本轮 entry commit；P5 locked_test 必须在提交后的干净树上再开始。
- Python 可执行文件：C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe；cpython 3.12.14。
- site-packages：C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\Lib\site-packages。
- pip 26.2.1 check：exit 0；No broken requirements found.。

## 2. 依赖实测（直接版本均与 requirements.txt 一致）

| requirement | import | installed | import路径在当前环境 site-packages |
|---|---|---|---|
| pandas==3.0.1 | pandas | 3.0.1 | True |
| numpy==2.3.5 | numpy | 2.3.5 | True |
| openpyxl==3.1.5 | openpyxl | 3.1.5 | True |
| pillow==12.3.0 | PIL | 12.3.0 | True |
| scikit-learn==1.8.0 | sklearn | 1.8.0 | True |
| scipy==1.18.1 | scipy | 1.18.1 | True |
| joblib==1.6.0 | joblib | 1.6.0 | True |
| threadpoolctl==3.8.0 | threadpoolctl | 3.8.0 | True |
| cloudpickle==3.1.3 | cloudpickle | 3.1.3 | True |

- 源文件 import 扫描：18 个 .py，含第三方根 ['PIL', 'numpy', 'openpyxl', 'pandas', 'sklearn']；未声明的非stdlib根 []。
- 绘图字体可用：C:\Windows\Fonts\msyh.ttc；C:\Windows\Fonts\msyhbd.ttc。

## 3. 路径与冻结输入

- 12项模块路径常量解析逐一一致；所需目录缺失=[]。
- test_lock file_fingerprints：22 个，全部匹配=True；mismatches=[]。
- test_lock JSON SHA-256：2ab229e44bd347a4ce0f325a901fca6a8cac949c71c7cd99499649fc4a34381c；Markdown SHA-256：c39a00c583b3424612d336a481abe9cb6adf52e726b8ebede1c42969eb36ee5b。
- 作者确认只改变 lock JSON 的 status 与 author_confirmation；其余冻结设计字段与准入前 0af3f80 提交逐项相同（由 check GATE06 核对）。
- P4 validation 21/21、leakage recheck 27/27 仍通过；registry 12条全为 validation/success，无 locked_test 或 post-test 运行。

## 4. 检查项（全部）

| id | check | passed |
|---|---|---|
| ENV01 | CPython 3.12.14 is the active interpreter | true |
| ENV02 | sys.executable exists and is the intended DSH runtime | true |
| ENV03 | requirements.txt pins all nine admitted dependencies | true |
| DEP_pandas | pandas installed and importable at pinned version | true |
| DEP_numpy | numpy installed and importable at pinned version | true |
| DEP_openpyxl | openpyxl installed and importable at pinned version | true |
| DEP_PIL | pillow installed and importable at pinned version | true |
| DEP_sklearn | scikit-learn installed and importable at pinned version | true |
| DEP_scipy | scipy installed and importable at pinned version | true |
| DEP_joblib | joblib installed and importable at pinned version | true |
| DEP_threadpoolctl | threadpoolctl installed and importable at pinned version | true |
| DEP_cloudpickle | cloudpickle installed and importable at pinned version | true |
| ENV04 | pip check reports a consistent dependency graph | true |
| ENV05 | All source/test imports are stdlib, local saqra, or the pinned stack | true |
| PATH01 | All imported path constants resolve to the intended existing project paths | true |
| PATH02 | Required project directories exist | true |
| PATH03 | The CJK regular/bold fonts used by Pillow figures are present | true |
| GATE01 | Author G4 confirmation is recorded in state as confirmed | true |
| GATE02 | Lock JSON records the same author confirmation | true |
| GATE03 | P4 is done with G4 passed; P5 remains only planned (not started) | true |
| GATE04 | No unresolved student question or blocker remains at the P5 threshold | true |
| GATE05 | The signed lock remains test_seen=false with zero completed locked_test | true |
| GATE06 | Author confirmation changed only status/author_confirmation; frozen design fields are unchanged | true |
| LOCK01 | All 22 frozen file fingerprints still match byte-for-byte | true |
| LOCK02 | 31 fixed feature columns and all four methods remain intact | true |
| VAL01 | P4 validation snapshot has 21/21 passes and no Test scoring | true |
| VAL02 | P4 leakage recheck remains 27/27 with G3_PASSED | true |
| VAL03 | The selected RF candidate and seed are exactly locked rf_d16_l1 | true |
| REG01 | Registry still has exactly the 12 prior validation runs | true |
| REG02 | Every registry row is stage=validation and status=success | true |
| REG03 | No locked_test or post-test run exists in registry or run directories | true |
| EVID01 | All state evidence paths exist on disk | true |
| GIT01 | Admission baseline is the clean 0af3f80 plan-alignment commit | true |
| GIT02 | Readiness check did not alter HEAD or branch | true |

## 5. 本轮没有做什么

- 未运行唯一一次 locked_test，未读/评分 Test 目标，未重拟四方法，未改特征/配置/数据/锁定设计，未推进 P5 状态为 in_progress。
- 下一动作：暂停，等作者明确 P5 启动指令；启动前须确认 entry commit 后 worktree clean，并保留全部锁定指纹与 test_seen=false。
