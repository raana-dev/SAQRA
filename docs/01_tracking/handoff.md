# 换班条（handoff）｜2026-12-27｜协议 v0.3 生效，P1/G1 通过，P2 起点就绪

> 换班先读本文件，再读 state.json、research_protocol.md v0.3、gates/G1.md 与 docs/05_data/provenance.md；不依赖聊天记忆。

## 当前状态

- 作者 2026-12-27 15:50:15 原话：「批准提案，把v0.3proposal加入archive，再进行升级，最小有效前提下进行必要修改。commit message符合CC规范。」
- 作者 2026-12-27 16:19:15 原话：「已审阅，批准，将工作树拉至phase2起点，完成任务。」
- `docs/00_protocol/research_protocol.md` 已升级为 **v0.3 active**。v0.2 原文逐字节归档为 `docs/00_protocol/archive/research_protocol_v0.2.md`，sha `b440bee32f038e90e62c152694678688f050f7ef69ffcb02cf54687ee3f024eb`；批准版提案归档为 `docs/00_protocol/archive/research_protocol_v0.3_proposal.md`。
- P1 status=done、G1 gate_status=passed；P2 status=in_progress、G2 gate_status=pending。**本次只完成 P2 入口切换，没有生成 RQ1/RQ2 或 S1/S2 结果。**

## v0.3 唯一新增内容

- **S1**：全市 computed PM2.5 与主面板 16 区等权 PM2.5 月均对照；2016-01—2025-09，117 月；delta=全市−等权，报告 mean(delta)、平均绝对差、均方根差、最大绝对差，不称预测误差。
- **S2**：区县 computed 仅取 2016—2024 九完整年；PM2.5/PM10/O3/NO2/SO2/CO/AQI_Good_Rate_pct 七指标；每区每年 12 月等权均值，再对 16 区算 CV（ddof=0），共 63 格。
- computed 只作描述补充；不得替换 original PM2.5，不进入预测特征、模型、选参或 Test，不补回旧区划段，不作因果解释。非 PM2.5 含发布方重建/补全值，必须披露，不称直接实测。
- `configs/study.json` 的 `supplementary` 固定两份 CSV 的 SHA-256、窗口、指标、单位、公式和 forecast_use=false。

## 不变的主数据与预测契约

- 主面板 `data/processed/pm25_panel.csv` 仍为 1,872 行，2016-01—2025-09，117 月×16 区；sha `8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208`。
- 源审计副本 `data/processed/pm25_panel_source_audit.csv` 仍为 2,160 行；sha `37d19a34e74014efe6892cd566cfebfb423d99c4fa65025cd3df62121e3539d9`。2014-07—2015-12 的 288 行继续排除。
- Train 2019–2022、Val 2023、Test 2024-01—2025-09；lag/类别特征、两基线、OLS、随机森林与 Test 唯一一次评分均不变。
- 原件 `data/raw/Shanghai_Air_Quality_Dataset_2014-2025.xlsx` sha `693a3d5d12de250ea000493727d6fa9f5e7cd01f1673a8b6c74c848618d5cdf2`。

## 补充输入（只本地，不入公开 Git）

- `data/raw/Shanghai_District_Air_Quality_Dataset_2014_2025+(computed).csv` sha `03d0efc39ab453dfd90af2b04f0702ffd08fa82335ebcf16195d307ee5253dbc`。
- `data/raw/Shanghai_Municipal_Air_Quality_Dataset_2014_2025(computed).csv` sha `d9fd5b765e6ba566e67f875f1999864e00be99284d4b2c759859a2b179cb94f6`。
- 两文件沿用作者确认的 CC BY-NC 4.0 许可依据和署名/非商业要求；许可冲突原始证据仍在 provenance，不扩大为无条件再分发。

## 持续披露与验证

- 5 格 original 仅 [136] 标引、非官方月报直接值：2022-04 Changning 18.4/Hongkou 24.8/Chongming 26.1、2022-06 Hongkou 20.7、2022-07 Hongkou 20.7。所有下游产物持续披露。
- 升级后重跑：QC **46/46 passed**，unittest **11/11 OK**；主面板和源审计副本 SHA 均未变化。
- 决策 `D-20261227-015` 记录作者批准与 v0.3 生效；`trace.jsonl` 追加升级事件并刷新 current-reference SHA。

## 下一步

从 P2 执行卡第 1 步开始，按协议 §3/§3.1 同时实现 RQ1/RQ2 与 S1/S2 固定表图，再写事实备忘、抽查记录并申请 G2；不得把补充输入接入 RQ3，不得改窗口、公式或预测设计。

## 读文件顺序

handoff.md → state.json → research_protocol.md v0.3 → archive/research_protocol_v0.3_proposal.md → gates/G1.md → docs/05_data/provenance.md → trace.jsonl 末尾。
