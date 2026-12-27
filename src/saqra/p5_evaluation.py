"""P5 locked-test evaluation helpers for SAQRA protocol v0.3.

Pure functions used by scripts/p05_locked_test.py.  They compute the four
pre-registered method predictions after the single author-authorised refit,
the descriptive group errors, and the fixed circular-block stability check.
No function here writes files or changes a frozen input.
"""
from __future__ import annotations

from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from saqra.modeling import (
    METHOD_IDS,
    METHOD_LABELS_ZH,
    historical_same_month_predictions,
    mean_error_metrics,
)

COMPARISON_SPECS: tuple[dict[str, str], ...] = (
    {"comparison_id": "ols_vs_persistence", "model_id": "ols", "baseline_id": "persistence"},
    {"comparison_id": "ols_vs_historical_same_month_mean", "model_id": "ols", "baseline_id": "historical_same_month_mean"},
    {"comparison_id": "random_forest_vs_persistence", "model_id": "random_forest", "baseline_id": "persistence"},
    {"comparison_id": "random_forest_vs_historical_same_month_mean", "model_id": "random_forest", "baseline_id": "historical_same_month_mean"},
)
COMPARISON_IDS: tuple[str, ...] = tuple(x["comparison_id"] for x in COMPARISON_SPECS)

TIER_LABELS_ZH = {
    "evidence_supports_improvement": "有证据支持改善",
    "possible_improvement_uncertain": "提示可能改善，但不确定",
    "no_improvement_shown": "未显示改善",
}
TIER_IDS: tuple[str, ...] = tuple(TIER_LABELS_ZH)

PREDICTION_COLUMNS = [
    "target_date", "district", "split", "method", "y_true", "y_pred",
    "residual_true_minus_pred", "abs_error", "squared_error",
]


def comparison_spec(comparison_id: str) -> dict[str, str]:
    for spec in COMPARISON_SPECS:
        if spec["comparison_id"] == comparison_id:
            return dict(spec)
    raise KeyError(f"unknown comparison_id: {comparison_id}")


def get_locked_test_frame(dataset: pd.DataFrame, lock: Mapping[str, Any]) -> pd.DataFrame:
    """Filter the fixed Test split and verify its lock contract without scoring."""
    required = ["target_date", "district", "split", "y", "lag1"]
    missing = [c for c in required if c not in dataset.columns]
    if missing:
        raise ValueError(f"dataset missing locked-test basics: {missing}")
    test = dataset.loc[dataset["split"].astype(str).eq("Test")].copy()
    test["target_date"] = pd.to_datetime(test["target_date"], errors="raise").dt.normalize()
    test["district"] = test["district"].astype(str)
    dates = pd.DatetimeIndex(test["target_date"])
    w = lock["test_window"]
    exp_months = pd.period_range(str(w["start"])[:7], str(w["end"])[:7], freq="M").astype(str).tolist()
    got_months = sorted(test["target_date"].dt.strftime("%Y-%m").unique().tolist())
    checks = {
        "rows_336": len(test) == 336,
        "months_21_exact": len(got_months) == 21 and got_months == exp_months,
        "start": str(test["target_date"].min())[:10] == str(w["start"]),
        "end": str(test["target_date"].max())[:10] == str(w["end"]),
        "districts_16": int(test["district"].nunique()) == 16,
        "each_month_16": test.groupby("target_date").size().eq(16).all(),
        "each_district_21": test.groupby("district").size().eq(21).all(),
        "unique_target_district": int(test.duplicated(["target_date", "district"]).sum()) == 0,
        "all_split_Test": test["split"].astype(str).eq("Test").all(),
    }
    bad = [k for k, ok in checks.items() if not bool(ok)]
    if bad:
        raise ValueError(f"locked Test frame violates lock contract: {bad}")
    y = pd.to_numeric(test["y"], errors="raise").to_numpy(dtype=float)
    lag1 = pd.to_numeric(test["lag1"], errors="raise").to_numpy(dtype=float)
    if not (np.isfinite(y).all() and np.isfinite(lag1).all() and (y > 0).all()):
        raise ValueError("locked Test y/lag1 contains missing, nonfinite or nonpositive values")
    if test.isna().any().any():
        raise ValueError("locked Test frame has missing cells")
    return test.reset_index(drop=True)


def get_locked_fit_frame(dataset: pd.DataFrame, lock: Mapping[str, Any]) -> pd.DataFrame:
    """Return Train union Val (60 months, 960 rows) for the one final refit."""
    fit = dataset.loc[dataset["split"].astype(str).isin(["Train", "Val"])].copy()
    fit["target_date"] = pd.to_datetime(fit["target_date"], errors="raise").dt.normalize()
    fit["district"] = fit["district"].astype(str)
    fw = lock["final_fit"]
    exp_months = pd.period_range(str(fw["start"])[:7], str(fw["end"])[:7], freq="M").astype(str).tolist()
    got_months = sorted(fit["target_date"].dt.strftime("%Y-%m").unique().tolist())
    if not (
        len(fit) == int(fw["rows"]) == 960
        and got_months == exp_months
        and len(got_months) == int(fw["months"]) == 60
        and fit["district"].nunique() == 16
        and fit.groupby("target_date").size().eq(16).all()
        and fit.groupby("district").size().eq(60).all()
        and not fit.duplicated(["target_date", "district"]).any()
    ):
        raise ValueError("Train union Val does not match the locked final_fit contract")
    if fit.isna().any().any():
        raise ValueError("Train union Val contains missing cells")
    return fit.reset_index(drop=True)


def make_locked_predictions(
    dataset: pd.DataFrame,
    feature_columns: Sequence[str],
    lock: Mapping[str, Any],
    *,
    make_ols,
    make_random_forest,
) -> tuple[pd.DataFrame, dict[str, pd.DataFrame]]:
    """Final refit on Train union Val, then predict the fixed Test rows once."""
    test = get_locked_test_frame(dataset, lock)
    fit = get_locked_fit_frame(dataset, lock)
    cols = list(feature_columns)
    if len(cols) != 31 or len(set(cols)) != 31:
        raise ValueError("expected exactly the 31 locked feature columns")
    if any(c not in dataset.columns for c in cols):
        raise ValueError("a locked feature column is absent from dataset")

    x_fit = fit.loc[:, cols].to_numpy(dtype=float)
    y_fit = fit["y"].to_numpy(dtype=float)
    x_test = test.loc[:, cols].to_numpy(dtype=float)
    if not (np.isfinite(x_fit).all() and np.isfinite(y_fit).all() and np.isfinite(x_test).all()):
        raise ValueError("nonfinite feature/target matrix")

    rf = dict(lock["selected_random_forest"])
    if int(rf["n_estimators"]) != 500 or int(rf["random_state"]) != 42 or int(rf["min_samples_leaf"]) != 1 or int(rf["max_depth"]) != 16:
        raise ValueError("selected_random_forest is not the G4-locked rf_d16_l1 contract")
    if int(rf["n_features"]) != 31:
        raise ValueError("locked RF n_features does not match 31")

    ols_model = make_ols()
    ols_model.fit(x_fit, y_fit)
    rf_model = make_random_forest(int(rf["max_depth"]), int(rf["min_samples_leaf"]))
    rf_model.fit(x_fit, y_fit)

    preds: dict[str, np.ndarray] = {
        "persistence": test["lag1"].to_numpy(dtype=float),
        "historical_same_month_mean": np.asarray(historical_same_month_predictions(fit, test), dtype=float),
        "ols": np.asarray(ols_model.predict(x_test), dtype=float),
        "random_forest": np.asarray(rf_model.predict(x_test), dtype=float),
    }
    frames: dict[str, pd.DataFrame] = {}
    for mid in METHOD_IDS:
        p = np.asarray(preds[mid], dtype=float).reshape(-1)
        if p.size != 336 or not np.isfinite(p).all():
            raise ValueError(f"invalid prediction vector for {mid}")
        frame = pd.DataFrame({
            "target_date": test["target_date"].dt.strftime("%Y-%m-%d").to_numpy(),
            "district": test["district"].to_numpy(),
            "split": "Test",
            "method": mid,
            "y_true": test["y"].to_numpy(dtype=float),
            "y_pred": p,
        })
        frame["residual_true_minus_pred"] = frame["y_true"] - frame["y_pred"]
        frame["abs_error"] = np.abs(frame["residual_true_minus_pred"])
        frame["squared_error"] = np.square(frame["residual_true_minus_pred"])
        frames[mid] = frame.loc[:, PREDICTION_COLUMNS].reset_index(drop=True)
    combined = pd.concat([frames[m] for m in METHOD_IDS], ignore_index=True)
    if len(combined) != 1344 or combined.isna().any().any():
        raise ValueError("combined locked-test predictions do not have 4 x 336 complete rows")
    return combined, frames


def overall_metrics_table(combined: pd.DataFrame) -> pd.DataFrame:
    """Equal-weight MAE/RMSE for each method over the same 336 Test rows."""
    rows: list[dict[str, Any]] = []
    for mid in METHOD_IDS:
        p = combined.loc[combined["method"].eq(mid)]
        if len(p) != 336:
            raise ValueError(f"{mid} does not have 336 predictions")
        m = mean_error_metrics(p["y_true"].to_numpy(dtype=float), p["y_pred"].to_numpy(dtype=float))
        rows.append({
            "method_id": mid,
            "method_label_zh": METHOD_LABELS_ZH[mid],
            "n": int(m["n"]), "n_districts": int(p["district"].nunique()),
            "n_months": int(pd.to_datetime(p["target_date"]).dt.strftime("%Y-%m").nunique()),
            "mae": float(m["mae"]), "rmse": float(m["rmse"]),
            "split": "Test",
        })
    return pd.DataFrame(rows)


def comparison_metrics_table(overall: pd.DataFrame, *, rf_candidate_id: str) -> pd.DataFrame:
    """Four pre-registered model-minus-baseline comparisons (positive delta is better)."""
    by = {str(r["method_id"]): r for r in overall.to_dict("records")}
    out: list[dict[str, Any]] = []
    for spec in COMPARISON_SPECS:
        mid, bid = spec["model_id"], spec["baseline_id"]
        m, b = by[mid], by[bid]
        d_mae = float(b["mae"]) - float(m["mae"])
        d_rmse = float(b["rmse"]) - float(m["rmse"])
        conflict = bool((d_mae > 0 and d_rmse < 0) or (d_mae < 0 and d_rmse > 0))
        out.append({
            "comparison_id": spec["comparison_id"],
            "model_id": mid, "baseline_id": bid,
            "model_label_zh": METHOD_LABELS_ZH[mid], "baseline_label_zh": METHOD_LABELS_ZH[bid],
            "candidate_id": rf_candidate_id if mid == "random_forest" else mid,
            "n": int(m["n"]),
            "model_mae": float(m["mae"]), "baseline_mae": float(b["mae"]),
            "delta_mae": d_mae,
            "relative_mae_improvement_pct": None if float(b["mae"]) == 0 else d_mae / float(b["mae"]) * 100.0,
            "model_rmse": float(m["rmse"]), "baseline_rmse": float(b["rmse"]),
            "delta_rmse": d_rmse,
            "relative_rmse_improvement_pct": None if float(b["rmse"]) == 0 else d_rmse / float(b["rmse"]) * 100.0,
            "point_mae_lower": bool(float(m["mae"]) < float(b["mae"])),
            "point_rmse_lower": bool(float(m["rmse"]) < float(b["rmse"])),
            "metrics_directions_conflict": conflict,
        })
    return pd.DataFrame(out)


def circular_block_bootstrap_indices(
    n_months: int = 21, block_length_months: int = 3, draws_per_replicate: int = 7,
    replicates: int = 5000, seed: int = 42,
) -> np.ndarray:
    """Return (replicates, n_months) indices into chronologically ordered months.

    One vectorized default_rng(seed).integers call draws seven circular starts
    with replacement; each start expands to its three consecutive months.
    """
    if block_length_months * draws_per_replicate != n_months:
        raise ValueError("block_length * draws must reconstruct the full month ring")
    if n_months < block_length_months or replicates <= 0 or draws_per_replicate <= 0:
        raise ValueError("invalid bootstrap dimensions")
    rng = np.random.default_rng(int(seed))
    starts = rng.integers(0, int(n_months), size=(int(replicates), int(draws_per_replicate)))
    offsets = np.arange(int(block_length_months), dtype=int)
    block_indices = (starts[:, :, None] + offsets[None, None, :]) % int(n_months)
    return block_indices.reshape(int(replicates), int(n_months))


def bootstrap_method_replicates(
    combined: pd.DataFrame, month_indices: np.ndarray,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Recompute MAE/RMSE per replicate for all four methods on the whole month blocks.

    Returns a long replicate-method table and a long replicate-comparison table.
    """
    idx = np.asarray(month_indices, dtype=int)
    if idx.ndim != 2 or idx.shape[1] != 21:
        raise ValueError("month_indices must be samples x 21")
    dates = pd.to_datetime(combined["target_date"], errors="raise").dt.strftime("%Y-%m")
    months = sorted(dates.unique().tolist())
    if len(months) != 21:
        raise ValueError("bootstrap requires exactly 21 Test months")
    districts = sorted(combined["district"].astype(str).unique().tolist())
    if len(districts) != 16:
        raise ValueError("bootstrap requires exactly 16 districts")
    out_methods: list[pd.DataFrame] = []
    key_index = pd.DataFrame({"month": dates, "district": combined["district"].astype(str)})
    for mid in METHOD_IDS:
        sub = combined.loc[combined["method"].eq(mid)].reset_index(drop=True)
        if len(sub) != 336:
            raise ValueError(f"bootstrap needs 336 rows for {mid}")
        sub_month = pd.to_datetime(sub["target_date"], errors="raise").dt.strftime("%Y-%m")
        long = pd.DataFrame({
            "month": sub_month.to_numpy(),
            "district": sub["district"].astype(str).to_numpy(),
            "y": sub["y_true"].to_numpy(dtype=float),
            "pred": sub["y_pred"].to_numpy(dtype=float),
        })
        ywide = long.pivot(index="month", columns="district", values="y").reindex(index=months, columns=districts)
        pwide = long.pivot(index="month", columns="district", values="pred").reindex(index=months, columns=districts)
        ymat = ywide.to_numpy(dtype=float)
        pmat = pwide.to_numpy(dtype=float)
        if not (np.isfinite(ymat).all() and np.isfinite(pmat).all()):
            raise ValueError("incomplete month x district matrix in bootstrap")
        month_mae = np.mean(np.abs(ymat - pmat), axis=1)
        month_mse = np.mean(np.square(ymat - pmat), axis=1)
        frame = pd.DataFrame({
            "replicate": np.arange(idx.shape[0], dtype=int) + 1,
            "method_id": mid,
            "n": 336,
            "mae": month_mae[idx].mean(axis=1),
            "rmse": np.sqrt(month_mse[idx].mean(axis=1)),
        })
        out_methods.append(frame)
    methods = pd.concat(out_methods, ignore_index=True)
    wide = methods.pivot(index="replicate", columns="method_id", values=["mae", "rmse"])
    comp_rows: list[pd.DataFrame] = []
    for spec in COMPARISON_SPECS:
        mid, bid = spec["model_id"], spec["baseline_id"]
        comp_rows.append(pd.DataFrame({
            "replicate": np.arange(idx.shape[0], dtype=int) + 1,
            "comparison_id": spec["comparison_id"],
            "model_id": mid, "baseline_id": bid,
            "delta_mae": wide["mae"][bid].to_numpy() - wide["mae"][mid].to_numpy(),
            "delta_rmse": wide["rmse"][bid].to_numpy() - wide["rmse"][mid].to_numpy(),
        }))
    comparisons = pd.concat(comp_rows, ignore_index=True)
    return methods, comparisons


def stability_summary_and_tiers(comparisons: pd.DataFrame, replicate_comparisons: pd.DataFrame) -> pd.DataFrame:
    """Append 2.5th/97.5th percentiles of both delta metrics and assign the frozen tiers."""
    out = comparisons.copy()
    if set(out["comparison_id"]) != set(COMPARISON_IDS):
        raise ValueError("comparison set does not match the fixed four comparisons")
    for col in ["delta_mae_p025", "delta_mae_p975", "delta_rmse_p025", "delta_rmse_p975"]:
        out[col] = np.nan
    out["bootstrap_replicates"] = 0
    out["tier_id"] = ""
    out["tier_label_zh"] = ""
    for i, row in out.iterrows():
        sub = replicate_comparisons.loc[replicate_comparisons["comparison_id"].eq(row["comparison_id"])]
        nrep = len(sub)
        if nrep != 5000:
            raise ValueError("each comparison must have all 5000 stability replicates")
        q_mae = np.quantile(sub["delta_mae"].to_numpy(dtype=float), [0.025, 0.975], method="linear")
        q_rmse = np.quantile(sub["delta_rmse"].to_numpy(dtype=float), [0.025, 0.975], method="linear")
        out.at[i, "delta_mae_p025"] = float(q_mae[0])
        out.at[i, "delta_mae_p975"] = float(q_mae[1])
        out.at[i, "delta_rmse_p025"] = float(q_rmse[0])
        out.at[i, "delta_rmse_p975"] = float(q_rmse[1])
        out.at[i, "bootstrap_replicates"] = int(nrep)
        tier = classify_improvement_tier(row, float(q_mae[0]))
        out.at[i, "tier_id"] = tier["tier_id"]
        out.at[i, "tier_label_zh"] = tier["tier_label_zh"]
    return out


def classify_improvement_tier(comparison: Mapping[str, Any], delta_mae_p025: float) -> dict[str, Any]:
    """Apply Section 5.3 exactly from point deltas and the 2.5th percentile."""
    both_lower = bool(float(comparison["delta_mae"]) > 0 and float(comparison["delta_rmse"]) > 0)
    if both_lower and float(delta_mae_p025) > 0:
        tid = "evidence_supports_improvement"
    elif both_lower:
        tid = "possible_improvement_uncertain"
    else:
        tid = "no_improvement_shown"
    conflict = bool((float(comparison["delta_mae"]) > 0 and float(comparison["delta_rmse"]) < 0)
                    or (float(comparison["delta_mae"]) < 0 and float(comparison["delta_rmse"]) > 0))
    return {"tier_id": tid, "tier_label_zh": TIER_LABELS_ZH[tid],
            "both_point_metrics_lower": both_lower,
            "metrics_directions_conflict": conflict,
            "delta_mae_p025_positive": bool(float(delta_mae_p025) > 0)}


def group_metrics_tables(combined: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Descriptive equal-row MAE/RMSE by district and natural month for all four methods."""
    tmp = combined.copy()
    tmp["natural_month"] = pd.to_datetime(tmp["target_date"], errors="raise").dt.month.astype(int)
    def one(keys: list[str], group_name: str) -> pd.DataFrame:
        rows: list[dict[str, Any]] = []
        for keyvals, sub in tmp.groupby(keys, sort=True, dropna=False):
            if not isinstance(keyvals, tuple):
                keyvals = (keyvals,)
            for mid in METHOD_IDS:
                p = sub.loc[sub["method"].eq(mid)]
                if len(p) == 0:
                    raise ValueError("missing method in a group")
                m = mean_error_metrics(p["y_true"].to_numpy(dtype=float), p["y_pred"].to_numpy(dtype=float))
                rec = {"group_type": group_name}
                for k, v in zip(keys, keyvals):
                    rec[k] = int(v) if k == "natural_month" else str(v)
                rec.update({
                    "method_id": mid, "method_label_zh": METHOD_LABELS_ZH[mid],
                    "n_rows": int(m["n"]),
                    "n_months": int(pd.to_datetime(p["target_date"]).dt.strftime("%Y-%m").nunique()),
                    "mae": float(m["mae"]), "rmse": float(m["rmse"]),
                })
                rows.append(rec)
        return pd.DataFrame(rows)
    district = one(["district"], "district")
    month = one(["natural_month"], "natural_month")
    district["district_order"] = district["district"].map({d: i for i, d in enumerate(sorted(tmp["district"].unique()))}) + 1
    district = district.sort_values(["district_order", "method_id"], kind="stable").drop(columns="district_order").reset_index(drop=True)
    month = month.sort_values(["natural_month", "method_id"], kind="stable").reset_index(drop=True)
    return district, month
