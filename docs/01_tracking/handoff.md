# 换班条（handoff）｜2026-12-27｜协议 v0.3，P0–P3 与 G0–G3 通过；等待 P4 指令

> 换班先读本文件，再读 state.json、research_protocol.md v0.3 §4、gates/G3.md、docs/05_data/forecast_data_dictionary.md、forecast_dataset_metadata.json、p3_leakage_report.json；不依赖聊天记忆。

## 当前状态

- 作者 2026-12-27 16:52:16 明确批准进入 P3：“作者审核通过，确认进入 P3，按协议执行。”
- `docs/00_protocol/research_protocol.md` 为 v0.3 active；P1 status=done/G1 passed，P2 status=done/G2 passed，**P3 status=done、G3 passed**。P4 保持 planned/pending，blocked_by 与 awaiting_student 均为空。
- P3 仅构造下一月逐区预测的输入表、数据字典、切分清单与自动泄漏检查；没有拟合模型，没有验证/Test指标，也没有选参。**下一步向作者报告并等待明确 P4 指令；不得自动开始 P4、调参或对验证/Test评分。**

## P3 产物（路径相对仓库根；本地派生CSV不入git）

- `data/processed/forecast_dataset.csv`：1,296行×35列（target_date,district,y + 31特征 + split），150,769字节，SHA-256 `00276f5ec56fd73cc11984967abb9808834fe41c9cb7405ce89915d0999f2483`；被.gitignore明确排除、仅本地。
- `docs/05_data/forecast_dataset_metadata.json`（20,354 B，`58f8253165133d430027595eed5ed7b82b58f6108939922087ad34ca4fbd9062`）：版本、字段/角色/单位、特征定义指纹、参考类、固定切分、来源限制、强制披露、modeling_status。
- `docs/05_data/forecast_data_dictionary.md`（11,686 B，`200743551f3a9c77166820c1d1ae513e088a1ca6e07f0e5934c994ab1d43adcf`）：35列字典、31特征逐项定义、参考类与不可越界说明。
- `docs/05_data/forecast_split_manifest.csv`（31,707 B，`589914c2547b813689c2d2aef2cfe37db127747fc6e871d02501c5a16669c376`）与 `.json`（1,525 B，`0d3b6a0523761c42ea8252d98aca9c2b2adcfa1a37a0a658cfcd792e2ae922bb`）：每目标月/区/切分清单与指纹。
- `docs/05_data/p3_leakage_report.json`（24,398 B，`699e375ff42f59da46877b9525cda6eeadef5fdf26d3fdd647f48b6996849aec`）：27/27 checks、G3_PASSED、81个cutoff扰动结果。
- `src/saqra/forecast_data.py`（31,802 B，`d0affa78404d0d846201b6c378694e462a027dbb1a91f40534f9c2c0c19e48fd`）；`scripts/p03_build_forecast_dataset.py`（14,599 B，`ab368b6b22631d9880f28a6237899765abf31959f6c0230e9f6943a5699934ea`）；`tests/test_p3_forecast_contract.py`（16,126 B，`b2c9bd30591df7d56114830a4fe95d681850fb300cd74444d1873116cfad812c`）。
- G3记录 `docs/01_tracking/gates/G3.md`（8,488 B，`1bea4aa638b0dd13f62fa50f808aa7be6625eea0c6b321bbe25f1c3c18ef5142`）；state当前SHA `33a00f44219a955694e0c4f0a423039c7fe4ed0388b2a3ec14f80e9751e8a241`。

## P3 冻结契约（31特征，不多不少）

- 目标：每区每月预测该区下一自然月 PM2.5 月均。目标月 2019-01—2025-09 共81月×16区=1,296行；不是随机抽样。
- 特征：`lag1`、`lag2`、`lag3`、`lag12`、`mean_lag1_3`（5列，同区历史原值）+ `month_02`…`month_12`（11列）+ 15个区县哑变量（列名如 `district_Changning`、`district_Jingan` — 以metadata的feature_columns为准）。参考月=1月（month_01省略），参考区=Baoshan（没有district_Baoshan列，其15区哑变量全0）。特征定义SHA256 `75a69f193277cb1c83ab497570baa7af7310b29aab550fc1faab664b01fa7910`。
- `lag12` 是去年同月（目标月−12），**不是过去12月均值**；`mean_lag1_3=(lag1+lag2+lag3)/3`。特征源日期严格早于目标月并须存在；2019-01的lag12回到2018-01合法。`y` 是目标，`split` 仅元数据，均不得当特征。
- 固定顺序时间切分：Train 2019-01—2022-12（48月/768行）、Val 2023-01—2023-12（12月/192行）、Test 2024-01—2025-09（21月/336行）；同月16区不拆，不随机打乱。行序按target_date升序 + config.district_order。
- 数据行序由config固定；缺值0、无重复目标键、每月16区/每区81行、所有y等于同区目标月original PM2.5。不得用其他污染物、AQI、气象、年份、外部数据或v0.3 S1/S2 computed。
- 27/27自动检查通过，G3三项条件全真（特征清单精确；时间/组别/边界全过；Test标签未用于调参/选模型）。P01逐81目标月扰动：81 cutoff×16区×31特征=40,176格changed=0（绝对容差1e-12），每个cutoff目标月y变16行，未来特征也变（说明扰动生效）。无模型拟合/无预测指标。

## 持续不变口径与披露

- 主面板 1,872 行（2016-01—2025-09，117月×16区），SHA-256 `8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208`；源审计2,160行只作审计，2014-07—2015-12的18月/288行旧区划已排除，未进入预测表。
- 5个official-silent original值仅 [136] 标引、非官方月报直接值：2022-04 Changning 18.4/Hongkou 24.8/Chongming 26.1、2022-06 Hongkou 20.7、2022-07 Hongkou 20.7（µg/m³）；保留原值不插值，所有下游继续披露。
- 原PM2.5主面板、窗口、16区等权、两基线+OLS+随机森林设计未改；v0.3 computed只属P2描述补充，非直接实测，**不进P3特征、P4选参或Test**。等权不是人口暴露，描述不作因果/显著性/预测性能。
- 协议v0.3 §4.3的四方法与调参规则仍留给P4；本轮没有任何拟合（0 models fitted）、无验证/Test评分。P4前应再次自动泄漏检查，并须按协议取得G4作者签字后才允许唯一一次Test。

## 追踪与下一步

- `state.json`：P3 done/G3 passed、evidence共13项；P4 planned/pending/evidence[]，blocked_by与awaiting_student均空。`claims.csv` 共22条（C-P2-001..014 + C-P3-001..008）；`decisions.jsonl` 追加D-20261227-017（P3特征表与泄漏检查；protocol_change=false/test_seen=false）。全部current-reference SHA已在trace中刷新，JSON/JSONL解析通过。
- 关闭后完整 unittest 30/30 OK（P1 11 + P2 9 + P3 10），p3_leakage_report 27/27，p2_validation 36/36；P1/P2只改下一阶段相态断言，数据结果未改。`git diff --check` clean。
- 下一步：向作者报告P3/G3完成并**等待明确进入P4的指示**；不得自动开始P4、拟合模型、选参或查看Test指标。
- 阅读顺序：handoff.md → state.json → research_protocol.md v0.3 §4 → gates/G3.md → forecast_data_dictionary.md → forecast_dataset_metadata.json → p3_leakage_report.json → trace.jsonl 末尾。
