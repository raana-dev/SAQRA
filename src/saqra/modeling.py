"""Fixed P4 validation models and selection rules for SAQRA protocol v0.3.

Only Train is used to fit; only Val labels are used to score and select among
the nine pre-specified random-forest candidates.  No Test scoring occurs here.
"""
from __future__ import annotations

import math
from typing import Any, Iterable, Mapping, Sequence

import numpy as np
import pandas as pd

from saqra.forecast_data import SPLIT_COLUMN, TARGET_COLUMN, allowed_feature_columns

METHOD_IDS: tuple[str, ...] = (
    "persistence",
    "historical_same_month_mean",
    "ols",
    "random_forest",
)
BASELINE_METHOD_IDS: tuple[str, ...] = (
    "persistence",
    "historical_same_month_mean",
)
MODEL_METHOD_IDS: tuple[str, ...] = ("ols", "random_forest")
METHOD_LABELS_ZH: dict[str, str] = {
    "persistence": "持续性基线",
    "historical_same_month_mean": "历史同月均值基线",
    "ols": "普通线性回归（OLS）",
    "random_forest": "随机森林回归",
}

RF_N_ESTIMATORS = 500
RF_RANDOM_STATE = 42
RF_GRID_DEPTHS: tuple[int | None, ...] = (8, 16, None)
RF_GRID_MIN_LEAVES: tuple[int, ...] = (1, 2, 4)


def _as_float_vector(values: Iterable[Any], name: str) -> np.ndarray:
    arr = np.asarray(values, dtype=float).reshape(-1)
    if arr.size == 0:
        raise ValueError(f"{name} is empty")
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} has non-finite values")
    return arr


def feature_columns_from_config(config: Mapping[str, Any]) -> list[str]:
    """Return the exact 31-column order fixed by the P3 data contract."""
    columns = list(allowed_feature_columns(dict(config)))
    if len(columns) != 31 or len(set(columns)) != 31:
        raise ValueError("feature column contract is not exactly 31 unique columns")
    if TARGET_COLUMN in columns or SPLIT_COLUMN in columns:
        raise ValueError("target or split column entered the feature list")
    return columns


def assert_feature_matrix(dataset: pd.DataFrame, config: Mapping[str, Any]) -> list[str]:
    """Check the model matrix without computing any validation or test metric."""
    columns = feature_columns_from_config(config)
    missing = [c for c in columns if c not in dataset.columns]
    if missing:
        raise ValueError(f"missing feature columns: {missing}")
    values = dataset.loc[:, columns].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("non-finite value in the 31-column model matrix")
    if TARGET_COLUMN not in dataset.columns or SPLIT_COLUMN not in dataset.columns:
        raise ValueError("dataset lacks y or split")
    ys = pd.to_numeric(dataset[TARGET_COLUMN], errors="coerce").to_numpy(dtype=float)
    if not np.isfinite(ys).all():
        raise ValueError("non-finite target under model contract")
    return columns


def get_split(dataset: pd.DataFrame, split_name: str) -> pd.DataFrame:
    """Return one configured split without measuring validation or test performance."""
    if split_name not in ("Train", "Val"):
        raise ValueError("P4 validation helpers only accept Train or Val, never Test")
    part = dataset.loc[dataset[SPLIT_COLUMN].eq(split_name), :].copy()
    months = pd.to_datetime(part["target_date"], errors="raise").dt.strftime("%Y-%m").nunique()
    districts = part["district"].nunique()
    if split_name == "Train" and (len(part), months, districts) != (768, 48, 16):
        raise ValueError("Train split is not the fixed 768-row, 48-month, 16-district frame")
    if split_name == "Val" and (len(part), months, districts) != (192, 12, 16):
        raise ValueError("Val split is not the fixed 192-row, 12-month, 16-district frame")
    return part.reset_index(drop=True)


def split_arrays(part: pd.DataFrame, columns: Sequence[str]) -> tuple[np.ndarray, np.ndarray]:
    """Return float64 X and y after checking finite shape/values."""
    x = part.loc[:, list(columns)].to_numpy(dtype=float)
    y = _as_float_vector(part[TARGET_COLUMN].to_numpy(dtype=float), "y")
    if x.ndim != 2 or x.shape[0] != y.size:
        raise ValueError("X/y row mismatch")
    if not np.isfinite(x).all():
        raise ValueError("X contains non-finite values")
    return x, y


def mean_error_metrics(y_true: Iterable[Any], y_pred: Iterable[Any]) -> dict[str, Any]:
    """Compute the two protocol metrics with equal weight for every row."""
    truth = _as_float_vector(y_true, "y_true")
    pred = _as_float_vector(y_pred, "y_pred")
    if truth.shape != pred.shape:
        raise ValueError("y_true/y_pred mismatch")
    err = truth - pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(np.square(err))))
    if not (math.isfinite(mae) and math.isfinite(rmse)):
        raise ValueError("non-finite error metric")
    return {"n": int(truth.size), "mae": mae, "rmse": rmse}


def prediction_frame(val: pd.DataFrame, y_pred: Iterable[Any], method_id: str) -> pd.DataFrame:
    """Make the fixed row-level Val prediction record (192 rows)."""
    pred = _as_float_vector(y_pred, "y_pred")
    if len(pred) != len(val) or len(val) != 192:
        raise ValueError("Val prediction must be exactly 192 rows")
    out = pd.DataFrame({
        "target_date": pd.to_datetime(val["target_date"]).dt.strftime("%Y-%m-%d").to_numpy(),
        "district": val["district"].to_numpy(),
        "split": "Val",
        "method": method_id,
        "y_true": val[TARGET_COLUMN].to_numpy(dtype=float),
        "y_pred": pred,
    })
    out["residual_true_minus_pred"] = out["y_true"] - out["y_pred"]
    out["abs_error"] = np.abs(out["residual_true_minus_pred"])
    out["squared_error"] = np.square(out["residual_true_minus_pred"])
    return out


def persistence_predictions(val: pd.DataFrame) -> np.ndarray:
    """Protocol persistence baseline: yhat[d,t] = same district observed lag1."""
    if "lag1" not in val.columns:
        raise ValueError("lag1 is required for persistence")
    return val["lag1"].to_numpy(dtype=float)


def _calendar_month(frame: pd.DataFrame) -> pd.Series:
    return pd.to_datetime(frame["target_date"], errors="raise").dt.month.astype(int)


def historical_same_month_predictions(train: pd.DataFrame, val: pd.DataFrame) -> np.ndarray:
    """Validation baseline: fixed same district x natural-month mean of Train y.

    The lookup is fitted once from Train only; it is not an expanding or
    rolling monthly mean and does not use any Val target value.
    """
    train_m = train.loc[:, ["district", "target_date", TARGET_COLUMN]].copy()
    train_m["calendar_month"] = _calendar_month(train_m)
    lookup = train_m.groupby(["district", "calendar_month"], sort=False)[TARGET_COLUMN].mean()
    frame = val.loc[:, ["district", "target_date"]].copy()
    frame["calendar_month"] = _calendar_month(frame)
    keys = pd.MultiIndex.from_frame(frame[["district", "calendar_month"]])
    missing = ~keys.isin(lookup.index)
    if missing.any():
        raise ValueError(f"historical month mean lacks {int(missing.sum())} district-month cells")
    pred = lookup.loc[keys].to_numpy(dtype=float)
    if len(pred) != len(val) or not np.isfinite(pred).all():
        raise ValueError("historical month mean prediction is invalid")
    return pred


def make_ols():
    """The fixed ordinary least-squares model: intercept, no regularisation."""
    from sklearn.linear_model import LinearRegression
    return LinearRegression(fit_intercept=True)


def make_random_forest(max_depth: int | None, min_samples_leaf: int):
    """Create one pre-registered forest candidate; all other arguments default."""
    if max_depth not in RF_GRID_DEPTHS:
        raise ValueError(f"max_depth not in fixed grid: {max_depth!r}")
    if min_samples_leaf not in RF_GRID_MIN_LEAVES:
        raise ValueError(f"min_samples_leaf not in fixed grid: {min_samples_leaf!r}")
    from sklearn.ensemble import RandomForestRegressor
    return RandomForestRegressor(
        n_estimators=RF_N_ESTIMATORS,
        max_depth=max_depth,
        min_samples_leaf=min_samples_leaf,
        random_state=RF_RANDOM_STATE,
    )


def rf_candidate_id(max_depth: int | None, min_samples_leaf: int) -> str:
    depth = "None" if max_depth is None else str(max_depth)
    return f"rf_d{depth}_l{min_samples_leaf}"


def rf_grid_candidates() -> list[dict[str, Any]]:
    """The fixed 3 x 3 grid, enumerated depth-major then leaf size."""
    out: list[dict[str, Any]] = []
    for depth in RF_GRID_DEPTHS:
        for leaf in RF_GRID_MIN_LEAVES:
            out.append({
                "candidate_id": rf_candidate_id(depth, leaf),
                "max_depth": depth,
                "min_samples_leaf": leaf,
                "n_estimators": RF_N_ESTIMATORS,
                "random_state": RF_RANDOM_STATE,
            })
    if len(out) != 9 or len({x["candidate_id"] for x in out}) != 9:
        raise AssertionError("RF grid must contain nine unique candidates")
    return out


def rf_selection_key(candidate: Mapping[str, Any]) -> tuple[float, float, int, float]:
    """Protocol tie order: MAE asc, RMSE asc, leaf larger, depth shallower.

    Parameters may be present either at top level or as candidate["parameters"]
    (used for the saved per-run payloads).  None is truly infinite depth.
    """
    metrics = candidate.get("metrics", candidate)
    params = candidate.get("parameters", candidate)
    depth = params.get("max_depth")
    depth_key = float("inf") if depth is None else float(depth)
    return (float(metrics["mae"]), float(metrics["rmse"]), -int(params["min_samples_leaf"]), depth_key)


def select_rf_candidate(candidates: Sequence[Mapping[str, Any]]) -> Mapping[str, Any]:
    """Return the preselected minimum after checking the grid has all nine."""
    if len(candidates) != 9:
        raise ValueError("the selection set must contain all nine RF candidates")
    ids = {str(c["candidate_id"]) for c in candidates}
    expected = {x["candidate_id"] for x in rf_grid_candidates()}
    if ids != expected:
        raise ValueError("RF candidate IDs are not the fixed nine-combination grid")
    return min(candidates, key=rf_selection_key)


def error_comparison(baseline: Mapping[str, Any], candidate: Mapping[str, Any]) -> dict[str, Any]:
    """Difference in the direction baseline minus candidate; positive is better."""
    b_mae, b_rmse = float(baseline["mae"]), float(baseline["rmse"])
    c_mae, c_rmse = float(candidate["mae"]), float(candidate["rmse"])
    d_mae = b_mae - c_mae
    d_rmse = b_rmse - c_rmse
    return {
        "baseline_mae": b_mae,
        "candidate_mae": c_mae,
        "delta_mae_baseline_minus_candidate": d_mae,
        "baseline_rmse": b_rmse,
        "candidate_rmse": c_rmse,
        "delta_rmse_baseline_minus_candidate": d_rmse,
        "relative_mae_improvement_pct": None if b_mae == 0 else d_mae / b_mae * 100.0,
        "relative_rmse_improvement_pct": None if b_rmse == 0 else d_rmse / b_rmse * 100.0,
        "note": "Validation-only diagnostic; not a locked-Test estimate and not a formal significance claim.",
    }
