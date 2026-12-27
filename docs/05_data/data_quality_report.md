# P1 数据质量报告｜SAQRA（v0.2，G1 通过）

日期：2026-12-27（Asia/Shanghai）。阶段：P1 数据体检。协议 v0.2 生效版。

> **关口判定：G1 通过，P1 完成。** 依据作者 2026-12-27 14:50:26 的 G1-Q1/Q2/Q3 裁断及协议 v0.2：主分析自 2016-01 起，16 区 × 117 月 = 1,872 行；2014-07—2015-12 的 18 月/288 行仅留源审计、不入任何分析窗。G1 通过不等于所有值都有官方月报逐值支持：5 格仅 [136] 标引的强披露必须持续保留。P2 尚未开始，须待作者明确指示。

## 1. 输入、输出与复现入口

- 唯一原始输入：`data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx`，327,296 bytes，SHA-256 `693a3d5d12de250ea000493727d6fa9f5e7cd01f1673a8b6c74c848618d5cdf2`，MD5 `487b070ae4892854bee198e6e50af2e5`；只读 `District-level_Data(original)` 的 `Year, Month, District, PM2.5_mean` 四列。未用 `computed`，也未用其他指标、AQI 或气象。原始文件不改写。
- 配置：`configs/study.json`（v0.2，sha256 `f51df0c8d53a6d4ad4f155f3ec0f5eafe23337d134b076454e6d94bc8c7ae37c`）；读取/标准化 `src/saqra/data.py`；质量检查与生成脚本 `scripts/p01_data_qc.py`；契约测试 `tests/test_p1_data_contract.py`。
- 机器可读输出：`docs/05_data/qc_results.json`；逐月来源审计 `docs/05_data/official_report_audit.json`；来源与许可 `docs/05_data/provenance.md`；关口记录 `docs/01_tracking/gates/G1.md`。
- **主分析面板** `data/processed/pm25_panel.csv`：1,872 行数据 + 1 行表头，58,499 bytes，SHA-256 `8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208`。仅 D_all（2016-01—2025-09）。
- 原表来源审计副本 `data/processed/pm25_panel_source_audit.csv`：2,160 行数据 + 表头，67,523 bytes，SHA-256 `37d19a34e74014efe6892cd566cfebfb423d99c4fa65025cd3df62121e3539d9`。完整保留 135 月原表标准化结果，只作来源审计；前 18 月/288 行不得用于分析。
- 复现命令（bundled Python）：`$env:PYTHONIOENCODING='utf-8'; & "C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" scripts/p01_data_qc.py`；测试用同解释器 `-m unittest discover -s tests -p "test_p1_data_contract.py" -v`。

## 2. 主分析面板结构与数值

| 检查 | 结果 |
|---|---|
| 主分析面板 | 1,872 行 × 5 列：date, year, month, district, pm25_ugm3 |
| 时间 | 2016-01-01 至 2025-09-01，连续 117 个日历月；无 2014–2015 行 |
| 区名 | 16 个冻结合法标签：Baoshan, Changning, Chongming, Fengxian, Hongkou, Huangpu, Jiading, Jing'an, Jinshan, Minhang, Pudong, Putuo, Qingpu, Songjiang, Xuhui, Yangpu |
| 网格 | 每月恰 16 行；每区恰 117 行；date×district 重复 0；缺格 0 |
| 日期规则 | date 均为目标月第一天；year/month 与 date 一致；month ∈ 1..12 |
| 行序 | 按 date 升序，再按配置中的 16 区序 |
| 年行数 | 2016–2024 各 192（全年）；2025=144（1–9 月） |
| PM2.5 数值 | 缺失 0；非数值/非有限 0；≤0 为 0；min 11.8，max 78.0；mean 33.20176282051282；中位 31.0；样本标准差 12.764236017187024；单位 µg/m³ |
| 标准化保真 | 主面板等于 original 在 D_all 的 1,872 个 PM2.5 值逐格相等；无四舍五入、无填补 |
| 自动检查 | 46/46 通过；`gate_assessment.outcome=G1_PASSED`、`must_not_start_P2=false`、blockers=[]、5 个 G1 conditions 全 passed |

v0.2 声明窗口与实测行数/月数一致：

| 窗口 | 起止（含） | 月数 | 行数 |
|---|---|---:|---:|
| D_all | 2016-01—2025-09 | 117 | 1,872 |
| D_full | 2016-01—2024-12 | 108 | 1,728 |
| Train | 2019-01—2022-12 | 48 | 768 |
| Val | 2023-01—2023-12 | 12 | 192 |
| Test | 2024-01—2025-09 | 21 | 336 |

原表范围（仅源审计）：2014-07—2025-09，135 月 × 16 标签 = 2,160 行；其中 2014-07—2015-12 共 18 月/288 行在 `excluded_prefix`，主分析窗命中 0 行（QC 已核）。源审计副本完整保留 2,160 行，是旧候选用途改名后的原表标准化全量，不是新的分析面板。

## 3. 官方月报逐值对照（以 v0.2 主窗为先）

`official_report_audit.json` 保持全部 135 月的逐条来源记录；v0.2 主窗摘要为：

| 项目 | 主窗 2016-01—2025-09 | 原全表 2014-07—2025-09 |
|---|---:|---:|
| 覆盖月数 | 117 | 135 |
| 核对依据 | 112 直接月报 + 4 表头重解析 + 1 官方替代页 | 129 直接 + 4 重解析 + 1 替代 + 1 仅次要镜像 |
| 官方给出并对照的 PM2.5 值 / 相等 / 不符 | 1,867 / 1,867 / **0** | 2,139 / 2,139 / **0** |
| 2015-01 次要镜像核对 | 不适用（已排除） | 16 / 16 |
| 官方月报未报告而 original 有值 | **5 格** | **5 格** |
| 数据集总格数 | 1,872 | 2,160 |
| 旧 17 统计单位口径的月份/行数 | 0 / 0 | 18 / 288（仅历史审计） |

- 表头列序差异：2021-01、2022-03、2022-04、2024-06 初扫出现假失配，按列名重解析后分别为 16/16、16/16、13/13、16/16 个官方给值全相符；2022-04 的 13 是官方只给 13 区值。
- 2020-03 原工作簿 [67] URL 是 HTTP 200 的空壳；同部门官方替代页 `https://sthj.sh.gov.cn/kqzlyb/20201030/8308ff7145db4bfd91015e79aa9dd1ef.html` 的 16 区值全相符，计官方替代依据。
- 2015-01 原官方 [129] URL 404，只用非官方次要镜像核对（17 统计单位、闸北剔除后 16 值全符）；该月在 v0.2 中已退出主窗，仅历史注记。
- 2014-10 Yangpu 的 Sources 写 [133] 而非 [132]；数值仍与 2014-10 月报相符，是引用元数据小异常（仅在已排除段）。
- 原表来源清单 [136] 仅写实时发布平台历史查询入口主页与访问日期，没有具体页面/参数/快照；这 5 格的独立查询不能复现。已按作者 Q2 明示为来源限制。

### 3.1 强制披露一：G1-Q2 的 5 个 official-silent 值

| 月份 | district | pm25_ugm3 | 工作簿 Sources | 官方月报 |
|---|---|---:|---|---|
| 2022-04 | Changning | 18.4 | [42], [136] | 未报告（有效天数不足未评价） |
| 2022-04 | Hongkou | 24.8 | [42], [136] | 未报告（同上） |
| 2022-04 | Chongming | 26.1 | [42], [136] | 未报告（同上） |
| 2022-06 | Hongkou | 20.7 | [40], [136] | 未报告（表内“- -”） |
| 2022-07 | Hongkou | 20.7 | [39], [136] | 未报告（表内“- -”） |

2022-04 官方原注（`https://sthj.sh.gov.cn/hbzhywpt1143/hbzhywpt5156/20220525/6d9646fe9a494a4b8cfff98c96f56d6c.html`）：“2022年4月，长宁区、崇明区和虹口区因受新冠疫情影响，当月空气质量监测数据有效天数不足，因此未对上述三个区开展环境空气质量评价。”2022-06、2022-07 官方表内虹口为“- -”。作者 Q2 裁断：**保留 original 原值，持续披露来源限制**。这 5 格不得称“官方月报直接值”或“逐值官方核实”。它们仍计入 1,872 行主面板（没有设缺或插值）。该披露已写入 `configs/study.json` 的 mandatory_disclosures、`qc_results.json`，下游必须重复。

### 3.2 强制披露二：G1-Q1 行政区划断点（已退出主分析）

- 2014-07—2015-12 官方月报分列旧静安区与闸北区，共 17 个统计单位；original 每月只有 16 行，无闸北，Jing'an 等于旧静安单列值。2015-12 官方注“为保证数据可比，本月静安区与闸北区仍分别统计。”；dataset Jing'an=81.0 等于旧静安 81，不是与闸北 88 合并。2016-01 起官方 16 区与原表逐值匹配。
- 受影响 18 月 × 16 行 = 288 行。工作簿 Summary 未解释该断点；不能称原表全范围“按现行 16 区回溯”。作者 Q1：主分析从 2016-01 起；这 288 行不在 D_all/D_full/Train/Val/Test 及任何 16 区描述/趋势/年度/自然月/预测证据中。保留在源审计副本与原件但不删，不补闸北。
- 2016 年起是现行 16 区口径；2016–2024 为完整年，2025 仅 1–9 月是不完整年。2016–2018 可作描述/滞后解读，但不是 2019 起的训练目标；不得跨已排除区间做训练目标稳健性扩展。

### 3.3 强制披露三：G1-Q3 许可依据（作者已裁断）

作者 Q3 原话“本地分析继续，已确认公开共享，CC BY-NC 4.0”。据此以 **CC BY-NC 4.0** 为本任务再利用依据，作者确认公开共享并允许本地分析继续；继续按引用方式署名（邓伟；杨海霖；上海海事大学 / NESDC，DOI 等，见 provenance），不得商业使用，不扩大为无条件再分发。原件与两个派生 CSV 仍仅本地、`.gitignore` 排除，不随公开仓库分发。NESDC 页面标签/链接/页脚印文的原始冲突记录在 provenance，保留为已裁断的历史证据。

## 4. G1 逐项评估（v0.2 通过）

| G1 条件（plan `P1） | 结果 | 说明 |
|---|---|---|
| 合法、可追溯的数据来源 | **通过** | 原件 hash 与 Zenodo 重取一致；Q3 许可已确认；5 格限制按 Q2 持续披露 |
| 确为指定 original 表与字段 | 通过 | District-level_Data(original) 的 PM2.5_mean；未用 computed |
| 16 区 × 117 月完整唯一 | 通过 | 1,872 行，连续 117 月，16 区，重键 0 |
| 数值可计算 | 通过 | 无缺失/非数值/非有限/非正值；min 11.8、max 78.0 |
| 单位与区划口径明确 | 通过 | 单位 µg/m³；v0.2 主窗 2016-01 起区划一致；旧 18 月已排除 |

G1 的正式记录为 **passed**（`docs/01_tracking/gates/G1.md`），P1 status=done。P2 尚未开始（state.P2 status=planned），等待作者明确指示。未做 P2 描述性分析、预测数据集、任何模型拟合、插值或删除区县/替换表。

## 5. 复现与追溯快照

- `qc_results.json` 的 input sha256 与 config/raw 一致；output sha256 与主面板一致；source_audit_output sha256 与源审计副本一致。主面板 UTF-8、LF，表头 `date,year,month,district,pm25_ugm3`。
- `check_totals={total_checks:46,passed:46,failed:[]}`；QC 通过包含输入身份、类型、主窗完整唯一、值域、标准化保真、窗口计数、强制披露与旧段排除。
- 全部 135 条逐月记录仍在 `official_report_audit.json` 的 monthly_report_audit；summary 保存原全表计数，main_window_summary 保存主窗计数，author_rulings_applied 保存作者裁断。
- 数据身份、引用和许可完整说明见 `docs/05_data/provenance.md`；决策 D-20261227-011/012/013 在 decisions.jsonl；事件在 trace.jsonl。
