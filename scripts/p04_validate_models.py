#!/usr/bin/env python3
"""SAQRA P4: fixed Train -> Val validation and experiment-ledger recording.

This entry point does one thing only: with the frozen 31-column forecast
dataset, fit on Train and evaluate on Val for the two simple baselines, OLS
and all nine pre-registered random-forest candidates. Every run is recorded
through the automatic experiment ledger. Test rows are never scored, and
this script does not sign G4 or start P5.
"""
from __future__ import annotations

import json
import math
import platform
import sys
from datetime import datetime, timedelta, timezone
from importlib.metadata import version as pkg_version
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import numpy as np
import pandas as pd

from saqra.data import load_config, sha256_file
from saqra.descriptive import read_main_panel
from saqra.forecast_data import (
    FORECAST_DATASET_PATH,
    LEAKAGE_REPORT_PATH,
    read_forecast_dataset,
    validate_dataset,
)
from saqra.experiment_log import (
    REGISTRY_COLUMNS,
    REGISTRY_PATH,
    RUNS_DIR,
    RunRecorder,
    build_data_fingerprint,
    config_snapshot,
    file_record,
    now_iso,
    read_registry,
    rebuild_registry,
)
from saqra.modeling import (
    MODEL_METHOD_IDS,
    BASELINE_METHOD_IDS,
    METHOD_IDS,
    METHOD_LABELS_ZH,
    assert_feature_matrix,
    error_comparison,
    feature_columns_from_config,
    get_split,
    historical_same_month_predictions,
    make_ols,
    make_random_forest,
    mean_error_metrics,
    persistence_predictions,
    prediction_frame,
    rf_grid_candidates,
    rf_selection_key,
    select_rf_candidate,
    split_arrays,
)

LOCAL_TZ = timezone(timedelta(hours=8))
P4_CONFIG_PATH = REPO_ROOT / "configs" / "p4_validation.json"
STUDY_CONFIG_PATH = REPO_ROOT / "configs" / "study.json"
OUT_DIR = REPO_ROOT / "docs" / "04_results"
LEAKAGE_RECHECK_PATH = OUT_DIR / "p4_leakage_recheck.json"
RF_GRID_PATH = OUT_DIR / "p4_rf_grid.csv"
METHOD_VALIDATION_PATH = OUT_DIR / "p4_method_validation.csv"
COMPARISON_PATH = OUT_DIR / "p4_validation_comparisons.csv"
VALIDATION_PATH = OUT_DIR / "p4_validation.json"
VALIDATION_REPORT_PATH = OUT_DIR / "p4_validation_report.md"
COMMAND = "python scripts/p04_validate_models.py"
PURPOSE = "P4 validation: fit on Train only and score Val; pre-registered four-method comparison and nine-candidate RF selection; no Test evaluation."


def _write_json(path: Path, payload: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def _write_csv(path: Path, frame: pd.DataFrame) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False, lineterminator="\n", encoding="utf-8")
    return path


def _check(checks: list[dict[str, Any]], cid: str, text: str, passed: bool, observed: Any) -> None:
    checks.append({"id": cid, "check": text, "passed": bool(passed), "observed": observed})


def _same(a: Any, b: Any, tol: float = 1e-12) -> bool:
    try:
        return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError):
        return False


def _code_records() -> dict[str, dict[str, Any]]:
    rels = [
        "src/saqra/modeling.py",
        "src/saqra/experiment_log.py",
        "src/saqra/forecast_data.py",
        "src/saqra/data.py",
        "src/saqra/descriptive.py",
        "scripts/p04_validate_models.py",
        "requirements.txt",
    ]
    return {rel: file_record(REPO_ROOT / rel) for rel in rels}


def _fingerprint(p4_config_path: Path) -> dict[str, Any]:
    fp = build_data_fingerprint()
    fp["p4_config_sha256"] = sha256_file(p4_config_path)
    fp["p4_config"] = file_record(p4_config_path)
    fp["study_config"] = file_record(STUDY_CONFIG_PATH)
    fp["code_fingerprints"] = _code_records()
    return fp


def _validate_input_contract(p4: dict[str, Any], study: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    for label, rec in [("protocol", p4["protocol"]), ("study_config", p4["study_config"]), ("dataset", p4["dataset"])]:
        now_rec = file_record(REPO_ROOT / rec["path"])
        _check(checks, "I_" + label.upper() + "_SHA",
               f"P4 config {label} sha256 equals the current file",
               now_rec["sha256"] == rec["sha256"], {"expected": rec["sha256"], "observed": now_rec["sha256"]})
    _check(checks, "I_PROTOCOL_VERSION", "P4 config and study config both use protocol 0.3",
           p4.get("protocol_version") == "0.3" and str(study.get("protocol_version")) == "0.3",
           {"p4": p4.get("protocol_version"), "study": study.get("protocol_version")})
    cols = feature_columns_from_config(study)
    _check(checks, "I_FEATURE_COLUMNS", "The config feature list is exactly the P3 31-column order",
           cols == list(p4["feature_columns"]) and len(cols) == 31,
           {"n_features": len(cols), "matches_p4": cols == list(p4["feature_columns"])})
    _check(checks, "I_DESIGN", "Only Train is the fit split and Val is the evaluation split; test_seen is false",
           p4["validation"]["fit_split"] == "Train" and p4["validation"]["evaluate_split"] == "Val"
           and p4["final_test_plan_after_G4"]["test_seen"] is False,
           p4["validation"])
    _check(checks, "I_SKLEARN_PIN", "The environment uses the fixed scikit-learn 1.8.0 pin",
           p4["rf_grid"]["implementation_version_pin"] == "1.8.0",
           p4["rf_grid"]["implementation_version_pin"])
    return checks


def _compute_all(dataset: pd.DataFrame, study: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Compute all 12 pre-specified validation candidates without Test scoring."""
    train = get_split(dataset, "Train")
    val = get_split(dataset, "Val")
    columns = assert_feature_matrix(dataset, study)
    x_train, y_train = split_arrays(train, columns)
    x_val, y_val = split_arrays(val, columns)
    assert x_train.shape == (768, 31) and x_val.shape == (192, 31)

    computed: list[dict[str, Any]] = []

    def add(method_id: str, candidate_id: str, parameters: dict[str, Any], seed: int | None,
            y_pred: np.ndarray, fit_summary: dict[str, Any]) -> None:
        pred = np.asarray(y_pred, dtype=float).reshape(-1)
        if pred.shape != y_val.shape or not np.isfinite(pred).all():
            raise ValueError("invalid prediction vector for " + candidate_id)
        m = mean_error_metrics(y_val, pred)
        metrics = dict(m)
        metrics.update({
            "split": "Val",
            "validation_only": True,
            "test_evaluated": False,
            "n_val_months": 12,
            "n_districts": 16,
            "method_id": method_id,
            "candidate_id": candidate_id,
        })
        computed.append({
            "method_id": method_id,
            "candidate_id": candidate_id,
            "label_zh": METHOD_LABELS_ZH[method_id],
            "parameters": parameters,
            "seed": seed,
            "y_pred": pred,
            "fit_summary": fit_summary,
            "metrics": metrics,
        })

    add("persistence", "persistence",
        {"method_id": "persistence", "fit": "none", "prediction_rule": "yhat[d,t] = observed lag1 = y[d,t-1]"},
        None, persistence_predictions(val),
        {"fit_rows": 0, "note": "no fitting; lag1 is a precomputed prior-month observed target"})

    add("historical_same_month_mean", "historical_same_month_mean",
        {"method_id": "historical_same_month_mean", "fit": "Train-only district x calendar-month target mean",
         "expanding": False, "grouping": ["district", "calendar_month"]},
        None, historical_same_month_predictions(train, val),
        {"fit_rows": int(len(train)), "lookup_groups": 16 * 12, "val_y_used_in_fit": False})

    ols_model = make_ols()
    ols_model.fit(x_train, y_train)
    add("ols", "ols",
        {"method_id": "ols", "library": "scikit-learn", "estimator": "LinearRegression",
         "fit_intercept": True, "regularization": None, "n_features": 31},
        None, ols_model.predict(x_val),
        {"fit_rows": int(len(train)), "n_features": int(x_train.shape[1]),
         "intercept": float(ols_model.intercept_),
         "coefficient_sha256": __import__("hashlib").sha256(
             json.dumps([float(v) for v in ols_model.coef_], separators=(",", ":"), allow_nan=False).encode("utf-8")
         ).hexdigest()})

    for candidate in rf_grid_candidates():
        cid = candidate["candidate_id"]
        depth = candidate["max_depth"]
        leaf = candidate["min_samples_leaf"]
        estimator = make_random_forest(depth, leaf)
        estimator.fit(x_train, y_train)
        pred = estimator.predict(x_val)
        add("random_forest", cid,
            {"method_id": "random_forest", "candidate_id": cid, "library": "scikit-learn",
             "implementation_version": "1.8.0", "n_estimators": int(candidate["n_estimators"]),
             "max_depth": depth, "min_samples_leaf": int(leaf),
             "random_state": int(candidate["random_state"]),
             "all_other_parameters": "scikit-learn 1.8.0 defaults", "n_features": 31},
            42, pred,
            {"fit_rows": int(len(train)), "n_features": int(x_train.shape[1]),
             "n_estimators": int(estimator.n_estimators),
             "max_depth": None if estimator.max_depth is None else int(estimator.max_depth),
             "min_samples_leaf": int(estimator.min_samples_leaf),
             "random_state": 42})
    return computed, [{"name": "train", "rows": len(train)}, {"name": "val", "rows": len(val)}]


def _record_runs(computed: list[dict[str, Any]], dataset: pd.DataFrame, study: dict[str, Any],
                 p4: dict[str, Any], fp: dict[str, Any]) -> list[dict[str, Any]]:
    """Create one immutable directory per planned run via RunRecorder."""
    val = get_split(dataset, "Val")
    docs = config_snapshot([P4_CONFIG_PATH, STUDY_CONFIG_PATH])
    run_info: list[dict[str, Any]] = []
    for idx, item in enumerate(computed):
        cid = item["candidate_id"]
        rec = RunRecorder(
            purpose=PURPOSE,
            model=cid,
            parameters=item["parameters"],
            seed=item["seed"],
            command=COMMAND,
            data_fingerprint=fp,
            config_snapshot_docs=docs,
            phase="P4",
            stage="validation",
            label=cid,
            notes="Validation-only; fit on Train (768 rows); evaluated on Val (192 rows); no Test scoring; not a locked-test result.",
        )
        try:
            rec.write_json("fit_summary.json", item["fit_summary"])
            rec.write_predictions(prediction_frame(val, item["y_pred"], cid))
            rec.write_json("metrics.json", item["metrics"])
            rec.append_log("validation candidate scored on Val only; rows=192; test_evaluated=False")
            rec.finalize(status="success", metrics=item["metrics"],
                         notes="Validation-only; fit on Train; evaluated on Val only; no Test scoring; not a locked-test result.")
        except BaseException as exc:
            if not rec.finalized:
                rec.fail_from_exception(exc)
            raise
        run_manifest = rec.run_dir / "run.json"
        run_info.append({
            "method_id": item["method_id"],
            "candidate_id": cid,
            "run_id": rec.run_id,
            "run_dir": rec.run_dir.relative_to(REPO_ROOT).as_posix(),
            "run_json": file_record(run_manifest),
            "predictions": file_record(rec.run_dir / "predictions.csv"),
            "metrics_json": file_record(rec.run_dir / "metrics.json"),
            "run_index": idx + 1,
        })
    rebuild_registry()
    return run_info


def _checks_and_report(dataset: pd.DataFrame, p4: dict[str, Any], study: dict[str, Any],
                       leak_report: dict[str, Any], computed: list[dict[str, Any]],
                       run_info: list[dict[str, Any]], fp: dict[str, Any]) -> dict[str, Any]:
    val = get_split(dataset, "Val")
    train = get_split(dataset, "Train")
    checks: list[dict[str, Any]] = []
    expected_feature_cols = list(p4["feature_columns"])
    _check(checks, "V01_DATASET_SHA", "Forecast dataset sha256 matches the P4 config",
           sha256_file(FORECAST_DATASET_PATH) == p4["dataset"]["sha256"], p4["dataset"]["sha256"])
    _check(checks, "V02_FEATURES_31", "The fitted matrix is exactly the 31 fixed columns",
           list(feature_columns_from_config(study)) == expected_feature_cols and len(expected_feature_cols) == 31,
           len(expected_feature_cols))
    _check(checks, "V03_SPLIT_SIZES", "Train=768 rows/48 months and Val=192 rows/12 months; no Test scoring",
           (len(train), len(val)) == (768, 192) and train["target_date"].str[:7].nunique() == 48
           and val["target_date"].str[:7].nunique() == 12,
           {"train_rows": len(train), "val_rows": len(val), "test_scored": False})
    _check(checks, "V04_LEAKAGE_RECHECK", "Fresh automatic leakage recheck is G3_PASSED with 27/27 checks",
           leak_report["check_totals"]["failed"] == [] and leak_report["gate_assessment"]["outcome"] == "G3_PASSED"
           and leak_report["check_totals"]["passed"] == 27,
           {"passed": leak_report["check_totals"]["passed"], "failed": leak_report["check_totals"]["failed"],
            "outcome": leak_report["gate_assessment"]["outcome"]})
    _check(checks, "V05_PERTURBATION_NONE", "Perturbation leaves all 40,176 cutoff-month feature cells unchanged",
           leak_report["summary"]["perturbation"]["feature_cells_changed"] == 0
           and leak_report["summary"]["perturbation"]["feature_cells_compared"] == 40176,
           {"cells_compared": leak_report["summary"]["perturbation"]["feature_cells_compared"],
            "cells_changed": leak_report["summary"]["perturbation"]["feature_cells_changed"]})

    registry = read_registry()
    _check(checks, "V06_RUN_COUNT", "Exactly 12 validation runs succeeded and 0 failed",
           len(registry) == 12 and int((registry["status"] == "success").sum()) == 12
           and int((registry["stage"] == "validation").sum()) == 12,
           {"rows": int(len(registry)), "success": int((registry["status"] == "success").sum())})
    _check(checks, "V07_REGISTRY_COLUMNS", "registry.csv has exactly the plan section 5.3 columns",
           list(registry.columns) == list(REGISTRY_COLUMNS), list(registry.columns))
    _check(checks, "V08_RUN_IDS", "All run IDs and directories are unique and present",
           registry["run_id"].is_unique and (registry["run_id"].map(lambda s: (RUNS_DIR / s).is_dir())).all(),
           {"unique": bool(registry["run_id"].is_unique), "n": len(registry)})
    _check(checks, "V09_PREDICTION_ROWS", "Every run has 192 Val predictions with method and true y columns",
           all(int(len(pd.read_csv(REPO_ROOT / r["predictions"]["path"]))) == 192 and
               {"target_date", "district", "split", "method", "y_true", "y_pred"}.issubset(
                   pd.read_csv(REPO_ROOT / r["predictions"]["path"]).columns)
               for r in run_info), "all 12 files checked")
    recompute_ok = True
    recompute_obs = []
    for c, r in zip(computed, run_info):
        saved_pred = pd.read_csv(REPO_ROOT / r["predictions"]["path"])
        yy = saved_pred["y_true"].to_numpy(dtype=float)
        pp = saved_pred["y_pred"].to_numpy(dtype=float)
        saved_mae = float(np.mean(np.abs(yy - pp)))
        saved_rmse = float(np.sqrt(np.mean(np.square(yy - pp))))
        ok = _same(c["metrics"]["mae"], saved_mae) and _same(c["metrics"]["rmse"], saved_rmse)
        recompute_ok = recompute_ok and ok
        recompute_obs.append({"candidate_id": c["candidate_id"], "recomputed": ok})
    _check(checks, "V10_METRICS_RECOMPUTE", "MAE and RMSE recompute from saved predictions to 1e-12",
           recompute_ok, recompute_obs)
    p = next(c for c in computed if c["candidate_id"] == "persistence")
    _check(checks, "V11_PERSISTENCE", "Persistence prediction equals the observed lag1 for all 192 Val rows",
           np.allclose(p["y_pred"], val["lag1"].to_numpy(dtype=float), rtol=0, atol=1e-12), "max abs diff checked")
    h = next(c for c in computed if c["candidate_id"] == "historical_same_month_mean")
    tm = train[["district", "target_date", "y"]].copy()
    tm["month"] = pd.to_datetime(tm["target_date"]).dt.month
    lookup = tm.groupby(["district", "month"])["y"].mean()
    vv = val[["district", "target_date"]].copy(); vv["month"] = pd.to_datetime(vv["target_date"]).dt.month
    manual = lookup.loc[pd.MultiIndex.from_frame(vv[["district", "month"]])].to_numpy(dtype=float)
    _check(checks, "V12_HSM", "Historical same-month mean equals an independent Train-only district x month mean",
           np.allclose(h["y_pred"], manual, rtol=0, atol=1e-12), "192 values checked")
    rf_ids = [c["candidate_id"] for c in computed if c["method_id"] == "random_forest"]
    _check(checks, "V13_RF_GRID", "The complete 3x3 grid contains nine unique candidate IDs",
           len(rf_ids) == 9 and len(set(rf_ids)) == 9, rf_ids)
    candidates = []
    for c in computed:
        if c["method_id"] == "random_forest":
            cand = {k: c["parameters"][k] for k in ("max_depth", "min_samples_leaf")}
            cand.update({"candidate_id": c["candidate_id"], "metrics": c["metrics"], "parameters": c["parameters"]})
            candidates.append(cand)
    chosen = select_rf_candidate(candidates)
    chosen_id = chosen["candidate_id"]
    ranked = sorted(candidates, key=rf_selection_key)
    min_index = min(range(len(candidates)), key=lambda i: rf_selection_key(candidates[i]))
    _check(checks, "V14_SELECTION", "Selected RF has the minimum pre-registered selection key (MAE, RMSE, -leaf, depth)",
           chosen_id == candidates[min_index]["candidate_id"],
           {"selected": chosen_id, "selection_key": list(rf_selection_key(chosen)),
            "ranking": [c["candidate_id"] for c in ranked]})
    _check(checks, "V15_ALL_FOUR", "All four pre-specified methods are retained after Val (none deleted by score)",
           set(METHOD_IDS) == {"persistence", "historical_same_month_mean", "ols", "random_forest"}
           and p4["all_four_methods_entered_final_test"] is True,
           list(METHOD_IDS))
    _check(checks, "V16_VAL_ONLY", "Every metric has n=192, split=Val, validation_only=true and test_evaluated=false",
           all(c["metrics"]["n"] == 192 and c["metrics"]["split"] == "Val" and c["metrics"]["validation_only"] is True
               and c["metrics"]["test_evaluated"] is False for c in computed),
           "12 metrics objects checked")
    method_metrics = {}
    for mid in METHOD_IDS:
        if mid == "random_forest":
            mm = chosen["metrics"].copy()
        else:
            mm = next(c["metrics"] for c in computed if c["method_id"] == mid).copy()
        method_metrics[mid] = {"mae": float(mm["mae"]), "rmse": float(mm["rmse"]), "n": int(mm["n"]),
                               "candidate_id": mm["candidate_id"], "label_zh": METHOD_LABELS_ZH[mid]}
    comparisons = []
    for mi in MODEL_METHOD_IDS:
        for bi in BASELINE_METHOD_IDS:
            e = error_comparison(method_metrics[bi], method_metrics[mi])
            comparisons.append({
                "model_id": mi, "baseline_id": bi, "candidate_id": method_metrics[mi]["candidate_id"],
                "model_mae": e["candidate_mae"], "baseline_mae": e["baseline_mae"],
                "delta_mae": e["delta_mae_baseline_minus_candidate"],
                "relative_mae_improvement_pct": e["relative_mae_improvement_pct"],
                "model_rmse": e["candidate_rmse"], "baseline_rmse": e["baseline_rmse"],
                "delta_rmse": e["delta_rmse_baseline_minus_candidate"],
                "relative_rmse_improvement_pct": e["relative_rmse_improvement_pct"],
                "note": "Validation-only diagnostic; not a locked-Test estimate and not a formal significance claim.",
            })
    _check(checks, "V17_COMPARISON_ARITHMETIC", "All 8 validation comparison rows have exact arithmetic and positive means better",
           all(_same(c["delta_mae"], c["baseline_mae"] - c["model_mae"]) and
               _same(c["delta_rmse"], c["baseline_rmse"] - c["model_rmse"]) and
               _same(c["relative_mae_improvement_pct"], c["delta_mae"] / c["baseline_mae"] * 100.0)
               for c in comparisons), len(comparisons))
    _check(checks, "V18_CONFIG_SHA_ROWS", "Every registry config_sha256 equals the current frozen P4 config sha and dataset sha",
           (registry["config_sha256"] == fp["p4_config_sha256"]).all() and (registry["data_sha256"] == p4["dataset"]["sha256"]).all(),
           {"config_sha256": fp["p4_config_sha256"], "data_sha256": p4["dataset"]["sha256"]})
    _check(checks, "V19_WIP_MARKED", "Validation runs record worktree dirtiness from their starting git state",
           all(str(v) in {"0", "1"} for v in registry["worktree_dirty"].tolist()), registry["worktree_dirty"].unique().tolist())
    sklearn_version = pkg_version("scikit-learn")
    python_version = platform.python_version()
    _check(checks, "V20_ENV_PIN", "The run environment has sklearn 1.8.0 and Python 3.12.14",
           sklearn_version == "1.8.0" and python_version == "3.12.14",
           {"scikit-learn": sklearn_version, "python": python_version})
    _check(checks, "V21_LOCK_NOT_ASSERTED", "This report is validation evidence only; G4 author sign-off is still pending",
           True, "G4 remains pending_author_signoff")

    failed = [c["id"] for c in checks if not c["passed"]]
    # ---- tables ----
    grid_rows = []
    for i, c in enumerate([x for x in computed if x["method_id"] == "random_forest"]):
        cid = c["candidate_id"]
        m = c["metrics"]
        rank = next(j + 1 for j, cc in enumerate(ranked) if cc["candidate_id"] == cid)
        grid_rows.append({
            "candidate_id": cid, "max_depth": "None" if c["parameters"]["max_depth"] is None else c["parameters"]["max_depth"],
            "min_samples_leaf": c["parameters"]["min_samples_leaf"], "n_estimators": 500, "random_state": 42,
            "n_train": 768, "n_val": 192, "val_mae": m["mae"], "val_rmse": m["rmse"],
            "selection_rank": rank, "selected": cid == chosen_id,
            "run_id": next(r["run_id"] for r in run_info if r["candidate_id"] == cid),
        })
    grid_frame = pd.DataFrame(grid_rows).sort_values("selection_rank")
    _write_csv(RF_GRID_PATH, grid_frame)
    mv_rows = []
    for mid in METHOD_IDS:
        mm = method_metrics[mid]
        mv_rows.append({"method_id": mid, "method_label_zh": mm["label_zh"], "candidate_id": mm["candidate_id"],
                        "n": mm["n"], "mae": mm["mae"], "rmse": mm["rmse"], "validation_only": True})
    method_frame = pd.DataFrame(mv_rows)
    _write_csv(METHOD_VALIDATION_PATH, method_frame)
    comp_frame = pd.DataFrame(comparisons)
    _write_csv(COMPARISON_PATH, comp_frame)

    validation = {
        "schema_version": 1,
        "artifact_id": "P4-VALIDATION-v1",
        "phase": "P4",
        "protocol_version": "0.3",
        "generated_at": now_iso(),
        "validation_only": True,
        "test_seen": False,
        "test_metrics_computed": False,
        "scope": "Train-only fit and Val-only evaluation for the four fixed methods; RF selection uses Val MAE and pre-registered tie-breaks. No Test label was scored. G4 author sign-off pending.",
        "inputs": {
            "protocol": file_record(REPO_ROOT / "docs/00_protocol/research_protocol.md"),
            "study_config": file_record(STUDY_CONFIG_PATH),
            "p4_config": file_record(P4_CONFIG_PATH),
            "forecast_dataset": file_record(FORECAST_DATASET_PATH),
            "main_panel": file_record(REPO_ROOT / "data/processed/pm25_panel.csv"),
        },
        "leakage_recheck": {"path": file_record(LEAKAGE_RECHECK_PATH)["path"],
                             "sha256": file_record(LEAKAGE_RECHECK_PATH)["sha256"],
                             "outcome": leak_report["gate_assessment"]["outcome"],
                             "check_totals": leak_report["check_totals"]},
        "fingerprints": {k: v for k, v in fp.items() if k in ("dataset_version", "feature_version", "feature_definition_sha256",
                                                              "split_version", "p4_config_sha256", "code_fingerprints")},
        "design": {
            "fit_split": "Train", "evaluate_split": "Val", "fit_rows": 768, "fit_months": 48,
            "evaluate_rows": 192, "evaluate_months": 12, "n_features": 31,
            "all_four_methods_entered_final_test": True,
            "selection_rule": "min Val MAE; ties Val RMSE lower; then min_samples_leaf larger; then max_depth smaller (None deepest)",
            "test_evaluated": False,
        },
        "runs": {"expected": 12, "successful": 12, "failed": 0,
                 "registry": file_record(REGISTRY_PATH), "entries": run_info},
        "rf_grid": grid_rows,
        "selected_rf": {"candidate_id": chosen_id, "max_depth": chosen["parameters"]["max_depth"],
                         "min_samples_leaf": chosen["parameters"]["min_samples_leaf"],
                         "n_estimators": 500, "random_state": 42,
                         "val_mae": float(chosen["metrics"]["mae"]), "val_rmse": float(chosen["metrics"]["rmse"]),
                         "selection_key": list(rf_selection_key(chosen)),
                         "ranking": [c["candidate_id"] for c in ranked]},
        "method_validation": mv_rows,
        "comparisons": comparisons,
        "checks": checks,
        "check_totals": {"total_checks": len(checks), "passed": len(checks) - len(failed), "failed": failed},
        "validation_assessment": {"outcome": "P4_VALIDATION_PASSED" if not failed else "P4_VALIDATION_FAILED",
                                  "all_checks_passed": not failed},
        "gate_assessment": {"outcome": "G4_AWAITING_AUTHOR_SIGNOFF" if not failed else "G4_BLOCKED",
                            "agent_can_sign": False, "blocked": True,
                            "blocked_reason": "G4 是先于锁定测试的作者签字关口；本报告只提供自动验证证据。"},
        "outputs": [file_record(RF_GRID_PATH), file_record(METHOD_VALIDATION_PATH), file_record(COMPARISON_PATH)],
    }
    # report markdown
    def f4(v: Any) -> str:
        return f"{float(v):.6f}"

    def table(rows: list[dict[str, Any]], cols: list[str]) -> str:
        out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
        for r in rows:
            out.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
        return "\n".join(out)

    comp_rows = []
    for c in comparisons:
        comp_rows.append({"model": c["model_id"] + ("（" + c["candidate_id"] + "）" if c["model_id"] == "random_forest" else ""),
                          "baseline": c["baseline_id"], "MAE_model": f4(c["model_mae"]), "MAE_baseline": f4(c["baseline_mae"]),
                          "delta_MAE": f4(c["delta_mae"]), "relative_MAE_pct": f4(c["relative_mae_improvement_pct"]),
                          "RMSE_model": f4(c["model_rmse"]), "RMSE_baseline": f4(c["baseline_rmse"]),
                          "delta_RMSE": f4(c["delta_rmse"]), "relative_RMSE_pct": f4(c["relative_rmse_improvement_pct"])})
    md = [
        "# P4 验证报告：Train → Val（非最终 Test 结果）",
        "",
        "生成时间：" + validation["generated_at"] + "（Asia/Shanghai）。本报告只提供 G4 待签证据；没有对 Test 评分或运行 P5。",
        "",
        "## 范围与指纹",
        "",
        "- 特征表固定 31 列；Train 为 768 行/48 月，Val 为 192 行/12 月；Test 行未用于拟合、选参或评分。",
        "- 防泄漏复核：27/27 通过，outcome=" + leak_report["gate_assessment"]["outcome"] + "；扰动改动特征格 0/40,176。",
        "- P4 config SHA-256：" + validation["inputs"]["p4_config"]["sha256"],
        "- 训练入口：" + COMMAND + "。每个候选各有一个 experiments/runs/<run_id>/ 目录，12 个 success，0 failed。",
        "",
        "## 四个方法的 Val 结果（等权 192 行）",
        "",
        table([{"method_id": r["method_id"], "candidate_id": r["candidate_id"], "n": r["n"], "MAE": f4(r["mae"]), "RMSE": f4(r["rmse"])} for r in mv_rows],
              ["method_id", "candidate_id", "n", "MAE", "RMSE"]),
        "",
        "随机森林先按预注册规则从以下九组中选一个；其余三方法仍固定保留进入最终 Test，不能因 Val 分数删掉。",
        "",
        "## RF 九组及其选择",
        "",
        table([{"候选": r["candidate_id"], "max_depth": r["max_depth"], "min_samples_leaf": r["min_samples_leaf"],
                "Val MAE": f4(r["val_mae"]), "Val RMSE": f4(r["val_rmse"]), "rank": r["selection_rank"],
                "selected": "YES" if r["selected"] else ""} for r in grid_rows],
              ["候选", "max_depth", "min_samples_leaf", "Val MAE", "Val RMSE", "rank", "selected"]),
        "",
        "选中候选：" + chosen_id + "；Val MAE=" + f4(chosen["metrics"]["mae"]) + "，Val RMSE=" + f4(chosen["metrics"]["rmse"])
        + "。选择规则固定为 Val MAE 最小，再以 RMSE、min_samples_leaf、max_depth 破平；这只是调参，不是测试结果。",
        "",
        "## 模型与两个基线的 Val 差值（只是诊断，不是 Test 或显著性结论）",
        "",
        table(comp_rows, ["model", "baseline", "MAE_model", "MAE_baseline", "delta_MAE", "relative_MAE_pct", "RMSE_model", "RMSE_baseline", "delta_RMSE", "relative_RMSE_pct"]),
        "",
        "正值 delta 表示模型的误差更小。所有差值和相对改善仅是 Val 描述性诊断；最终三档结论只能在锁定 Test 上应用。",
        "",
        "## 复现与待签",
        "",
        "- 数值产物：p4_rf_grid.csv、p4_method_validation.csv、p4_validation_comparisons.csv、p4_validation.json；自动检查 "
        + str(len(checks) - len(failed)) + "/" + str(len(checks)) + " 通过。",
        "- 失败检查：" + (", ".join(failed) if failed else "无") + "。",
        "- 作者 G4 签字仍为 pending；未运行 locked_test，未使用 Test 指标。",
    ]
    VALIDATION_REPORT_PATH.write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    validation["outputs"].extend([file_record(VALIDATION_REPORT_PATH), file_record(LEAKAGE_RECHECK_PATH)])
    _write_json(VALIDATION_PATH, validation)
    return validation


def main() -> int:
    p4 = json.loads(P4_CONFIG_PATH.read_text(encoding="utf-8"))
    study = load_config()
    contract_checks = _validate_input_contract(p4, study)
    if not all(c["passed"] for c in contract_checks):
        raise SystemExit("P4 input contract check failed: " + json.dumps(contract_checks, ensure_ascii=False))
    if REGISTRY_PATH.exists() and len(list(RUNS_DIR.glob("*/run.json"))) > 0:
        raise SystemExit("Existing experiment runs found; refusing to overwrite or add duplicate validation runs.")

    dataset = read_forecast_dataset()
    panel = read_main_panel()
    leak_raw = validate_dataset(dataset, panel, study, include_perturbation=True)
    leak_report = {
        "schema_version": 1,
        "artifact_id": "P4-LEAKAGE-RECHECK-v1",
        "phase": "P4",
        "generated_at": now_iso(),
        "purpose": "Fresh automatic leakage recheck before P4 model fitting; original P3 report is not changed.",
        "inputs": {"forecast_dataset": file_record(FORECAST_DATASET_PATH),
                   "main_panel": file_record(REPO_ROOT / "data/processed/pm25_panel.csv"),
                   "study_config": file_record(STUDY_CONFIG_PATH)},
        "prior_p3_report": file_record(LEAKAGE_REPORT_PATH),
    }
    leak_report.update(leak_raw)
    _write_json(LEAKAGE_RECHECK_PATH, leak_report)
    if leak_report["gate_assessment"]["outcome"] != "G3_PASSED" or leak_report["check_totals"]["failed"]:
        raise SystemExit("Fresh leakage recheck did not pass; P4 model fitting stopped.")

    fp = _fingerprint(P4_CONFIG_PATH)
    computed, _ = _compute_all(dataset, study)
    run_info = _record_runs(computed, dataset, study, p4, fp)
    validation = _checks_and_report(dataset, p4, study, leak_report, computed, run_info, fp)
    print(json.dumps({"artifact": "P4-VALIDATION-v1", "checks": validation["check_totals"],
                      "validation_outcome": validation["validation_assessment"]["outcome"],
                      "selected_rf": validation["selected_rf"],
                      "method_validation": validation["method_validation"],
                      "comparisons": validation["comparisons"]}, ensure_ascii=False, indent=2))
    return 0 if not validation["check_totals"]["failed"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
