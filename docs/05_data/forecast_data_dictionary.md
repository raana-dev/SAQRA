# P3 预测数据集数据字典｜上海 16 区 PM2.5 下一自然月一步预测

- 状态：**P3 已交付，G3 passed**；尚未进入 P4，未拟合模型、未计算预测指标。
- 协议：`docs/00_protocol/research_protocol.md` v0.3，§4.1–4.2、§4.5；配置版本 p1-20261227-v0.3。
- 数据集：`data/processed/forecast_dataset.csv`（1,296 行 × 35 列，150,769 字节，UTF-8/LF，SHA-256 00276f5ec56fd73cc11984967abb9808834fe41c9cb7405ce89915d0999f2483）。
- 机器可读字典：`docs/05_data/forecast_dataset_metadata.json`（20,354 字节，SHA-256 58f8253165133d430027595eed5ed7b82b58f6108939922087ad34ca4fbd9062）；本字典是口读说明，若有冲突以 metadata、脚本与自动报告为准。
- 数据版本：dataset_version **saqra-forecast-dataset-v1**；feature_version **saqra-forecast-features-v1**；特征定义指纹 **75a69f193277cb1c83ab497570baa7af7310b29aab550fc1faab664b01fa7910**。

## 1. 一行是什么

- 一行 = 一个 **行政区 × 目标自然月**。目标月用该月首日 `target_date`（YYYY-MM-01）表示；不是观测日期，也不是预测日期。
- 目标月：2019-01-01 至 2025-09-01，连续 81 个自然月 × 16 区 = **1,296 行**；每月恰 16 行、每区恰 81 行。
- 主键：`(target_date, district)`，无重复；无合并非月、无跨月缺失行、无 2014–2015 旧区划段、无 2025-10 后外推。
- 行序：`target_date` 月序升序，月内按 `config.district_order` 的固定顺序（Huangpu, Jing'an, Xuhui, Changning, Putuo, Hongkou, Yangpu, Baoshan, Minhang, Pudong, Jiading, Jinshan, Songjiang, Fengxian, Qingpu, Chongming）排列；未随机打乱。
- 表内缺失格 0；未填补、未插值、未删行。`y` 是已观测的目标标签，**不是特征**；预测的 yhat 尚未在 P3 生成。

## 2. 35 列合同与列顺序

CSV 列顺序固定为：

`target_date, district, y, lag1, lag2, lag3, lag12, mean_lag1_3, month_02, month_03, month_04, month_05, month_06, month_07, month_08, month_09, month_10, month_11, month_12, district_Changning, district_Chongming, district_Fengxian, district_Hongkou, district_Huangpu, district_Jiading, district_Jingan, district_Jinshan, district_Minhang, district_Pudong, district_Putuo, district_Qingpu, district_Songjiang, district_Xuhui, district_Yangpu, split`

- **身份/时间 2 列**：`target_date`（ISO 日期字符串，月初）、`district`（英文固定区名）。
- **目标 1 列**：`y`（数值，µg/m³），即该区该目标月的 original PM2.5 月均浓度。
- **特征 31 列，仅限 §3 清单**：5 个时序派生特征 + 11 个月份哑变量 + 15 个区县哑变量；不含任何其他列。
- **仅元数据 1 列**：`split`（Train/Val/Test）；由目标月窗口确定，为工作表/切分审计列，**不是模型特征**，不可传入 P4 模型。
- 合计 2 + 1 + 31 + 1 = **35 列**；`target_date` 和 `district` 为标识列，作对照合并键而非数值特征；`y` 不是特征。

## 3. 特征清单（逐项的定义、单位与源日期）

设目标区 d、目标自然月 t；所有浓度来自同区 `original` PM2.5 主面板（µg/m³）。

| 列 | 角色/类型 | 精确定义 | 特征源月 |
|---|---|---|---|
| `lag1` | float 特征 | 同区前一自然月 PM2.5，`y[d,t−1]` | t−1 |
| `lag2` | float 特征 | 同区前 2 个自然月 PM2.5，`y[d,t−2]` | t−2 |
| `lag3` | float 特征 | 同区前 3 个自然月 PM2.5，`y[d,t−3]` | t−3 |
| `lag12` | float 特征 | 同区**去年同月**的 PM2.5，`y[d,t−12]`；不是过去 12 个月均值 | t−12 |
| `mean_lag1_3` | float 特征 | `(lag1 + lag2 + lag3) / 3`，仅前三个自然月，绝不含目标月 | 由 t−1 至 t−3 派生 |
| `month_02` … `month_12` | 11 个 int8 0/1 特征 | `month_MM = 1` 当且仅当 `target_date` 的自然月为 MM（MM=02..12）；1 月为参考，无 `month_01` 列 | 目标月类别，事先固定 |
| `district_Changning` … `district_Yangpu` | 15 个 int8 0/1 特征 | 列名对应行政区时为 1，否则为 0（完整列名见 §2）；Baoshan 为参考，无 `district_Baoshan` 列 | 目标区类别，事先固定 |

- **完整 5 个数值/派生特征**：`lag1, lag2, lag3, lag12, mean_lag1_3`。
- **完整 11 个月份列**：`month_02, month_03, month_04, month_05, month_06, month_07, month_08, month_09, month_10, month_11, month_12`。
- **完整 15 个区县列**：`district_Changning, district_Chongming, district_Fengxian, district_Hongkou, district_Huangpu, district_Jiading, district_Jingan, district_Jinshan, district_Minhang, district_Pudong, district_Putuo, district_Qingpu, district_Songjiang, district_Xuhui, district_Yangpu`。`Jing'an` 的列名去撇号后为 `district_Jingan`；`district` 列本身仍保留 `"Jing'an"` 原文。
- 按月份与行政区做成 0/1 哑变量，只为带截距 OLS 的可识别与统一矩阵；编码只依赖目标月/区名，不依赖 y。
- **不得把任何其他量加入模型矩阵**：年份、其他污染物、AQI、气象、额外窗口统计、S1/S2 computed 或任何其派生量都未做特征。原始 y、`target_date` 的数值序、`split` 也不作特征。

### 3.1 源日期与合法历史

- 每个特征的源自然月都**严格早于** `target_date`（提前 1、2、3、12 个自然月），同时区匹配；任何特征都不看当月 y 或未来月。
- 对 2019-01 首个目标月：`lag1=2018-12`、`lag2=2018-11`、`lag3=2018-10`、`lag12=2018-01`，均早于目标月且在主面板（2016-01 起）内；特征历史可早于 Train 目标窗。
- `lag12` 与“过去 12 个月均值/滚动均值”不同；`mean_lag1_3` 只含 lag1–lag3。
- 时间单位按月历算（月相减），不是行数偏移；同一区每月有且仅有一个目标行，因此按月对齐与按同区行对齐一致。

## 4. 类别参考与哑变量约定

- **月份参考类 = 1 月**：1 月的 `month_02..month_12` 全为 0；2 月 `month_02=1`，其余 month 列 0，依此类推；无 `month_01`。
- **行政区参考类 = Baoshan**。固定区名清单按 Unicode 码点升序：Baoshan, Changning, Chongming, Fengxian, Hongkou, Huangpu, Jiading, Jing'an, Jinshan, Minhang, Pudong, Putuo, Qingpu, Songjiang, Xuhui, Yangpu；首项 Baoshan 为参考，无 `district_Baoshan`。
- 非参考区的区县哑变量恰有一个 1；Baoshan 的全部 15 个区县哑变量全为 0（全零不是缺失）。
- P4 使用同一张 31 列矩阵：OLS 保留截距并对 month、district 各去掉参考类；随机森林也使用同一矩阵，参考类表现为对应哑变量全 0。不得为两个模型各改一套列。本 P3 未拟合任何模型。

## 5. 固定切分清单

切分只依 `target_date` 的固定窗口：同日 16 区同 split；不随机分配、不拆同月；`random_state_used_in_P3=null`。`random_state=42` 只为协议规定的 P4 随机森林预留，不是特征也未用于 P3 切分。

| split | 目标月起 | 目标月止 | 月数 | 行数 |
|---|---|---|---:|---:|
| Train | 2019-01-01 | 2022-12-01 | 48 | 768 |
| Val | 2023-01-01 | 2023-12-01 | 12 | 192 |
| Test | 2024-01-01 | 2025-09-01 | 21 | 336 |
| 合计 | 2019-01-01 | 2025-09-01 | 81 | 1,296 |

- `docs/05_data/forecast_split_manifest.csv`（1,296 行 × 3 列，31,707 字节，SHA-256 589914c2547b813689c2d2aef2cfe37db127747fc6e871d02501c5a16669c376）逐行给出 `target_date,district,split`，与数据集同三列逐行全等。
- `docs/05_data/forecast_split_manifest.json`（1,525 字节，SHA-256 0d3b6a0523761c42ea8252d98aca9c2b2adcfa1a37a0a658cfcd792e2ae922bb）记录分配规则、月数、行数及 manifest/dataset 指纹。

## 6. 缺失、来源限制与持续披露

- 全表 1,296×35 无数值缺失、无重复、无非有限值、无负浓度或零浓度；无需也不得插补。
- P1 裁断保留的 5 个 official-silent original 值仍在目标 y 及其作合法滞后时出现：2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7（µg/m³）。必须写 **“仅 [136] 标引，非官方月报直接值”**，保留原值未插补。不得称全部来自逐项可读的官方月报或直接实测。
- 2014-07—2015-12 的 18 月/288 行旧 17 统计单位区划段已从全部分析排除；预测表的目标与滞后源也不得越回该段。主面板 1,872 行 SHA-256 8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208。
- v0.3 的 computed S1/S2 系列只是 P2 描述补充，为发布方重建/补齐、非直接实测；**从未作为本表的特征、目标、特征源、切分依据或任何 P4 选择输入**。computed_used_as_forecast_input=false。
- 16 区等权/PM2.5 月均是分析样本口径，不是人口加权暴露或官方全市统计；本表只构造下一步预测的训练/评价行，不作因果、暴露或显著性声明。

## 7. 自动契约与泄漏检查入口

- 自动报告 `docs/05_data/p3_leakage_report.json`（24,398 字节，SHA-256 699e375ff42f59da46877b9525cda6eeadef5fdf26d3fdd647f48b6996849aec）：**27/27 checks，G3_PASSED**，3 个 G3 条件全 true，blocked=false。
- 关键检查：S01–S04 约束与特征白名单；B01–B10 行数/日期/键/切分/行序/缺失/边界；L01–L06 逐 lag 源日期与 y 精确对齐、lag12 语义、均值；C01–C04 月份和区县哑变量逐行；P01 全 81 个 cutoff 扰动；F01–F02 本阶段 0 模型拟合、0 验证/测试指标、测试标签不用于选模型。
- **P01 扰动**：对 81 个目标月分别作为 cutoff，把面板中 `date >= cutoff` 的全部 PM2.5 改为 `x*2.75+137` 后重建。每个 cutoff 月 16×31=496 个特征格，共 40,176 格，**changed=0**（绝对容差 1e-12；最大表观差 7.105e−15，来自 CSV 浮点回读；容差前有 369 格 ~1e−14 级表示噪声）。同期 y 均恰改 16 行；未来月特征改变，80 个 cutoff 有感、242,176 格变更（证非空转）。无失败 cutoff。
- 复跑：`python scripts/p03_build_forecast_dataset.py` 依固定配置生成表、元数据、manifest、报告（退出 0 才可继续；当前产物指纹已冻结，不改动）。契约测试 `tests/test_p3_forecast_contract.py`；模块 `src/saqra/forecast_data.py`。P4 读训练/验证标签前必须再次运行自动泄漏检查并由 G3 通过。

## 8. P4 前冻结的 P3 边界

- 当前 `modeling_status`：p3_models_fitted=0；p3_validation_or_test_metrics_computed=false；test_labels_used_for_tuning_or_selection=false。未做模型拟合、验证/测试评分、超参数选择或看结果改设计；P4 仍需作者明确指令。
- 两基线规则已冻结供 P4 使用：持续性基线预测 `yhat=lag1`、不拟合；历史同月均值基线用同区×同自然月的拟合期目标 y 均值，验证阶段仅 Train，锁定测试阶段仅 Train ∪ Val 重估，非逐月扩张。P3 未生成任何基线预测值。
- P4 固定：OLS 带截距、无正则；随机森林 n_estimators=500，max_depth∈{8,16,None}，min_samples_leaf∈{1,2,4}，random_state=42，其余库默认；Val MAE 最小选参，规则见协议 §4.3–4.4。P3 不执行这些步骤。
- `split` 绝不能作为特征；Test y 只可作将来评分标签。P3 仅构造固定目标表（其 y 是表结构所需），未据任何验证/Test 标签作模型或设计选择；P4 的自动泄漏/流程检查需重跑后才可读 Train/Val 训练。

---

本字典与 `forecast_dataset_metadata.json`、`p3_leakage_report.json`、`forecast_split_manifest.json` 在 generated_at 2026-12-27T16:58:56+08:00 生成；主输入仅 `data/processed/pm25_panel.csv` 的 original PM2.5，配置哈希见元数据 inputs。
