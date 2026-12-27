#!/usr/bin/env python
"""Build, validate, and document the protocol v0.3 P3 forecast dataset.

This script never fits a model or computes validation/test forecast metrics.
Exit code 0 means every P3 leakage/contract check passed.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import pandas as pd

from saqra.data import load_config, sha256_file
from saqra.descriptive import read_main_panel
from saqra.forecast_data import (
    FEATURE_VERSION,
    FORECAST_DATASET_PATH,
    FORECAST_DATASET_REL,
    FORECAST_DATASET_VERSION,
    LAG_OFFSETS,
    LEAKAGE_REPORT_PATH,
    LEAKAGE_REPORT_REL,
    MANIFEST_CSV_PATH,
    MANIFEST_CSV_REL,
    MANIFEST_JSON_PATH,
    MANIFEST_JSON_REL,
    METADATA_PATH,
    METADATA_REL,
    SPLIT_NAMES,
    TARGET_COLUMN,
    allowed_feature_columns,
    build_forecast_dataset,
    district_dummy_column,
    district_reference,
    expected_dataset_columns,
    feature_definition,
    feature_definition_sha256,
    read_forecast_dataset,
    sha256_json,
    unicode_sorted_districts,
    validate_dataset,
    write_forecast_dataset,
)


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def file_fact(path: Path) -> dict[str, Any]:
    return {"path": rel(path), "sha256": sha256_file(path), "bytes": path.stat().st_size}


def split_summary(ds: pd.DataFrame, config: dict[str, Any]) -> dict[str, Any]:
    dts = pd.to_datetime(ds["target_date"], errors="raise")
    out: dict[str, Any] = {}
    for s in SPLIT_NAMES:
        sub = ds.loc[ds["split"] == s]
        dt = dts.loc[ds["split"] == s]
        out[s] = {
            "start": dt.min().strftime("%Y-%m-%d"),
            "end": dt.max().strftime("%Y-%m-%d"),
            "actual_months": int(dt.nunique()),
            "expected_months": int(config["windows"][s]["expected_months"]),
            "actual_rows": int(len(sub)),
            "expected_rows": int(config["windows"][s]["expected_rows"]),
        }
    return out


def column_contract(config: dict[str, Any]) -> list[dict[str, Any]]:
    ref = district_reference(config)
    cols: list[dict[str, Any]] = [
        {"name": "target_date", "role": "identity_time", "dtype": "date_iso", "description": "Target month first day, YYYY-MM-01; forecasting unit is district x target month."},
        {"name": "district", "role": "identity_group", "dtype": "string", "description": "English district label in fixed config district_order; 16 districts."},
        {"name": TARGET_COLUMN, "role": "target", "dtype": "float", "unit": "µg/m³", "description": "Same district original monthly mean PM2.5 for the target month; used as the prediction label, never a feature."},
    ]
    lag_desc = {
        "lag1": "same district PM2.5 one calendar month before target month",
        "lag2": "same district PM2.5 two calendar months before target month",
        "lag3": "same district PM2.5 three calendar months before target month",
        "lag12": "same district PM2.5 in the same natural month one year earlier (not trailing 12-month mean)",
        "mean_lag1_3": "(lag1 + lag2 + lag3) / 3",
    }
    for name in ["lag1", "lag2", "lag3", "lag12", "mean_lag1_3"]:
        cols.append({"name": name, "role": "feature", "dtype": "float", "unit": "µg/m³", "description": lag_desc[name]})
    for m in range(2, 13):
        cols.append({"name": f"month_{m:02d}", "role": "feature", "dtype": "int8_binary", "description": f"Target calendar month indicator ({m:02d}); reference January has all month dummies 0.", "reference_for_month1": 0})
    for d in unicode_sorted_districts(config)[1:]:
        cols.append({"name": district_dummy_column(d), "role": "feature", "dtype": "int8_binary", "description": f"1 if target district is {d}, else 0. Reference district {ref} has no column and all district dummies 0.", "named_district": d})
    cols.append({"name": "split", "role": "metadata_only_not_model_feature", "dtype": "string_enum", "description": "Train, Val or Test, determined only from configured target_date windows; must not be passed to models."})
    return cols


def main() -> int:
    generated_at = datetime.now().astimezone().isoformat(timespec="seconds")
    config_path = ROOT / "configs" / "study.json"
    protocol_path = ROOT / "docs" / "00_protocol" / "research_protocol.md"
    panel_path = ROOT / "data" / "processed" / "pm25_panel.csv"
    config = load_config()
    panel = read_main_panel()

    # Build from the locked 1,872-row main panel, write CSV, then validate the
    # actual serialized artifact rather than only the in-memory frame.
    built = build_forecast_dataset(panel, config)
    write_forecast_dataset(built, FORECAST_DATASET_PATH)
    dataset = read_forecast_dataset(FORECAST_DATASET_PATH)
    if list(dataset.columns) != list(expected_dataset_columns(config)):
        raise ValueError("serialized dataset columns mismatch")
    if len(dataset) != 1296:
        raise ValueError("serialized dataset row count mismatch")

    validation = validate_dataset(dataset, panel, config, include_perturbation=True)
    if validation["gate_assessment"]["outcome"] != "G3_PASSED":
        print(json.dumps(validation["check_totals"], ensure_ascii=False))
        return 2

    # Split assignment manifest (local row-level key/split listing) and compact summary.
    manifest = dataset[["target_date", "district", "split"]].copy()
    MANIFEST_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_CSV_PATH.write_text(manifest.to_csv(index=False, lineterminator="\n"), encoding="utf-8", newline="\n")
    splits = split_summary(dataset, config)
    manifest_json = {
        "schema_version": 1,
        "artifact_id": "P3-SPLIT-MANIFEST-V1",
        "generated_at": generated_at,
        "generated_by": "scripts/p03_build_forecast_dataset.py",
        "dataset_version": FORECAST_DATASET_VERSION,
        "dataset_sha256": sha256_file(FORECAST_DATASET_PATH),
        "assignment_key": ["target_date", "district"],
        "assignment_rule": "Fixed target_date windows from config only; no random shuffle. All 16 districts of a target month receive the same split.",
        "random_assignment": False,
        "random_state_used_in_P3": None,
        "manifest_csv": {**file_fact(MANIFEST_CSV_PATH), "rows": int(len(manifest)), "columns": list(manifest.columns)},
        "split_summary": splits,
        "same_month_16_districts_share_split": True,
        "month_count_across_splits": int(pd.to_datetime(dataset["target_date"]).dt.to_period("M").nunique()),
    }
    write_json(MANIFEST_JSON_PATH, manifest_json)

    report = {
        "schema_version": 1,
        "artifact_id": "P3-LEAKAGE-REPORT-V1",
        "phase": "P3",
        "protocol_version": str(config["protocol_version"]),
        "generated_at": generated_at,
        "generated_by": "scripts/p03_build_forecast_dataset.py",
        "dataset": {**file_fact(FORECAST_DATASET_PATH), "rows": int(len(dataset)), "columns": int(dataset.shape[1]), "column_order": list(dataset.columns)},
        "inputs": {
            "main_panel": {**file_fact(panel_path), "rows": int(len(panel)), "months": int(pd.to_datetime(panel["date"]).nunique()), "districts": int(panel["district"].nunique())},
            "config": file_fact(config_path),
            "protocol": file_fact(protocol_path),
        },
        "scope": "P3 feature construction and leakage checks only. No model fitting, no prediction metrics, no validation/test performance evaluation, no hyperparameter selection.",
        "checks": validation["checks"],
        "check_totals": validation["check_totals"],
        "summary": validation["summary"],
        "gate_assessment": validation["gate_assessment"],
        "notes": [
            "Every feature source month is strictly earlier than target_date. lag12 is previous-year same-natural-month PM2.5, not a trailing 12-month average.",
            "The y column is the observed target label, not a feature. Features never include y at the target month or later.",
            "The P01 perturbation changed all panel PM2.5 values on and after every one of 81 cutoffs and rebuilt the dataset. All 81 cutoff-month 16x31 feature blocks were unchanged within absolute tolerance 1e-12 (0 of 40,176 cells outside tolerance; CSV round-trip introduces only ~1e-14 float-representation noise). Cutoff-month y changed in all 16 districts for every cutoff.",
            "The five official-silent original values remain in the target history and are disclosed as '仅 [136] 标引，非官方月报直接值'; no value was imputed.",
            "Computed CSV series from P2 supplements were never used as a source for any feature, target, split, or model choice.",
            "F01/F02 are procedural assertions recorded by this P3-only script: no model fitting and no tuning or model selection using Test labels occurred in P3. P4 must repeat the automated leakage check before reading validation/test labels.",
        ],
    }
    write_json(LEAKAGE_REPORT_PATH, report)

    fd = feature_definition(config)
    cc = config["mandatory_disclosures"]
    metadata = {
        "schema_version": 1,
        "artifact_id": "P3-FORECAST-DATASET-METADATA-V1",
        "dataset_version": FORECAST_DATASET_VERSION,
        "feature_version": FEATURE_VERSION,
        "feature_definition_sha256": feature_definition_sha256(config),
        "generated_at": generated_at,
        "generated_by": "scripts/p03_build_forecast_dataset.py",
        "protocol_version": str(config["protocol_version"]),
        "protocol_section": "4.1-4.2",
        "config_version": config["config_version"],
        "dataset": {**file_fact(FORECAST_DATASET_PATH), "rows": int(len(dataset)), "columns": int(dataset.shape[1]), "column_order": list(dataset.columns), "encoding": "utf-8", "line_endings": "LF"},
        "target": {"unit": "µg/m³", "definition": "district original PM2.5 monthly mean for target_date", "start": "2019-01-01", "end": "2025-09-01", "months": 81, "districts": 16, "rows": 1296},
        "inputs": {
            "main_panel": {**file_fact(panel_path), "rows": int(len(panel))},
            "config": file_fact(config_path),
            "protocol": file_fact(protocol_path),
        },
        "row_key": ["target_date", "district"],
        "row_order": "target_date ascending, then config district_order; no random shuffle",
        "split_summary": splits,
        "split_manifest": {
            "csv": file_fact(MANIFEST_CSV_PATH),
            "json": file_fact(MANIFEST_JSON_PATH),
            "assignment_rule": "Fixed config target_date windows only; all 16 districts in a month share the split.",
        },
        "columns": column_contract(config),
        "identity_columns": ["target_date", "district"],
        "target_column": "y",
        "metadata_only_columns": ["split"],
        "feature_columns": list(allowed_feature_columns(config)),
        "feature_count": len(allowed_feature_columns(config)),
        "feature_definition": fd,
        "reference_categories": {"month_number": 1, "month_column_omitted": "month_01", "district": district_reference(config), "district_column_omitted": district_dummy_column(district_reference(config)), "reference_rule": "reference category rows have all-zero dummy columns for that dimension"},
        "dummy_convention": "0/1; reference category has all zeros for that dimension",
        "feature_source_rule": "lag values come only from the same district original PM2.5 main panel and strictly earlier calendar months; target y is not a feature.",
        "baseline_rules_frozen": {
            "persistence": {"prediction": "lag1", "fit": "none"},
            "historical_same_month_mean": {"for_validation_stage": "mean target y in same district x same natural month over Train only", "for_final_test_after_lock": "mean target y over Train union Val only", "expanding_or_rolling_monthly": False},
            "note": "Baselines are fixed here for P4; no baseline prediction is computed in P3.",
        },
        "random_state": 42,
        "random_state_use": "P4 random forest only; not a feature and not used for P3 split assignment.",
        "missing_values": {"count": 0, "imputation": "none"},
        "mandatory_disclosures": {
            "official_silent_values": cc["official_silent_values"],
            "official_silent_statement": cc["official_silent_statement"],
            "statement_zh": "5个original原值仅 [136] 标引，非官方月报直接值：2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；2022-06 Hongkou 20.7；2022-07 Hongkou 20.7（µg/m³）。保留原值未插补，须持续披露。",
            "excluded_prefix": cc["excluded_prefix"],
            "computed_statement": cc["computed_statement"],
            "computed_used_as_forecast_input": False,
        },
        "leakage_validation": {"report_path": LEAKAGE_REPORT_REL, "report_sha256": sha256_file(LEAKAGE_REPORT_PATH), "check_totals": validation["check_totals"], "outcome": validation["gate_assessment"]["outcome"], "perturbation": validation["summary"]["perturbation"]},
        "modeling_status": {"p3_models_fitted": 0, "p3_validation_or_test_metrics_computed": False, "test_labels_used_for_tuning_or_selection": False, "next_phase": "P4 only after explicit author instruction"},
    }
    write_json(METADATA_PATH, metadata)

    print(json.dumps({
        "outcome": validation["gate_assessment"]["outcome"],
        "check_totals": validation["check_totals"],
        "dataset": {"rows": int(len(dataset)), "columns": int(dataset.shape[1]), "sha256": sha256_file(FORECAST_DATASET_PATH), "bytes": FORECAST_DATASET_PATH.stat().st_size},
        "split_counts": {s: int((dataset["split"] == s).sum()) for s in SPLIT_NAMES},
        "perturbation": {k: validation["summary"]["perturbation"][k] for k in ("cutoffs_tested", "feature_cells_compared", "feature_cells_changed", "passed")},
        "generated_at": generated_at,
    }, ensure_ascii=False, indent=2))
    return 0 if validation["gate_assessment"]["all_conditions_passed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
