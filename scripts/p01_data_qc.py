#!/usr/bin/env python3
"""Run P1 structural/computability checks and write the candidate standard panel.

This script does not fit, impute, interpolate, delete, or model anything.
It records an explicit G1 BLOCK pending author decisions on two data issues and
the licence-scope question documented in docs/05_data/provenance.md.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from saqra.data import (  # noqa: E402
    build_standard_panel,
    load_config,
    panel_path,
    raw_path,
    read_original_district,
    select_window,
    sha256_file,
)

QC_PATH = ROOT / "docs" / "05_data" / "qc_results.json"
AUDIT_PATH = ROOT / "docs" / "05_data" / "official_report_audit.json"


def md5_file(path: Path) -> str:
    digest = hashlib.md5()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def add_check(checks: list[dict[str, Any]], check_id: str, check: str, expected: Any, observed: Any, passed: bool) -> None:
    checks.append(
        {"id": check_id, "check": check, "expected": expected, "observed": observed, "passed": bool(passed)}
    )


def main() -> int:
    config = load_config()
    source = raw_path(config)
    dest = panel_path()
    checks: list[dict[str, Any]] = []

    actual_sha = sha256_file(source)
    actual_md5 = md5_file(source)
    actual_bytes = source.stat().st_size
    add_check(checks, "Q01", "raw file sha256 matches frozen config", config["dataset"]["raw_sha256"], actual_sha, actual_sha == config["dataset"]["raw_sha256"])
    add_check(checks, "Q02", "raw file md5 matches frozen config", config["dataset"]["raw_md5"], actual_md5, actual_md5 == config["dataset"]["raw_md5"])
    add_check(checks, "Q03", "raw file byte count matches frozen config", config["dataset"]["raw_bytes"], actual_bytes, actual_bytes == config["dataset"]["raw_bytes"])

    sheets = pd.ExcelFile(source, engine="openpyxl").sheet_names
    sheet = config["dataset"]["raw_sheet"]
    add_check(checks, "Q04", "configured original sheet exists", sheet, sheet if sheet in sheets else "missing", sheet in sheets)
    add_check(checks, "Q05", "computed sheet is not the configured input", False, "District-level_Data(computed)" in sheets, sheet != "District-level_Data(computed)")

    raw = read_original_district(config)
    expected_cols = [config["raw_fields"][k] for k in ("year", "month", "district", "pm25")]
    add_check(checks, "Q06", "raw read uses exactly four configured fields", expected_cols, list(raw.columns), list(raw.columns) == expected_cols)
    add_check(checks, "Q07", "raw row count", config["windows"]["D_all"]["expected_rows"], len(raw), len(raw) == config["windows"]["D_all"]["expected_rows"])

    panel = build_standard_panel(raw, config)
    dest.parent.mkdir(parents=True, exist_ok=True)
    panel.to_csv(dest, index=False, encoding="utf-8", lineterminator="\n")
    panel_sha = sha256_file(dest)
    panel_bytes = dest.stat().st_size
    disk = pd.read_csv(dest, dtype={"date": "string", "district": "string"})

    expected_columns = list(config["standard_columns"])
    add_check(checks, "Q08", "standard column order", expected_columns, list(disk.columns), list(disk.columns) == expected_columns)
    add_check(checks, "Q09", "written row count", config["windows"]["D_all"]["expected_rows"], len(disk), len(disk) == config["windows"]["D_all"]["expected_rows"])
    add_check(checks, "Q10", "written columns exactly five", 5, len(disk.columns), len(disk.columns) == 5)
    add_check(checks, "Q11", "no missing cell in standard panel", 0, int(disk.isna().sum().sum()), int(disk.isna().sum().sum()) == 0)
    add_check(checks, "Q12", "year is integer", "integer", str(disk["year"].dtype), pd.api.types.is_integer_dtype(disk["year"]))
    add_check(checks, "Q13", "month is integer", "integer", str(disk["month"].dtype), pd.api.types.is_integer_dtype(disk["month"]))
    add_check(checks, "Q14", "pm25_ugm3 is floating", "float", str(disk["pm25_ugm3"].dtype), pd.api.types.is_float_dtype(disk["pm25_ugm3"]))
    add_check(checks, "Q15", "all PM2.5 values finite", 0, int((~np.isfinite(disk["pm25_ugm3"])).sum()), bool(np.isfinite(disk["pm25_ugm3"]).all()))

    invalid_months = int((~disk["month"].between(1, 12)).sum())
    add_check(checks, "Q16", "month is within 1..12", 0, invalid_months, invalid_months == 0)
    date_dt = pd.to_datetime(disk["date"], errors="raise")
    add_check(checks, "Q17", "date is first day of month", True, bool((date_dt.dt.day == 1).all()), bool((date_dt.dt.day == 1).all()))
    date_consistent = (date_dt.dt.year == disk["year"]) & (date_dt.dt.month == disk["month"])
    add_check(checks, "Q18", "date agrees with year and month", 0, int((~date_consistent).sum()), bool(date_consistent.all()))

    duplicated = int(disk.duplicated(["date", "district"]).sum())
    add_check(checks, "Q19", "no duplicate month x district key", 0, duplicated, duplicated == 0)
    month_counts = disk.groupby("date").size()
    add_check(checks, "Q20", "every month has exactly 16 rows", [16], sorted(month_counts.unique().tolist()), bool((month_counts == 16).all()))
    district_counts = disk.groupby("district").size()
    add_check(checks, "Q21", "every district has exactly 135 rows", [135], sorted(district_counts.unique().tolist()), bool((district_counts == 135).all()))
    add_check(checks, "Q22", "district label set equals frozen 16-label codebook", sorted(config["district_order"]), sorted(disk["district"].unique().tolist()), set(disk["district"]) == set(config["district_order"]))
    add_check(checks, "Q23", "135 unique calendar months", config["windows"]["D_all"]["expected_months"], int(disk["date"].nunique()), disk["date"].nunique() == config["windows"]["D_all"]["expected_months"])
    month_index = pd.PeriodIndex(date_dt, freq="M").unique().sort_values()
    expected_periods = pd.period_range(config["windows"]["D_all"]["start"], config["windows"]["D_all"]["end"], freq="M")
    add_check(checks, "Q24", "months are a contiguous 2014-07..2025-09 sequence", len(expected_periods), len(month_index), list(month_index) == list(expected_periods))
    add_check(checks, "Q25", "date range endpoints", [config["windows"]["D_all"]["start"], config["windows"]["D_all"]["end"]], [str(disk["date"].min()), str(disk["date"].max())], [str(disk["date"].min()), str(disk["date"].max())] == [config["windows"]["D_all"]["start"], config["windows"]["D_all"]["end"]])

    order = {name: i for i, name in enumerate(config["district_order"])}
    sort_keys = list(zip(disk["date"], disk["district"].map(order)))
    add_check(checks, "Q26", "rows sorted by date then frozen district order", True, bool(sort_keys == sorted(sort_keys)), sort_keys == sorted(sort_keys))

    bounds = config["quality_bounds"]
    pm = disk["pm25_ugm3"].astype(float)
    add_check(checks, "Q28", "PM2.5 strictly greater than zero", 0, int((pm <= 0).sum()), int((pm <= 0).sum()) == 0)
    add_check(checks, "Q29", "PM2.5 not above sanity ceiling 500", 0, int((pm > bounds["pm25_ugm3_max_sanity_inclusive"]).sum()), int((pm > bounds["pm25_ugm3_max_sanity_inclusive"]).sum()) == 0)

    # Raw-to-panel preservation after a pure label/type conversion (order can differ).
    raw_pm = pd.to_numeric(raw[config["raw_fields"]["pm25"]], errors="raise").to_numpy(dtype="float64")
    add_check(checks, "Q30", "standardization preserves multiset of all PM2.5 values without rounding", True, bool(np.array_equal(np.sort(pm.to_numpy()), np.sort(raw_pm))), np.array_equal(np.sort(pm.to_numpy()), np.sort(raw_pm)))
    add_check(checks, "Q31", "row count is preserved by standardization", len(raw), len(panel), len(raw) == len(panel))

    # Window expectations by exact inclusive dates.
    window_summary: dict[str, dict[str, Any]] = {}
    for name, spec in config["windows"].items():
        sub = select_window(disk, spec)
        ok = len(sub) == spec["expected_rows"] and sub["date"].nunique() == spec["expected_months"]
        window_summary[name] = {"start": spec["start"], "end": spec["end"], "expected_rows": spec["expected_rows"], "observed_rows": int(len(sub)), "expected_months": spec["expected_months"], "observed_months": int(sub["date"].nunique()), "passed": bool(ok)}
        add_check(checks, f"Q32-{name}", f"window {name} row/month counts", [spec["expected_rows"], spec["expected_months"]], [int(len(sub)), int(sub["date"].nunique())], ok)

    year_counts = {str(int(y)): int(n) for y, n in disk.groupby("year").size().items()}
    district_counts_mapping = {str(d): int(n) for d, n in district_counts.items()}
    outside = int((date_dt < pd.Timestamp(config["windows"]["D_all"]["start"])).sum() + (date_dt > pd.Timestamp(config["windows"]["D_all"]["end"])).sum())
    add_check(checks, "Q33", "no records outside D_all range", 0, outside, outside == 0)

    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    asum = audit["summary"]
    flagged_boundary = asum["legacy_17_unit_dataset_rows"]
    flagged_missing = asum["official_pm25_values_not_reported_by_any_readable_official_monthly_report"]
    add_check(checks, "Q34", "boundary anomaly count in audit equals 18 months x 16 rows", 288, flagged_boundary, flagged_boundary == 288)
    add_check(checks, "Q35", "official-silent value count in audit is the recorded five cells", 5, flagged_missing, flagged_missing == 5)

    # G1 assessment. Passing count checks cannot close the gate.
    g1 = [
        {"condition": "合法、可追溯的数据来源", "assessment": "待作者确认许可依据：NESDC 页面标签(CC BY-NC 4.0)与其链接(CC BY 4.0)及平台版权声明矛盾；Zenodo 记录为 CC BY 4.0；官方附件列表当前为 0，已用 Zenodo 重取同哈希原件核对", "blocked": True},
        {"condition": "确为指定数据表和字段", "assessment": "通过：District-level_Data(original) 的 PM2.5_mean，未使用 computed 的数值", "blocked": False},
        {"condition": "16区 x 135月完整唯一", "assessment": "算术上通过：2160行、135个连续月、每月16行、district-date零重复；但2014-07..2015-12为旧17统计单位口径且未含闸北，因此“16区”语义不成立，待作者决定窗口", "blocked": True},
        {"condition": "数值可计算", "assessment": "通过：统一表无缺失、无重复键、无非数值/非有限值、无负值，范围11.8..99.0", "blocked": False},
        {"condition": "单位和区划口径明确", "assessment": "单位通过(PM2.5 µg/m³，Summary!C16及单位注)；区划不通过：2014-07..2015-12的 Jing'an 是旧静安区值，闸北缺列，待作者裁断", "blocked": True},
    ]
    blockers = [
        {"code": "G1-B1_ADMIN_BOUNDARY", "severity": "blocking", "summary": "2014-07..2015-12 (18 months x 16 = 288 rows) 官方月报为17个统计单位；数据集的 Jing'an 等于旧静安区单列值，不含闸北。2016-01起才为16区。", "evidence": "docs/05_data/official_report_audit.json#administrative_boundary"},
        {"code": "G1-B2_OFFICIAL_SILENT_VALUES", "severity": "blocking_pending_author_acceptance", "summary": "5 cells in dataset original have values but official monthly reports omit them: 2022-04 Changning 18.4, Hongkou 24.8, Chongming 26.1; 2022-06 Hongkou 20.7; 2022-07 Hongkou 20.7. Dataset cites [136] as an additional source; [136] has no precise page/API.", "evidence": "docs/05_data/official_report_audit.json#summary and #monthly_report_audit"},
        {"code": "G1-B3_LICENCE_AMBIGUITY", "severity": "blocking_pending_author_confirmation", "summary": "NESDC displayed licence label/link inconsistent and footer restricts copying/distribution; Zenodo record is open cc-by-4.0. We treat raw and candidate panel as local-only until author decides, and do not call usage legally cleared for redistribution.", "evidence": "docs/05_data/provenance.md"},
    ]

    missing_cells: list[dict[str, Any]] = []
    for audit_rec in audit["monthly_report_audit"]:
        for missing_district in audit_rec["official_pm25_not_reported"]:
            missing_date = f"{audit_rec['month']}-01"
            cell = disk.loc[(disk["date"] == missing_date) & (disk["district"] == missing_district), "pm25_ugm3"].iloc[0]
            missing_cells.append({"date": missing_date, "district": missing_district, "pm25_ugm3": float(cell), "dataset_source_ref_sets": audit_rec["dataset_source_ref_sets"]})
    if len(missing_cells) != flagged_missing:
        raise AssertionError("missing-cell list does not reconcile with audit summary")

    all_possible_changed = {"total_checks": len(checks), "passed": sum(1 for c in checks if c["passed"]), "failed": [c["id"] for c in checks if not c["passed"]]}
    result = {
        "schema_version": 1,
        "artifact_id": "P1-QC-v1",
        "generated_by": "scripts/p01_data_qc.py",
        "scope": "P1 structural, type, range, completeness, and window-count checks only; no modeling, no imputation, no interpolation.",
        "input": {"path": config["dataset"]["raw_path"], "sheet": sheet, "raw_field_map": config["raw_fields"], "sha256": actual_sha, "sha256_matches_config": actual_sha == config["dataset"]["raw_sha256"], "md5": actual_md5, "bytes": actual_bytes, "workbook_sheet_names": sheets},
        "output": {"path": "data/processed/pm25_panel.csv", "sha256": panel_sha, "bytes": panel_bytes, "rows": int(len(disk)), "columns": list(disk.columns), "encoding": "utf-8", "newline": "LF", "note": "Candidate standardized panel; do not use in P2 until G1 is passed. Local-only pending licence decision."},
        "config": {"path": "configs/study.json", "config_version": config["config_version"], "plan_version": config["plan_version"], "protocol_version": config["protocol_version"]},
        "checks": checks,
        "check_totals": all_possible_changed,
        "structure": {"rows": int(len(disk)), "columns": int(len(disk.columns)), "months": int(disk["date"].nunique()), "districts": int(disk["district"].nunique()), "date_min": str(disk["date"].min()), "date_max": str(disk["date"].max()), "duplicate_month_district_keys": duplicated, "rows_per_month_min": int(month_counts.min()), "rows_per_month_max": int(month_counts.max()), "rows_per_district_min": int(district_counts.min()), "rows_per_district_max": int(district_counts.max()), "year_row_counts": year_counts, "district_row_counts": district_counts_mapping, "window_summary": window_summary},
        "pm25_summary": {"n": int(pm.size), "n_missing": int(pm.isna().sum()), "n_nonfinite": int((~np.isfinite(pm)).sum()), "n_le_zero": int((pm <= 0).sum()), "min": float(pm.min()), "max": float(pm.max()), "mean": float(pm.mean()), "median": float(pm.median()), "std_ddof1": float(pm.std(ddof=1)), "unit": config["units"]["pm25_ugm3"], "sanity_ceiling_inclusive": bounds["pm25_ugm3_max_sanity_inclusive"]},
        "anomaly_flags": {"policy": "Flag only. No interpolation, no imputation, no deletion, no replacement, and no district change was performed.", "administrative_boundary": {"months": audit["administrative_boundary"]["months"], "month_count": asum["legacy_17_unit_months"], "affected_rows": flagged_boundary, "kind": "legacy_17_statistical_units; Jing'an=old Jing'an; Zhabei omitted", "affects_G1": True}, "official_report_silent_dataset_values": {"cells": missing_cells, "count": flagged_missing, "detail": "Official monthly report has no PM2.5 number for these cells; the dataset original has a value and cites [136] in addition to the monthly report. See official_report_audit.json.", "affects_G1": True}, "source_metadata_anomaly": audit["source_metadata_anomaly"], "data_quality_checks_failed": all_possible_changed["failed"]},
        "gate_assessment": {"gate": "G1", "outcome": "NOT_PASSED_BLOCKED_AWAITING_AUTHOR", "state_gate_status": "pending", "phase_status": "blocked", "g1_conditions": g1, "blockers": blockers, "must_not_start_P2": True, "author_decision_needed": "docs/01_tracking/gates/G1.md"},
    }
    QC_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"wrote": str(QC_PATH), "rows": len(disk), "checks_passed": all_possible_changed["passed"], "checks_total": all_possible_changed["total_checks"], "failed": all_possible_changed["failed"], "panel_sha256": panel_sha, "gate": "blocked; do not enter P2"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
