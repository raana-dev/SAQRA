# P6-05 独立复核报告

- 复核日期（Asia/Shanghai）：**2026-12-27**；整合脚本时间戳：`2026-12-27T19:56:07+08:00`。
- 复核者：`p6-independent-reviewer`（新上下文独立复核子代理）。
- 机器可读证据：[independent_evidence.json](./independent_evidence.json)；其中 `execution.review_script` 保存完整复算源代码。

## 0. 结论、差异与权限边界

**数值/结构差异为空（0 项）：独立复核结果一致。** 总体、抽样、区县与自然月分组、比较及三档、S1/S2，以及 claims 的关键数值/引用均可复算到一致；仅存在下述浮点尾差和 JSON 显示舍入，且均可解释。

**文档合规发现：`DOC-P6-05-01`（未关闭，不改变数值核验）。** 协议要求模型报告重复的强制限制，在 [p5_validation_report.md](../04_results/p5_validation_report.md) 中没有明确披露；[rq3_findings.md:19](../04_results/rq3_findings.md#L19) 也少了“旧区划/18 月/288 行”的明确表述。详见 §8–§9。

**权限边界。** 我不是 SAQRA 作者或学生，不能代替 G6 学生签字，不自批，也不宣布 G6 通过；本报告只完成 P6-05 的独立复算。没有改实现、已有结果或 P5 文档；没有模型拟合，没有重新运行或重算 bootstrap 重采样，没有改写、重新生成或重新评分预测。任何发现都不构成对实现的修改授权。

### 0.1 差异总览（均不构成实质数值/结构差异）

| 核验对象 | 最大绝对差 | 解释 |
|---|---:|---|
| `p5_overall_metrics.csv` 的 8 个 MAE/RMSE 浮点值 | 0.0 | 与独立重算 float64 完全一致 |
| `p5_locked_test_results.json` 的 8 个总体值（10 位显示） | 4.057021385506232e-11 | 10 位小数显示/JSON 舍入 |
| 保存的 residual / abs_error 往返 | 8.881784197001252e-15 | 浮点尾差；各有 256/1344 行非 bit 相同 |
| 保存的 squared_error 往返 | 2.8421709430404007e-13 | 浮点尾差；267/1344 行非 bit 相同 |
| 64 行区县表、48 行自然月表的 MAE/RMSE | 1.7763568394002505e-15 | 浮点求和顺序 |
| 已存 comparison replicate 的 4 个分位数/比较 | 8.881784197001252e-16 | `numpy.quantile(method="linear")` |
| S1 汇总的 mean(abs(delta))、RMSE | 2.220446049250313e-16 | 浮点求和顺序 |
| S2 63 格汇总列的最大差 | 1.4210854715202004e-14 | 浮点求和顺序 |

### 0.2 可信水平与限制

- 对“已保存产物的数值与结构是否吻合”的把握为**高**：直接读 float64 预测/表格，与落盘结果逐项比对，且全量特征/分组/S1/S2 均覆盖。
- 这是 **artifact-only** 复核：不重新训练或重跑模型，不验证上游训练源码的正确性，也不独立证明原始唯一一次评分没有别的实现问题；不重新重采样，仅核对已存 bootstrap replicate 的分位数和标记。16 行是固定种子审计样本，不是性能估计。
- 文件指纹在复核时记录；若之后输入变动，sha256 需重新比对。复核时间、身份限制和完整脚本见证据 JSON 的 `meta`、`execution`。

## 1. 复核方法、环境与确切命令

- 输入为任务列出的只读对象：`data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx` 的 `District-level_Data(original)` 工作表（Year、Month、District、PM2.5_mean；2160 数据行，表头在第 1 行），`data/processed/pm25_panel.csv`、`data/processed/forecast_dataset.csv`、`results/predictions/locked_test_predictions.csv`、`results/rq3/tables/`、`results/tables/`、协议/锁定/结果文字与 `docs/01_tracking/claims.csv`。所有文件逐一计算 sha256，24 个文件全表在证据 JSON 的 `sha256`。核心：原始工作簿 `693a3d5d…d5cdf2`，协议 `b004e43b…220f2`，锁定 `2ab229e4…1c`，预测 `739c39a8…afeef`。
- 总体/分组重算只由预测表的 `y_true` 与 `y_pred` 生成误差：`abs_error=|y_true−y_pred|`、`squared_error=(y_true−y_pred)^2`、`MAE=mean(abs_error)`、`RMSE=sqrt(mean(squared_error))`；不把已存的误差列当输入。原始与 computed 的 CSV、XLSX 独立读取后按区县×月手工查找，未调用现成 lag 特征。所有 bootstrap 数值仅从已存 replicate/summary 表读取并使用 `numpy.quantile`。
- 环境：Python 3.12.14、pandas 3.0.1、numpy 2.3.5、openpyxl 3.1.5（Windows-11-10.0.26300-SP0）。未拟合模型、未重采样 bootstrap、未改写预测。
- 实际运行命令（脚本当时先以自身源码置于该路径，运行后自覆盖为 JSON 证据）：

```powershell
$env:PYTHONIOENCODING='utf-8'; [Console]::OutputEncoding=[System.Text.Encoding]::UTF8; & 'C:/Users/RaanaQwQ/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe' 'C:\Academic\dsci_SAQRA\docs\03_reviews\independent_evidence.json'
```

- 复核源程序 43,605 字符，SHA-256 `e7acd7b37fec83c8ddd27950f4b994bf7faa45014fb82c394554f2ea65cd30c7`，逐字保存在 [independent_evidence.json](./independent_evidence.json) 的 `execution.review_script`。该 JSON 现有 SHA-256 `928612d95e3b323d032ebff8219bba1324c8a98b1dea17696fb62a888c6461f6`、159,330 bytes。为避免把证据误当脚本执行，审阅源代码应读取此 JSON 字段；本报告不重抄 43KB 源程序。

## 2. 已保存 Test 预测的总体重算（n=336/方法）

`locked_test_predictions.csv` 为 1344 行 × 9 列：四方法各 336 行，16 区 × 21 个 Test 月（2024-01—2025-09），无缺失、无 `(method,target_date,district)` 重复；`y_true` 与 forecast 的 Test `y` 最大差 0.0，persistence 的 `y_pred` 与 `lag1` 最大差 0.0。下表数值按 6 位显示；完整 float64 在证据 JSON：

| method_id | n | 重算 MAE | 重算 RMSE | 与 CSV 差（MAE/RMSE） | JSON MAE | JSON RMSE |
|---|---:|---:|---:|---:|---:|---:|
| persistence | 336 | 6.497619 | 8.487000 | 0 / 0 | 6.4976190476 | 8.4869998625 |
| historical_same_month_mean | 336 | 5.199881 | 6.222588 | 0 / 0 | 5.1998809524 | 6.2225882687 |
| ols | 336 | 5.212253 | 6.136438 | 0 / 0 | 5.212252617 | 6.1364382439 |
| random_forest | 336 | 5.453116 | 7.054693 | 0 / 0 | 5.4531156593 | 7.054692978 |

全精度重算值（MAE / RMSE）：persistence `6.497619047619047 / 8.486999862534857`；historical_same_month_mean `5.199880952380953 / 6.222588268711402`；ols `5.2122526170297006 / 6.136438243929639`；random_forest `5.45311565925943 / 7.054692978036293`。与 `p5_overall_metrics.csv` 的 8 个对应浮点字段最大差 **0.0**（逐值完全一致）；n=336、n_districts=16、n_months=21、split=Test 全部一致。JSON 仅显示 10 位小数，最大差 **4.057021385506232e-11**；8/8 个值在显示精度内一致。

**残差一致性。** n=1344；`residual_true_minus_pred` 与 `y_true−y_pred` 的最大绝对差 **8.881784197001252e-15**（256/1344 行非 bit 相同）；`abs_error` 对 `|y_true−y_pred|` 最大差同为 **8.881784197001252e-15**（256/1344 行）；`squared_error` 对平方误差最大差 **2.8421709430404007e-13**（267/1344 行）。属于浮点往返尾差，不是数值不一致。

## 3. 固定种子抽样与特征对原表核对

### 3.1 抽样规则（seed=20261227）

使用 Python `random.Random(20261227)`（Mersenne Twister）。先把 16 个区名升序排序并 `rng.shuffle`，取 shuffle 后的前 6 区依次与 6 个边界锚点 2019-01-01、2022-12-01、2023-01-01、2023-12-01、2024-01-01、2025-09-01 配对；剩余 10 区用同一 RNG 对 `['Train']*6+['Val']*2+['Test']*2` 洗牌后，逐区 `rng.choice(sorted(该 split 的日期))`。shuffle 后区序为：Pudong、Jinshan、Jing'an、Chongming、Putuo、Qingpu、Baoshan、Songjiang、Jiading、Hongkou、Yangpu、Xuhui、Huangpu、Minhang、Changning、Fengxian。

结果：**16 行、16 区各 1 行、16 个不同 target_date；Train 8、Val 4、Test 4**，恰好含首月 2019-01、Train 末月 2022-12、Val 首月 2023-01、Val 末月 2023-12、Test 首月 2024-01、全表末月 2025-09。以下 16 行的 `target_date` 与 `district` 为固定种子抽出的全部行；`lag*`/`mean_lag1_3` 抄自已保存的 forecast 表（6 位显示；完整 float64 在证据 JSON）。

| target_date | district | split | y | lag1 | lag2 | lag3 | lag12 | mean_lag1_3 | 源月 l1/l2/l3/l12 |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| 2019-01-01 | Pudong | Train | 47 | 35 | 38 | 25 | 54 | 32.666667 | 2018-12 / 2018-11 / 2018-10 / 2018-01 |
| 2019-05-01 | Hongkou | Train | 32 | 37 | 50 | 43 | 46 | 43.333333 | 2019-04 / 2019-03 / 2019-02 / 2018-05 |
| 2019-11-01 | Jiading | Train | 28 | 33 | 22 | 25 | 45 | 26.666667 | 2019-10 / 2019-09 / 2019-08 / 2018-11 |
| 2021-05-01 | Baoshan | Train | 31 | 31 | 35 | 29 | 41 | 31.666667 | 2021-04 / 2021-03 / 2021-02 / 2020-05 |
| 2021-06-01 | Songjiang | Train | 25 | 31 | 33 | 38 | 31 | 34.000000 | 2021-05 / 2021-04 / 2021-03 / 2020-06 |
| 2021-08-01 | Yangpu | Train | 16 | 17 | 21 | 29 | 19 | 22.333333 | 2021-07 / 2021-06 / 2021-05 / 2020-08 |
| 2021-09-01 | Xuhui | Train | 18 | 17 | 17 | 23 | 24 | 19.000000 | 2021-08 / 2021-07 / 2021-06 / 2020-09 |
| 2022-12-01 | Jinshan | Train | 39 | 27 | 18 | 18 | 46 | 21.000000 | 2022-11 / 2022-10 / 2022-09 / 2021-12 |
| 2023-01-01 | Jing'an | Val | 37 | 34 | 26 | 15 | 44 | 25.000000 | 2022-12 / 2022-11 / 2022-10 / 2022-01 |
| 2023-02-01 | Huangpu | Val | 27 | 37 | 33 | 26 | 30 | 32.000000 | 2023-01 / 2022-12 / 2022-11 / 2022-02 |
| 2023-08-01 | Minhang | Val | 19 | 21 | 30 | 29 | 18 | 26.666667 | 2023-07 / 2023-06 / 2023-05 / 2022-08 |
| 2023-12-01 | Chongming | Val | 44 | 28 | 20 | 16 | 34 | 21.333333 | 2023-11 / 2023-10 / 2023-09 / 2022-12 |
| 2024-01-01 | Putuo | Test | 58 | 49 | 33 | 25 | 39 | 35.666667 | 2023-12 / 2023-11 / 2023-10 / 2023-01 |
| 2024-12-01 | Changning | Test | 42 | 22 | 19 | 13 | 49 | 18.000000 | 2024-11 / 2024-10 / 2024-09 / 2023-12 |
| 2025-05-01 | Fengxian | Test | 24.5 | 37.2 | 28 | 39 | 21 | 34.733333 | 2025-04 / 2025-03 / 2025-02 / 2024-05 |
| 2025-09-01 | Qingpu | Test | 16.5 | 16 | 12.7 | 19.9 | 18 | 16.200000 | 2025-08 / 2025-07 / 2025-06 / 2024-09 |

### 3.2 直接回查 raw original 与全量 1,296 行

用 openpyxl（read_only、data_only）直接读取原始工作簿的 `District-level_Data(original)` 工作表，按 `(Year, Month, District)` 自建查找表，再按“target 的月序号减 1/2/3/12、同一 district”取 `PM2.5_mean`。未用 forecast 的任何 lag 去推 lag。16 行样本的 raw 值与 forecast 值逐项相符：`lag1/lag2/lag3/lag12` 最大绝对差均为 **0.0**，`mean_lag1_3` 最大绝对差 **3.552713678800501e-15**（来自 `(raw lag1+lag2+lag3)/3` 与保存值）；每个区都是同一区，所有源月严格早于 target 月，无缺失，全部 target_date 为当月 01 日。源月的月运算跨年合法（如 Pudong 2019-01 的 lag1–3 为 2018-12/11/10，lag12 为 2018-01；跨 Train/Val/Test 的年初边界均用过去月份）。

全 1,296 行（2019-01—2025-09，16 区×81 月）重复该回查：`lag1/lag2/lag3/lag12` 最大差 **0.0**，`mean_lag1_3` 最大差 **7.105427357601002e-15**（>1e-12 的 0 个）；lookup 缺失 0，全部源月 < target，按同一 district 读取。**lag12 不是“前 12 个月均值”**：同区 t−1..t−12 的滚动 12 月均值与 lag12 比，**1290/1296** 行绝对差 >1e-12（仅 6 行巧合相等），最大差 **32.41666666666667**、中位差 **7.083333333333332**，`np.allclose=False`；lag12 与去年同月（t−12）原值 **1296/1296** 精确相等。首、末文件行也在这 1,296 行全查之中。

**31 个特征与无未来信息。** `forecast_dataset.csv` 为 1296×35；去掉 target_date、district、y、split 后恰 **31** 列：`lag1,lag2,lag3,lag12,mean_lag1_3` + `month_02`…`month_12`（11 个，1 月参考）+ 15 个 `district_*` 哑变量（Baoshan 参考，区名 `Jing'an` 的列名是 `district_Jingan`）。哑变量取值仅 {0,1}，month 与目标月的 mismatch **0**，district 与归一化区名（去 apostrophe）的 mismatch **0**；`january_is_reference=true`、`baoshan_is_reference=true`。这些列只含同区历史原值、月历和区县标识，没有 y、没有目标月或未来月、没有 computed/其他污染物/气象；与 §3.2 的全量源月早于 target 检查一起，本层未发现特征泄漏。`pm25_panel.csv` 与 raw original 的 PM2.5 最大差 0.0，`y_true` 与 forecast Test 的 `y` 最大差 0.0。

## 4. 按区县（64）与自然月（48）全表重算

从 `locked_test_predictions.csv` 的 `y_true/y_pred` 重算 16 区×4 方法=64 组、12 自然月×4 方法=48 组。与 `p5_metrics_by_district.csv` / `p5_metrics_by_natural_month.csv` 按 (district 或 natural_month, method_id) 外连接核对：**64/64 与 48/48 都为 both**，所有 `n_rows`、`n_months` 相等，MAE 与 RMSE 的最大绝对差均 **1.7763568394002505e-15**。区县表每个格 n=21、n_months=21；自然月各格 n/n_months 见表。非 bit 相同的 MAE/RMSE 行数：区县 29/18，自然月 11/8（均为浮点尾差）。

### 4.1 区县×方法 64 行全表（MAE/RMSE，6 位显示）

表头方法简称：`pers`=persistence、`hist`=historical_same_month_mean、`RF`=random_forest；OLS 即 `ols`。所有格 n=21。

| district | n | pers MAE | pers RMSE | hist MAE | hist RMSE | OLS MAE | OLS RMSE | RF MAE | RF RMSE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Baoshan | 21 | 6.771429 | 8.415462 | 5.971429 | 7.034134 | 5.607327 | 6.569747 | 6.608965 | 8.013947 |
| Changning | 21 | 6.309524 | 8.385333 | 5.457143 | 6.265707 | 5.193535 | 5.927049 | 5.067103 | 6.745391 |
| Chongming | 21 | 6.357143 | 8.160970 | 5.576190 | 6.522324 | 5.278686 | 6.199973 | 4.786935 | 6.092812 |
| Fengxian | 21 | 6.495238 | 8.509602 | 4.757143 | 5.806523 | 5.534527 | 6.456686 | 5.562711 | 7.068288 |
| Hongkou | 21 | 6.428571 | 8.634538 | 4.679048 | 5.790417 | 4.839231 | 5.825288 | 5.263049 | 6.960282 |
| Huangpu | 21 | 6.233333 | 8.385049 | 5.123810 | 6.018226 | 5.123601 | 5.853967 | 5.055936 | 6.651051 |
| Jiading | 21 | 6.652381 | 8.352331 | 5.000000 | 6.221239 | 5.242734 | 6.267055 | 5.624188 | 7.455932 |
| Jing'an | 21 | 6.380952 | 8.592910 | 5.042857 | 6.075987 | 5.129658 | 6.096204 | 5.435783 | 7.072463 |
| Jinshan | 21 | 6.395238 | 8.353927 | 4.700000 | 5.592555 | 4.848445 | 5.797855 | 5.372695 | 6.883086 |
| Minhang | 21 | 6.433333 | 8.164412 | 5.261905 | 6.268629 | 5.234841 | 6.026758 | 5.748146 | 7.117700 |
| Pudong | 21 | 6.519048 | 8.288862 | 5.047619 | 6.154286 | 5.281709 | 6.173659 | 5.413286 | 6.900744 |
| Putuo | 21 | 6.404762 | 8.442325 | 5.600000 | 6.450987 | 5.304844 | 6.383224 | 6.081086 | 7.504810 |
| Qingpu | 21 | 6.138095 | 8.269594 | 5.266667 | 6.286342 | 5.051261 | 6.057156 | 4.804605 | 6.611894 |
| Songjiang | 21 | 7.361905 | 9.388849 | 5.857143 | 7.026684 | 5.547212 | 6.615924 | 5.906789 | 7.888051 |
| Xuhui | 21 | 6.561905 | 8.734551 | 4.885714 | 5.961064 | 5.315563 | 6.103752 | 5.322312 | 7.149284 |
| Yangpu | 21 | 6.519048 | 8.637212 | 4.971429 | 5.888649 | 4.862866 | 5.737555 | 5.196261 | 6.493690 |

重算的区县 MAE 极值与文字一致（仅描述）：persistence 6.138095（Qingpu）—7.361905（Songjiang）；hist 4.679048（Hongkou）—5.971429（Baoshan）；OLS 4.839231（Hongkou）—5.607327（Baoshan）；RF 4.786935（Chongming）—6.608965（Baoshan）。这些与 `[p5_validation_report.md:48](../04_results/p5_validation_report.md#L48)` 的 6.138/7.362、4.679/5.971、4.839/5.607、4.787/6.609 一致（按显示位数）。

### 4.2 自然月×方法 48 行全表（MAE/RMSE，6 位显示）

| month | n | n_months | pers MAE | pers RMSE | hist MAE | hist RMSE | OLS MAE | OLS RMSE | RF MAE | RF RMSE |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 32 | 2 | 5.468750 | 6.645017 | 8.000000 | 10.037679 | 4.659808 | 5.828427 | 9.625129 | 12.061950 |
| 2 | 32 | 2 | 10.687500 | 13.369742 | 7.662500 | 7.950157 | 6.363356 | 7.642640 | 7.392766 | 7.856197 |
| 3 | 32 | 2 | 7.187500 | 8.422440 | 4.837500 | 5.469232 | 7.897756 | 8.654821 | 9.413760 | 11.626446 |
| 4 | 32 | 2 | 8.793750 | 9.077307 | 4.043750 | 4.415020 | 7.662910 | 8.050635 | 6.525222 | 7.203494 |
| 5 | 32 | 2 | 7.284375 | 7.506143 | 6.403125 | 6.968658 | 8.365453 | 8.423005 | 4.655183 | 4.823227 |
| 6 | 32 | 2 | 4.709375 | 5.979157 | 6.133750 | 6.279638 | 2.997646 | 3.673186 | 4.485264 | 5.180120 |
| 7 | 32 | 2 | 3.815625 | 4.387589 | 6.411875 | 7.195731 | 3.659057 | 4.777141 | 4.546136 | 5.145761 |
| 8 | 32 | 2 | 2.153125 | 2.787752 | 1.700000 | 2.165641 | 3.516144 | 3.629735 | 1.421067 | 1.727032 |
| 9 | 32 | 2 | 2.937500 | 3.692899 | 5.256250 | 5.424193 | 3.607602 | 3.993766 | 3.208771 | 3.433221 |
| 10 | 16 | 1 | 6.375000 | 6.490377 | 1.400000 | 1.777639 | 2.885867 | 3.111217 | 1.239159 | 1.582463 |
| 11 | 16 | 1 | 3.000000 | 3.201562 | 5.700000 | 5.772781 | 4.185425 | 4.278922 | 3.163144 | 3.432950 |
| 12 | 16 | 1 | 21.000000 | 21.029741 | 1.200000 | 1.464582 | 4.926546 | 5.080861 | 7.566529 | 7.720868 |

**样本覆盖不同，直接比较受限。** 1–9 月每格 n_rows=32、n_months=2（Test 同时含 2024、2025 年各一个该自然月）；10–12 月每格 n_rows=16、n_months=1（只有 2024 年，2025 无 10–12 月 Test）。因此不能把 10–12 月较小的误差当模型优劣（RMSE 也会受样本影响）；跨月横向比较不等样本，仅作描述。`p5_validation_report.md:49` 与 `rq3_findings.md:59` 已明确写这一限制。重算的自然月 MAE 极值也与文字一致：persistence 2.153125（8 月）—21.0（12 月）；hist 1.2（12 月）—8.0（1 月）；OLS 2.885867（10 月）—8.365453（5 月）；RF 1.239159（10 月）—9.625129（1 月）。

## 5. 四组比较、稳定性分位与三档结论

定义：`ΔMAE = baseline MAE − model MAE`、`ΔRMSE = baseline RMSE − model RMSE`；正值表示模型误差较低。`p5_comparisons.csv` 与 `p5_stability_summary.csv` 共享列逐值相同；用总体重算值复核公式，最大差 **6.938893903907228e-17**，布尔方向/冲突标志 4/4 一致。各比较 n=336。

### 5.1 点估计与相对改善（6/12 位显示）

| comparison_id | ΔMAE | ΔMAE 相对% | ΔRMSE | ΔRMSE 相对% | point MAE lower / RMSE lower / conflict | tier_id |
|---|---:|---:|---:|---:|---|---|
| ols_vs_historical_same_month_mean | -0.012371664649 | -0.237922 | 0.086150024782 | 1.384473 | false / true / true | no_improvement_shown |
| ols_vs_persistence | 1.285366430589 | 19.782114 | 2.350561618605 | 27.696025 | true / true / false | possible_improvement_uncertain |
| random_forest_vs_historical_same_month_mean | -0.253234706878 | -4.870010 | -0.832104709325 | -13.372325 | false / false / false | no_improvement_shown |
| random_forest_vs_persistence | 1.044503388360 | 16.075171 | 1.432306884499 | 16.876481 | true / true / false | possible_improvement_uncertain |

### 5.2 2.5%/97.5% bootstrap Δ 分位（stored；12 位显示）

| comparison_id | ΔMAE p2.5 | ΔMAE p97.5 | ΔRMSE p2.5 | ΔRMSE p97.5 |
|---|---:|---:|---:|---:|
| ols_vs_historical_same_month_mean | -1.518214192013 | 1.526349492889 | -1.624077274448 | 1.906084993288 |
| ols_vs_persistence | -0.485815257268 | 3.258809546646 | -0.362449540403 | 5.025549397428 |
| random_forest_vs_historical_same_month_mean | -2.089818026900 | 1.323280148391 | -2.731352137917 | 1.171904516723 |
| random_forest_vs_persistence | -0.836052944059 | 2.980706323265 | -1.201292901718 | 4.278290113182 |

**分位检查。** 读取已保存的 `p5_stability_comparison_replicates.csv`（每比较 5,000 行，replicate 1..5000 无重复；总计 20,000 行）并用 `numpy.quantile(method="linear")` 重算上述 4 个分位，与 summary 最大绝对差 **8.881784197001252e-16**。未做任何新的 bootstrap 重采样。全部 4 个 ΔMAE 的 2.5% 分位均 <0。三档规则与结局：

- `ols_vs_persistence`：ΔMAE 1.285366430589、ΔRMSE 2.350561618605，两指标点估计都更低，但 ΔMAE p2.5=−0.485815257268≤0 → **possible_improvement_uncertain**。
- `random_forest_vs_persistence`：ΔMAE 1.044503388360、ΔRMSE 1.432306884499，两点都更低，但 ΔMAE p2.5=−0.836052944059≤0 → **possible_improvement_uncertain**。
- `ols_vs_historical_same_month_mean`：ΔMAE=−0.012371664649（相对−0.237922%）、ΔRMSE=0.086150024782（相对+1.384473%），方向冲突；MAE 点估计不低于基线 → **no_improvement_shown**。
- `random_forest_vs_historical_same_month_mean`：ΔMAE=−0.253234706878（−4.870010%）、ΔRMSE=−0.832104709325（−13.372325%），两点都更差 → **no_improvement_shown**。

按预注册规则重新分类 4/4 一致：`possible_improvement_uncertain` **2** 组、`no_improvement_shown` **2** 组、`evidence_supports_improvement` **0** 组。`p5_comparisons.csv` 与 `p5_stability_summary.csv` 的 tier/stored 标志正确；`p5_locked_test_results.json` 的 `tier_counts` 与结果一致（0 组第一档）。

**文字用语检查。** 对 `rq1_rq2_findings.md`、`rq3_findings.md`、`p5_validation_report.md`、`p4_validation_report.md` 检索 `显著/置信区间` 等词并阅读上下文：命中 4/8/4/1 处，全部是否定、规则或方法边界说明（如 `rq3_findings.md:17` 说“不是正式置信区间或显著性检验”，`:44` 说“没有 evidence_supports_improvement”），未见把 2.5%/97.5% 分位范围称为“显著/置信区间”的肯定表述，也未见错误声称某组已达到 `evidence_supports_improvement`。`p5_validation_report.md:10` 同样明确其为分位范围而非正式显著性检验或置信区间。

## 6. S1：全市 computed 与 16 区 original 等权月均

口径严格照表：C[t]=当月 16 区 `original` PM2.5 的等权算术平均；M[t]=发布方全市 `computed` 的 PM2.5 月值；`delta=M−C`（仅聚合口径描述性对照，不是预测误差，不是人口加权，不是官方全市统计指标）。从 raw original 逐月聚合得 2016-01—2025-09 共 **117 月×16 区=1,872 行**（每月恰16区）；computed 全市 CSV 135 行中与窗口相匹配 117 行。读 `s1_city_monthly_comparison.csv` 逐行比对 117 月：日期 mismatch 0，M 最大差 0.0，C（由 raw original 重聚合）最大差 0.0，delta 最大差 **5.551115123125783e-17**。

| 量 | 独立重算 | 保存 summary | 绝对差 |
|---|---:|---:|---:|
| n（月） | 117 | 117 | 0 |
| mean(delta) | -0.9504807692307692 | -0.9504807692307692 | 0 |
| mean(abs(delta)) | 1.1118055555555557 | 1.1118055555555555 | 2.220446049250313e-16 |
| root mean square delta | 1.4665178983772014 | 1.4665178983772016 | 2.220446049250313e-16 |
| max(abs(delta)) | 4.1875 | 4.1875 | 0 |
| max(abs(delta)) 日期 | 2016-12-01 | 2016-12-01 | 同日 |

重算 `delta>0` **16** 月、`delta<0` **99** 月、`delta=0` **2** 月；与 p2 validation 的 `positive_delta/negative_delta/zero_delta` 及 claims 一致。最大正 delta **+1.9375 @2020-02-01**（M=33.0，C=31.0625）；最大负（同时最大绝对）delta **−4.1875 @2016-12-01**（M=58.0，C=62.1875）。首行 2016-01：M=70.0，C=71.4375，delta=−1.4375；末行 2025-09：M=14.8，C=15.7375，delta=−0.9375。`s1_city_discrepancy_summary.csv` 与 `p2_validation.json summary_stats.s1` 的 summary 相符；与重算仅有上表 ≤2.220446049250313e-16 的尾差。`rq1_rq2_findings.md:100–102` 的 mean(delta)/mean(abs(delta))/RMSE/max 与端点、以及 `claims.csv` 的 C-P2-009、C-P2-010 数值相符；S1 的 117 行表与 1 行 summary 的 `disclosure` 列全部非空。

## 7. S2：9 完整年×7 指标=63 格 CV

从 `Shanghai_District_Air_Quality_Dataset_2014_2025+(computed).csv`（2,160 行、16 区，2014–2025）独立重算。仅取 **2016–2024 九个完整年**（2,024 年不完整段与 2014–15 旧区划不在年度表），每年×每指标按以下顺序：① 每区 12 个自然月原值先等权平均，得该区年度均值；② 对该年 16 区年度均值取均值；③ `SD(ddof=0)/均值` 得 CV。144 个 year×district 组均恰有 12 个月，2016–24 共 1,728 区—月；无缺失。所有 **63** 行（9×7）的 `n_districts=16`、`n_months_per_district=12` 与存储一致。所有指标的单位也一致：PM2.5、PM10、O3、NO2、SO2 为 µg/m³；CO 为 mg/m³；AQI_Good_Rate_pct 为 %。

63 格 CV 最大绝对差（与 `s2_annual_district_cv.csv`）：`district_mean_min` 1.4210854715202004e-14、`district_mean_max` 同、`district_mean_mean` 同、`sd_population` 8.881784197001252e-16、`cv` 9.71445146547012e-17；>1e-12 的 0 格。以下每格显示 6 位（完整 float64 在证据 JSON）；表中为 CV 比率，不是百分数。

| year | PM2.5_mean | PM10_mean | O3_mean | NO2_mean | SO2_mean | CO_mean | AQI_Good_Rate_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 2016 | 0.065485 | 0.025640 | 0.027465 | 0.105986 | 0.050092 | 0.042044 | 0.015442 |
| 2017 | 0.063877 | 0.031717 | 0.028010 | 0.113203 | 0.055087 | 0.059819 | 0.015652 |
| 2018 | 0.048831 | 0.030892 | 0.029391 | 0.121856 | 0.061072 | 0.071222 | 0.013999 |
| 2019 | 0.052002 | 0.047687 | 0.028315 | 0.133753 | 0.073881 | 0.072014 | 0.013933 |
| 2020 | 0.036205 | 0.060945 | 0.027904 | 0.141506 | 0.081806 | 0.081543 | 0.007248 |
| 2021 | 0.043332 | 0.044368 | 0.030853 | 0.139922 | 0.085715 | 0.070624 | 0.017729 |
| 2022 | 0.053541 | 0.043516 | 0.041850 | 0.134065 | 0.104708 | 0.104108 | 0.024966 |
| 2023 | 0.048449 | 0.058277 | 0.034871 | 0.157673 | 0.104006 | 0.072258 | 0.018784 |
| 2024 | 0.051592 | 0.020893 | 0.023213 | 0.144723 | 0.106476 | 0.082945 | 0.011332 |

全表 CV 最小 **0.007248225523638995**（2020，AQI_Good_Rate_pct），最大 **0.15767305188844868**（2023，NO2_mean）。各指标九年 CV 简单平均与年度极值如下（6 位显示；再次为比率）：

| indicator | 九年 CV 简单均值 | 最小 CV（年） | 最大 CV（年） |
|---|---:|---:|---:|
| PM2.5_mean | 0.051479 | 0.036205（2020） | 0.065485（2016） |
| PM10_mean | 0.040437 | 0.020893（2024） | 0.060945（2020） |
| O3_mean | 0.030208 | 0.023213（2024） | 0.041850（2022） |
| NO2_mean | 0.132521 | 0.105986（2016） | 0.157673（2023） |
| SO2_mean | 0.080316 | 0.050092（2016） | 0.106476（2024） |
| CO_mean | 0.072953 | 0.042044（2016） | 0.104108（2022） |
| AQI_Good_Rate_pct | 0.015454 | 0.007248（2020） | 0.024966（2022） |

按九个年度 CV 的简单平均，NO2_mean 最高、AQI_Good_Rate_pct 最低、PM2.5_mean=0.051479——与 `p2_validation.json summary_stats.s2`、`rq1_rq2_findings.md:108–119` 和 claims C-P2-011/C-P2-012 相符（`n_cells 63`、min/max 年/指标也一致）。S2 的 63 行表与 S1 的 117+1 行表的 `disclosure` 共 181 行全部非空。G2 的 36/36、六条件全 true（`S1_117_months_and_disclosure`、`S2_63_cells_complete_units_ddof0` 等）与重算及单位检查一致。CV 只描述区年度均值的相对离散，不是监测质量、因果或预测性能。

## 8. Claims 引用与强制披露

### 8.1 claims 证据路径与定位

- `docs/01_tracking/claims.csv` 45 行 × 12 列，全部 12 列 45 行均非空（`empty_cells=0`）；evidence_path 与 location 中合计 **30 个唯一路径 token 全部实际存在**，缺路径 0。拆分兼容 `;`/全角分号 `；`，3 条多路径 claim 为 C-P2-009、C-P2-013、C-P2-014。`results/tables/*.csv` 实际 9 个文件、`results/figures/*.png` 实际 6 个，均与 claim 的 glob 描述一致。
- 抽查 10 条 CSV 行号范围（C-P2-001/002/003/004/005/006/009/010/011/012）全部按表头在第 1 行换算成立：117/9/12/16/117 数据行对应物理第 2–118、2–10、2–13、2–17、2–118 行等；63 行表对应第 2–64 行。例如 C-P2-009 → `results/tables/s1_city_monthly_comparison.csv` rows 2–118；C-P2-011 → `results/tables/s2_annual_district_cv.csv` rows 2–64。C-P5-005、C-P5-011、C-P5-012 分别对应总体 4 行、区县 64 行、自然月 48 行表；C-P5-005..016 的数值、档位、n 与已读表一致。
- 重点比对 C-P2-009..014、C-P5-005..016 的文字/数值/范围：S1 的 4 个 summary、S2 的 63 格与极值、四方法总体、四条比较的 Δ/分位/tier、区县/自然月极值与 n、27/27 防泄漏、唯一一次评分后的恢复披露，均与对应表格/JSON 一致。claims 的 `verified_by=lead_agent` 是原记录的状态；独立复核未改写 claims，也不构成学生签字。
- 一处编号约定：C-P4-001 的 `rows 1–4` 指 4 个**数据行**，实际 CSV 物理行是表头后的 2–5（表内数值一致）。建议写清为“数据行 1–4 / 物理行 2–5”；这是定位书写习惯，不是实质不一致。
- 门禁 readback：p2 `check_totals=36/36, failed=[]`、`G2_PASSED`，六条件 true；p5 `check_totals=27/27, failed=[]`、`G5_PASSED`，四条件 true；`verification_mode` 为 artifact-only post-check recovery，`tier_counts` 仅 possible 2/no 2，防泄漏 27/27。本文只读核对这些状态，不宣布新门禁。

### 8.2 协议要求的强制披露是否仍在（research_protocol.md:87 起）

协议第 87 行规定这些限制必须在任何 RQ 表图、数据/预测说明、模型报告、论文方法与限制中明确披露，不得只留在协议。逐文件阅读结果：

- **`docs/04_results/rq1_rq2_findings.md:15–19`：完整。** 第 15 行“16 区等权算术平均，不是人口加权暴露，也不是官方全市统计指标”；第 16 行 2014-07—2015-12 的“18 个月/288 行属 17 统计单位旧区划口径，已退出所有分析”；第 17 行 5 格完整名单（2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7）、仅 [136] 标引、非官方月报直接值、未插补；第 19 行 computed 是发布方重建/补齐、非直接实测、仅两项描述性补充且不进特征/模型/选参/Test。词面上没有写英文 `official-silent`（关键词扫描为 false），但披露内容完整；不能把词面缺英文误报成披露缺失。第 20、134 行还注明无显著性/因果/置信区间声明。
- **`docs/04_results/rq3_findings.md:19`：部分保留。** 同一条保留 5 个 official-silent 名单及 [136] 性质、16 区等权非人口加权、computed 不进预测、不插值；旧段只写“不补算 2014–15”，**没有明确写出“旧区划/18 月/288 行被排除”**。建议把 `rq1_rq2_findings.md:16` 的表述补入该行（本次未改）。
- **`docs/04_results/p5_validation_report.md`：缺失强制披露块。** 全文无 `official-silent`、`等权`、`人口加权`、`computed`、`旧区划`、`2014`（`288` 只出现在第 57 行 SHA-256 字符串中，不构成限制披露）。第 50 行有“不作因果或人口暴露推断”、第 10 行有分位范围免责声明，但**没有**说明：①16 区等权并非人口加权；②2014-07—2015-12 的 18 月/288 行旧区划已排除；③5 个 official-silent 值及仅 [136] 标引、非官方直接值；④computed 是重建值、仅描述且不进预测。该文件属模型报告，按 `research_protocol.md:87` 应有这些披露；第 63 行仅链接 `rq3_findings.md` 不足以替代本报告中的明确披露（而 rq3 对旧段也仅部分）。
- **附带观察（非本次主清单）：** `p4_validation_report.md` 同样没有这组强制披露块；其“等权”只在第 12 行“等权 192 行”的 Val 行样本语境，不是 16 区等权的定义。可按同一协议要求另行检查。
- **S1/S2 表的 disclosure 列：** 117 月表 +1 行 summary +63 行年度表共 **181 行全部非空**，且逐项检索到旧区划 18 月/288 行排除、5 格 official-silent/仅 [136]、16 区等权非人口加权、computed 仅描述且不进预测这四类事实；与 C-P2-013 一致。

## 9. 发现、处置建议与结论边界

### 9.1 发现清单

1. **数值/结构不一致：无（0 项）。** 全量总体、64/48 分组、4 比较分位、S1 117 月、S2 63 格和 claims 数值均通过。所有看起来非零的微小差均属 §0.1 的 IEEE 754 float64 运算顺序、保存残差往返或 JSON 固定小数位显示；不能写成模型/数据/评估不一致。S1 的两项 2.22e-16 与 S2 的 1.42e-14 在本报告按显示位数照常引用，全精度与差异字段在证据 JSON。
2. **DOC-P6-05-01（文档合规缺口，严重性：文档要求未闭合；不改变数值核验）。** `p5_validation_report.md` 属模型报告但未写明四个强制限制（旧区划 18 月/288 行排除、5 格 official-silent 与 [136] 性质、16 区等权非人口加权、computed 非直接实测且仅描述/不进预测）。`rq3_findings.md:19` 对第 1/3/4 项有部分或完整覆盖，但缺“旧区划/18 月/288”。建议（**本次未应用，需负责人自行决定是否授权**）：在 `p5_validation_report.md` 的 §1 结尾或 §6 前增加“口径与强制限制”块，并把 `rq3_findings.md:19` 的旧段补成与 `rq1_rq2_findings.md:16` 同等明确的表述；附到 `research_protocol.md:87–93`。不要只在协议或链接中保留。
3. **小注（非不一致）：** C-P4-001 的 `rows 1–4` 按数据行计数；如按物理 CSV 行应写 2–5。数值正确。
4. **未发现：** 未发现把稳定性 2.5%/97.5% 分位范围称“置信区间/显著”、未发现声称任何组达到 `evidence_supports_improvement`。如有这几词，均是明确的否定/规则说明（§5）。

### 9.2 总括答复

**独立复核结果一致：数值与结构差异为空；差异仅为可解释的浮点尾差/显示舍入。** DOC-P6-05-01 是独立于数值核验的文档合规缺口，仍存在，不能粉饰为“所有检查全部通过”。我的结论不作为 G6 的通过判断；我不是作者/学生，不能替代学生签字，也不自批。没有授权修改实现或 P5 文档，本次也确实未修改。

## 10. 复核产物

- 本报告：`docs/03_reviews/independent_verification.md`（UTF-8 无 BOM、LF）。
- 证据：`docs/03_reviews/independent_evidence.json` — 159,330 bytes；SHA-256 `928612d95e3b323d032ebff8219bba1324c8a98b1dea17696fb62a888c6461f6`；生成/最后整合时间戳 `2026-12-27T19:56:07+08:00`（Asia/Shanghai）；包含 24 个输入 sha256、环境、命令、43,605 字符复核源码、全量 64/48 分组、4 比较及 replicate 分位、S1 汇总和月度差检查、S2 全部 63 格、disclosure/显著性文字扫描、claims 检查和 `known_findings`。
- 本次复核只新建/写入上述允许的两个文件；未改实现、预测、已有结果、claims、P5 文档或任何数据。没有运行模型拟合，没有调用 bootstrap 重采样（仅从已保存 replicate 算分位）。

