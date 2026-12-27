# P1 数据质量报告｜SAQRA

日期：2026-12-27（Asia/Shanghai）。阶段：P1 数据体检。

> **关口判定：G1 未通过，P1 = blocked，等待作者裁断。** 结构与数值的机器检查通过，不等于 G1 通过；仍有三项不能由实现 agent 自行解决的口径/来源/许可阻塞。进入 P2 及任何建模均未授权。

## 1. 输入、输出与复现入口

- 唯一原始输入：`data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx`，327,296 bytes，SHA-256 `693a3d5d12de250ea000493727d6fa9f5e7cd01f1673a8b6c74c848618d5cdf2`，MD5 `487b070ae4892854bee198e6e50af2e5`；读取 `District-level_Data(original)` 的 `Year, Month, District, PM2.5_mean` 四列。未用 `computed` 表，未用其他指标。
- 配置：`configs/study.json`；读取和标准化：`src/saqra/data.py`；质量检查与生成脚本：`scripts/p01_data_qc.py`；契约测试：`tests/test_p1_data_contract.py`。
- 机器可读输出：`docs/05_data/qc_results.json`；逐月来源审计：`docs/05_data/official_report_audit.json`；来源与许可说明：`docs/05_data/provenance.md`。
- 候选标准面板：`data/processed/pm25_panel.csv`（2,161 行含表头，67,523 bytes，SHA-256 `37d19a34e74014efe6892cd566cfebfb423d99c4fa65025cd3df62121e3539d9`）。**这是 G1 前的候选面板，不是已获批准的分析表。** 本阶段没有建模、没有描述性分析结论、没有插值、没有删区或改表。
- 复现命令（bundled Python）：`$env:PYTHONIOENCODING='utf-8'; & "C:\Users\RaanaQwQ\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe" scripts/p01_data_qc.py`；再运行 `... -m unittest discover -s tests -p "test_p1_data_contract.py" -v`。

## 2. 结构检查（算术层面通过）

| 检查 | 结果 |
|---|---|
| 候选面板 | 2,160 行 × 5 列：date, year, month, district, pm25_ugm3 |
| 时间 | 2014-07-01 至 2025-09-01，连续 135 个日历月 |
| 区名 | 16 个冻结合法标签：Baoshan, Changning, Chongming, Fengxian, Hongkou, Huangpu, Jiading, Jing'an, Jinshan, Minhang, Pudong, Putuo, Qingpu, Songjiang, Xuhui, Yangpu |
| 网格 | 每月恰 16 行；每区恰 135 行；date×district 重复 0；缺格 0 |
| 日期规则 | date 均为目标月第一天；year/month 与 date 一致；month ∈ 1..12 |
| 行序 | 按 date 升序，再按配置中的 16 区序；与原始表按同一规则对齐 |
| 年行数 | 2014=96（7–12 月）；2015–2024 各 192；2025=144（1–9 月） |
| PM2.5 数值 | 缺失 0；非数值/非有限 0；≤0 为 0；min 11.8，max 99.0；mean 35.99615740740741；中位 34.0；样本标准差 15.052048006581751；单位 µg/m³ |
| 标准化保真 | 与 original 的 2,160 个 PM2.5 值逐格相等；无四舍五入、无填补 |
| 自动检查 | 38/38 通过（Q01–Q35，Q27 未使用；数值检查加五项窗口计数） |

配置预先声明的窗口计数如下。**这些只是行数/月份数校验，不能治愈下文区划断点所影响的语义。**

| 窗口 | 起止（含） | 月数 | 行数 |
|---|---|---:|---:|
| D_all | 2014-07—2025-09 | 135 | 2,160 |
| D_full | 2015-01—2024-12 | 120 | 1,920 |
| Train | 2019-01—2022-12 | 48 | 768 |
| Val | 2023-01—2023-12 | 12 | 192 |
| Test | 2024-01—2025-09 | 21 | 336 |

`qc_results.json` 的 `check_totals = {total_checks:38, passed:38, failed:[]}`；`gate_assessment.outcome = NOT_PASSED_BLOCKED_AWAITING_AUTHOR`、`must_not_start_P2 = true`。检查覆盖的是冻结输入 hash、列/类型/单位声明、网格连续唯一、值域、标准化保真、窗口计数和异常计数；它**不会也不能**自动证明行政区的历史语义或授权再分发。

## 3. 官方月报逐值对照：绝大多数数值支持，但 5 格没有月报明文

`official_report_audit.json` 对工作簿 `Data sources` 的 [1]–[135] 条月度月报逐条取得并解析，结果为：

| 项目 | 数量 |
|---|---:|
| 工作簿列出的 135 条原始月报 URL | 135 |
| 原始 URL HTTP 200 / HTTP 404 | 134 / 1（2015-01） |
| 核对依据：直接月报 / 表头感知重解析 / 同部门官方替代页 / 仅次要镜像 | 129 / 4 / 1 / 1 |
| 可与官方月报（含官方替代页）逐值比较的月份 | 134 个月 |
| 官方给出了值的 dataset 对照次数 / 相等 / 不符 | 2,139 / 2,139 / **0** |
| 官方月报未报告而 dataset original 有值 | **5 格** |
| 次要镜像另核对的 2015-01 值 / 相等 | 16 / 16 |
| 总计 | 2,160 个 dataset 值 = 2,139 官方月报支持 + 16 镜像支持 + 5 仅 [136] 支撑 |

- 四个最初表头列序不同造成假失配的月份是 2021-01、2022-03、2022-04、2024-06；按表头列名重解析后分别核对 16/16、16/16、13/13、16/16 个给出的值，全相符。
- 2020-03 原始 URL（工作簿 [67]）HTTP 200 但只有没有表格的短壳。另找到上海市生态环境局官网的替代页 `https://sthj.sh.gov.cn/kqzlyb/20201030/8308ff7145db4bfd91015e79aa9dd1ef.html`，其 16 区值全部相符。替代页不覆盖工作簿来源清单。
- 2015-01 的 [129] 官方 URL（https://sthj.sh.gov.cn/hbzhywpt1143/hbzhywpt5156/20150215/0024-93822.html ）HTTP 404。只用次要转载镜像 `http://sh148.org/web/shlaw/35787.htm`（标题“市环保局公布2015年1月上海市空气质量月报”，来源标注上海市政府，17 个统计单位）核对；剔除闸北后 16 个 dataset 区名对应值全相符。**这只算次要佐证，不算官方主源核对。**
- 2014-10 的 Yangpu `Sources` 单独写成 [133]（2014-09 的月报），同月其余 15 区为 [132]（2014-10）；Yangpu 的数值仍与 2014-10 官方月报相符。这是引用标签不一致、不是数值冲突，已记入 `source_metadata_anomaly`。

### 3.1 G1-B1 行政区划断点（阻塞）：2014-07—2015-12 不是同一套 16 区口径

- 官方月报在这一 _18 个月_ 每月分列 **17** 个统计单位：旧静安区与闸北区同时存在。数据集 monthly row 只有 16 行，没有闸北，且 Jing'an 等于官方的旧静安区单列值，不是两区平均或现行静安区口径。
- 例：2015-12 官方表（https://sthj.sh.gov.cn/hbzhywpt1143/hbzhywpt5156/20160120/0024-97415.html ）原注 **“为保证数据可比，本月静安区与闸北区仍分别统计。”** 同月 dataset Jing'an=81.0，等于旧静安区 81，而不是与闸北（88）合并的结果；其余 15 区匹配。2014-12 的 dataset Jing'an=73，也等于旧静安 73（闸北 77 单列）。
- 从 **2016-01** 起官方月报改用 16 个区且逐值匹配。因此 `Jing'an` 这个 district 标签在 2014-07—2015-12 与 2016-01 以后指代的行政范围不同；跨该断点的“16 区”比较、固定区名/固定效应或区县差异趋势会把区划/统计口径变化混入。工作簿的 `Summary` 只有两条 notes（单位；PM10 方法变化），**没有**解释这个断点。
- 影响：**18 个月 ×16 行=288 行**；不是 1 个数据录入错误、不能靠重新排序或插值修复。数据论文称 original 是 16 个行政区的 unmodified historical records，并不能支持“按现行 16 区回溯”这一解释。
- 当前处置：只标 `administrative_boundary`；不删这 288 行、不改 Jing'an、不补闸北、不擅自改变研究窗口。是否将主分析窗口改为 2016-01—2025-09、还是另立包含旧静安/闸北的定义，须作者决定并升版协议。

### 3.2 G1-B2 官方未报告而 original 有值：5 格（阻塞）

| 月份 | district | dataset pm25_ugm3 | 工作簿 Sources | 官方月报 |
|---|---|---:|---|---|
| 2022-04 | Changning | 18.4 | [42], [136] | 未报告 |
| 2022-04 | Hongkou | 24.8 | [42], [136] | 未报告 |
| 2022-04 | Chongming | 26.1 | [42], [136] | 未报告 |
| 2022-06 | Hongkou | 20.7 | [40], [136] | 未报告（表内“- -”） |
| 2022-07 | Hongkou | 20.7 | [39], [136] | 未报告（表内“- -”） |

- 官方 2022-04 月报原注（https://sthj.sh.gov.cn/hbzhywpt1143/hbzhywpt5156/20220525/6d9646fe9a494a4b8cfff98c96f56d6c.html ）：“2022年4月，长宁区、崇明区和虹口区因受新冠疫情影响，当月空气质量监测数据有效天数不足，因此未对上述三个区开展环境空气质量评价。”该月其余 13 区值均与原表相符。
- 2022-06、2022-07 的官方月报中，虹口区 PM2.5 月均浓度分别为缺失“- -”；该两月其余 15 区都匹配。
- 这 5 格的 `Sources` 都含 [136]。工作簿仅在 `Data sources` 写：“Shanghai Municipal Ecology and Environment Bureau. Shanghai Air Quality Real-time Publishing Platform: Historical Data Query System. Available at: https://sthj.sh.gov.cn [Accessed 3 November 2025]。”没有给明确的查询页、参数、快照或导出规则。本次未取得可独立定位的 [136] 历史查询页面，无法复现这 5 格由哪条记录、按什么规则填入。
- 数值有限、可计算，不等价于它已被证明来自官方月报。暂不判定它是伪造或错误；按 G1 的“来源合法可追溯、单位和区划口径明确”要求，须由作者决定：接受 original 值并明确标注“仅作者数据表 [136] 支撑，非官方月报直接值”，还是作为缺失/另行处理。实现 agent 不静默保留为“实测”，也不擅自删除或插补。

### 3.3 G1-B3 许可冲突与可追溯性（阻塞）

NESDC 页面标签写 CC BY-NC 4.0 但链接到 CC BY 4.0，页脚又有未经书面许可不得复制的文字；Zenodo 记录为 cc-by-4.0，配套论文文章是 CC BY-NC-ND 4.0。许可依据不能由实现 agent 自选。当前只在本地取用；原始 xlsx 与候选面板不入公开 git。完整链接、原文、获取与同一性证据见 `docs/05_data/provenance.md`。作者须确认在此任务中的使用/引用/再分发口径。

## 4. G1 逐项评估与放行条件

| G1 条件（plan §P1） | 结果 | 说明 |
|---|---|---|
| 合法、可追溯的数据来源 | 未完全成立 | 身份 hash 与 Zenodo 重取相同；许可冲突待作者（G1-B3）；5 格仅 [136] 有待核（G1-B2） |
| 确为指定 original 表与字段 | 成立 | `District-level_Data(original)` 的 `PM2.5_mean`，没有使用 computed |
| 16 区 × 135 月完整唯一 | 算术成立、语义未成立 | 2,160 行、每月 16、零重复；但前 18 个月是旧 17 统计单位口径（G1-B1） |
| 数值可计算 | 成立 | 无缺失/非数值/非有限/负值，范围 11.8–99.0 |
| 单位与区划口径明确 | 单位成立、区划未成立 | µg/m³ 明确；Jing'an 跨断点不是同一地理范围（G1-B1） |

**G1 的正式记录是 pending/未通过，P1 blocked；不是 failed，也不进入 P2。** 在作者裁断前，不进行 P2 描述分析，不建立预测数据集，不训练任何模型，不插值、不删区、不换表。作者决定入口：`docs/01_tracking/gates/G1.md`。

## 5. 复现与追溯快照

- `qc_results.json` 的 `input.sha256` 与 config/raw 一致；`output.sha256` 与落盘候选面板一致。面板的编码 UTF-8、换行 LF；表头为 `date,year,month,district,pm25_ugm3`。
- 完整 135 条逐月记录在 `official_report_audit.json`；`summary` 给出 2,139/0/5/16/288 等计数，`administrative_boundary.months` 列出 18 个月与引文，`official_quotes` 保存 2022-04、2015-12、2022-06、2022-07 的核对文字，`header_aware_reparse.results` 保存四个重解析月的官方值。
- 数据文件身份、论文引用、访问日期和许可冲突的完整说明见 `docs/05_data/provenance.md`；决策记录在 `docs/01_tracking/decisions.jsonl`，事件在 `docs/01_tracking/trace.jsonl`。
