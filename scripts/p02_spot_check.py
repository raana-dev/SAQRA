#!/usr/bin/env python3
"""P2 独立抽查：直接从原始 original 工作簿与全市 computed CSV 复算，再核结果表。"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import random
from datetime import datetime
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "Shanghai_Air_Quality_Dataset_2014-2025.xlsx"
CITY_COMPUTED = ROOT / "data" / "raw" / "Shanghai_Municipal_Air_Quality_Dataset_2014_2025(computed).csv"
TABLES = ROOT / "results" / "tables"
OUT = ROOT / "docs" / "04_results" / "p2_spot_check.json"
SEED = 20261227
RANDOM_N = 4
TARGETED = ["2016-12", "2022-04"]
TARGETED_REASON = {
    "2016-12": "S1 最大绝对差月、首个尾随 12 月值，且已给 S1 摘要提供极端值定位",
    "2022-04": "五个官方月报未报告但 original 保留的格中占三格；仅复核保留原值被一致纳入，不提升来源等级",
}
TOL = 1e-12


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> int:
    months = [(year, month) for year in range(2016, 2025) for month in range(1, 13)]
    months += [(2025, month) for month in range(1, 10)]
    labels = [f"{y}-{m:02d}" for y, m in months]
    rng = random.Random(SEED)
    sampled = rng.sample(labels, RANDOM_N)
    checked = sampled + TARGETED

    wb = load_workbook(RAW, read_only=True, data_only=True)
    ws = wb["District-level_Data(original)"]
    rows = list(ws.iter_rows(min_row=2, values_only=True))
    wb.close()
    raw: dict[tuple[int, int], list[float]] = {}
    for row in rows:
        y, m = int(row[0]), int(row[1])
        if (y, m) in months:
            raw.setdefault((y, m), []).append(float(row[3]))
    assert len(raw) == 117 and all(len(v) == 16 for v in raw.values())

    with CITY_COMPUTED.open(encoding="utf-8-sig", newline="") as f:
        city_computed = {(int(r["Year"]), int(r["Month"])): float(r["PM2.5_mean"]) for r in csv.DictReader(f)}

    def load_csv(name: str, date_field: str = "date") -> dict[str, dict[str, str]]:
        with (TABLES / name).open(encoding="utf-8", newline="") as f:
            return {r[date_field]: r for r in csv.DictReader(f)}

    city = load_csv("rq1_city_monthly.csv")
    dispersion = load_csv("rq2_monthly_dispersion.csv")
    s1 = load_csv("s1_city_monthly_comparison.csv")

    def mean(y: int, m: int) -> float:
        vals = raw[(y, m)]
        return sum(vals) / len(vals)

    checks = []
    max_diff_all = 0.0
    for label in checked:
        y, m = map(int, label.split("-"))
        vals = raw[(y, m)]
        direct_mean = sum(vals) / 16
        direct_sd = math.sqrt(sum((v - direct_mean) ** 2 for v in vals) / 16)
        direct_range = max(vals) - min(vals)
        direct_cv = direct_sd / direct_mean
        window = [(yy, mm) for yy in range(2016, 2026) for mm in range(1, 13)]
        idx = window.index((y, m))
        wt = window[idx - 11 : idx + 1]
        direct_trailing = sum(mean(*ym) for ym in wt) / 12
        direct_computed = city_computed[(y, m)]
        direct_delta = direct_computed - direct_mean
        date = f"{label}-01"
        published = {
            "city_mean": float(city[date]["city_mean_pm25_ugm3"]),
            "trailing_12m": float(city[date]["trailing_12m_pm25_ugm3"]),
            "range": float(dispersion[date]["range_pm25_ugm3"]),
            "sd_population": float(dispersion[date]["sd_population_pm25_ugm3"]),
            "cv": float(dispersion[date]["cv"]),
            "city_computed": float(s1[date]["city_computed_pm25_ugm3"]),
            "delta_s1": float(s1[date]["delta_city_minus_equal_weight_ugm3"]),
        }
        direct = {
            "city_mean": direct_mean,
            "trailing_12m": direct_trailing,
            "range": direct_range,
            "sd_population": direct_sd,
            "cv": direct_cv,
            "city_computed": direct_computed,
            "delta_s1": direct_delta,
        }
        diffs = {k: abs(direct[k] - published[k]) for k in direct}
        max_diff = max(diffs.values())
        max_diff_all = max(max_diff_all, max_diff)
        ok = max_diff <= TOL
        assert ok, (label, diffs)
        checks.append({
            "month": label,
            "selection": "random" if label in sampled else "targeted",
            "values_16_original_workbook": vals,
            "sum_16": sum(vals),
            "direct": direct,
            "published": published,
            "absolute_differences": diffs,
            "max_abs_difference": max_diff,
            "within_1e-12": ok,
            "trailing_window": f"{wt[0][0]}-{wt[0][1]:02d}..{wt[-1][0]}-{wt[-1][1]:02d}",
        })

    record = {
        "schema_version": 1,
        "record_id": "P2-SPOT-20261227-01",
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "protocol_version": "0.3",
        "method": "从 original 工作簿的 16 个区—月原值直接算 C、R、range、SD(ddof=0)、CV；从全市 computed CSV 直接取 M 并算 delta；然后与正式结果表对应单元格比较。",
        "sampling": {
            "month_frame": "117 个月：2016-01..2025-09",
            "seed": SEED,
            "random_count": RANDOM_N,
            "random_months": sampled,
            "targeted_months": TARGETED,
            "targeted_reason": TARGETED_REASON,
        },
        "sources": [
            {"path": str(RAW.relative_to(ROOT)), "sha256": sha256(RAW)},
            {"path": str(CITY_COMPUTED.relative_to(ROOT)), "sha256": sha256(CITY_COMPUTED)},
        ],
        "tolerance": TOL,
        "checks": checks,
        "summary": {
            "months_checked": len(checks),
            "random_months": RANDOM_N,
            "targeted_months": len(TARGETED),
            "numeric_fields_compared": 7,
            "comparisons": len(checks) * 7,
            "all_within_tolerance": True,
            "max_abs_difference": max_diff_all,
            "discrepancies": 0,
            "data_modified": False,
        },
        "notes": [
            "这是定向抽查，不是对抽样误差的推断，也不作显著性检验。",
            "2022-04 的 C=24.20625 包含 2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；这三格仅 [136] 标引、非官方月报直接值。复核不改变该来源限制。",
            "2016-12 的 R=46.989583333333336 是第一个有定义的尾随 12 月值；前 11 个月保持空白不补 0。",
        ],
    }
    OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(record["summary"], ensure_ascii=False))
    print("wrote", OUT.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
