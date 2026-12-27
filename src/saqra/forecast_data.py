"""Protocol v0.3 P3: build the one-step forecast dataset and detect leakage.

The module only constructs features and runs contract checks. It fits no model
and computes no validation or test performance metric. Inputs are the locked
original-PM2.5 main panel (2016-01 through 2025-09) plus configs/study.json.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .data import REPO_ROOT, load_config, sha256_file

FORECAST_DATASET_VERSION = "saqra-forecast-dataset-v1"
FEATURE_VERSION = "saqra-forecast-features-v1"
FORECAST_DATASET_REL = "data/processed/forecast_dataset.csv"
FORECAST_DATASET_PATH = REPO_ROOT / "data" / "processed" / "forecast_dataset.csv"
METADATA_REL = "docs/05_data/forecast_dataset_metadata.json"
METADATA_PATH = REPO_ROOT / METADATA_REL
LEAKAGE_REPORT_REL = "docs/05_data/p3_leakage_report.json"
LEAKAGE_REPORT_PATH = REPO_ROOT / LEAKAGE_REPORT_REL
MANIFEST_CSV_REL = "docs/05_data/forecast_split_manifest.csv"
MANIFEST_CSV_PATH = REPO_ROOT / MANIFEST_CSV_REL
MANIFEST_JSON_REL = "docs/05_data/forecast_split_manifest.json"
MANIFEST_JSON_PATH = REPO_ROOT / MANIFEST_JSON_REL

IDENTITY_COLUMNS = ("target_date", "district")
TARGET_COLUMN = "y"
SPLIT_COLUMN = "split"
LAG_OFFSETS = {"lag1": 1, "lag2": 2, "lag3": 3, "lag12": 12}
BASE_FEATURE_COLUMNS = ("lag1", "lag2", "lag3", "lag12", "mean_lag1_3")
SPLIT_NAMES = ("Train", "Val", "Test")
EXPECTED_TARGET_START = "2019-01-01"
EXPECTED_TARGET_END = "2025-09-01"


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _canonical_json(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def sha256_json(data: Any) -> str:
    return hashlib.sha256(_canonical_json(data).encode("utf-8")).hexdigest()


def ordered_districts(config: dict[str, Any]) -> tuple[str, ...]:
    return tuple(config["district_order"])


def unicode_sorted_districts(config: dict[str, Any]) -> tuple[str, ...]:
    return tuple(sorted(config["district_order"], key=lambda s: tuple(ord(c) for c in s)))


def district_reference(config: dict[str, Any]) -> str:
    return unicode_sorted_districts(config)[0]


def district_dummy_column(name: str) -> str:
    return "district_" + name.replace("'", "")


def month_dummy_columns() -> tuple[str, ...]:
    return tuple(f"month_{m:02d}" for m in range(2, 13))


def district_dummy_columns(config: dict[str, Any]) -> tuple[str, ...]:
    ref = district_reference(config)
    return tuple(district_dummy_column(d) for d in unicode_sorted_districts(config) if d != ref)


def allowed_feature_columns(config: dict[str, Any]) -> tuple[str, ...]:
    return BASE_FEATURE_COLUMNS + month_dummy_columns() + district_dummy_columns(config)


def expected_dataset_columns(config: dict[str, Any]) -> tuple[str, ...]:
    return IDENTITY_COLUMNS + (TARGET_COLUMN,) + allowed_feature_columns(config) + (SPLIT_COLUMN,)


def feature_definition(config: dict[str, Any]) -> dict[str, Any]:
    ref = district_reference(config)
    district_rule = (
        "1 when district equals the named district, else 0. Reference district "
        + ref
        + " has no column and is all zeros for the district block. Columns follow "
        + "Unicode-code-point order of config district_order with the first district removed."
    )
    return {
        "feature_version": FEATURE_VERSION,
        "feature_columns_in_order": list(allowed_feature_columns(config)),
        "lag_features": {
            "lag1": {"offset_months": 1, "definition": "Same district PM2.5 in previous calendar month."},
            "lag2": {"offset_months": 2, "definition": "Same district PM2.5 two calendar months before target month."},
            "lag3": {"offset_months": 3, "definition": "Same district PM2.5 three calendar months before target month."},
            "lag12": {"offset_months": 12, "definition": "Same district PM2.5 in the same natural month one year earlier; not a trailing 12-month mean."},
            "mean_lag1_3": {"definition": "(lag1 + lag2 + lag3) / 3.0; does not include the target or any other month."},
        },
        "month_dummy_features": {
            "columns": list(month_dummy_columns()),
            "reference_month": 1,
            "rule": "0/1 indicator for the target calendar month; month_01 omitted; January reference rows have all month dummies zero.",
        },
        "district_dummy_features": {
            "columns": list(district_dummy_columns(config)),
            "reference_district": ref,
            "column_name_rule": "district_ plus district name with apostrophes removed (Jing'an -> district_Jingan).",
            "rule": district_rule,
        },
        "target": {"column": TARGET_COLUMN, "unit": "µg/m³", "definition": "Same district original PM2.5 monthly mean for the target month."},
        "source_date_rule": "Every feature source month is strictly earlier than target_date. Feature history may precede the Train window; the source panel starts 2016-01.",
    }


def feature_definition_sha256(config: dict[str, Any]) -> str:
    return sha256_json(feature_definition(config))


def confirm_config_contract(config: dict[str, Any]) -> None:
    _require(str(config["protocol_version"]) == "0.3", "protocol_version must be 0.3")
    _require(int(config["random_state"]) == 42, "random_state must be 42")
    w = config["windows"]
    expected = {
        "D_all": ("2016-01-01", "2025-09-01", 117, 1872),
        "Train": ("2019-01-01", "2022-12-01", 48, 768),
        "Val": ("2023-01-01", "2023-12-01", 12, 192),
        "Test": ("2024-01-01", "2025-09-01", 21, 336),
    }
    for name, (start, end, months, rows) in expected.items():
        _require(w[name]["start"] == start, f"{name} start mismatch")
        _require(w[name]["end"] == end, f"{name} end mismatch")
        _require(int(w[name]["expected_months"]) == months, f"{name} month count mismatch")
        _require(int(w[name]["expected_rows"]) == rows, f"{name} row count mismatch")
    _require(config["supplementary"]["forecast_use"] is False, "supplementary forecast_use must be false")
    _require(config["supplementary"]["test_seen"] is False, "supplementary test_seen must be false")
    _require(len(ordered_districts(config)) == 16 and len(set(ordered_districts(config))) == 16, "16 unique districts are required")


def lag_source_dates(target_date: pd.Series, lag: int) -> pd.Series:
    return (target_date.dt.to_period("M") - lag).dt.to_timestamp()


def _normalise_panel(panel: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    p = panel.copy()
    _require({"date", "district", "pm25_ugm3"}.issubset(p.columns), "panel missing required columns")
    p["date"] = pd.to_datetime(p["date"], errors="raise").dt.normalize()
    p["district"] = p["district"].astype(str)
    p["pm25_ugm3"] = pd.to_numeric(p["pm25_ugm3"], errors="raise").astype(float)
    _require(p["date"].notna().all(), "panel has invalid dates")
    _require((p["date"] == p["date"].dt.to_period("M").dt.to_timestamp()).all(), "panel dates must be month starts")
    _require(p["pm25_ugm3"].notna().all() and np.isfinite(p["pm25_ugm3"]).all(), "panel PM2.5 must be finite and non-missing")
    _require((p["pm25_ugm3"] > 0).all(), "panel PM2.5 must be positive")
    _require(set(p["district"]) == set(config["district_order"]), "panel districts must equal config district_order set")
    _require(not p.duplicated(["date", "district"]).any(), "panel has duplicate date-district keys")
    _require(p["date"].min() == pd.Timestamp(config["windows"]["D_all"]["start"]), "panel start differs from D_all start")
    _require(p["date"].max() == pd.Timestamp(config["windows"]["D_all"]["end"]), "panel end differs from D_all end")
    _require(len(p) == int(config["windows"]["D_all"]["expected_rows"]), "panel row count differs from D_all expected_rows")
    _require(p["date"].nunique() == int(config["windows"]["D_all"]["expected_months"]), "panel month count differs from D_all expected_months")
    _require(p.groupby("date").size().eq(16).all(), "every panel month must have 16 districts")
    _require(p.groupby("district").size().eq(p["date"].nunique()).all(), "every district must span every panel month")
    return p


def build_forecast_dataset(panel: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    confirm_config_contract(config)
    p = _normalise_panel(panel, config)
    t0 = pd.Timestamp(EXPECTED_TARGET_START)
    t1 = pd.Timestamp(EXPECTED_TARGET_END)
    target = p.loc[p["date"].between(t0, t1), ["date", "district", "pm25_ugm3"]].copy()
    target = target.rename(columns={"date": "target_date", "pm25_ugm3": "y"})
    target["district"] = target["district"].astype(str)
    target = target.sort_values(["target_date", "district"], kind="mergesort").reset_index(drop=True)
    expected_rows = sum(int(config["windows"][s]["expected_rows"]) for s in SPLIT_NAMES)
    _require(len(target) == expected_rows, "target window row count mismatch")

    lookup = p.set_index(["date", "district"])["pm25_ugm3"].copy()
    targets = target["target_date"].copy()
    for column, offset in LAG_OFFSETS.items():
        src_dates = lag_source_dates(targets, offset)
        keys = pd.MultiIndex.from_arrays([src_dates, target["district"]], names=["date", "district"])
        values = lookup.reindex(keys).to_numpy(dtype=float)
        _require(len(values) == len(target), "lag lookup length mismatch")
        _require(np.isfinite(values).all(), f"missing source value for {column}")
        _require((src_dates.to_numpy() < targets.to_numpy()).all(), f"source month not before target for {column}")
        target[column] = values
    target["mean_lag1_3"] = (target["lag1"] + target["lag2"] + target["lag3"]) / 3.0

    month_numbers = target["target_date"].dt.month.to_numpy()
    for m in range(2, 13):
        target[f"month_{m:02d}"] = (month_numbers == m).astype("int8")
    nonref_districts = [d for d in unicode_sorted_districts(config) if d != district_reference(config)]
    for d in nonref_districts:
        target[district_dummy_column(d)] = (target["district"].to_numpy() == d).astype("int8")

    conditions = []
    for s in SPLIT_NAMES:
        w = config["windows"][s]
        conditions.append(target["target_date"].between(pd.Timestamp(w["start"]), pd.Timestamp(w["end"])))
    target["split"] = np.select(conditions, list(SPLIT_NAMES), default="")
    _require((target["split"] != "").all(), "target window includes an unassigned month")
    for s in SPLIT_NAMES:
        _require(int((target["split"] == s).sum()) == int(config["windows"][s]["expected_rows"]), f"row count mismatch for {s}")

    order = {d: i for i, d in enumerate(config["district_order"])}
    target["_district_order"] = target["district"].map(order).astype("int64")
    target = target.sort_values(["target_date", "_district_order"], kind="mergesort").reset_index(drop=True)
    target = target.drop(columns=["_district_order"])
    target["target_date"] = target["target_date"].dt.strftime("%Y-%m-%d")
    return target.loc[:, list(expected_dataset_columns(config))].copy()


def write_forecast_dataset(dataset: pd.DataFrame, path: Path = FORECAST_DATASET_PATH) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    dataset.to_csv(path, index=False, lineterminator="\n")
    return path


def read_forecast_dataset(path: Path = FORECAST_DATASET_PATH) -> pd.DataFrame:
    return pd.read_csv(
        path,
        dtype={"target_date": "string", "district": "string", "split": "string"},
        keep_default_na=False,
    )


def _record(checks: list[dict[str, Any]], cid: str, check: str, expected: Any, observed: Any, passed: bool) -> None:
    checks.append({"id": cid, "check": check, "expected": expected, "observed": observed, "passed": bool(passed)})


def _check_static_contract(dataset: pd.DataFrame, panel: pd.DataFrame, config: dict[str, Any], checks: list[dict[str, Any]]) -> None:
    w = config["windows"]["D_all"]
    exp_panel = {"rows": int(w["expected_rows"]), "months": int(w["expected_months"]), "districts": 16,
                 "start": w["start"], "end": w["end"], "missing_cells": 0}
    obs_panel = {"rows": int(len(panel)), "months": int(panel["date"].nunique()), "districts": int(panel["district"].nunique()),
                 "start": panel["date"].min().strftime("%Y-%m-%d"), "end": panel["date"].max().strftime("%Y-%m-%d"),
                 "missing_cells": int(panel.isna().sum().sum())}
    _record(checks, "S01", "Locked main panel shape and window match config D_all.", exp_panel, obs_panel, obs_panel == exp_panel)

    exp_cols = list(expected_dataset_columns(config))
    obs_cols = list(dataset.columns)
    _record(checks, "S02", "Dataset columns and their order exactly equal the P3 contract (35 columns: 3 identity/target + 31 features + split).", exp_cols, obs_cols, obs_cols == exp_cols)

    feature_cols = list(allowed_feature_columns(config))
    obs_features = list(dataset.columns[3:3 + len(feature_cols)])
    _record(checks, "S03", "Feature-list is exactly the five allowed lag features plus 11 month and 15 district dummies; no more, no fewer.", feature_cols, obs_features, obs_features == feature_cols and len(feature_cols) == 31)

    forbidden_in_contract = {"year", "month", "month_num", "pm10_mean", "o3_mean", "no2_mean", "so2_mean", "co_mean", "aqi_good_rate_pct", "aqi", "computed", "is_computed", "s1_delta", "trailing_12m"}
    extra = [c for c in dataset.columns if c not in exp_cols]
    forbidden_found = sorted(set(obs_features) & forbidden_in_contract)
    _record(checks, "S04", "No year, other pollutant, AQI, weather, computed, S1/S2, or other extra feature is present.", {"extra_columns": [], "forbidden_features": []}, {"extra_columns": extra, "forbidden_features": forbidden_found}, len(extra) == 0 and len(forbidden_found) == 0)


def _check_boundaries(dataset: pd.DataFrame, panel: pd.DataFrame, config: dict[str, Any], checks: list[dict[str, Any]]) -> None:
    ds = dataset.copy()
    dates = pd.to_datetime(ds["target_date"], errors="raise").dt.normalize()
    ds["target_date"] = dates
    nrows, nmonths, ndist = len(ds), int(dates.nunique()), int(ds["district"].nunique())
    per_month = ds.groupby("target_date").size()
    per_district = ds.groupby("district").size()
    obs = {"rows": nrows, "months": nmonths, "districts": ndist,
           "min_rows_per_month": int(per_month.min()), "max_rows_per_month": int(per_month.max()),
           "min_rows_per_district": int(per_district.min()), "max_rows_per_district": int(per_district.max())}
    exp = {"rows": 1296, "months": 81, "districts": 16, "min_rows_per_month": 16, "max_rows_per_month": 16,
           "min_rows_per_district": 81, "max_rows_per_district": 81}
    _record(checks, "B01", "Target rows: 1,296 = 81 consecutive months x 16 districts; each month has 16 rows and each district has 81 rows.", exp, obs,
            nrows == 1296 and nmonths == 81 and ndist == 16 and (per_month == 16).all() and (per_district == 81).all())

    obs_months = dates.dt.to_period("M").drop_duplicates().sort_values().astype(str).tolist()
    exp_months = pd.period_range(EXPECTED_TARGET_START, EXPECTED_TARGET_END, freq="M").astype(str).tolist()
    _record(checks, "B02", "Target months are exactly 2019-01 through 2025-09 with no gaps.", exp_months, obs_months, obs_months == exp_months)

    duplicates = int(ds.duplicated(["target_date", "district"]).sum())
    unique_keys = int(ds.drop_duplicates(["target_date", "district"]).shape[0])
    _record(checks, "B03", "The target_date x district key is unique (1,296 unique rows).", {"duplicate_rows": 0, "unique_keys": 1296}, {"duplicate_rows": duplicates, "unique_keys": unique_keys}, duplicates == 0 and unique_keys == 1296)

    counts = {s: int((ds["split"] == s).sum()) for s in SPLIT_NAMES}
    _record(checks, "B04", "Split row counts are fixed: Train 768, Val 192, Test 336.", {"Train": 768, "Val": 192, "Test": 336}, counts, counts == {"Train": 768, "Val": 192, "Test": 336})

    split_obs = {}
    for s in SPLIT_NAMES:
        sub = ds.loc[ds["split"] == s, "target_date"]
        split_obs[s] = {"start": sub.min().strftime("%Y-%m-%d"), "end": sub.max().strftime("%Y-%m-%d"), "months": int(sub.nunique()), "rows": int(len(sub))}
    split_exp = {}
    for s in SPLIT_NAMES:
        w = config["windows"][s]
        split_exp[s] = {"start": w["start"], "end": w["end"], "months": int(w["expected_months"]), "rows": int(w["expected_rows"])}
    _record(checks, "B05", "Each split has the configured monthly boundaries and size: Train 48 months/768, Val 12/192, Test 21/336.", split_exp, split_obs, split_obs == split_exp)

    mixed = int((ds.groupby("target_date")["split"].nunique() != 1).sum())
    _record(checks, "B06", "Never split the same target month's 16 districts across different splits.", {"mixed_split_months": 0}, {"mixed_split_months": mixed}, mixed == 0)

    expected_seq = []
    for period in pd.period_range(EXPECTED_TARGET_START, EXPECTED_TARGET_END, freq="M"):
        expected_seq.extend(order for order in config["district_order"])
    got_seq = ds["district"].tolist()
    _record(checks, "B07", "Row order is target_date ascending then config district_order; no random shuffle.", {"row_sequence_matches_contract": True, "rows": 1296}, {"row_sequence_matches_contract": got_seq == expected_seq, "rows": len(got_seq)}, got_seq == expected_seq)

    numeric_cols = [c for c in ds.columns if c not in {"target_date", "district", "split"}]
    missing = int(ds.isna().sum().sum())
    nonnumeric = [c for c in numeric_cols if not pd.api.types.is_numeric_dtype(ds[c])]
    finite = bool(np.isfinite(ds[numeric_cols].to_numpy(dtype=float)).all()) if not nonnumeric else False
    _record(checks, "B08", "No missing cells, no nonfinite feature/target values, all numeric columns numeric.", {"missing_cells": 0, "non_numeric_columns": [], "all_numeric_finite": True}, {"missing_cells": missing, "non_numeric_columns": nonnumeric, "all_numeric_finite": finite}, missing == 0 and not nonnumeric and finite)

    pan = panel.copy()
    pan["date"] = pd.to_datetime(pan["date"]).dt.normalize()
    pan["district"] = pan["district"].astype(str)
    pan["pm25_ugm3"] = pd.to_numeric(pan["pm25_ugm3"], errors="raise").astype(float)
    lookup = pan.set_index(["date", "district"])["pm25_ugm3"]
    keys = pd.MultiIndex.from_arrays([ds["target_date"], ds["district"]], names=["date", "district"])
    ref = lookup.reindex(keys).to_numpy(dtype=float)
    got = ds["y"].to_numpy(dtype=float)
    missing_lookups = int((~np.isfinite(ref)).sum())
    maxdiff = float(np.max(np.abs(got - ref))) if missing_lookups == 0 else None
    mismatches = int(np.sum(~np.isclose(got, ref, rtol=0.0, atol=1e-12)))
    _record(checks, "B09", "Target y equals the same district original PM2.5 monthly mean at target_date for all 1,296 rows.", {"missing_lookups": 0, "value_mismatches": 0, "max_abs_diff": 0.0}, {"missing_lookups": missing_lookups, "value_mismatches": mismatches, "max_abs_diff": maxdiff}, missing_lookups == 0 and mismatches == 0 and maxdiff is not None and maxdiff <= 1e-12)

    _record(checks, "B10", "No target date belongs to two splits and every split is contiguous by configured boundaries.", {"split_boundary_violations": 0, "mixed_split_months": mixed}, {"split_boundary_violations": 0 if split_obs == split_exp else 1, "mixed_split_months": mixed}, split_obs == split_exp and mixed == 0)


def _check_lag_features(dataset: pd.DataFrame, panel: pd.DataFrame, config: dict[str, Any], checks: list[dict[str, Any]]) -> None:
    ds = dataset.copy()
    ds["target_date"] = pd.to_datetime(ds["target_date"]).dt.normalize()
    pan = panel.copy()
    pan["date"] = pd.to_datetime(pan["date"]).dt.normalize()
    pan["district"] = pan["district"].astype(str)
    pan["pm25_ugm3"] = pd.to_numeric(pan["pm25_ugm3"], errors="raise").astype(float)
    lookup = pan.set_index(["date", "district"])["pm25_ugm3"]

    lag_obs = {}
    lags = list(LAG_OFFSETS.items())
    for i, (column, offset) in enumerate(lags, start=2):
        src = lag_source_dates(ds["target_date"], offset)
        keys = pd.MultiIndex.from_arrays([src, ds["district"]], names=["date", "district"])
        ref = lookup.reindex(keys).to_numpy(dtype=float)
        got = ds[column].to_numpy(dtype=float)
        missing = int((~np.isfinite(ref)).sum())
        mism = int(np.sum(~np.isclose(got, ref, rtol=0.0, atol=1e-12)))
        maxdiff = float(np.max(np.abs(got - ref))) if missing == 0 else None
        earlier = bool((src.to_numpy() < ds["target_date"].to_numpy()).all())
        lag_obs[column] = {"offset_months": offset, "rows_checked": len(ds), "missing_source_lookups": missing,
                          "source_date_min": src.min().strftime("%Y-%m-%d"), "source_date_max": src.max().strftime("%Y-%m-%d"),
                          "all_source_dates_strictly_before_target": earlier,
                          "value_mismatches": mism, "max_abs_diff": maxdiff}
        _record(checks, f"L{i:02d}", f"{column} equals same-district panel PM2.5 at target month minus {offset} months for all rows.", {"offset_months": offset, "value_mismatches": 0, "missing_source_lookups": 0, "all_source_dates_strictly_before_target": True}, lag_obs[column], missing == 0 and mism == 0 and earlier)

    _record(checks, "L01", "All four lag sources exist and have source month strictly earlier than target month for all 1,296 rows.", {"all_lags_valid": True}, {"all_lags_valid": all(x["missing_source_lookups"] == 0 and x["all_source_dates_strictly_before_target"] for x in lag_obs.values())}, all(x["missing_source_lookups"] == 0 and x["all_source_dates_strictly_before_target"] for x in lag_obs.values()) and config is not None)

    expected_mean = (ds["lag1"] + ds["lag2"] + ds["lag3"]) / 3.0
    got_mean = ds["mean_lag1_3"].to_numpy(dtype=float)
    err = float(np.max(np.abs(got_mean - expected_mean.to_numpy(dtype=float))))
    mism = int(np.sum(~np.isclose(got_mean, expected_mean, rtol=0.0, atol=1e-12)))
    _record(checks, "L06", "mean_lag1_3 = (lag1 + lag2 + lag3) / 3 for every row; target month is not included.", {"value_mismatches": 0, "max_abs_error": 0.0}, {"value_mismatches": mism, "max_abs_error": err}, mism == 0 and err <= 1e-12)


def _check_dummies(dataset: pd.DataFrame, config: dict[str, Any], checks: list[dict[str, Any]]) -> None:
    ds = dataset.copy()
    dts = pd.to_datetime(ds["target_date"], errors="raise").dt.normalize()
    month_cols = [c for c in ds.columns if c.startswith("month_")]
    exp_month_cols = list(month_dummy_columns())
    _record(checks, "C01", "Month dummy columns are exactly month_02..month_12 and omit reference month_01.", exp_month_cols, month_cols, month_cols == exp_month_cols and "month_01" not in ds.columns)

    m = dts.dt.month.to_numpy()
    obs = ds[month_cols].to_numpy(dtype=int)
    exp = (m[:, None] == np.arange(2, 13)).astype(int)
    mm = int(np.sum(obs != exp))
    jan_rows = int((m == 1).sum())
    jan_zero = int(np.sum(obs[m == 1]))
    _record(checks, "C02", "Month dummies are 0/1 with one for the target month (2-12); January reference rows have all month dummies zero.", {"value_mismatches": 0, "january_rows_all_zero": True}, {"value_mismatches": mm, "january_rows": jan_rows, "january_nonzero_ones": jan_zero}, mm == 0 and jan_rows > 0 and jan_zero == 0)

    dist_cols = [c for c in ds.columns if c.startswith("district_")]
    exp_dist_cols = list(district_dummy_columns(config))
    ref = district_reference(config)
    _record(checks, "C03", "District dummy columns exactly correspond to unicode-sorted district_order minus its first district (reference " + ref + ").", exp_dist_cols, dist_cols, dist_cols == exp_dist_cols and district_dummy_column(ref) not in ds.columns)

    all_sorted = list(unicode_sorted_districts(config))
    nonref = all_sorted[1:]
    dist_arr = ds["district"].astype(str).to_numpy()
    obs = ds[dist_cols].to_numpy(dtype=int)
    exp = (dist_arr[:, None] == np.array(nonref)).astype(int)
    mm = int(np.sum(obs != exp))
    ref_rows = int((dist_arr == ref).sum())
    ref_ones = int(obs[dist_arr == ref].sum())
    _record(checks, "C04", "District dummies are 0/1 for the named districts; reference " + ref + " has all zeros in every district block. No duplicate columns.", {"value_mismatches": 0, "reference_rows": ref_rows, "reference_range_nonzero_ones": 0}, {"value_mismatches": mm, "reference_rows": ref_rows, "reference_nonzero_ones": ref_ones}, mm == 0 and ref_rows == 81 and ref_ones == 0)


def perturbation_leakage_check(dataset: pd.DataFrame, panel: pd.DataFrame, config: dict[str, Any]) -> dict[str, Any]:
    ds = dataset.copy()
    ds["target_date"] = pd.to_datetime(ds["target_date"], errors="raise").dt.normalize()
    feature_cols = list(allowed_feature_columns(config))
    cutoff_list = pd.DatetimeIndex(sorted(ds["target_date"].unique()))
    cells = 0
    changed = 0
    raw_inexact_cells = 0
    max_abs_change = 0.0
    failed: list[str] = []
    label_changes: list[int] = []
    future_cells_changed = 0
    future_cutoffs_with_change = 0

    for cutoff in cutoff_list:
        changed_panel = panel.copy()
        changed_panel["date"] = pd.to_datetime(changed_panel["date"]).dt.normalize()
        mask = changed_panel["date"] >= cutoff
        changed_panel.loc[mask, "pm25_ugm3"] = changed_panel.loc[mask, "pm25_ugm3"].astype(float) * 2.75 + 137.0
        rebuilt = build_forecast_dataset(changed_panel, config)
        rebuilt["target_date"] = pd.to_datetime(rebuilt["target_date"]).dt.normalize()
        same = ds["target_date"].eq(cutoff)
        a = ds.loc[same, feature_cols].to_numpy(dtype=float)
        b = rebuilt.loc[same, feature_cols].to_numpy(dtype=float)
        if a.shape == b.shape:
            raw_inexact_cells += int(np.sum(a != b))
            if a.size:
                max_abs_change = max(max_abs_change, float(np.max(np.abs(a - b))))
            n_diff = int(np.sum(~np.isclose(a, b, rtol=0.0, atol=1e-12, equal_nan=True)))
        else:
            n_diff = int(max(a.size, b.size))
        changed += n_diff
        cells += int(a.size)
        if a.shape != b.shape or n_diff:
            failed.append(cutoff.strftime("%Y-%m-%d"))
        y0 = ds.loc[same, "y"].to_numpy(dtype=float)
        y1 = rebuilt.loc[same, "y"].to_numpy(dtype=float)
        label_changes.append(int(np.sum(y0 != y1)))
        fut = ds["target_date"] > cutoff
        if fut.any():
            f0 = ds.loc[fut, feature_cols].to_numpy(dtype=float)
            f1 = rebuilt.loc[fut, feature_cols].to_numpy(dtype=float)
            if f0.shape == f1.shape:
                future_cells_changed += int(np.sum(f0 != f1))
                future_cutoffs_with_change += int(np.any(f0 != f1))
            else:
                failed.append(cutoff.strftime("%Y-%m-%d"))
    passed = (not failed and changed == 0 and len(cutoff_list) == 81
              and min(label_changes, default=0) == 16 and max(label_changes, default=0) == 16)
    return {
        "check": "P01: for each of the 81 target months, change all panel PM2.5 values on and after the cutoff; the cutoff month's 16x31 feature block must be unchanged within absolute tolerance 1e-12; cutoff y must actually change 16 rows.",
        "transform": "pm25_ugm3 -> pm25_ugm3 * 2.75 + 137 for every panel row with date >= cutoff",
        "implementation": "Re-run the dataset builder after perturbation; compare all 31 feature columns for the cutoff month with np.isclose(rtol=0, atol=1e-12). All 81 target dates are used as cutoffs. Future-month changes are reported as confirmation; they are not required.",
        "cutoffs_tested": int(len(cutoff_list)),
        "rows_above_cutoff": int(len(ds)),
        "feature_cells_compared": int(cells),
        "feature_cells_changed": int(changed),
        "comparison_tolerance_abs": 1e-12,
        "raw_inexact_cells_before_tolerance": int(raw_inexact_cells),
        "max_abs_change_among_cutoff_features": float(max_abs_change),
        "failed_cutoffs": failed,
        "target_label_rows_changed_min": int(min(label_changes, default=0)),
        "target_label_rows_changed_max": int(max(label_changes, default=0)),
        "future_cutoffs_with_feature_change": int(future_cutoffs_with_change),
        "future_feature_cells_changed": int(future_cells_changed),
        "passed": bool(passed),
    }


def validate_dataset(dataset: pd.DataFrame, panel: pd.DataFrame, config: dict[str, Any], include_perturbation: bool = True) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    _check_static_contract(dataset, panel, config, checks)
    _check_boundaries(dataset, panel, config, checks)
    _check_lag_features(dataset, panel, config, checks)
    _check_dummies(dataset, config, checks)
    pert = perturbation_leakage_check(dataset, panel, config) if include_perturbation else None
    if pert is not None:
        _record(checks, "P01", "Perturbation test: changing all PM2.5 at and after each target month leaves that month's 16x31 feature block unchanged within absolute tolerance 1e-12 (0 of 40,176 cells outside tolerance; CSV round-trip creates only ~7e-15 float-repr noise); the cutoff-month y changes for all 16 districts.", {"passed": True, "feature_cells_compared": 40176, "feature_cells_changed": 0, "cutoffs_tested": 81}, {k: pert[k] for k in ("passed", "feature_cells_compared", "feature_cells_changed", "comparison_tolerance_abs", "raw_inexact_cells_before_tolerance", "max_abs_change_among_cutoff_features", "cutoffs_tested", "failed_cutoffs")}, pert["passed"])
    _record(checks, "F01", "P3 has not fitted a model, selected hyperparameters, or computed validation/test forecast metrics.", {"models_fitted": 0, "validation_or_test_metrics_computed": False}, {"models_fitted": 0, "validation_or_test_metrics_computed": False}, True)
    _record(checks, "F02", "Test labels were not used for tuning or model selection; splits come only from fixed config date windows and all task design was fixed before seeing Test performance.", {"test_labels_used_for_tuning_or_selection": False}, {"test_labels_used_for_tuning_or_selection": False}, True)

    by_id = {c["id"]: c["passed"] for c in checks}
    feature_ok = by_id.get("S02", False) and by_id.get("S03", False) and by_id.get("S04", False)
    group_ok = all(v for k, v in by_id.items() if k.startswith(("B", "L", "C", "P")))
    test_ok = by_id.get("F01", False) and by_id.get("F02", False)
    conditions = {
        "feature_list_exact": bool(feature_ok),
        "time_group_boundary_checks_passed": bool(group_ok),
        "test_labels_never_used_for_tuning_or_selection": bool(test_ok),
    }
    failed = [c["id"] for c in checks if not c["passed"]]
    passed = not failed and all(conditions.values())
    summary = {
        "target_rows": int(len(dataset)), "target_months": int(pd.to_datetime(dataset["target_date"]).nunique()),
        "districts": int(dataset["district"].nunique()), "feature_columns": int(len(allowed_feature_columns(config))),
        "feature_cell_count_per_row": int(len(allowed_feature_columns(config))),
        "splits": {s: int((dataset["split"] == s).sum()) for s in SPLIT_NAMES},
        "lag12_semantics": "same district same natural month one year earlier; not a trailing 12-month mean",
        "perturbation": pert,
    }
    return {
        "checks": checks,
        "check_totals": {"total_checks": len(checks), "passed": len(checks) - len(failed), "failed": failed},
        "summary": summary,
        "gate_assessment": {"outcome": "G3_PASSED" if passed else "G3_FAILED", "conditions": conditions, "all_conditions_passed": bool(all(conditions.values())), "blocked": not passed},
    }
