# P6.2 文档合规整改登记｜DOC-P6-05-01 强制限制披露补写

| 字段 | 值 |
|---|---|
| 修订 ID / 时间 | P6.2-DOC-001；2026-12-27T21:07:04+08:00（Asia/Shanghai） |
| 授权 | 作者 2026-12-27T21:04:08+08:00 确认 Phase6.1 进度，批准 Phase6.2 补写披露与统一措辞；不改数字、预测、参数、结果文件，不重新评分、调参或新增模型。 |
| 状态 | **文档整改完成，待作者审阅**；G6 仍 PENDING，author_signed=false，未进入 P7；Phase6.2 已开始并完成本修订。 |
| Finding | [独立复核报告](independent_verification.md) 的 DOC-P6-05-01（§8.2/§9.1）：P5 报告无四项强制限制块；RQ3 缺旧区划/18 月/288 行明说；P4 报告亦被提醒。数值/结构差异仍为 0。 |
| 机读登记 | [p6_2_disclosure_revision.json](p6_2_disclosure_revision.json) |
| 待作者审阅 | [p6_2_author_review_record.md](p6_2_author_review_record.md)（空白未签，不能代签） |

## 1. 改了哪些文档（只改文档）

| 文档 | 修订前 SHA-256 / 字节 | 修订后 SHA-256 / 字节 | 性质 |
|---|---|---|---|
| [p5_validation_report.md](../04_results/p5_validation_report.md) | `2b69922022062bad28b197056777877750e0ea7b48ab29f6150afdc9ba0cfc93` / 10,301 | `8764bced2e909959bd4eda34a416ae7f3ba8b853a7af3594cfe6253b36faac3e` / 12014 | 仅 §1.1 新增四项披露及状态措辞；原有数字/表图/链接未改 |
| [rq3_findings.md](../04_results/rq3_findings.md) | `e761bfe6fb8f4a5340ef333030e27499b715c23d0b00bfdfa06c802b6cc34096` / 9,036 | `3dbffc2e14baba95d03162b91b837eb0129402b397c44c66d563ea58944009da` / 9689 | 第19行补全旧区划排除与统一四项披露，状态措辞更新；数值未改 |
| [p4_validation_report_addendum.md](../04_results/p4_validation_report_addendum.md)（新增） | — | `c1b0221c71d403de05e15f6cacdbf12de1046d2a5b14056514b34056fcc4e4b4` / 3,250 | 同口径四项披露补遗；原 P4 报告与 p4_validation.json 不动 |

**为什么 P4 只补遗、不直接改原报告：**`p4_validation_report.md`（SHA-256 `fef45c9e3852306da8597f0145ebaa5add6fc1474badd58717bf2d902df2a1f1`）在作者确认的 `test_lock_v1.json.file_fingerprints` 中，也是 `p4_validation.json.outputs` 的一项。直接编辑会破坏签署锁与 G4 证据，因此原报告 3,220 B 逐字节保持，同口径四项披露写入新增补遗并与原报告一并阅读。`p4_validation.json` 也未改（SHA-256 `b82e0b120b7b22ea55437df17adab69fa5539e3c1d1a7518a2abfc78a8d76687`）。

## 2. 四项披露覆盖检查（三份报告均通过）

| 检查 | 要求 | P5 报告 §1.1 | RQ3 第19行 | P4 补遗 §2 |
|---|---|---|---|---|
| D01 | 2014-07—2015-12 旧静安/闸北 17 统计单位口径，18 月/288 行已排除；主窗 117 月/1,872 行 | 有 | 有 | 有 |
| D02 | 五个 official-silent 原值、仅 [136] 标引、非官方月报直接值、不插补 | 有 | 有 | 有 |
| D03 | 16 区等权，不是人口/面积/经济加权或人口暴露/官方全市统计 | 有 | 有 | 有 |
| D04 | computed 是发布方重建/补齐、非直接实测；仅 v0.3 的 S1/S2 描述性补充，不进特征/模型/选参/Test | 有 | 有 | 有 |

四类×三份文档共 12 个覆盖项全通过（关键词复核明细见机读 JSON；仅检查文字，不把文档整改当数值新证据）。原 [独立复核报告](independent_verification.md) 是 P6.1 历史证据，本次不改；其 Finding 由本登记和待作者签记录回应。

## 3. 不改数字的证据与边界

- 重新读盘并重算 P5 结果 manifest 的 **17/17 项输出 SHA-256**（预测 1、表 8、图 4、leakage recheck、execution、attempt、recovery），全部与 `p5_locked_test_results.json` 的 `outputs` 相同；见机读 JSON `numerical_immutability.protected_outputs`。
- 不改 P4/P5 数字、预测、参数、模型、重采样、锁定、协议或数据；未再拟合、未再预测、未再 bootstrap，**未再评分**。`test_lock_v1.json` / v0.3 protocol 的 SHA-256 未变；仍仅一次 locked Test 评分，execution_index=1。
- 不改原 P4 报告、p4_validation.json；P4 报告补遗只是同口径披露。P5 报告原有章节号未改，§1.1 位于 §1 之后。
- 作者此项授权是文档整改，不是 G6 签字；G6 状态仍 pending，author_signed=false，P7 planned/pending，未进入 P7。
