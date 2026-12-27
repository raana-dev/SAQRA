# 换班条（handoff）｜2026-12-27｜协议 v0.3，P1/G1 与 P2/G2 通过；等待 P3 指令

> 换班先读本文件，再读 state.json、research_protocol.md v0.3、gates/G1.md、gates/G2.md、docs/04_results/rq1_rq2_findings.md；不依赖聊天记忆。

## 当前状态

- 作者 2026-12-27 16:19:15 明确批准拉至 P2 起点：“已审阅，批准，将工作树拉至phase2起点，完成任务。”
- `docs/00_protocol/research_protocol.md` 为 v0.3 active; P1 status=done, G1 passed; **P2 status=done, G2 passed**。P3 保持 planned/pending，G3 尚未进入。
- P2 已交付：RQ1/RQ2 固定表图、v0.3 的 S1/S2 补充表图、事实备忘、独立抽查、p2_validation 36/36 与 G2 记录；**不得据此自动开始 P3**。

## P2 产物（相对仓库根）

- 事实备忘 `docs/04_results/rq1_rq2_findings.md`；验证 `docs/04_results/p2_validation.json`（36/36，G2_PASSED，sha ebbcaa609bfd81dabc3350763ad6263dbdf1a0df0aa8c966236120ee9061d4d1）；门记录 `docs/01_tracking/gates/G2.md`。
- 9 个表在 `results/tables/`：rq1_city_monthly.csv、rq1_annual_mean.csv、rq1_month_distribution_obs.csv、rq1_month_distribution_summary.csv、rq1_district_long_term_mean.csv、rq2_monthly_dispersion.csv、s1_city_monthly_comparison.csv、s1_city_discrepancy_summary.csv、s2_annual_district_cv.csv。逐文件 SHA/行数/列数见 p2_validation。
- 6 个 1800×1300 图在 `results/figures/`：4 张 RQ1/RQ2 必需图（城市月均+尾随12月、自然月分布、区长期均值排序、逐月 range/SD/CV）与 2 张 S1/S2 补充图。
- 可重跑脚本：`scripts/p02_descriptive.py`、`scripts/p02_spot_check.py`；模块 `src/saqra/descriptive.py`、`src/saqra/plotting.py`；测试 `tests/test_p2_descriptive.py`。
- 抽查：随机 4 月（2024-07、2025-09、2024-09、2023-07）加定向 2 月（2016-12、2022-04），换源独立重算 7 字段×6 月=42 比较，0 discrepancy，max_abs_diff 8.88e-16；`docs/04_results/p2_spot_check.md/.json`。

## 关键结果（全部为描述性）

- RQ1：城市等权月均 117 月总均 33.201763，最高 71.4375（2016-01）、最低 12.65625（2025-07）；2016—2024 完整年年均 46.9896、41.1094、37.2031、35.5260、31.3698、28.0052、25.4828、29.3177、28.9896；尾随12月有106个定义值，前11月留空，首值46.9896、最低24.8734（2023-02）、末值27.1302。
- RQ1 自然月：144 区月/自然月，1月均51.299最高、8月20.625最低。区长期均值（2016—2024、每区108月）：Qingpu 37.6667最高、Pudong 31.3704最低，首末差6.2963。
- RQ2（117月逐月）：range 均值8.0213675、SD(ddof=0) 均值2.110526、CV 均值0.065539906；range最高20（2016-03）、CV最高0.118142（2016-08）、CV最低0.032495（2024-01）。不称趋势显著性。
- S1：n=117，mean(delta)=−0.9504807692、mean|delta|=1.1118055556、RMSE=1.4665178984、max|delta|=4.1875（2016-12）；最大正差+1.9375（2020-02），正16/负99/零2。delta=全市computed−16区original等权，**不是模型预测误差**。
- S2：63格（2016—2024×7指标）；全表CV最小0.007248（2020 AQI）、最大0.157673（2023 NO2）；NO2九年CV均值 .132521最高、AQI .015454最低、PM2.5 .051479。CV为无量纲相对离散，不是监测质量/预测性能/因果。

## 不变口径与持续披露

- 主面板 1,872 行（2016-01—2025-09，117月×16区），sha 8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208；源审计 2,160 行仍只作审计，2014-07—2015-12 的 18月/288行排除。
- 5 个 official-silent original 值仅 [136] 标引、非官方月报直接值：2022-04 Changning 18.4/Hongkou 24.8/Chongming 26.1、2022-06 Hongkou 20.7、2022-07 Hongkou 20.7；不插值，所有 P2 表/图/备忘披露。
- 所有年度、自然月和区长期均值只用 2016—2024 九个完整年，2025 不完整段不入内。16区等权不是人口加权暴露或官方全市指标。
- v0.3 computed 仅描述补充：发布方重建/补齐、非直接实测；不替换 original PM2.5，不进特征/模型/选参/Test，不补旧区划段，不作因果解释。完整边界见 provenance 与 G2。
- 主窗口、等权、Train 2019–2022、Val 2023、Test 2024-01—2025-09、两基线+OLS+随机森林设计全部未改；P3 前仍不得碰 Test。

## 状态、追踪与下一步

- `state.json` 已记 P2 done / G2 passed、P3 planned / G3 pending 与证据；`claims.csv` 有 C-P2-001..014 共14条；decisions 记 D-20261227-016（抽查设计、protocol_change=false）；trace 追加 P2 事件并刷新 current-reference SHA。
- 关闭后完整 unittest 20/20 OK（P1 11 + P2 9），requirements 以实际 Python 3.12.14 为准并新增 pillow==12.3.0。
- 下一步是报告作者并**等待明确进入 P3 的指示**；不得自动开始 RQ3 建模，不得读取 Test 或更改预测设计。
- 读文件顺序：handoff.md → state.json → research_protocol.md v0.3 → gates/G2.md → docs/04_results/rq1_rq2_findings.md → p2_validation.json → trace.jsonl 末尾。
