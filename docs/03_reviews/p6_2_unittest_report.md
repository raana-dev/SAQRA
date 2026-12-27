# P6.2 文档整改的自动测试报告

- 时间：2026-12-27T21:09:17+08:00（Asia/Shanghai）
- 结果：**Ran 65 tests in 13.687s — OK，exit 0**。其中 P6.1 既有 61 项全过，新增 P6.2 契约 4 项全过。
- 命令（工作目录 repository root）：`python -m unittest discover -s tests -p "test_*.py" -v`
- Python：`C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（3.12.14）。
- 新测试：`tests/test_p6_2_disclosure_revision_contract.py`（8,598 B，SHA-256 `363d6215e501859b8d914eb87f2dd9521e1f68715ec6eb42762232642d9b9ecb`）。

## 覆盖（新增 4 项）

1. P5 报告 §1.1、RQ3 第19行、P4 报告补遗三份文档均含四类强制限制披露：旧区划 18 月/288 行排除、5 个 official-silent 原值仅 [136] 标引、16 区等权非人口加权、computed 仅描述且不进预测。
2. 修订登记前后 SHA/字节正确；原 P4 报告 SHA 与 signed lock 指纹一致且未改；补遗新增；G6 仍 pending。
3. 重新 SHA-256 P5 结果 manifest 的 17 项输出（预测 1、表 8、图 4、leakage/execution/attempt/recovery 4）全部一致；唯一 Test 执行仍 execution_index=1、scoring_passes=1、4 个 locked_test run，未重跑。
4. state 仍 current_phase=P6、P6 in_progress、G6 pending、author_signed=false；Phase6.2 completed，P7 planned/pending，未自签。

这次运行只读验证文档与哈希；没有拟合、预测、bootstrap 或新评分。完整 unittest 输出由运行终端记录，本报告摘录最终计数。
