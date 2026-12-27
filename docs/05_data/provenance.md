# P1 数据来源、版本与许可记录（provenance）

日期：2026-12-27（Asia/Shanghai）。阶段：P1 数据体检。**状态：G1 通过（主数据契约 v0.2，作者 2026-12-27 14:50:26 裁断）；P1 done；当前协议 v0.3，S1/S2 尚未执行。** 本文件记录证据与作者许可裁断，不构成法律意见。

## 1. 数据集标识与固定版本

| 项目 | 记录 |
|---|---|
| 数据集中文题名与发布方 | 2014年7月至2025年9月上海市及16个行政区时空连续空气质量数据集；国家生态科学数据中心（NESDC），2026 |
| 作者/机构（页面引用方式） | 邓伟；杨海霖；上海海事大学 |
| 数据页面 | https://www.nesdc.org.cn/sdo/detail?id=6ae95c1a7e281726cbd2b414 |
| 团队/项目页 | https://www.nesdc.org.cn/otherProject/index?menuId=team&projectId=1343 |
| DOI（页面引用方式） | https://doi.org/10.1038/s41597-026-07922-9 |
| CSTR | https://cstr.cn/15732.11.nesdc.ecodb.rs.airquality.shanghai |
| 配套数据论文 | Deng, W.; Yang, H. *Reconstructing a 16-District Spatio-Temporal Air Quality Inventory for Shanghai (2014–2025): Reverse Backcasting via Hierarchical Multi-Layer Stacked Generalization*. Scientific Data 13:1590 (2026). DOI 10.1038/s41597-026-07922-9；PMID 43015308；PMCID PMC13754775 |
| Zenodo 概念 DOI | https://doi.org/10.5281/zenodo.18017957（all versions） |
| Zenodo 版本记录 | record 18017958，DOI 10.5281/zenodo.18017958，https://zenodo.org/records/18017958；记录日期 2025-12-22 创建、2025-12-23 修改；resource_type=Dataset；access_right=open；license.id=cc-by-4.0 |
| 论文 Code availability | https://github.com/Shanghai-AirQuality-Research/Shanghai-AQ-Reconstruction-AMLSG |
| 本次访问/核验日期 | 2026-12-27（Asia/Shanghai） |

页面引用方式原文：邓伟；杨海霖；上海海事大学. 2014年7月至2025年9月上海市及16个行政区时空连续空气质量数据集[DS/OL]. 国家生态科学数据中心, 2026. https://doi.org/10.1038/s41597-026-07922-9. https://cstr.cn/15732.11.nesdc.ecodb.rs.airquality.shanghai.

## 2. 实际取得的文件和身份核对

- 工作簿：`Shanghai_Air_Quality_Dataset_2014-2025.xlsx`；327,296 bytes；SHA-256 `693a3d5d12de250ea000493727d6fa9f5e7cd01f1673a8b6c74c848618d5cdf2`；MD5 `487b070ae4892854bee198e6e50af2e5`。本地只读原件：`data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx`。
- 初次取得路径：论文 Code availability 指向的作者 GitHub 仓库；随后以 Zenodo 官方 API 重取版本记录 18017958 的文件（`https://zenodo.org/api/records/18017958/files/Shanghai_Air_Quality_Dataset_2014-2025.xlsx/content`），本地原件与下载字节的 SHA-256、MD5、byte count 相同，Zenodo 记录所列 MD5 也相同。因此固定的是同一文件内容。
- 工作簿含 6 个工作表：`Summary`、`District-level_Data(original)`、`City-level_Data(original)`、`District-level_Data(computed)`、`City-level_Data(computed)`、`Data sources`。主面板唯一数据输入是 `District-level_Data(original)` 的 `Year, Month, District, PM2.5_mean` 四列；`computed` 和其他污染物未参与标准化面板。v0.3 补充输入另记于 §6。
- NESDC 页面显示“公开共享：填写用途后直接下载数据”，但 2026-12-27 的 file-list 接口返回文件数 0 并有“保护期内，不展示文件列表”的页面提示；当日未从 NESDC 站内取得附件。可复取来源为 Zenodo 版本记录；此事实不改变已确认的许可依据。

## 3. 许可、引用与分发：原始冲突证据及作者裁断

### 3.1 作者裁断（生效结论）

作者 2026-12-27 14:50:26 原话：“Q3: 本地分析继续，已确认公开共享，CC BY-NC 4.0”。结合 G1-Q3 的题面，登记为：作者确认该数据公开共享，**以 CC BY-NC 4.0 作为本任务再利用的许可依据**，并确认本地分析继续。该裁断记在 `configs/study.json` 的 author_rulings、D-20261227-013 和 G1.md。

依此：引用必须按上面的作者/来源方式署名，成果署名与引用包括邓伟、杨海霖、上海海事大学，NESDC 数据集名称、DOI 与 CSTR；使用限非商业。作者没有批准把原始 xlsx 或派生 CSV 随公开仓库/附件再分发；继续保守本地保留（`data/raw/*.xlsx` 与 `data/processed/*.csv` 均由 `.gitignore` 排除）。不得把本裁断扩大为无条件再分发。

### 3.2 冲突的原始证据（保留供追溯）

1. NESDC 详情页 2026-12-27 的“数据使用许可协议”标签文字为 **CC BY-NC 4.0**，但链接 href 指向 `https://creativecommons.org/licenses/by/4.0/`（CC BY 4.0）；两处不一致，所以曾作为 G1-B3 阻塞上报，现由作者 Q3 裁断选定 CC BY-NC 4.0。
2. 同页页脚写：“未经本平台书面许可，任何单位及个人不得以任何方式或理由对上述数据产品、服务、信息、材料的任何部分进行复制、修改、抄录、传播及销售。”页面还要求成果按引用方式同时标注参考文献与数据引用，并提到将可公开成果电子版发送至 nesdc@igsnrr.ac.cn、邮件标题“国家生态科学数据中心 资源共享服务发表成果”的流程。该平台页脚文字没有被改写；本任务的分发范围依作者 Q3 仍限定本地、不分发原件/派生 CSV。
3. Zenodo 记录 18017958 的机器可读许可为 `cc-by-4.0`；配套论文文章本身标注 CC BY-NC-ND 4.0。文章许可不自动等于数据许可，故本任务以作者指定的 CC BY-NC 4.0 为再利用依据，而非自行选 Zenodo 的 cc-by-4.0。

## 4. 来源真实性核验与必须持续披露的限制（v0.2）

- 工作簿 `Data sources` 有 [1]–[136] 条；[1]–[135] 对应 2014-07—2025-09 共 135 个月的上海市生态环境局月报，[136] 是上海市空气质量实时发布平台历史查询入口（只有主页 URL，没有具体页面/API/快照）。逐月 HTTP 核对、表头感知解析、官方替代页与次要镜像证据在 `docs/05_data/official_report_audit.json`。
- 原全表 135 月审计：可读官方主源或同部门替代页共 134 个月，逐区县对照 2,139 个官方给值全部相等、0 不符；2015-01 官方链接 404，只用非官方次要镜像另核 16 个值全相符；2020-03 的原表链接 HTTP 200 但无表，改用同部门官方页核对 16 值；4 个月（2021-01、2022-03、2022-04、2024-06）表头列序不同，按表头重解析后 0 不符。
- **v0.2 主分析窗 2016-01—2025-09**：117 月、1,872 行；1,867 个官方给值全部匹配、0 不符；官方未报告而 original 有值的 **5 格**必须持续披露：2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7。Official 2022-04 原注说明三区受新冠疫情影响有效天数不足未评价，2022-06/07 虹口官方表为“- -”。
- 这 5 格的 `Sources` 都含 [136]。[136] 仅记“Shanghai Municipal Ecology and Environment Bureau. Shanghai Air Quality Real-time Publishing Platform: Historical Data Query System. Available at: https://sthj.sh.gov.cn [Accessed 3 November 2025].”，无具体页面、参数或快照，本次未能独立复现该 5 格历史查询。作者 Q2：保留 original 原值并持续披露来源限制。**不得称全部值经官方月报逐值核实，也不得称未经处理实测；这 5 格不是官方月报直接值。**
- **2014-07—2015-12（18 月 ×16 行=288 行）**：官方月报是 17 个统计单位（旧静安与闸北分列）；original 只有 16 行，无闸北，Jing'an 是旧静安单列值（例 2015-12：dataset Jing'an=81.0，旧静安 81，闸北 88；官方注“为保证数据可比，本月静安区与闸北区仍分别统计。”），不是现行 16 区回溯。工作簿 Summary 只有两条 notes，没有解释。作者 Q1 使主分析从 2016-01 起；该 288 行退出所有分析窗，但保留在 `pm25_panel_source_audit.csv` 与原表，不删、不补闸北、不插值。
- 元数据小问题：2014-10 Yangpu 的 `Sources` 标 [133]（2014-09），当月其余 15 区为 [132]（2014-10）；其数值仍与 2014-10 官方月报一致，属引用标签异常且在已排除段。

## 5. 关联产物（v0.2）

- `docs/05_data/official_report_audit.json`：135 月逐条 URL/http_status/核对依据/官方缺值；旧 `summary` 保留全表计数，`main_window_summary` 为主窗计数，`author_rulings_applied` 记作者裁断。
- `docs/05_data/qc_results.json`：46/46 检查通过；`gate_assessment.outcome=G1_PASSED`、state_gate_status=passed、must_not_start_P2=false；强制披露也在此机器可读保存。
- 主分析面板 `data/processed/pm25_panel.csv`：1,872 行 + 表头，SHA-256 `8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208`；仅 2016-01—2025-09，已为 G1 通过后的正式分析表（G1 不授权自动开始 P2）。
- 原表来源审计副本 `data/processed/pm25_panel_source_audit.csv`：2,160 行 + 表头，SHA-256 `37d19a34e74014efe6892cd566cfebfb423d99c4fa65025cd3df62121e3539d9`；仅供审计，旧 18 月不得用于分析。
- v0.2 原文归档：`docs/00_protocol/archive/research_protocol_v0.2.md`（sha `b440bee32f038e90e62c152694678688f050f7ef69ffcb02cf54687ee3f024eb`）；v0.1 原文归档：`docs/00_protocol/archive/research_protocol_v0.1.md`（sha `63a9a3b7fb0516a6ec6f126e8773f683e59d8ee2409e65a6ca351cb904126607`）。当前协议 v0.3：`docs/00_protocol/research_protocol.md`。G1 裁断与记录：`docs/01_tracking/gates/G1.md`。

## 6. v0.3 已批准补充输入（登记，不代表已执行 P2）

| 文件 | SHA-256 | 唯一用途 |
|---|---|---|
| `data/raw/Shanghai_District_Air_Quality_Dataset_2014_2025+(computed).csv` | `03d0efc39ab453dfd90af2b04f0702ffd08fa82335ebcf16195d307ee5253dbc` | S2：2016—2024 七指标年度跨区 CV |
| `data/raw/Shanghai_Municipal_Air_Quality_Dataset_2014_2025(computed).csv` | `d9fd5b765e6ba566e67f875f1999864e00be99284d4b2c759859a2b179cb94f6` | S1：117 月全市 computed PM2.5 与 16 区等权序列对照 |

- 两文件来自同一 NESDC 数据集，沿用 §3 的作者许可裁断并只留本地，`.gitignore` 排除，不进入公开 Git。区县 computed 的 PM2.5 与原表逐值一致；其余污染物/AQI 为发布方重建/补齐产品，不得称为直接实测。
- 作者 2026-12-27 15:50:15 批准提案；批准版归档于 `docs/00_protocol/archive/research_protocol_v0.3_proposal.md`，决策 `D-20261227-015`。只批准 S1/S2 描述性补充，不批准新增预测变量、模型、窗口或 Test 使用。
