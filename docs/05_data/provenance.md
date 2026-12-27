# P1 数据来源、版本与许可记录（provenance）

日期：2026-12-27（Asia/Shanghai）。阶段：P1 数据体检。**状态：G1 未通过，P1 blocked，待作者裁断；本文件记录证据，不构成许可法律意见。**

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
- 初次取得路径：论文 Code availability 指向的作者 GitHub 仓库；随后以 Zenodo 官方 API 重取版本记录 18017958 的文件（`https://zenodo.org/api/records/18017958/files/Shanghai_Air_Quality_Dataset_2014-2025.xlsx/content`），本地原件与下载字节的 SHA-256、MD5、byte count 相同，Zenodo 记录列出的 MD5 也相同。因此固定的是同一文件内容，不是同名不同版本。
- 工作簿含 6 个工作表：`Summary`、`District-level_Data(original)`、`City-level_Data(original)`、`District-level_Data(computed)`、`City-level_Data(computed)`、`Data sources`。本研究的唯一数据输入是 `District-level_Data(original)` 的 `Year, Month, District, PM2.5_mean` 四列；`computed` 和其他污染物未参与候选面板。
- NESDC 页面显示“公开共享：填写用途后直接下载数据”，但 2026-12-27 的 `getFileListByResourceId?resourceId=6ae95c1a7e281726cbd2b414` 返回文件列表为空/文件数 0，页面有“保护期内，不展示文件列表”的注释；因此当日未从 NESDC 站内取得附件。可复取来源为 Zenodo 版本记录；此事实不消除下面的许可歧义。
- 原始文件只读保留在本地；`data/raw/*.xlsx` 与候选面板 `data/processed/pm25_panel.csv` 均被 `.gitignore` 排除，不随仓库公开分发。`data/raw/README.md` 记录身份和路径。

## 3. 许可、引用与二次分发状态的证据（未由实现 agent 裁断）

1. NESDC 详情页在 2026-12-27 的可见“数据使用许可协议”标签文字为 **CC BY-NC 4.0**，但该链接的 href 指向 `https://creativecommons.org/licenses/by/4.0/`（CC BY 4.0）；两处不一致，不能自行选一个作为确定许可。
2. 同一 NESDC 页面页脚又写：“未经本平台书面许可，任何单位及个人不得以任何方式或理由对上述数据产品、服务、信息、材料的任何部分进行复制、修改、抄录、传播及销售。”页面还要求成果按引用方式同时标注参考文献与数据引用，并提到将可公开成果电子版发送至 nesdc@igsnrr.ac.cn、邮件标题“国家生态科学数据中心 资源共享服务发表成果”的流程。
3. Zenodo 记录 18017958 的机器可读许可为 `cc-by-4.0`；配套论文文章本身标注 CC BY-NC-ND 4.0。文章许可不自动等于数据集许可，故不据此免除数据许可核验。
4. 保守临时处置：在作者明确许可依据前，不把数据集或候选面板在公开仓库分发、不宣称已获再许可；只在本地为质量检查读取。此处置是风险控制，不是已经解决许可问题（G1-B3）。

## 4. 与来源真实性直接相关的核验及边界

- 工作簿的 `Data sources` 有 [1]–[136] 条；[1]–[135] 对应 2014-07—2025-09 共 135 个月的上海市生态环境局月报，[136] 是上海市空气质量实时发布平台历史查询入口（只有主页 URL，未给具体页面/API）。逐月 HTTP 核对、表头感知解析、官方替代页及次要镜像的证据在 `docs/05_data/official_report_audit.json`，机器检查摘要在 `docs/05_data/qc_results.json`。
- 可读主源或同一部门官方替代页共 134 个月，逐区县对照 2,139 个给出的 PM2.5 月均值，**全部相等、0 个不符**；2015-01 的官方链接 404，只用上海市政府转载的次要镜像在 16 个对应区多核对到 16 个值，均相符，单列为次要证据。2020-03 的原表链接返回 HTTP 200 但只有空壳，另找到同一部门官方页替代并核对 16 个值。4 个表头列序不同的月份（2021-01、2022-03、2022-04、2024-06）经按列名重解析后同样 0 不符。
- 但 5 个 PM2.5 月均值在可读的官方月报中未报告，而 `original` 表有数值且列了 [136]：见质量报告 G1-B2。配套数据论文把 `original` 称为“unmodified historical records”，但这句话不是逐值的独立溯源；在核清这 5 格和行政区划断点之前，不能把原表所有行称作“未经处理、经官方月报逐值核实的实测”。
- 2014-07—2015-12 共 18 个月的官方月报是 17 个统计单位（旧静安区与闸北区分列）；数据集用 16 行，其中 Jing’an 为旧静安区单列的数值而非现行 16 区口径。见质量报告 G1-B1。
- 元数据小问题：2014-10 Yangpu 的 `Sources` 标成 [133]（2014-09），同月其余 15 区为 [132]（2014-10）；该区数值仍与 2014-10 官方月报一致，是引用标签不一致，不改数值。

## 5. 关联产物

- 机器可读逐月来源审计：`docs/05_data/official_report_audit.json`（135 个月、每条 URL/http_status/核对依据/是否有官方缺值）。
- 机器可读 QC 与异常标记：`docs/05_data/qc_results.json`（38/38 项算术与结构化检查通过；仍因三个 G1 阻塞不通过关口）。
- 候选标准面板（不是已获 G1 许可的正式分析数据）：`data/processed/pm25_panel.csv`，2,160 行加表头，SHA-256 `37d19a34e74014efe6892cd566cfebfb423d99c4fa65025cd3df62121e3539d9`；由 `scripts/p01_data_qc.py` 生成。
- 许可、窗口和 5 格取舍须作者裁断：`docs/01_tracking/gates/G1.md`。在裁断前停留 P1，不进行 P2，也不实现 P3–P5 的建模。
