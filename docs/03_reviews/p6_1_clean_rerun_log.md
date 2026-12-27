# P6.1 干净重跑日志（复核性复现）

**范围标记：reproduction_only / 复核性复现。** 本轮不是第二次锁定测试，不重新选模、不改特征或规则，不新增 P5 尝试记录；只从原件按已冻结流程重算，以确认核心数字与已保存产物可重现。

- 开始：2026-12-27T19:52:16+08:00；完成：2026-12-27T19:52:30+08:00；总耗时约 13.653 秒。
- 解释器：'C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe'（Python 3.12.14，Windows-11-10.0.26300-SP0）。
- 全新输出目录：'data/processed/p6_clean_rerun'（本地证据，含 row-level 派生面板，遵守原数据不公开分发边界，不入 git；下方 manifest 已记录每个文件的 SHA-256）。
- 可机读结果：'docs/03_reviews/p6_1_clean_rerun_manifest.json'；检查 **19/19** 通过，失败：无。

## 依序重算（由原始 xlsx 开始）
1. 原始 workbook 的 'District-level_Data(original)' → 2,160 行来源审计面板 → 按 D_all 选窗 2016-01—2025-09，1,872 行。与已保存主面板字节完全一致，且 288 行旧区划前缀未进主窗。
2. 从新面板重建 P2 九表六图；逐文件 SHA-256 与 'results/tables/'、'results/figures/' 对比，包含图注/强制披露和与源数据的链接。
3. 从新面板重建 1,296×35 预测数据集；重跑 validate_dataset(..., include_perturbation=True)，27/27 通过（G3_PASSED）。
4. Train(768) → Val(192) 的 12 个 P4 验证候选全部重算；预测 CSV 逐字节一致，RF 仍按预先规则选中 rf_d16_l1。
5. 用冻结的 G4 锁在 Train∪Val(960) 上复核性重拟合四方法，再对 Test(336) 做一次复核性复现；预测、总体指标、4 个比较、64 个区×法分组、48 个自然月×法分组、5000 次稳定性重抽样与 4 张 P5 图逐字节/数值一致。

## 关键结果核对
| 方法 | Test MAE | Test RMSE |
|---|---:|---:|
| 持续性基线 | 6.497619 | 8.487000 |
| 历史同月均值基线 | 5.199881 | 6.222588 |
| 普通线性回归（OLS） | 5.212253 | 6.136438 |
| 随机森林回归 | 5.453116 | 7.054693 |

- 逐文件字节一致的 P2 表：9/9；P2 图：6/6；P5 表：8/8；P5 图：4/4；P5 预测哈希：一致。
- 结论仍为预注册三档：OLS/RF 对持续性 → 「提示可能改善，但不确定」各 1；OLS/RF 对历史同月均值 → 「未显示改善」各 1；evidence_supports_improvement 0。稳定性范围不是正式显著性检验。
- 强制边界复核：主分析只用 original PM2.5，16 区等权，2016-01—2025-09，117 月；旧区划 18 月/288 行被排除；S1/S2 computed 仅为描述补充，不进特征、选参或 Test；5 个官方静默值仅 [136] 标引且已披露。

## 实现约束
- 复核性复现不写入 experiments/registry.csv，不创建 locked_test attempt，也不修改 P5 的 execution 计数。没有模型或特征选择发生变更。
- 输出文件全部在全新的本地目录，若同目录已存在，脚本仅在确认解析到指定的 data/processed/p6_clean_rerun 后清空重做。原始文件、冻结数据/配置、主要 P2/P5 参考产物未修改。
- 本轮是 P6.1；G6 仍待作者审关键代码签字，Phase6.2 未启动。

