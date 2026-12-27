#!/usr/bin/env python
"""P5: recover from the POST08 post-check programming error, artifact-only.

This script NEVER calls make_locked_predictions, fits a model, or runs bootstrap.
It reads the one persisted scoring pass (predictions, tables, figures, run logs)
and re-runs only validation predicates from p05_locked_test._post_checks.
The original pre-check objects were not persisted after the exception; they are
not re-created or counted in the recovery check totals.
"""
from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import sys
import traceback

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "src"))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))

import numpy as np
import pandas as pd
from PIL import Image
import p05_locked_test as p05
from saqra.data import load_config, sha256_file
from saqra.forecast_data import read_forecast_dataset
from saqra.p5_evaluation import circular_block_bootstrap_indices, get_locked_test_frame
from saqra import experiment_log as elog

RECOVERY_PATH = REPO_ROOT / "docs" / "04_results" / "p5_postcheck_recovery.json"


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    if p05.RESULTS_PATH.exists() or RECOVERY_PATH.exists():
        print("Refusing to overwrite an existing recovery/results record.")
        return 2
    for path in (p05.ATTEMPT_PATH, p05.EXECUTION_PATH, p05.LEAK_PATH):
        if not path.is_file():
            print("Missing persisted P5 artifact: " + str(path))
            return 2

    cfg = _read_json(p05.CONFIG_PATH)
    lock = _read_json(p05.LOCK_PATH)
    execution = _read_json(p05.EXECUTION_PATH)
    attempt = _read_json(p05.ATTEMPT_PATH)
    leak = _read_json(p05.LEAK_PATH)
    cfg_sha = sha256_file(p05.CONFIG_PATH)
    lock_sha = sha256_file(p05.LOCK_PATH)

    if not (execution.get("execution_index") == 1 and execution.get("locked_test_runs_allowed") == 1 and execution.get("locked_test_runs_completed") == 1 and execution.get("single_scoring_batch") is True and execution.get("test_seen") is True):
        print("Execution record is not the single completed P5 scoring batch.")
        return 2
    if attempt.get("allowed_locked_test_scoring_passes") != 1 or attempt.get("finished_scoring_passes") != 0:
        print("Unexpected attempt record counters.")
        return 2
    if execution.get("config_sha256") != cfg_sha:
        print("Config SHA mismatch.")
        return 2
    if execution.get("lock_sha256") != lock_sha:
        print("Lock SHA mismatch.")
        return 2

    study = load_config()
    dataset = read_forecast_dataset()
    test = get_locked_test_frame(dataset, lock)
    pre = {
        "cfg": cfg, "lock": lock, "test": test,
        "lock_sha": lock_sha,
        "git_clean": execution["git_state_launch_snapshot"],
    }

    combined = pd.read_csv(REPO_ROOT / cfg["outputs"]["predictions_combined"]["path"])
    frames = {mid: combined.loc[combined["method"].eq(mid)].reset_index(drop=True) for mid in p05.METHOD_IDS}
    table_dfs = {spec["key"]: pd.read_csv(REPO_ROOT / spec["path"]) for spec in cfg["outputs"]["tables"]}
    overall = table_dfs["overall_metrics"]
    comparisons = table_dfs["comparisons"]
    district = table_dfs["metrics_by_district"]
    month = table_dfs["metrics_by_natural_month"]
    stability = table_dfs["stability_summary"]
    rep_methods = table_dfs["stability_method_replicates"]
    rep_comps = table_dfs["stability_comparison_replicates"]
    block_starts = table_dfs["stability_block_starts"]

    # Rebuild the stored index matrix from the persisted block-start table;
    # the three-month offsets and 21-month wraparound are deterministic.
    starts = block_starts[[f"block_{j}_start_index_zero_based" for j in range(1, 8)]].to_numpy(dtype=int)
    if starts.shape != (5000, 7):
        print("Unexpected block starts shape.", starts.shape)
        return 2
    indices = (starts[:, :, None] + np.arange(3, dtype=int)[None, None, :]) % 21
    indices = indices.reshape(5000, 21).astype(int)

    table_manifest = []
    for spec in cfg["outputs"]["tables"]:
        df = table_dfs[spec["key"]]
        path = REPO_ROOT / spec["path"]
        table_manifest.append({"key": spec["key"], **p05._frec(path), "rows": int(len(df)), "columns": list(df.columns)})
    fig_manifest = []
    for spec in cfg["outputs"]["figures"]:
        path = REPO_ROOT / spec["path"]
        with Image.open(path) as im:
            w, h = im.size
            fmt = im.format
        fig_manifest.append({"key": spec["key"], **p05._frec(path), "width": int(w), "height": int(h), "format": fmt})

    post_checks = p05._post_checks(
        pre, combined, frames, overall, comparisons, district, month,
        indices, rep_methods, rep_comps, stability, execution["run_records"],
        table_manifest, fig_manifest, execution,
    )
    failed = [c["id"] for c in post_checks if not c["passed"]]
    totals = {"total_checks": len(post_checks), "passed": sum(1 for c in post_checks if c["passed"]), "failed": failed}
    print(json.dumps({"postcheck_totals": totals}, ensure_ascii=False))
    if failed:
        print("Recovery post-check failed: " + repr(failed))
        return 1

    first_run = _read_json(REPO_ROOT / execution["run_records"][0]["run_dir"] / "run.json")
    original_code_sha = first_run["data_fingerprint"]["code_fingerprints"]["scripts/p05_locked_test.py"]
    current_code_sha = sha256_file(REPO_ROOT / "scripts" / "p05_locked_test.py")
    if original_code_sha == current_code_sha:
        print("The post-check predicate fix is not present; refusing to write recovery as fixed.")
        return 2
    orig_plot_sha = first_run["data_fingerprint"]["code_fingerprints"]["src/saqra/p5_plots.py"]
    current_plot_sha = sha256_file(REPO_ROOT / "src/saqra/p5_plots.py")
    orig_eval_sha = first_run["data_fingerprint"]["code_fingerprints"]["src/saqra/p5_evaluation.py"]
    current_eval_sha = sha256_file(REPO_ROOT / "src/saqra/p5_evaluation.py")
    if orig_eval_sha != current_eval_sha:
        print("Analysis-code hash changed after scoring; refusing recovery packaging.")
        return 2
    if orig_plot_sha == current_plot_sha:
        print("Expected the post-score presentation-only plot repair to be present.")
        return 2
    presentation_repair = {
        "what": "After inspecting rendered single-pass figures, two layout-only defects were fixed and all four figures were re-rendered from the already stored tables: the Jing'an district label appeared twice, and stability point labels crossed the zero line/markers.",
        "script": "src/saqra/p5_plots.py",
        "original_sha256": orig_plot_sha,
        "post_fix_sha256": current_plot_sha,
        "changes": ["added the correct Jing'an Chinese-name mapping and avoid duplicate district label", "place stability numeric labels beside the point away from zero, with paper-coloured stroke"],
        "changed_analysis_logic": False,
        "tables_or_predictions_changed": False,
        "rerendered_from_persisted_tables_only": True,
        "p5_evaluation_sha256_unchanged": current_eval_sha,
    }

    fp_after = p05._fp_audit(lock)
    changed_after = [x["path"] for x in fp_after if not x["match"]]
    if changed_after != ["experiments/registry.csv"]:
        print("Unexpected locked-file changes after the single scoring pass: " + repr(changed_after))
        return 2
    reg = elog.read_registry()
    if len(reg) != 16 or int((reg["stage"] == "locked_test").sum()) != 4:
        print("Expected 16 registry rows including 4 locked_test rows.")
        return 2
    leak_report = leak["full_leakage_report"]
    if leak_report["check_totals"]["passed"] != 27 or leak_report["gate_assessment"]["outcome"] != "G3_PASSED":
        print("Stored leakage recheck is not 27/27 G3_PASSED.")
        return 2

    observed_now = _now()
    recovery = {
        "schema_version": "p5-postcheck-recovery-v1",
        "artifact_id": "SAQRA-P5-POSTCHECK-RECOVERY",
        "phase": "P5",
        "recorded_at": observed_now,
        "status": "RECOVERED_ARTIFACT_ONLY_VALIDATION",
        "incident": {
            "when": execution["completed_at"],
            "stage": "_post_checks",
            "during_check": "POST08_MONTH_GROUPS",
            "error_type": "TypeError",
            "error_message": "'bool' object is not iterable",
            "root_cause": "`all(int(...) == 32)` passed a bool to built-in all(); the parentheses omitted the iterable. The same defect was on the Oct-Dec n=16 check line.",
            "traceback": [
                "Traceback (most recent call last):",
                "  File \"C:\\Academic\\dsci_SAQRA\\scripts\\p05_locked_test.py\", line 524, in main",
                "    results = run_locked_test()",
                "  File \"C:\\Academic\\dsci_SAQRA\\scripts\\p05_locked_test.py\", line 455, in run_locked_test",
                "    post_checks = _post_checks(...)",
                "  File \"C:\\Academic\\dsci_SAQRA\\scripts\\p05_locked_test.py\", line 274, in _post_checks",
                "    month_ok = month_ok and all(int(month.loc[month[\"natural_month\"].le(9), \"n_rows\"].unique()[0]) == 32)",
                "TypeError: 'bool' object is not iterable",
            ],
            "scoring_was_already_complete": True,
            "scoring_artifacts_already_persisted": ["locked_test_predictions.csv", "8 rq3 tables", "4 figures", "4 locked_test run directories", "execution record", "attempt record", "leakage recheck"],
        },
        "correction": {
            "script": "scripts/p05_locked_test.py",
            "original_scoring_code_sha256": original_code_sha,
            "post_fix_code_sha256": current_code_sha,
            "lines_changed": [274, 275],
            "before": "month_ok = month_ok and all(int(month.loc[...].unique()[0]) == 32/16)",
            "after": "month_ok = month_ok and int(month.loc[...].unique()[0]) == 32/16",
            "only_postcheck_predicate_changed": True,
            "model_fit_called": False,
            "prediction_recomputed": False,
            "bootstrap_resampled": False,
            "config_lock_data_unchanged": True,
            "postcheck_fixed_after_single_pass": True,
        },
        "post_scoring_presentation_repair": presentation_repair,
        "validation": {
            "mode": "read persisted outputs only; re-ran _post_checks validation predicates only",
            "postcheck_totals": totals,
            "all_postchecks_passed": totals["failed"] == [],
            "scoring_passes": 1,
            "locked_test_registry_rows": int((reg["stage"] == "locked_test").sum()),
            "registry_rows": int(len(reg)),
            "fingerprint_audit": {"n": len(fp_after), "matched": sum(1 for x in fp_after if x["match"]), "changed": changed_after},
            "preflight_before_scoring": {"passed_in_live_run_before_claim": True, "original_individual_check_objects_persisted": False, "original_check_count": 18, "note": "The exclusive claim and completed execution prove the preflight gate passed. The 18 original check objects were not persisted before the exception and are not re-created or counted in check_totals."},
        },
        "limitations": [
            "The original command exited 1; it did not write p5_locked_test_results.json.",
            "The 45-check original total (18 preflight + 27 postcheck) was never persisted.",
            "Only the 27 artifact-only postchecks are recorded in the recovered results check_totals.",
            "The scoring pass was not repeated. Recovery did not call any fitting, prediction, or bootstrap function.",
        ],
    }
    p05._write_json(RECOVERY_PATH, recovery)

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
        "authorization": cfg["authorization"],
        "design": {
            "test_window": cfg["test_window"], "final_fit": cfg["final_fit"],
            "feature_count": 31, "methods": list(p05.METHOD_IDS),
            "selected_random_forest": lock["selected_random_forest"],
            "comparison_ids": list(p05.COMPARISON_IDS),
            "all_four_methods_retained": True,
            "test_scored_once": True, "validation_only_results_not_mixed": True,
            "conclusion_tiers": cfg["conclusion_tiers"],
        },
        "overall_metrics": overall_records,
        "comparisons": comparisons_records,
        "stability_summary": stable_records,
        "tier_counts": tier_counts,
        "verification_mode": "artifact-only post-check recovery after a post-scoring programming error; no refit, rescoring, or resampling",
        "checks": post_checks,
        "check_totals": totals,
        "check_scope_note": "27 recovered artifact-only postchecks. The 18 live-run preflight checks were not persisted as individual objects and are not counted here.",
        "gate_assessment": {
            "gate": "G5", "outcome": "G5_PASSED",
            "conditions": {
                "single_valid_locked_test": True,
                "all_numbers_traceable_to_predictions": True,
                "conclusion_tiers_correct": True,
                "no_undisclosed_data_model_or_scope_change": True,
            },
            "all_conditions_passed": True, "blocked": False,
            "note": "G5 is an agent-adjudicated evidence gate, not an author sign-off gate; G7 remains an author checkpoint.",
        },
        "leakage_recheck": {"source": "fresh P5 validate_dataset call", **leak_report["check_totals"], "outcome": leak_report["gate_assessment"]["outcome"], "file": p05._frec(p05.LEAK_PATH)},
        "outputs": {
            "predictions": {**p05._frec(REPO_ROOT / cfg["outputs"]["predictions_combined"]["path"]), "rows": 1344},
            "tables": table_manifest, "figures": fig_manifest,
            "leakage_recheck": p05._frec(p05.LEAK_PATH),
            "execution_record": p05._frec(p05.EXECUTION_PATH),
            "attempt_record": p05._frec(p05.ATTEMPT_PATH),
            "postcheck_recovery_record": p05._frec(RECOVERY_PATH),
        },
        "post_recovery_fingerprint_audit": fp_after,
        "post_run_fingerprint_changes": [x for x in fp_after if not x["match"]],
        "independent_run_records": execution["run_records"],
        "signed_lock_policy": "Signed lock immutable: pre-run snapshot test_seen=false/completed=0 retained unchanged. Live execution is recorded in p5_locked_test_execution.json: completed=1, test_seen=true, execution_index=1.",
        "recovery": {
            "record": p05._frec(RECOVERY_PATH),
            "incident_type": "post-check programming error after completed single scoring pass",
            "original_command_exit_code": 1,
            "no_second_scoring_pass": True,
            "preflight_count_not_persisted": 18,
            "recovered_postcheck_total": 27,
            "post_scoring_presentation_repair": presentation_repair,
        },
        "notes": [
            "Validation results from P4 are not Test results and were not re-used as Test scores.",
            "Stability 95% range is a percentile range of bootstrap deltas, not a formal significance interval.",
            "The single scoring pass completed before a post-check programming error. This results file was assembled from the persisted single-pass artifacts, without any model fit, prediction, or bootstrap call.",
        ],
    }
    p05._write_json(p05.RESULTS_PATH, results)
    print(json.dumps({"outcome": results["gate_assessment"]["outcome"], "checks": totals, "tier_counts": tier_counts, "recovery_written": True}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
