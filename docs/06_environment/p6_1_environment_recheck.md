# P6.1 环境与依赖复核（P6-03）

记录时间：2026-12-27T19:57:18+08:00；范围：只读环境复核／确认性复核；不重选模型、不启动 Phase6.2、不自签 G6。

结果：P6_1_ENVIRONMENT_OK；检查 8/8 通过。

## 运行环境
- Python 3.12.14（C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe）
- 平台 Windows-11-10.0.26300-SP0
- 依赖 pin 与原 P4/P5 一致；完整版本见 JSON。

## 检查

| ID | 结果 | 说明 |
|---|---|---|
| ENV01_PYTHON | PASS | Python interpreter is 3.12.14 and is the runtime used for this phase. |
| ENV02_PINS | PASS | requirements.txt has exact pins for all nine direct dependencies and installed versions equal those pins. |
| ENV03_IMPORT | PASS | All nine direct dependencies import successfully. |
| ENV04_PIP_CHECK | PASS | pip check reports no broken requirements. |
| ENV05_IMPORT_SCAN | PASS | All Python sources, scripts and tests parse; imports are stdlib, declared dependencies, saqra or local scripts. |
| ENV06_CRITICAL_PATHS | PASS | All 14 critical frozen-data and results paths exist and hash. |
| ENV07_LOCK_FINGERPRINTS | PASS | All 21 non-registry files frozen by the signed test lock are byte-unchanged; registry is the single expected ledger extension (12 validation + 4 locked_test rows). |
| ENV08_GRAPHICS_STACK | PASS | No unlisted plotting package is required: Pillow is the declared/rechecked renderer; matplotlib and seaborn are absent. |

## 边界
- 环境复核对应当前 requirements 的 9 个实际安装版本；未新增依赖，不使用其修改研究边界。
- 画图依赖 Pillow 存在；matplotlib/seaborn 未安装、未被代码导入。
- 锁定文件 22 项中 21 项字节未变；唯一预期变化为 experiments/registry.csv 从 12 个 validation 运行扩为 16 行（含 4 个 locked_test）。
- 本记录不构成作者对关键代码的审核签字；G6 仍待作者确认。

对应机器可读结果：`docs/06_environment/p6_1_environment_recheck.json`。
