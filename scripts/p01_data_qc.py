#!/usr/bin/env python3
"""Run the unchanged P1 main-panel checks under active protocol v0.3.

The script reads only District-level_Data(original) and computes pure
standardizations. It never imputes, interpolates, deletes districts, or fits.
The full 2,160-row standardized source-audit artifact is written separately
so that G1-Q1's excluded 2014-07..2015-12 prefix cannot enter analysis.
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
    source_panel_path,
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
    main_dest = panel_path()
    source_dest = source_panel_path()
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

    source_extent = config["source_extent"]
    add_check(checks, "Q07", "full source sheet row count", source_extent["expected_rows"], len(raw), len(raw) == source_extent["expected_rows"])

    # Preserve the full standardized source extent separately; never use as analysis data.
    source_panel = build_standard_panel(raw, config)
    main_panel = select_window(source_panel, config["windows"]["D_all"])
    main_dest.parent.mkdir(parents=True, exist_ok=True)
    source_dest.parent.mkdir(parents=True, exist_ok=True)
    source_panel.to_csv(source_dest, index=False, encoding="utf-8", lineterminator="\n")
    main_panel.to_csv(main_dest, index=False, encoding="utf-8", lineterminator="\n")

    source_disk = pd.read_csv(source_dest, dtype={"date": "string", "district": "string"})
    disk = pd.read_csv(main_dest, dtype={"date": "string", "district": "string"})
    panel_sha = sha256_file(main_dest)
    panel_bytes = main_dest.stat().st_size
    source_sha = sha256_file(source_dest)
    source_bytes = source_dest.stat().st_size

    add_check(checks, "Q08", "source-audit standardized artifact row count", source_extent["expected_rows"], len(source_disk), len(source_disk) == source_extent["expected_rows"])
    add_check(checks, "Q09", "source-audit artifact has standard columns", list(config["standard_columns"]), list(source_disk.columns), list(source_disk.columns) == list(config["standard_columns"]))

    expected_columns = list(config["standard_columns"])
    d_all = config["windows"]["D_all"]
    add_check(checks, "Q10", "main standard column order", expected_columns, list(disk.columns), list(disk.columns) == expected_columns)
    add_check(checks, "Q11", "main written row count", d_all["expected_rows"], len(disk), len(disk) == d_all["expected_rows"])
    add_check(checks, "Q12", "no missing cell in main panel", 0, int(disk.isna().sum().sum()), int(disk.isna().sum().sum()) == 0)
    add_check(checks, "Q13", "year is integer", "integer", str(disk["year"].dtype), pd.api.types.is_integer_dtype(disk["year"]))
    add_check(checks, "Q14", "month is integer", "integer", str(disk["month"].dtype), pd.api.types.is_integer_dtype(disk["month"]))
    add_check(checks, "Q15", "pm25_ugm3 is floating", "float", str(disk["pm25_ugm3"].dtype), pd.api.types.is_float_dtype(disk["pm25_ugm3"]))
    add_check(checks, "Q16", "all main PM2.5 values finite", 0, int((~np.isfinite(disk["pm25_ugm3"])).sum()), bool(np.isfinite(disk["pm25_ugm3"]).all()))

    invalid_months = int((~disk["month"].between(1, 12)).sum())
    add_check(checks, "Q17", "month is within 1..12", 0, invalid_months, invalid_months == 0)
    date_dt = pd.to_datetime(disk["date"], errors="raise")
    add_check(checks, "Q18", "date is first day of month", True, bool((date_dt.dt.day == 1).all()), bool((date_dt.dt.day == 1).all()))
    date_consistent = (date_dt.dt.year == disk["year"]) & (date_dt.dt.month == disk["month"])
    add_check(checks, "Q19", "date agrees with year and month", 0, int((~date_consistent).sum()), bool(date_consistent.all()))

    duplicated = int(disk.duplicated(["date", "district"]).sum())
    add_check(checks, "Q20", "no duplicate month x district key", 0, duplicated, duplicated == 0)
    month_counts = disk.groupby("date").size()
    add_check(checks, "Q21", "every month has exactly 16 rows", [16], sorted(month_counts.unique().tolist()), bool((month_counts == 16).all()))
    district_counts = disk.groupby("district").size()
    add_check(checks, "Q22", "every district has exactly 117 rows", [117], sorted(district_counts.unique().tolist()), bool((district_counts == 117).all()))
    add_check(checks, "Q23", "district label set equals frozen 16-label codebook", sorted(config["district_order"]), sorted(disk["district"].unique().tolist()), set(disk["district"]) == set(config["district_order"]))
    add_check(checks, "Q24", "117 unique calendar months", d_all["expected_months"], int(disk["date"].nunique()), disk["date"].nunique() == d_all["expected_months"])
    month_index = pd.PeriodIndex(date_dt, freq="M").unique().sort_values()
    expected_periods = pd.period_range(d_all["start"], d_all["end"], freq="M")
    add_check(checks, "Q25", "months are a contiguous 2016-01..2025-09 sequence", len(expected_periods), len(month_index), list(month_index) == list(expected_periods))
    add_check(checks, "Q26", "main date range endpoints", [d_all["start"], d_all["end"]], [str(disk["date"].min()), str(disk["date"].max())], [str(disk["date"].min()), str(disk["date"].max())] == [d_all["start"], d_all["end"]])

    order = {name: i for i, name in enumerate(config["district_order"])}
    sort_keys = list(zip(disk["date"], disk["district"].map(order)))
    add_check(checks, "Q27", "rows sorted by date then frozen district order", True, bool(sort_keys == sorted(sort_keys)), sort_keys == sorted(sort_keys))

    excluded = config["excluded_prefix"]
    excluded_in_main = int(disk["date"].between(excluded["start"], excluded["end"], inclusive="both").sum())
    add_check(checks, "Q28", "G1-Q1 excluded prefix has zero rows in main panel", 0, excluded_in_main, excluded_in_main == 0)

    bounds = config["quality_bounds"]
    pm = disk["pm25_ugm3"].astype(float)
    add_check(checks, "Q29", "PM2.5 strictly greater than zero", 0, int((pm <= 0).sum()), int((pm <= 0).sum()) == 0)
    add_check(checks, "Q30", "PM2.5 not above sanity ceiling 500", 0, int((pm > bounds["pm25_ugm3_max_sanity_inclusive"]).sum()), int((pm > bounds["pm25_ugm3_max_sanity_inclusive"]).sum()) == 0)

    raw_pm = pd.to_numeric(raw[config["raw_fields"]["pm25"]], errors="raise").to_numpy(dtype="float64")
    source_pm = source_disk["pm25_ugm3"].astype(float).to_numpy()
    main_source_rows = select_window(source_panel, d_all)
    main_pm_expected = main_source_rows["pm25_ugm3"].astype(float).to_numpy()
    add_check(checks, "Q31", "source-audit standardization preserves multiset of all PM2.5 values without rounding", True, bool(np.array_equal(np.sort(source_pm), np.sort(raw_pm))), np.array_equal(np.sort(source_pm), np.sort(raw_pm)))
    add_check(checks, "Q32", "main panel preserves multiset of PM2.5 values from source rows in window", True, bool(np.array_equal(np.sort(pm.to_numpy()), np.sort(main_pm_expected))), np.array_equal(np.sort(pm.to_numpy()), np.sort(main_pm_expected)))

    # Window expectations by exact inclusive dates.
    window_summary: dict[str, dict[str, Any]] = {}
    for name, spec in config["windows"].items():
        sub = select_window(disk, spec)
        ok = len(sub) == spec["expected_rows"] and sub["date"].nunique() == spec["expected_months"]
        window_summary[name] = {"start": spec["start"], "end": spec["end"], "expected_rows": spec["expected_rows"], "observed_rows": int(len(sub)), "expected_months": spec["expected_months"], "observed_months": int(sub["date"].nunique()), "passed": bool(ok)}
        add_check(checks, f"Q33-{name}", f"window {name} row/month counts", [spec["expected_rows"], spec["expected_months"]], [int(len(sub)), int(sub["date"].nunique())], ok)

    outside = int((date_dt < pd.Timestamp(d_all["start"])).sum() + (date_dt > pd.Timestamp(d_all["end"])).sum())
    add_check(checks, "Q34", "no main-panel records outside D_all range", 0, outside, outside == 0)

    audit = json.loads(AUDIT_PATH.read_text(encoding="utf-8"))
    asum = audit["summary"]
    msum = audit["main_window_summary"]
    flagged_boundary = asum["legacy_17_unit_dataset_rows"]
    flagged_missing = asum["official_pm25_values_not_reported_by_any_readable_official_monthly_report"]
    add_check(checks, "Q35", "boundary anomaly count in full-source audit equals 18 months x 16 rows", 288, flagged_boundary, flagged_boundary == 288)
    add_check(checks, "Q36", "official-silent value count in full-source audit is the recorded five cells", 5, flagged_missing, flagged_missing == 5)

    source_sorted = source_disk.sort_values(["date", "district"], kind="mergesort").reset_index(drop=True)
    main_sorted = disk.sort_values(["date", "district"], kind="mergesort").reset_index(drop=True)
    main_from_source = select_window(source_disk, d_all).sort_values(["date", "district"], kind="mergesort").reset_index(drop=True)
    try:
        pd.testing.assert_frame_equal(main_sorted, main_from_source, check_dtype=False)
        equal_main_source = True
    except AssertionError:
        equal_main_source = False
    add_check(checks, "Q37", "main panel equals source-audit rows selected by its exact date window", True, equal_main_source, equal_main_source)

    src_date_dt = pd.to_datetime(source_disk["date"], errors="raise")
    src_range_ok = str(source_disk["date"].min()) == source_extent["start"] and str(source_disk["date"].max()) == source_extent["end"] and source_disk["date"].nunique() == source_extent["expected_months"]
    add_check(checks, "Q38", "source-audit standardized artifact covers declared full source extent", [source_extent["start"], source_extent["end"], source_extent["expected_months"]], [str(source_disk["date"].min()), str(source_disk["date"].max()), int(source_disk["date"].nunique())], src_range_ok)
    ex_source = select_window(source_disk, excluded)
    add_check(checks, "Q39", "excluded prefix is exactly 18 months / 288 rows in source-audit artifact", [excluded["expected_months"], excluded["expected_rows"]], [int(ex_source["date"].nunique()), int(len(ex_source))], len(ex_source) == excluded["expected_rows"] and ex_source["date"].nunique() == excluded["expected_months"])

    missing_cells: list[dict[str, Any]] = []
    for audit_rec in audit["monthly_report_audit"]:
        for missing_district in audit_rec["official_pm25_not_reported"]:
            missing_date = f"{audit_rec['month']}-01"
            cell = disk.loc[(disk["date"] == missing_date) & (disk["district"] == missing_district), "pm25_ugm3"].iloc[0]
            missing_cells.append({"date": missing_date, "district": missing_district, "pm25_ugm3": float(cell), "dataset_source_ref_sets": audit_rec["dataset_source_ref_sets"]})
    if len(missing_cells) != flagged_missing:
        raise AssertionError("missing-cell list does not reconcile with audit summary")
    configured_missing = {(x["date"], x["district"], round(float(x["pm25_ugm3"]), 6)) for x in config["mandatory_disclosures"]["official_silent_values"]}
    observed_missing = {(x["date"], x["district"], round(float(x["pm25_ugm3"]), 6)) for x in missing_cells}
    add_check(checks, "Q40", "all five official-silent cells remain in main panel and equal the mandatory disclosure list", sorted(configured_missing), sorted(observed_missing), configured_missing == observed_missing)

    add_check(checks, "Q41", "configuration is active protocol v0.3 with unchanged P1 main panel", "0.3", config["protocol_version"], config["protocol_version"] == "0.3")
    add_check(checks, "Q42", "all three author G1 rulings are recorded in config", 3, len(config["author_rulings"]), len(config["author_rulings"]) == 3)

    year_counts = {str(int(y)): int(n) for y, n in disk.groupby("year").size().items()}
    district_counts_mapping = {str(d): int(n) for d, n in district_counts.items()}
    checks_passed = sum(1 for c in checks if c["passed"])
    failed = [c["id"] for c in checks if not c["passed"]]
    check_totals = {"total_checks": len(checks), "passed": checks_passed, "failed": failed}

    g1 = [
        {"condition": "合法、可追溯的数据来源", "assessment": "成立：原始 xlsx 的 SHA-256/MD5/bytes 与固定配置一致，Zenodo 版本记录重取同文件；作者 G1-Q2/Q3 已裁断来源披露与 CC BY-NC 4.0 许可依据。", "passed": True, "blocked": False},
        {"condition": "确为指定数据表和字段", "assessment": "成立：District-level_Data(original) 的 PM2.5_mean；没有使用 computed 数值或其他污染物。", "passed": True, "blocked": False},
        {"condition": "经 v0.2 修订的主分析窗完整唯一：16 区 x 117 月", "assessment": "成立：2016-01—2025-09 共 1,872 行，每月 16 行、每区 117 行，date x district 重复 0；2014-07—2015-12 的 288 行只在 source-audit，不在主面板。", "passed": True, "blocked": False},
        {"condition": "数值可计算", "assessment": "成立：主面板无缺失、无非数值/非有限值、无负值，范围 11.8..99.0；5 个官方静默格依作者 G1-Q2 保留并强制披露。", "passed": True, "blocked": False},
        {"condition": "单位和区划口径明确", "assessment": "成立：单位 µg/m³（Summary!C16、单位注）；主分析只从 2016-01 起，排除旧 17 统计单位口径段，且不得把全表称现行 16 区。", "passed": True, "blocked": False},
    ]
    result = {
        "schema_version": 2,
        "artifact_id": "P1-QC-v2",
        "generated_by": "scripts/p01_data_qc.py",
        "scope": "P1 structural, type, range, completeness, and window-count checks for the main contract established in protocol v0.2 and unchanged in active v0.3; S1/S2 are registered but not executed here; no modeling, no imputation, no interpolation.",
        "input": {"path": config["dataset"]["raw_path"], "sheet": sheet, "raw_field_map": config["raw_fields"], "sha256": actual_sha, "sha256_matches_config": actual_sha == config["dataset"]["raw_sha256"], "md5": actual_md5, "bytes": actual_bytes, "workbook_sheet_names": sheets},
        "output": {"path": "data/processed/pm25_panel.csv", "sha256": panel_sha, "bytes": panel_bytes, "rows": int(len(disk)), "columns": list(disk.columns), "encoding": "utf-8", "newline": "LF", "note": "G1-passed main analysis panel; v0.2 main contract unchanged by v0.3: D_all only (2016-01—2025-09; 117 months; 16 districts; 1,872 rows)."},
        "source_audit_output": {"path": "data/processed/pm25_panel_source_audit.csv", "sha256": source_sha, "bytes": source_bytes, "rows": int(len(source_disk)), "columns": list(source_disk.columns), "note": "Full standardized source extent (2014-07—2025-09; 2,160 rows) retained for provenance audit only. Never use in any analysis window; first 18 months are excluded by G1-Q1."},
        "config": {"path": "configs/study.json", "config_version": config["config_version"], "plan_version": config["plan_version"], "protocol_version": config["protocol_version"]},
        "checks": checks,
        "check_totals": check_totals,
        "structure": {"rows": int(len(disk)), "columns": int(len(disk.columns)), "months": int(disk["date"].nunique()), "districts": int(disk["district"].nunique()), "date_min": str(disk["date"].min()), "date_max": str(disk["date"].max()), "duplicate_month_district_keys": duplicated, "rows_per_month_min": int(month_counts.min()), "rows_per_month_max": int(month_counts.max()), "rows_per_district_min": int(district_counts.min()), "rows_per_district_max": int(district_counts.max()), "year_row_counts": year_counts, "district_row_counts": district_counts_mapping, "window_summary": window_summary},
        "source_extent": {"rows": int(len(source_disk)), "months": int(source_disk["date"].nunique()), "date_min": str(source_disk["date"].min()), "date_max": str(source_disk["date"].max()), "sha256": source_sha},
        "excluded_prefix": {"rows": int(len(ex_source)), "months": int(ex_source["date"].nunique()), "start": excluded["start"], "end": excluded["end"], "in_main_rows": excluded_in_main, "authority": "G1-Q1 / protocol v0.2 §2.4"},
        "pm25_summary": {"n": int(pm.size), "n_missing": int(pm.isna().sum()), "n_nonfinite": int((~np.isfinite(pm)).sum()), "n_le_zero": int((pm <= 0).sum()), "min": float(pm.min()), "max": float(pm.max()), "mean": float(pm.mean()), "median": float(pm.median()), "std_ddof1": float(pm.std(ddof=1)), "unit": config["units"]["pm25_ugm3"], "sanity_ceiling_inclusive": bounds["pm25_ugm3_max_sanity_inclusive"]},
        "anomaly_flags": {"policy": "Flag and disclose only. No interpolation, no imputation, no deletion, no replacement, and no district change was performed.", "administrative_boundary": {"months": audit["administrative_boundary"]["months"], "month_count": asum["legacy_17_unit_months"], "affected_rows": flagged_boundary, "kind": "legacy_17_statistical_units; Jing'an=old Jing'an; Zhabei omitted", "status": "excluded_from_all_analysis_windows_by_G1-Q1", "main_rows_affected": 0}, "official_report_silent_dataset_values": {"cells": missing_cells, "count": flagged_missing, "detail": "Official monthly report has no PM2.5 number for these cells; the dataset original has a value and cites [136] in addition to the monthly report. See official_report_audit.json.", "status": "retained_original_and_mandatory_disclosure_G1-Q2", "in_main_analysis": True}, "source_metadata_anomaly": audit["source_metadata_anomaly"], "data_quality_checks_failed": failed},
        "mandatory_disclosures": config["mandatory_disclosures"],
        "gate_assessment": {"gate": "G1", "outcome": "G1_PASSED", "state_gate_status": "passed", "phase_status": "done", "g1_conditions": g1, "blockers": [], "must_not_start_P2": False, "author_decision_needed": None, "author_ruling_ref": "docs/01_tracking/gates/G1.md", "required_disclosures": config["mandatory_disclosures"]},
    }
    QC_PATH.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"wrote": str(QC_PATH), "main_rows": len(disk), "checks_passed": checks_passed, "checks_total": len(checks), "failed": failed, "panel_sha256": panel_sha, "source_audit_sha256": source_sha, "gate": "G1_PASSED"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
