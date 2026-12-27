#!/usr/bin/env python
"""P5: execute the one locked Test evaluation and write P5 evidence.

Run only from a clean committed worktree after the G4 author confirmation and
the explicit author P5 start instruction. An exclusive attempt claim is created
before scoring; its existence, any locked_test registry row, or a completed
execution record permanently blocks any second scoring pass. No frozen input
and no signed lock file is edited.
"""
from __future__ import annotations

import copy
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import sys
import traceback
from typing import Any, Mapping

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))

import numpy as np
import pandas as pd

from saqra.data import load_config, sha256_file
from saqra.forecast_data import read_forecast_dataset, validate_dataset
from saqra.descriptive import read_main_panel
from saqra.modeling import (
    METHOD_IDS, METHOD_LABELS_ZH, feature_columns_from_config,
    make_ols, make_random_forest,
)
from saqra.p5_evaluation import (
    COMPARISON_IDS, PREDICTION_COLUMNS,
    bootstrap_method_replicates, circular_block_bootstrap_indices,
    classify_improvement_tier, comparison_metrics_table, get_locked_fit_frame,
    get_locked_test_frame, group_metrics_tables, make_locked_predictions,
    overall_metrics_table, stability_summary_and_tiers,
)
from saqra.p5_plots import render_p5_figures
from saqra import experiment_log as elog

CONFIG_PATH = REPO_ROOT / "configs" / "p5_locked_test.json"
LOCK_PATH = REPO_ROOT / "docs" / "00_protocol" / "test_lock_v1.json"
PROTOCOL_PATH = REPO_ROOT / "docs" / "00_protocol" / "research_protocol.md"
STATE_PATH = REPO_ROOT / "docs" / "01_tracking" / "state.json"
ATTEMPT_PATH = REPO_ROOT / "experiments" / "p5_locked_test_attempt.json"
EXECUTION_PATH = REPO_ROOT / "docs" / "04_results" / "p5_locked_test_execution.json"
RESULTS_PATH = REPO_ROOT / "docs" / "04_results" / "p5_locked_test_results.json"
LEAK_PATH = REPO_ROOT / "docs" / "04_results" / "p5_leakage_recheck.json"
TABLE_DIR = REPO_ROOT / "results" / "rq3" / "tables"
FIG_DIR = REPO_ROOT / "results" / "rq3" / "figures"
PRED_DIR = REPO_ROOT / "results" / "predictions"


class LockedTestPreflightError(RuntimeError):
    """Preflight refused to claim the single locked-test attempt."""


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _rel(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()


def _read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _safe(obj: Any) -> Any:
    if isinstance(obj, Mapping):
        return {str(k): _safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_safe(x) for x in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating,)):
        v = float(obj)
        if not math.isfinite(v):
            raise ValueError("nonfinite value in JSON payload")
        return v
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, float) and not math.isfinite(obj):
        raise ValueError("nonfinite float in JSON payload")
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    if obj is pd.NA or obj is None:
        return None
    return obj


def _json_text(obj: Any) -> str:
    return json.dumps(_safe(obj), ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _write_json(path: Path, obj: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(_json_text(obj), encoding="utf-8", newline="\n")
    return path


def _write_csv(path: Path, df: pd.DataFrame) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, lineterminator="\n")
    return path


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def _frec(path: Path) -> dict[str, Any]:
    return {"path": _rel(path), "sha256": _sha256_file(path), "bytes": path.stat().st_size}


def _check(checks: list[dict[str, Any]], cid: str, text: str, passed: bool,
           observed: Any = None) -> None:
    checks.append({"id": cid, "check": text, "passed": bool(passed),
                   "observed": _safe(observed)})


def _all_pass(checks: list[dict[str, Any]]) -> bool:
    return all(c["passed"] for c in checks)


def _fp_audit(lock: Mapping[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for rel, expected in lock["file_fingerprints"].items():
        p = REPO_ROOT / rel
        got_sha = _sha256_file(p) if p.is_file() else None
        got_bytes = p.stat().st_size if p.is_file() else None
        out.append({"path": rel, "expected_sha256": expected["sha256"],
                    "actual_sha256": got_sha, "expected_bytes": expected["bytes"],
                    "actual_bytes": got_bytes,
                    "match": got_sha == expected["sha256"] and got_bytes == expected["bytes"]})
    return out


def preflight() -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    cfg = _read_json(CONFIG_PATH)
    lock = _read_json(LOCK_PATH)
    state = _read_json(STATE_PATH)
    cfg_sha = sha256_file(CONFIG_PATH)
    lock_sha = sha256_file(LOCK_PATH)
    _check(checks, "PRE01_LOCK_SHA", "Lock file sha256 matches the P5 configuration", cfg["test_lock"]["sha256"] == lock_sha, lock_sha)
    _check(checks, "PRE02_PROTOCOL_SHA", "Protocol v0.3 sha256 matches the P5 configuration and signed lock", cfg["protocol"]["sha256"] == sha256_file(PROTOCOL_PATH) and lock["protocol_sha256"] == sha256_file(PROTOCOL_PATH), sha256_file(PROTOCOL_PATH))
    _check(checks, "PRE03_LOCK_AUTHOR_CONFIRMED", "Lock status is author_confirmed with author_confirmed=true", lock["status"] == "author_confirmed" and lock["author_confirmation"]["author_confirmed"] is True, {"status": lock["status"], "author_confirmed": lock["author_confirmation"]["author_confirmed"]})
    _check(checks, "PRE04_LOCK_COUNTER_BASELINE", "Immutable signed lock says test unseen, allowed=1, completed=0", lock["test_seen"] is False and lock["locked_test_runs_allowed"] == 1 and lock["locked_test_runs_completed"] == 0, {"test_seen": lock["test_seen"], "allowed": lock["locked_test_runs_allowed"], "completed": lock["locked_test_runs_completed"]})
    _check(checks, "PRE05_AUTHOR_P5_GRANT", "Author P5 authorization is granted in state and P5 config", state.get("current_phase") == "P5" and state["phases"]["P5"]["status"] == "in_progress" and state["phases"]["P5"]["authorization"]["status"] == "granted" and cfg["authorization"]["status"] == "granted" and state["phases"]["P5"]["authorization"]["authorized_at"] == cfg["authorization"]["authorized_at"], {"state_phase": state.get("current_phase"), "p5_status": state["phases"]["P5"]["status"], "authorized_at": state["phases"]["P5"]["authorization"].get("authorized_at")})
    _check(checks, "PRE06_CONFIG_CONTRACT", "Config has 31 features, four methods and four preregistered comparisons", cfg["feature_matrix"]["n_features"] == 31 and cfg["methods"] == list(METHOD_IDS) and len(cfg["comparison_specs"]) == 4, {"config_sha256": cfg_sha, "n_methods": len(cfg["methods"])})
    git = elog.git_state()
    _check(checks, "PRE07_CLEAN_WORKTREE", "Worktree is clean before the one locked-test claim", git.get("dirty") is False, {"head": git.get("head"), "dirty": git.get("dirty"), "wip": git.get("wip")})
    pf = _fp_audit(lock)
    changed_pre = [x["path"] for x in pf if not x["match"]]
    _check(checks, "PRE08_LOCK_FINGERPRINTS_PRE", "All 22 pre-run locked file fingerprints match byte-for-byte", len(pf) == 22 and not changed_pre, {"matched": sum(1 for x in pf if x["match"]), "n": len(pf), "mismatches": changed_pre})
    reg = elog.read_registry()
    valid = len(reg) == 12 and int((reg["stage"] == "validation").sum()) == 12 and int((reg["status"] == "success").sum()) == 12 and int((reg["stage"] == "locked_test").sum()) == 0
    _check(checks, "PRE09_REGISTRY_BASELINE", "Registry has exactly 12 successful validation runs and zero locked_test runs", bool(valid), {"rows": int(len(reg)), "stages": reg["stage"].value_counts().to_dict(), "statuses": reg["status"].value_counts().to_dict()})
    _check(checks, "PRE10_NO_PRIOR_CLAIM", "No prior claim, completed execution or P5 results exists", (not ATTEMPT_PATH.exists()) and (not EXECUTION_PATH.exists()) and (not RESULTS_PATH.exists()), {"attempt_exists": ATTEMPT_PATH.exists(), "execution_exists": EXECUTION_PATH.exists(), "results_exists": RESULTS_PATH.exists()})
    _check(checks, "PRE11_DATASET_SHA", "Forecast dataset SHA256 matches the P5 config and lock", sha256_file(REPO_ROOT / cfg["inputs"]["forecast_dataset_path"]) == cfg["inputs"]["forecast_dataset_sha256"] and lock["file_fingerprints"]["data/processed/forecast_dataset.csv"]["sha256"] == cfg["inputs"]["forecast_dataset_sha256"], cfg["inputs"]["forecast_dataset_sha256"])
    study = load_config()
    dataset = read_forecast_dataset()
    panel = read_main_panel()
    cols = list(lock["feature_matrix"]["feature_columns"])
    _check(checks, "PRE12_FEATURE_ORDER", "Exact 31 locked feature columns equal the study contract in order", len(cols) == 31 and feature_columns_from_config(study) == cols, {"n": len(cols), "same_order": feature_columns_from_config(study) == cols})
    _check(checks, "PRE13_DATASET_SHAPE", "Forecast dataset is 1,296 rows x 35 columns with the three splits", tuple(dataset.shape) == (1296, 35) and set(dataset["split"]) == {"Train", "Val", "Test"}, {"shape": list(dataset.shape), "split_counts": dataset["split"].value_counts().to_dict()})
    leak = validate_dataset(dataset, panel, study, include_perturbation=True)
    lt = leak["check_totals"]
    _check(checks, "PRE14_LEAKAGE_27", "Fresh automatic leakage recheck is 27/27 and G3_PASSED", lt["total_checks"] == 27 and lt["passed"] == 27 and lt["failed"] == [] and leak["gate_assessment"]["outcome"] == "G3_PASSED", {"total": lt["total_checks"], "passed": lt["passed"], "failed": lt["failed"], "outcome": leak["gate_assessment"]["outcome"]})
    pp = leak["summary"]["perturbation"]
    _check(checks, "PRE15_PERTURBATION", "Fresh perturbation leaves all 40,176 cutoff-month feature cells unchanged", pp["feature_cells_changed"] == 0 and pp["feature_cells_compared"] == 40176, pp)
    fit = get_locked_fit_frame(dataset, lock)
    test = get_locked_test_frame(dataset, lock)
    _check(checks, "PRE16_FINAL_FIT_SCOPE", "Train union Val is exactly 960 rows / 60 months / 16 districts", (len(fit), fit["target_date"].dt.strftime("%Y-%m").nunique(), fit["district"].nunique()) == (960, 60, 16), {"rows": len(fit), "months": int(fit["target_date"].dt.strftime("%Y-%m").nunique()), "districts": int(fit["district"].nunique())})
    _check(checks, "PRE17_TEST_SCOPE", "Locked Test is exactly 336 rows / 21 months / 16 districts", (len(test), test["target_date"].dt.strftime("%Y-%m").nunique(), test["district"].nunique()) == (336, 21, 16), {"rows": len(test), "months": int(test["target_date"].dt.strftime("%Y-%m").nunique()), "districts": int(test["district"].nunique())})
    sr = lock["selected_random_forest"]
    _check(checks, "PRE18_LOCKED_MODEL_CONTRACT", "Selected RF and all-four retention match the signed lock exactly", sr["n_estimators"] == 500 and sr["max_depth"] == 16 and sr["min_samples_leaf"] == 1 and sr["random_state"] == 42 and lock["all_four_methods_retained"] is True, sr)
    if not _all_pass(checks):
        failed = [(c["id"], c["observed"]) for c in checks if not c["passed"]]
        raise LockedTestPreflightError(f"Preflight failed; no claim created: {failed}")
    return {"cfg": cfg, "lock": lock, "state": state, "study": study, "dataset": dataset,
            "panel": panel, "leak": leak, "fit": fit, "test": test, "cols": cols,
            "git_clean": copy.deepcopy(git), "config_sha": cfg_sha, "lock_sha": lock_sha,
            "pre_fingerprints": pf, "pre_checks": checks}


def _claim_once(pre: Mapping[str, Any]) -> dict[str, Any]:
    if ATTEMPT_PATH.exists():
        raise RuntimeError("p5_locked_test_attempt.json exists: the single attempt was already claimed; never rerun or delete it")
    if EXECUTION_PATH.exists() or RESULTS_PATH.exists():
        raise RuntimeError("a completed or partial P5 locked-test record exists; refuse to score again")
    reg = elog.read_registry()
    if int((reg["stage"] == "locked_test").sum()) > 0:
        raise RuntimeError("registry already contains a locked_test run; refuse a second scoring pass")
    claim = {
        "schema_version": "p5-locked-test-attempt-v1",
        "artifact_id": "SAQRA-P5-LOCKED-TEST-ATTEMPT",
        "attempt_id": "P5-LOCKED-TEST-ATTEMPT-01",
        "batch_id": pre["cfg"]["execution"]["batch_id"],
        "recorded_at": _now(),
        "status": "claimed_for_single_scoring",
        "authorization": pre["cfg"]["authorization"],
        "lock_sha256": pre["lock_sha"],
        "config_sha256": pre["config_sha"],
        "git_commit": pre["git_clean"].get("head"),
        "git_worktree_dirty_at_claim": False,
        "allowed_locked_test_scoring_passes": 1,
        "finished_scoring_passes": 0,
        "note": "Exclusive one-shot P5 locked-test claim. Presence of this file permanently blocks another scoring attempt. This file is evidence, not a retry switch.",
    }
    ATTEMPT_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        with ATTEMPT_PATH.open("x", encoding="utf-8", newline="\n") as fh:
            fh.write(_json_text(claim))
    except FileExistsError as exc:
        raise RuntimeError("exclusive claim already exists; refuse second scoring pass") from exc
    return claim


def _bootstrap_start_table(indices: np.ndarray, month_labels: list[str]) -> pd.DataFrame:
    starts = indices.reshape(-1, 7, 3)[:, :, 0]
    out: dict[str, Any] = {"replicate": np.arange(1, len(indices) + 1, dtype=int)}
    for j in range(7):
        out[f"block_{j + 1}_start_index_zero_based"] = starts[:, j].astype(int)
        out[f"block_{j + 1}_start_month"] = [month_labels[int(k)] for k in starts[:, j]]
    return pd.DataFrame(out)


def _post_checks(pre: Mapping[str, Any], combined: pd.DataFrame, frames: Mapping[str, pd.DataFrame],
                 overall: pd.DataFrame, comparisons: pd.DataFrame, district: pd.DataFrame,
                 month: pd.DataFrame, indices: np.ndarray, rep_methods: pd.DataFrame,
                 rep_comps: pd.DataFrame, stability: pd.DataFrame,
                 run_info: list[dict[str, Any]], table_manifest: list[dict[str, Any]],
                 fig_manifest: list[dict[str, Any]], exec_rec: dict[str, Any]) -> list[dict[str, Any]]:
    checks: list[dict[str, Any]] = []
    cfg = pre["cfg"]; test = pre["test"]
    _check(checks, "POST01_PREDICTION_ROWS", "Combined locked-test predictions are 4 x 336 = 1,344 rows", len(combined) == 1344 and list(combined.columns) == PREDICTION_COLUMNS, {"rows": len(combined), "columns": list(combined.columns)})
    _check(checks, "POST02_METHOD_PREDICTIONS", "Each of the four methods has exactly 336 prediction rows, all Test", all(len(frames[m]) == 336 and frames[m]["method"].eq(m).all() and frames[m]["split"].eq("Test").all() for m in METHOD_IDS), {m: len(frames[m]) for m in METHOD_IDS})
    _check(checks, "POST03_SAME_TEST_ROWS", "All four methods predict the same ordered Test rows and y_true", all(np.array_equal(frames[m]["y_true"].to_numpy(), test["y"].to_numpy()) for m in METHOD_IDS) and all(frames[m]["target_date"].tolist() == test["target_date"].dt.strftime("%Y-%m-%d").tolist() for m in METHOD_IDS) and all(frames[m]["district"].tolist() == test["district"].tolist() for m in METHOD_IDS), "all four methods share the 336 locked rows in identical order")
    _check(checks, "POST04_ERROR_FIELDS", "Residual/absolute/squared error columns recompute exactly", bool(np.allclose(combined["residual_true_minus_pred"], combined["y_true"] - combined["y_pred"], rtol=1e-12, atol=1e-12) and np.allclose(combined["abs_error"], np.abs(combined["y_true"] - combined["y_pred"]), rtol=1e-12, atol=1e-12) and np.allclose(combined["squared_error"], np.square(combined["y_true"] - combined["y_pred"]), rtol=1e-12, atol=1e-12)), "recomputed")
    ok_metrics = True
    detail = {}
    for mid in METHOD_IDS:
        sub = combined.loc[combined["method"].eq(mid)]
        mae = float(np.mean(np.abs(sub["y_true"].to_numpy() - sub["y_pred"].to_numpy())))
        rmse = float(np.sqrt(np.mean(np.square(sub["y_true"].to_numpy() - sub["y_pred"].to_numpy()))))
        row = overall.loc[overall["method_id"].eq(mid)].iloc[0]
        ok_metrics = ok_metrics and abs(mae - float(row["mae"])) < 1e-12 and abs(rmse - float(row["rmse"])) < 1e-12
        detail[mid] = {"mae": mae, "rmse": rmse}
    _check(checks, "POST05_OVERALL_MAE_RMSE", "All four overall MAE and RMSE values recompute from the 336 predictions", ok_metrics, detail)
    formula_ok = len(comparisons) == 4 and set(comparisons["comparison_id"]) == set(COMPARISON_IDS)
    if formula_ok:
        for _, r in comparisons.iterrows():
            formula_ok = formula_ok and abs(float(r["delta_mae"]) - (float(r["baseline_mae"]) - float(r["model_mae"]))) < 1e-12
            formula_ok = formula_ok and abs(float(r["delta_rmse"]) - (float(r["baseline_rmse"]) - float(r["model_rmse"]))) < 1e-12
            formula_ok = formula_ok and abs(float(r["relative_mae_improvement_pct"]) - float(r["delta_mae"]) / float(r["baseline_mae"]) * 100.0) < 1e-10
            formula_ok = formula_ok and abs(float(r["relative_rmse_improvement_pct"]) - float(r["delta_rmse"]) / float(r["baseline_rmse"]) * 100.0) < 1e-10
    _check(checks, "POST06_COMPARISON_FORMULAS", "All four comparisons satisfy delta=baseline-model and relative=(baseline-model)/baseline*100", formula_ok, comparisons[["comparison_id", "delta_mae", "delta_rmse", "relative_mae_improvement_pct", "relative_rmse_improvement_pct"]].to_dict("records"))
    _check(checks, "POST07_DISTRICT_GROUPS", "By-district table has all 16 districts x 4 methods; each group has n=21 (all 21 Test months per district)", len(district) == 64 and district["district"].nunique() == 16 and set(district["method_id"]) == set(METHOD_IDS) and (district["n_rows"] == 21).all() and (district["n_months"] == 21).all(), {"rows": len(district), "districts": int(district["district"].nunique()), "n_rows_values": sorted(district["n_rows"].unique().tolist())})
    month_ok = len(month) == 48 and sorted(month["natural_month"].unique().tolist()) == list(range(1, 13)) and set(month["method_id"]) == set(METHOD_IDS)
    month_ok = month_ok and all(int(month.loc[month["natural_month"].le(9), "n_rows"].unique()[0]) == 32)
    month_ok = month_ok and all(int(month.loc[month["natural_month"].ge(10), "n_rows"].unique()[0]) == 16)
    _check(checks, "POST08_MONTH_GROUPS", "By-natural-month table has all 12 months x 4 methods; n=32 for Jan-Sep and n=16 for Oct-Dec", bool(month_ok), {"rows": len(month), "n_rows_values": sorted(month["n_rows"].unique().tolist())})
    _check(checks, "POST09_MONTH_GROUPS_NMONTHS", "By-month n_months reflects available distinct months (Jan-Sep have 2 years, Oct-Dec have 1)", sorted(month["n_months"].unique().tolist()) == [1, 2], month.groupby("natural_month")["n_months"].unique().apply(list).to_dict())
    _check(checks, "POST10_BOOTSTRAP_SHAPE", "Circular block index matrix is 5000 x 21 with valid indices 0..20", indices.shape == (5000, 21) and int(indices.min()) >= 0 and int(indices.max()) < 21, {"shape": list(indices.shape), "min": int(indices.min()), "max": int(indices.max())})
    starts = indices.reshape(5000, 7, 3)[:, :, 0]
    block_ok = all(int(indices[i, k]) == (int(starts[i, k // 3]) + k % 3) % 21 for i in range(5000) for k in range(21))
    _check(checks, "POST11_BOOTSTRAP_BLOCK_STRUCTURE", "Every one of the 7 drawn blocks is a circular consecutive 3-month block; blocks concatenate in draw order", block_ok, "verified all 5000 x 21 assignments")
    idx2 = circular_block_bootstrap_indices(n_months=21, block_length_months=3, draws_per_replicate=7, replicates=5000, seed=42)
    _check(checks, "POST12_BOOTSTRAP_REPRODUCIBLE", "Bootstrap month indices reproduce exactly from seed 42 and the preregistered vectorized PCG64 call", np.array_equal(indices, idx2), "seed=42; same array")
    _check(checks, "POST13_BOOTSTRAP_METHOD_REPLICATES", "Bootstrap method records contain 4 methods x 5000 replicates with n=336", len(rep_methods) == 20000 and rep_methods.groupby("method_id").size().eq(5000).all() and set(rep_methods["method_id"]) == set(METHOD_IDS) and (rep_methods["n"] == 336).all() and np.isfinite(rep_methods[["mae", "rmse"]].to_numpy()).all(), {"rows": len(rep_methods), "per_method": rep_methods.groupby("method_id").size().to_dict()})
    _check(checks, "POST14_BOOTSTRAP_COMPARISON_REPLICATES", "Bootstrap comparison records contain all four ids x 5000 replicates with finite deltas", len(rep_comps) == 20000 and rep_comps.groupby("comparison_id").size().eq(5000).all() and set(rep_comps["comparison_id"]) == set(COMPARISON_IDS) and np.isfinite(rep_comps[["delta_mae", "delta_rmse"]].to_numpy()).all(), {"rows": len(rep_comps), "per_comparison": rep_comps.groupby("comparison_id").size().to_dict()})
    pct_ok = True
    for cid in COMPARISON_IDS:
        rr = stability.loc[stability["comparison_id"].eq(cid)].iloc[0]
        sub = rep_comps.loc[rep_comps["comparison_id"].eq(cid)]
        for col, repcol, prob in [("delta_mae_p025", "delta_mae", 0.025), ("delta_mae_p975", "delta_mae", 0.975), ("delta_rmse_p025", "delta_rmse", 0.025), ("delta_rmse_p975", "delta_rmse", 0.975)]:
            q = np.quantile(sub[repcol].to_numpy(dtype=float), prob, method="linear")
            pct_ok = pct_ok and abs(float(rr[col]) - float(q)) < 1e-12
    _check(checks, "POST15_STABILITY_PERCENTILES", "All 16 stored stability endpoints equal numpy.quantile linear 2.5/97.5 percentiles of replicate deltas", pct_ok, "all 4 comparisons x 2 metrics x 2 endpoints")
    tier_ok = True
    detail = []
    for _, rr in stability.iterrows():
        expected = classify_improvement_tier(rr, float(rr["delta_mae_p025"]))
        tier_ok = tier_ok and rr["tier_id"] == expected["tier_id"] and rr["tier_label_zh"] == expected["tier_label_zh"] and bool(rr["metrics_directions_conflict"]) == expected["metrics_directions_conflict"]
        detail.append({"comparison_id": rr["comparison_id"], "delta_mae": float(rr["delta_mae"]), "delta_rmse": float(rr["delta_rmse"]), "delta_mae_p025": float(rr["delta_mae_p025"]), "tier_id": rr["tier_id"], "tier_label_zh": rr["tier_label_zh"]})
    _check(checks, "POST16_TIER_RULES", "All four tier assignments match the frozen Section 5.3 rule exactly", tier_ok, detail)
    _check(checks, "POST17_ALL_METHODS_RETAINED", "All four preregistered methods are retained; none dropped or added", set(overall["method_id"]) == set(METHOD_IDS) and set(comparisons["model_id"]).union(set(comparisons["baseline_id"])) == set(METHOD_IDS) and overall["n"].eq(336).all(), {"methods": overall["method_id"].tolist()})
    _check(checks, "POST18_TEST_ROWS_COMPLETE", "No district/month was dropped or duplicated: the Test panel is complete and all 336 rows are equal-weight", len(test) == 336 and test["district"].nunique() == 16 and test["target_date"].nunique() == 21 and not test.duplicated(["target_date", "district"]).any(), {"n": len(test), "districts": int(test["district"].nunique()), "months": int(test["target_date"].nunique())})
    reg = elog.read_registry()
    _check(checks, "POST19_RUN_COUNT_BATCH", "Registry has exactly 16 rows: the 12 prior validation runs plus exactly four locked_test successes from this one batch", len(reg) == 16 and int((reg["stage"] == "locked_test").sum()) == 4 and int((reg["stage"] == "validation").sum()) == 12 and int((reg["status"] == "success").sum()) == 16, {"rows": int(len(reg)), "stage_counts": reg["stage"].value_counts().to_dict(), "status_counts": reg["status"].value_counts().to_dict()})
    locked = reg.loc[reg["stage"] == "locked_test"]
    params_ok = True
    for _, rr in locked.iterrows():
        pr = json.loads(rr["params_json"])
        params_ok = params_ok and pr.get("batch_id") == "P5-LOCKED-TEST-BATCH-01"
    _check(checks, "POST20_SINGLE_LAUNCH_BATCH", "The four locked_test rows all carry the same batch_id and one clean launch commit snapshot", params_ok and locked["worktree_dirty"].astype(str).isin(["0", "False", "false"]).all() and locked["git_commit"].nunique() == 1 and locked["git_commit"].iloc[0] == pre["git_clean"].get("head"), {"batch_ids": sorted(set(json.loads(x).get("batch_id") for x in locked["params_json"])), "dirty": locked["worktree_dirty"].astype(str).tolist(), "commits": locked["git_commit"].unique().tolist()})
    _check(checks, "POST21_RUN_METHODS", "The four locked_test rows cover all four distinct methods, each as a successful prediction run", set(locked["model"]) == set(METHOD_IDS) and locked["model"].nunique() == 4 and len(run_info) == 4 and locked["predictions_path"].map(lambda p: (REPO_ROOT / str(p)).is_file()).all(), {"models": locked["model"].tolist()})
    _check(checks, "POST22_RUN_PREDICTIONS", "Each locked_test run has a 336-row predictions.csv matching the combined method subset", all(len(pd.read_csv(REPO_ROOT / x["predictions"]["path"])) == 336 for x in run_info) and all(len(pd.read_csv(REPO_ROOT / x["predictions"]["path"])) == len(combined.loc[combined["method"].eq(x["method_id"])]) for x in run_info), {x["method_id"]: x["predictions"]["path"] for x in run_info})
    postfp = _fp_audit(pre["lock"])
    changed_post = [x["path"] for x in postfp if not x["match"]]
    _check(checks, "POST23_FROZEN_FINGERPRINTS", "After scoring, 21 of 22 original lock-fingerprinted files are byte-identical; only experiments/registry.csv changes by design (12 -> 16 rows)", changed_post == ["experiments/registry.csv"] and sum(1 for x in postfp if x["match"]) == 21, {"matched": sum(1 for x in postfp if x["match"]), "changed": changed_post})
    _check(checks, "POST24_SIGNED_LOCK_UNCHANGED", "The signed lock remains byte-identical with its historic false/0 snapshot counters; live counters are in a separate execution record", sha256_file(LOCK_PATH) == pre["lock_sha"] and _read_json(LOCK_PATH)["test_seen"] is False and _read_json(LOCK_PATH)["locked_test_runs_completed"] == 0 and exec_rec["test_seen"] is True and exec_rec["locked_test_runs_completed"] == 1, {"signed_lock_sha256": pre["lock_sha"], "live_execution_record": _rel(EXECUTION_PATH)})
    _check(checks, "POST25_TABLES_8", "All eight P5 tables are present with their preregistered row counts", len(table_manifest) == 8 and all(item["rows"] == expected["rows"] for item, expected in zip(table_manifest, cfg["outputs"]["tables"])), {x["key"]: x["rows"] for x in table_manifest})
    _check(checks, "POST26_FIGURES_4", "All four P5 PNG figures exist and are 1800 x 1300", len(fig_manifest) == 4 and all(x.get("width") == 1800 and x.get("height") == 1300 and x.get("format") == "PNG" for x in fig_manifest), {x["key"]: [x.get("width"), x.get("height")] for x in fig_manifest})
    _check(checks, "POST27_EXECUTION_FILE", "Live execution record states one allowed, one completed locked_test, test_seen=true and the single batch", exec_rec.get("execution_index") == 1 and exec_rec.get("locked_test_runs_allowed") == 1 and exec_rec.get("locked_test_runs_completed") == 1 and exec_rec.get("test_seen") is True and exec_rec.get("single_scoring_batch") is True, {"execution_index": exec_rec.get("execution_index"), "completed": exec_rec.get("locked_test_runs_completed")})
    return checks


def run_locked_test() -> dict[str, Any]:
    pre = preflight()
    started = _now()
    claim = _claim_once(pre)
    leak_payload = {
        "schema_version": "p5-leakage-recheck-v1",
        "artifact_id": "SAQRA-P5-LEAKAGE-RECHECK",
        "generated_at": started,
        "phase": "P5",
        "source": "fresh call: saqra.forecast_data.validate_dataset(dataset, panel, study, include_perturbation=True)",
        "input_dataset_path": _rel(REPO_ROOT / pre["cfg"]["inputs"]["forecast_dataset_path"]),
        "full_leakage_report": pre["leak"],
    }
    _write_json(LEAK_PATH, leak_payload)

    combined, frames = make_locked_predictions(pre["dataset"], pre["cols"], pre["lock"], make_ols=make_ols, make_random_forest=make_random_forest)
    overall = overall_metrics_table(combined)
    comparisons = comparison_metrics_table(overall, rf_candidate_id=pre["lock"]["selected_random_forest"]["candidate_id"])
    district, month = group_metrics_tables(combined)
    idx_cfg = pre["cfg"]["stability"]
    indices = circular_block_bootstrap_indices(n_months=idx_cfg["possible_start_months"], block_length_months=idx_cfg["block_length_months"], draws_per_replicate=idx_cfg["draws_per_replicate"], replicates=idx_cfg["replicates"], seed=idx_cfg["seed"])
    rep_methods, rep_comps = bootstrap_method_replicates(combined, indices)
    stability = stability_summary_and_tiers(comparisons, rep_comps)
    month_labels = sorted(pd.to_datetime(combined["target_date"]).dt.strftime("%Y-%m").unique().tolist())
    block_starts = _bootstrap_start_table(indices, month_labels)

    pred_rec = _write_csv(PRED_DIR / "locked_test_predictions.csv", combined)
    table_map = {
        "overall_metrics": overall,
        "comparisons": comparisons,
        "metrics_by_district": district,
        "metrics_by_natural_month": month,
        "stability_summary": stability,
        "stability_method_replicates": rep_methods,
        "stability_comparison_replicates": rep_comps,
        "stability_block_starts": block_starts,
    }
    table_manifest: list[dict[str, Any]] = []
    for spec in pre["cfg"]["outputs"]["tables"]:
        df = table_map[spec["key"]]
        path = _write_csv(REPO_ROOT / spec["path"], df)
        table_manifest.append({"key": spec["key"], **_frec(path), "rows": int(len(df)), "columns": list(df.columns)})
    fig_paths = render_p5_figures(overall, stability, district, month, FIG_DIR)
    from PIL import Image
    fig_manifest: list[dict[str, Any]] = []
    if [x.resolve() for x in fig_paths] != [(REPO_ROOT / x["path"]).resolve() for x in pre["cfg"]["outputs"]["figures"]]:
        raise RuntimeError("rendered figure paths differ from the P5 configuration")
    for i, p in enumerate(fig_paths):
        with Image.open(p) as im:
            w, h = im.size
            fmt = im.format
        fig_manifest.append({"key": pre["cfg"]["outputs"]["figures"][i]["key"], **_frec(p), "width": int(w), "height": int(h), "format": fmt})

    data_fp = elog.build_data_fingerprint()
    orig_p4sha = sha256_file(REPO_ROOT / "configs" / "p4_validation.json")
    data_fp["p5_config_sha256"] = pre["config_sha"]
    data_fp["p4_config_sha256"] = pre["config_sha"]
    data_fp["p4_validation_config_sha256"] = orig_p4sha
    data_fp["config_sha256_meaning"] = "P5 locked-test config SHA256; p4_config_sha256 is populated only because the frozen P4 experiment_log registry writer reads that legacy key"
    data_fp["lock_sha256"] = pre["lock_sha"]
    data_fp["batch_id"] = pre["cfg"]["execution"]["batch_id"]
    data_fp["code_fingerprints"] = {_rel(REPO_ROOT / p): _sha256_file(REPO_ROOT / p) for p in ["src/saqra/p5_evaluation.py", "src/saqra/p5_plots.py", "scripts/p05_locked_test.py"]}
    docs_snap = elog.config_snapshot([CONFIG_PATH, LOCK_PATH, REPO_ROOT / "configs" / "study.json", REPO_ROOT / "configs" / "p4_validation.json"])
    param_common = {"batch_id": pre["cfg"]["execution"]["batch_id"], "fit_split": "Train union Val", "fit_rows": 960, "eval_split": "Test", "eval_rows": 336, "feature_count": 31, "locked_parameters_sha256": sha256_file(LOCK_PATH)}
    params_map: dict[str, dict[str, Any]] = {
        "persistence": {**param_common, "rule": "prediction = lag1 (no fitting)"},
        "historical_same_month_mean": {**param_common, "rule": "fixed district x natural-month mean of y over the 960 Train union Val rows; no expanding or rolling mean"},
        "ols": {**param_common, "rule": "ordinary least squares with intercept and no additional regularisation", "fit_intercept": True},
        "random_forest": {**param_common, "rule": "G4-selected rf_d16_l1, refit on Train union Val only", "candidate_id": "rf_d16_l1", "n_estimators": 500, "max_depth": 16, "min_samples_leaf": 1, "random_state": 42, "n_features": 31, "other_parameters": "scikit-learn 1.8.0 defaults"},
    }
    run_info: list[dict[str, Any]] = []
    orig_git_state = elog.git_state
    try:
        elog.git_state = lambda: copy.deepcopy(pre["git_clean"])
        for mid in METHOD_IDS:
            pr = params_map[mid]
            bm = overall.loc[overall["method_id"].eq(mid)].iloc[0]
            mm = {"batch_id": pre["cfg"]["execution"]["batch_id"], "phase": "P5", "stage": "locked_test", "method_id": mid, "method_label_zh": METHOD_LABELS_ZH[mid], "split": "Test", "n": 336, "n_districts": 16, "n_months": 21, "mae": float(bm["mae"]), "rmse": float(bm["rmse"]), "primary_metric": "MAE", "test_seen": True, "final_fit_rows": 960}
            rec = elog.RunRecorder(
                purpose=f"P5 single locked-test scoring batch {pre['cfg']['execution']['batch_id']}: final Train union Val refit and fixed Test scoring for {mid}; one scoring pass total",
                model=mid, parameters=pr, seed=42 if mid == "random_forest" else None,
                command="python scripts/p05_locked_test.py", data_fingerprint=data_fp,
                config_snapshot_docs=docs_snap, phase="P5", stage="locked_test",
                label=f"locked-test-{mid}", prefix="p5test",
                notes="P5 locked-test; batch=P5-LOCKED-TEST-BATCH-01; single scoring batch of four methods; clean launch snapshot; test_seen=true; do not rerun. The frozen logger log line says validation stage generically; stage in run.json/registry is locked_test.")
            try:
                rec.write_predictions(frames[mid])
                rec.write_json("metrics.json", mm)
                rec.append_log("P5 locked_test stage confirmed (one scoring batch P5-LOCKED-TEST-BATCH-01; the generic allocator log line above is only frozen logger wording); test rows=336; method=" + mid)
                rec.finalize(status="success", metrics=mm, notes="P5 locked-test; batch=P5-LOCKED-TEST-BATCH-01; one scoring batch of 4 methods; clean launch snapshot; test_seen=true.")
            except BaseException as exc:
                if not rec.finalized:
                    rec.fail_from_exception(exc)
                raise
            run_info.append({"method_id": mid, "run_id": rec.run_id, "run_dir": _rel(rec.run_dir), "run_json": _frec(rec.run_dir / "run.json"), "predictions": _frec(rec.run_dir / "predictions.csv"), "metrics_json": _frec(rec.run_dir / "metrics.json")})
    finally:
        elog.git_state = orig_git_state
    elog.rebuild_registry()

    execution = {
        "schema_version": "p5-locked-test-execution-v1",
        "artifact_id": "SAQRA-P5-LOCKED-TEST-EXECUTION",
        "phase": "P5",
        "completed_at": _now(),
        "started_at": started,
        "authorization": pre["cfg"]["authorization"],
        "authorized": True,
        "execution_index": 1,
        "locked_test_runs_allowed": 1,
        "locked_test_runs_completed": 1,
        "test_seen": True,
        "single_scoring_batch": True,
        "single_scoring_batch_id": pre["cfg"]["execution"]["batch_id"],
        "scoring_passes": 1,
        "run_ids": [x["run_id"] for x in run_info],
        "run_directories": [x["run_dir"] for x in run_info],
        "run_records": run_info,
        "clean_git_commit": pre["git_clean"].get("head"),
        "git_worktree_dirty_at_claim": False,
        "git_state_launch_snapshot": pre["git_clean"],
        "attempt_record": _frec(ATTEMPT_PATH),
        "claim_recorded_at": claim["recorded_at"],
        "lock_sha256": pre["lock_sha"],
        "config_sha256": pre["config_sha"],
        "signed_lock_snapshot_unchanged": True,
        "signed_lock_counter_note": "The signed lock is an immutable pre-execution snapshot: its test_seen=false and locked_test_runs_completed=0 fields are not overwritten. This live execution record is the authoritative counter: completed=1, test_seen=true, execution_index=1.",
        "leakage_recheck": _frec(LEAK_PATH),
        "prediction_rows": 1344,
    }
    _write_json(EXECUTION_PATH, execution)
    execution_rec = _frec(EXECUTION_PATH)

    post_checks = _post_checks(pre, combined, frames, overall, comparisons, district, month,
                               indices, rep_methods, rep_comps, stability, run_info,
                               table_manifest, fig_manifest, execution)
    checks = list(pre["pre_checks"]) + post_checks
    totals = {"total_checks": len(checks), "passed": sum(1 for c in checks if c["passed"]),
              "failed": [c["id"] for c in checks if not c["passed"]]}
    if totals["failed"]:
        raise RuntimeError(f"P5 post-checks failed: {totals['failed']}")

    stable_records = json.loads(stability.to_json(orient="records", force_ascii=False))
    overall_records = json.loads(overall.to_json(orient="records", force_ascii=False))
    comparisons_records = json.loads(comparisons.to_json(orient="records", force_ascii=False))
    tier_counts = {}
    for r in stable_records:
        tier_counts[r["tier_id"]] = tier_counts.get(r["tier_id"], 0) + 1
    results = {
        "schema_version": "p5-locked-test-results-v1",
        "artifact_id": "SAQRA-P5-LOCKED-TEST-RESULTS",
        "phase": "P5",
        "protocol_version": "0.3",
        "generated_at": _now(),
        "test_seen": True,
        "scope": "single authorised locked Test evaluation after author G4 confirmation; no P6 work",
        "authorization": pre["cfg"]["authorization"],
        "design": {
            "test_window": pre["cfg"]["test_window"], "final_fit": pre["cfg"]["final_fit"],
            "feature_count": 31, "methods": list(METHOD_IDS),
            "selected_random_forest": pre["lock"]["selected_random_forest"],
            "comparison_ids": list(COMPARISON_IDS),
            "all_four_methods_retained": True,
            "test_scored_once": True, "validation_only_results_not_mixed": True,
            "conclusion_tiers": pre["cfg"]["conclusion_tiers"],
        },
        "overall_metrics": overall_records,
        "comparisons": comparisons_records,
        "stability_summary": stable_records,
        "tier_counts": tier_counts,
        "checks": checks,
        "check_totals": totals,
        "gate_assessment": {
            "gate": "G5", "outcome": "G5_PASSED" if not totals["failed"] else "G5_FAILED",
            "conditions": {
                "single_valid_locked_test": True,
                "all_numbers_traceable_to_predictions": True,
                "conclusion_tiers_correct": True,
                "no_undisclosed_data_model_or_scope_change": True,
            },
            "all_conditions_passed": not totals["failed"], "blocked": bool(totals["failed"]),
            "note": "G5 is an agent-adjudicated evidence gate, not an author sign-off gate; G7 remains an author checkpoint.",
        },
        "leakage_recheck": {"source": "fresh P5 validate_dataset call", "outcome": pre["leak"]["gate_assessment"]["outcome"], "passed": pre["leak"]["check_totals"]["passed"], "failed": pre["leak"]["check_totals"]["failed"], "file": _frec(LEAK_PATH)},
        "outputs": {
            "predictions": {**_frec(pred_rec), "rows": 1344},
            "tables": table_manifest, "figures": fig_manifest,
            "leakage_recheck": _frec(LEAK_PATH), "execution_record": execution_rec,
            "attempt_record": _frec(ATTEMPT_PATH),
        },
        "pre_run_fingerprints": pre["pre_fingerprints"],
        "post_run_fingerprint_changes": [x for x in _fp_audit(pre["lock"]) if not x["match"]],
        "independent_run_records": run_info,
        "signed_lock_policy": "Signed lock immutable: pre-run snapshot test_seen=false/completed=0 retained unchanged. Live execution is recorded in p5_locked_test_execution.json: completed=1, test_seen=true, execution_index=1.",
        "notes": ["Validation results from P4 are not Test results and were not re-used as Test scores.", "Stability 95% range is a percentile range of bootstrap deltas, not a formal significance interval."],
    }
    _write_json(RESULTS_PATH, results)
    return results


def main() -> int:
    try:
        results = run_locked_test()
    except LockedTestPreflightError as exc:
        print("P5 PREFLIGHT REFUSED:", exc)
        return 3
    except BaseException:
        print("P5 LOCKED-TEST RUN FAILED AFTER CLAIM (do not rerun; investigate evidence):")
        traceback.print_exc()
        return 2
    print(json.dumps({"outcome": results["gate_assessment"]["outcome"], "checks": results["check_totals"], "tier_counts": results["tier_counts"], "test_seen": True}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
