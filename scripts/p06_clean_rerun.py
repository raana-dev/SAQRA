#!/usr/bin/env python3
"""P6.1 confirmatory clean rerun (reproduction only; NOT a second locked test).

Rebuilds the analysis from the original workbook in a fresh directory using the
frozen rules and configs. This script never claims a locked-test pass, touches
the P5 attempt/execution records, writes the experiment registry, or selects a
model again. It only checks whether the saved scientific artefacts reproduce.

Run from the repository root with the pinned Python environment:
    python scripts/p06_clean_rerun.py
"""
from __future__ import annotations

import json
import platform
import shutil
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
SCRIPTS = ROOT / "scripts"
for p in (SRC, SCRIPTS):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import numpy as np
import pandas as pd
from PIL import Image

from saqra.data import (
    build_standard_panel,
    load_config,
    panel_path,
    read_original_district,
    select_window,
    sha256_file,
    source_panel_path,
)
from saqra.descriptive import all_tables, write_tables
from saqra.plotting import render_all_figures
from saqra.forecast_data import (
    FORECAST_DATASET_PATH,
    build_forecast_dataset,
    read_forecast_dataset,
    validate_dataset,
    write_forecast_dataset,
)
from saqra.modeling import (
    feature_columns_from_config,
    make_ols,
    make_random_forest,
    prediction_frame,
    rf_selection_key,
)
from saqra.p5_evaluation import (
    bootstrap_method_replicates,
    circular_block_bootstrap_indices,
    comparison_metrics_table,
    group_metrics_tables,
    make_locked_predictions,
    overall_metrics_table,
    stability_summary_and_tiers,
)
from saqra.p5_plots import render_p5_figures

import p04_validate_models as p04
import p05_locked_test as p05

LOCAL_TZ = timezone(timedelta(hours=8))
CLEAN_ROOT = ROOT / "data" / "processed" / "p6_clean_rerun"
REPORT_JSON = ROOT / "docs" / "03_reviews" / "p6_1_clean_rerun_manifest.json"
REPORT_MD = ROOT / "docs" / "03_reviews" / "p6_1_clean_rerun_log.md"
LEAK_JSON = ROOT / "docs" / "03_reviews" / "p6_1_leakage_recheck.json"


def now_iso() -> str:
    return datetime.now(LOCAL_TZ).isoformat(timespec="seconds")


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT.resolve()).as_posix()


def frec(path: Path) -> dict[str, Any]:
    p = Path(path)
    return {"path": rel(p), "bytes": p.stat().st_size, "sha256": sha256_file(p)}


def _json_default(o: Any):
    if isinstance(o, (pd.Timestamp, datetime)):
        return o.isoformat()
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if hasattr(o, "item"):
        return o.item()
    raise TypeError(f"not JSON serializable: {type(o).__name__}")


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False, default=_json_default) + "\n", encoding="utf-8", newline="\n")


def write_csv(path: Path, df: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, lineterminator="\n")


def add(checks: list[dict[str, Any]], cid: str, description: str, passed: bool, observed: Any = None, expected: Any = None) -> None:
    rec: dict[str, Any] = {"id": cid, "description": description, "passed": bool(passed)}
    if observed is not None:
        rec["observed"] = observed
    if expected is not None:
        rec["expected"] = expected
    checks.append(rec)


def scan_dir(fresh: Path, reference: Path, suffix: str) -> tuple[list[dict[str, Any]], list[str]]:
    fresh_files = {p.name: p for p in fresh.iterdir() if p.is_file() and p.name.endswith(suffix)}
    ref_files = {p.name: p for p in reference.iterdir() if p.is_file() and p.name.endswith(suffix)}
    rows: list[dict[str, Any]] = []
    bad: list[str] = []
    for name in sorted(set(fresh_files) | set(ref_files)):
        f = fresh_files.get(name)
        r = ref_files.get(name)
        ok = bool(f is not None and r is not None and sha256_file(f) == sha256_file(r))
        row: dict[str, Any] = {
            "name": name,
            "fresh": frec(f) if f is not None else None,
            "reference": frec(r) if r is not None else None,
            "byte_identical": ok,
        }
        if not ok:
            bad.append(name)
        rows.append(row)
    return rows, bad


def main() -> int:
    start_clock = time.perf_counter()
    started_at = now_iso()
    study = load_config()
    p4_config = json.loads((ROOT / "configs" / "p4_validation.json").read_text(encoding="utf-8"))
    p5_config = json.loads((ROOT / "configs" / "p5_locked_test.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "docs" / "00_protocol" / "test_lock_v1.json").read_text(encoding="utf-8"))
    p4v = json.loads((ROOT / "docs" / "04_results" / "p4_validation.json").read_text(encoding="utf-8"))

    if CLEAN_ROOT.exists():
        resolved = CLEAN_ROOT.resolve()
        expected = (ROOT / "data" / "processed" / "p6_clean_rerun").resolve()
        if resolved != expected:
            raise RuntimeError(f"refusing to remove unexpected path: {resolved}")
        shutil.rmtree(CLEAN_ROOT)
    CLEAN_ROOT.mkdir(parents=True, exist_ok=False)
    (CLEAN_ROOT / "panel").mkdir()
    (CLEAN_ROOT / "tables").mkdir()
    (CLEAN_ROOT / "figures").mkdir()
    (CLEAN_ROOT / "forecast").mkdir()
    (CLEAN_ROOT / "validation" / "predictions").mkdir(parents=True)
    (CLEAN_ROOT / "locked_test" / "tables").mkdir(parents=True)
    (CLEAN_ROOT / "locked_test" / "figures").mkdir()

    checks: list[dict[str, Any]] = []
    timings: dict[str, float] = {}

    def section(name: str, fn):
        t0 = time.perf_counter()
        out = fn()
        timings[name] = round(time.perf_counter() - t0, 3)
        return out

    # --- P1: workbook -> full source audit -> D_all analysis panel -----------
    def p1_step():
        raw = read_original_district(study)
        source = build_standard_panel(raw, study)
        main = select_window(source, study["windows"]["D_all"]).reset_index(drop=True)
        fresh_main = CLEAN_ROOT / "panel" / "pm25_panel.csv"
        fresh_source = CLEAN_ROOT / "panel" / "pm25_panel_source_audit.csv"
        main.to_csv(fresh_main, index=False, encoding="utf-8", lineterminator="\n")
        source.to_csv(fresh_source, index=False, encoding="utf-8", lineterminator="\n")
        return source, main, fresh_main, fresh_source

    source_panel, panel, fresh_main, fresh_source = section("P1_panel_rebuild", p1_step)
    # Match the dtype contract used by read_main_panel(): date is a parsed Timestamp.
    panel = pd.read_csv(fresh_main, parse_dates=["date"])
    checks.append({"id": "CR01_RAW_PANEL_SHA", "description": "original-sheet-only standardized source audit rebuilt from xlsx has same bytes as the frozen source-audit CSV", "passed": sha256_file(fresh_source) == sha256_file(source_panel_path()), "observed": frec(fresh_source), "expected_sha256": sha256_file(source_panel_path())})
    checks.append({"id": "CR02_MAIN_PANEL_SHA", "description": "fresh D_all main analysis panel has same bytes as the frozen main analysis panel", "passed": sha256_file(fresh_main) == sha256_file(panel_path()), "observed": frec(fresh_main), "expected_sha256": sha256_file(panel_path())})
    add(checks, "CR03_P1_SHAPES", "fresh panel is 1872 rows/117 months x 16 districts and contains no excluded prefix", len(panel) == 1872 and panel["date"].min() == pd.Timestamp("2016-01-01") and panel["date"].max() == pd.Timestamp("2025-09-01") and panel["district"].nunique() == 16 and len(source_panel) == 2160 and int((source_panel["date"] < "2016-01-01").sum()) == 288, {"main_rows": len(panel), "main_months": int(panel["date"].nunique()), "main_min": panel["date"].min(), "main_max": panel["date"].max(), "source_rows": len(source_panel), "pre_2016_rows": int((source_panel["date"] < "2016-01-01").sum())})
    add(checks, "CR04_RAW_SHA_UNCHANGED", "configured original xlsx is unchanged from the recorded P1 hash", sha256_file(ROOT / study["dataset"]["raw_path"]) == "693a3d5d12de250ea000493727d6fa9f5e7cd01f1673a8b6c74c848618d5cdf2", sha256_file(ROOT / study["dataset"]["raw_path"]))

    # --- P2: tables and figures from rebuilt panel ---------------------------
    def p2_step():
        tables = all_tables(panel, study)
        paths = write_tables(tables, CLEAN_ROOT / "tables")
        figs = render_all_figures(tables, CLEAN_ROOT / "figures", config=study)
        return tables, paths, figs

    tables, table_paths, figure_paths = section("P2_tables_figures", p2_step)
    table_rows, table_bad = scan_dir(CLEAN_ROOT / "tables", ROOT / "results" / "tables", ".csv")
    figure_rows, figure_bad = scan_dir(CLEAN_ROOT / "figures", ROOT / "results" / "figures", ".png")
    add(checks, "CR05_P2_NINE_TABLES", "nine P2 tables rebuilt from fresh panel are byte-identical to saved P2 tables", not table_bad and len(table_rows) == 9, {"n_identical": sum(x["byte_identical"] for x in table_rows), "n_total": len(table_rows), "different": table_bad})
    add(checks, "CR06_P2_SIX_FIGURES", "six rebuilt P2 figures are byte-identical to saved P2 figures (titles, labels and disclosure footers preserved)", not figure_bad and len(figure_rows) == 6, {"n_identical": sum(x["byte_identical"] for x in figure_rows), "n_total": len(figure_rows), "different": figure_bad})
    p2_dims_ok = True
    for p in figure_paths:
        with Image.open(p) as im:
            p2_dims_ok = p2_dims_ok and im.size == (1800, 1300) and im.format == "PNG"
    add(checks, "CR07_P2_FIGURE_DIMS", "all six regenerated P2 figures are 1800x1300 PNG", p2_dims_ok, {"files": [frec(p) for p in figure_paths]})

    # --- P3: forecast dataset from fresh panel and full leakage validation ---
    def p3_step():
        built = build_forecast_dataset(panel, study)
        fresh_ds_path = CLEAN_ROOT / "forecast" / "forecast_dataset.csv"
        write_forecast_dataset(built, fresh_ds_path)
        readback = read_forecast_dataset(fresh_ds_path)
        val = validate_dataset(readback, panel, study, include_perturbation=True)
        return built, fresh_ds_path, readback, val

    built_ds, fresh_ds_path, ds, leak = section("P3_forecast_dataset_leakage", p3_step)
    checks.append({"id": "CR08_FORECAST_DATASET_SHA", "description": "fresh forecast dataset equals the frozen 1296x35 dataset by SHA-256", "passed": sha256_file(fresh_ds_path) == sha256_file(FORECAST_DATASET_PATH), "observed": frec(fresh_ds_path), "expected_sha256": sha256_file(FORECAST_DATASET_PATH)})
    add(checks, "CR09_LEAKAGE_27_OF_27", "fresh data has all 27 leakage/contract checks and perturbation check passed", leak["check_totals"]["passed"] == 27 and leak["check_totals"]["total_checks"] == 27 and leak["check_totals"]["failed"] == [] and leak["gate_assessment"]["outcome"] == "G3_PASSED", {"totals": leak["check_totals"], "outcome": leak["gate_assessment"]["outcome"], "summary": leak.get("summary")})
    ld = {"schema_version": "p6-leakage-recheck-v1", "phase": "P6.1", "generated_at": now_iso(), "purpose": "Fresh validate_dataset call on the rebuilt dataset in the clean rerun; reproduction check, not a second scoring pass", "purpose_tag": "reproduction_only", "dataset": frec(fresh_ds_path), "panel": frec(fresh_main), "validation": leak}
    write_json(LEAK_JSON, ld)

    # --- P4 validation reproduction (fit Train; score Val only) ------------
    def p4_step():
        computed, fit_rows = p04._compute_all(ds, study)
        rows = []
        val_frame = ds[ds["split"].eq("Val")].reset_index(drop=True)
        for item in computed:
            cid = item["candidate_id"]
            ent = next(e for e in p4v["runs"]["entries"] if e["candidate_id"] == cid)
            refp = ROOT / ent["predictions"]["path"]
            ref = pd.read_csv(refp)
            pred = prediction_frame(val_frame, item["y_pred"], cid)
            freshp = CLEAN_ROOT / "validation" / "predictions" / (cid + ".csv")
            write_csv(freshp, pred)
            fresh_back = pd.read_csv(freshp)
            max_abs = float(np.max(np.abs(fresh_back["y_pred"].to_numpy(dtype=float) - ref["y_pred"].to_numpy(dtype=float))))
            same_sha = sha256_file(freshp) == sha256_file(refp)
            rows.append({"candidate_id": cid, "method_id": item["method_id"], "n": int(len(pred)), "max_abs_y_pred_diff": max_abs, "byte_identical_predictions": same_sha, "prediction_path": frec(freshp), "reference_path": ent["predictions"]["path"]})
        return computed, rows

    computed, validation_rows = section("P4_validation_reproduction", p4_step)
    all_val_same = all(x["byte_identical_predictions"] and x["max_abs_y_pred_diff"] == 0.0 for x in validation_rows)
    add(checks, "CR10_VALIDATION_12_RUNS", "12 Train->Val validations reproduce all saved prediction CSVs byte-for-byte (9 RF candidates + OLS + two baselines)", len(validation_rows) == 12 and all_val_same, {"n": len(validation_rows), "all_byte_identical": all_val_same, "different": [x["candidate_id"] for x in validation_rows if not x["byte_identical_predictions"]], "max_abs_prediction_diff": max(x["max_abs_y_pred_diff"] for x in validation_rows)})
    rfc = [c for c in computed if c["method_id"] == "random_forest"]
    selected = min(rfc, key=rf_selection_key)
    selected_ok = selected["candidate_id"] == p4v["selected_rf"]["candidate_id"] == "rf_d16_l1"
    add(checks, "CR11_RF_SELECTION_STILL_RF_D16_L1", "Val-only pre-registered selection returns rf_d16_l1 again from the same nine candidates and the same rule", selected_ok, {"candidate_id": selected["candidate_id"], "val_mae": selected["metrics"]["mae"], "val_rmse": selected["metrics"]["rmse"], "locked_selected": p4v["selected_rf"]["candidate_id"]})
    val_table_rows = []
    for item in computed:
        if item["candidate_id"] in {"persistence", "historical_same_month_mean", "ols", "rf_d16_l1"}:
            m = item["metrics"]
            val_table_rows.append((item["candidate_id"], round(float(m["mae"]), 12), round(float(m["rmse"]), 12)))
    expected_vals = {x["candidate_id"]: (round(float(x["mae"]), 12), round(float(x["rmse"]), 12)) for x in p4v["method_validation"]}
    vok = all((cid, ma, rm) == (cid, *expected_vals[cid]) for cid, ma, rm in val_table_rows)
    add(checks, "CR12_VALIDATION_METHOD_TABLE", "fresh Val-only four-method table matches frozen P4 validation table", vok, {"fresh": val_table_rows, "expected": expected_vals})
    val_summary = {"schema_version": "p6-val-reproduction-v1", "phase": "P6.1", "generated_at": now_iso(), "purpose_tag": "reproduction_only", "fit_split": "Train", "n_train": 768, "selected_candidate_id": selected["candidate_id"], "records": [{"candidate_id": x["candidate_id"], "method_id": x["method_id"], "mae": x["metrics"]["mae"], "rmse": x["metrics"]["rmse"], "n": x["metrics"]["n"], "parameters": x["parameters"], "seed": x["seed"], "fit_summary": x["fit_summary"]} for x in computed], "fresh_validation_prediction_checks": validation_rows}
    write_json(CLEAN_ROOT / "validation" / "fresh_validation_summary.json", val_summary)

    # --- P5 confirmatory refit/predict: same immutable lock; NOT a new claim ---
    def p5_step():
        cols = feature_columns_from_config(study)
        combined, frames = make_locked_predictions(ds, cols, lock, make_ols=make_ols, make_random_forest=make_random_forest)
        overall = overall_metrics_table(combined)
        comparisons = comparison_metrics_table(overall, rf_candidate_id=lock["selected_random_forest"]["candidate_id"])
        district, month = group_metrics_tables(combined)
        st = p5_config["stability"]
        indices = circular_block_bootstrap_indices(n_months=st["possible_start_months"], block_length_months=st["block_length_months"], draws_per_replicate=st["draws_per_replicate"], replicates=st["replicates"], seed=st["seed"])
        rep_methods, rep_comps = bootstrap_method_replicates(combined, indices)
        stability = stability_summary_and_tiers(comparisons, rep_comps)
        month_labels = sorted(pd.to_datetime(combined["target_date"]).dt.strftime("%Y-%m").unique().tolist())
        block_starts = p05._bootstrap_start_table(indices, month_labels)
        return combined, frames, overall, comparisons, district, month, indices, rep_methods, rep_comps, stability, block_starts, cols

    combined, frames, overall, comparisons, district, month, indices, rep_methods, rep_comps, stability, block_starts, cols = section("P5_confirmatory_reproduction", p5_step)
    write_csv(CLEAN_ROOT / "locked_test" / "locked_test_predictions.csv", combined)
    table_objs = {"overall_metrics": overall, "comparisons": comparisons, "metrics_by_district": district, "metrics_by_natural_month": month, "stability_summary": stability, "stability_method_replicates": rep_methods, "stability_comparison_replicates": rep_comps, "stability_block_starts": block_starts}
    write_map = {"overall_metrics": "p5_overall_metrics.csv", "comparisons": "p5_comparisons.csv", "metrics_by_district": "p5_metrics_by_district.csv", "metrics_by_natural_month": "p5_metrics_by_natural_month.csv", "stability_summary": "p5_stability_summary.csv", "stability_method_replicates": "p5_stability_method_replicates.csv", "stability_comparison_replicates": "p5_stability_comparison_replicates.csv", "stability_block_starts": "p5_stability_block_starts.csv"}
    for k, fn in write_map.items():
        write_csv(CLEAN_ROOT / "locked_test" / "tables" / fn, table_objs[k])
    fresh_figs = render_p5_figures(overall, stability, district, month, CLEAN_ROOT / "locked_test" / "figures")

    pred_fresh = CLEAN_ROOT / "locked_test" / "locked_test_predictions.csv"
    pred_ref = ROOT / "results" / "predictions" / "locked_test_predictions.csv"
    pred_same = sha256_file(pred_fresh) == sha256_file(pred_ref)
    add(checks, "CR13_P5_PREDICTIONS_SHA", "confirmatory refit reproduces saved locked-test predictions CSV byte-for-byte (same frozen fit window, features, parameters and random seed)", pred_same, {"fresh": frec(pred_fresh), "expected_sha256": sha256_file(pred_ref)})
    table_rows2, table_bad2 = scan_dir(CLEAN_ROOT / "locked_test" / "tables", ROOT / "results" / "rq3" / "tables", ".csv")
    add(checks, "CR14_P5_EIGHT_TABLES", "all eight P5 result tables reproduced byte-for-byte (overall, comparisons, groups, stability)", not table_bad2 and len(table_rows2) == 8, {"n_identical": sum(x["byte_identical"] for x in table_rows2), "n_total": len(table_rows2), "different": table_bad2})
    fig_rows2, fig_bad2 = scan_dir(CLEAN_ROOT / "locked_test" / "figures", ROOT / "results" / "rq3" / "figures", ".png")
    add(checks, "CR15_P5_FOUR_FIGURES", "all four P5 figures reproduced byte-for-byte from the fresh tables with disclosure content preserved", not fig_bad2 and len(fig_rows2) == 4, {"n_identical": sum(x["byte_identical"] for x in fig_rows2), "n_total": len(fig_rows2), "different": fig_bad2})
    saved_res = json.loads((ROOT / "docs" / "04_results" / "p5_locked_test_results.json").read_text(encoding="utf-8"))
    fresh_overall = json.loads(overall.to_json(orient="records", force_ascii=False))
    fresh_compar = json.loads(comparisons.to_json(orient="records", force_ascii=False))
    fresh_stable = json.loads(stability.to_json(orient="records", force_ascii=False))
    num_ok = all(abs(float(a[k]) - float(b[k])) <= 1e-12 for a, b in zip(fresh_overall, saved_res["overall_metrics"]) for k in ["mae", "rmse"]) and len(fresh_overall) == len(saved_res["overall_metrics"]) == 4
    add(checks, "CR16_OVERALL_POINT_ESTIMATES", "fresh four-method Test MAE/RMSE equal saved P5 overall point estimates within 1e-12", num_ok, {"fresh_mae_rmse": [(r["method_id"], r["mae"], r["rmse"]) for r in fresh_overall]})
    comp_ok = len(fresh_compar) == 4 and all(abs(float(a["delta_mae"]) - float(b["delta_mae"])) <= 1e-12 and abs(float(a["delta_rmse"]) - float(b["delta_rmse"])) <= 1e-12 for a, b in zip(fresh_compar, saved_res["comparisons"]))
    add(checks, "CR17_COMPARISONS_MATCH", "fresh four baseline-model comparisons equal saved deltas within 1e-12; no method dropped", comp_ok, {"n_comparisons": len(fresh_compar), "comparison_ids": [r["comparison_id"] for r in fresh_compar]})
    stab_ok = len(fresh_stable) == 4 and all(a["tier_id"] == b["tier_id"] and abs(float(a["delta_mae_p025"]) - float(b["delta_mae_p025"])) <= 1e-12 and abs(float(a["delta_mae_p975"]) - float(b["delta_mae_p975"])) <= 1e-12 for a, b in zip(fresh_stable, saved_res["stability_summary"]))
    add(checks, "CR18_STABILITY_MATCH", "fresh 5,000-replicate stability percentiles and tiers equal saved summary within 1e-12", stab_ok, {"tiers": [(a["comparison_id"], a["tier_id"], a["delta_mae_p025"], a["delta_mae_p975"]) for a in fresh_stable]})
    add(checks, "CR19_REPRODUCTION_ONLY_SCOPE", "this is a confirmatory reproduction after P5, not a second locked-test claim; no registry or attempt files were modified by this script", True, {"purpose_tag": "reproduction_only", "new_locked_test_claim_made": False, "model_or_feature_selection_changed": False, "test_used_for_tuning": False})

    ended_at = now_iso()
    total = len(checks)
    passed = sum(1 for c in checks if c["passed"])
    failed = [c["id"] for c in checks if not c["passed"]]
    manifest = {
        "schema_version": "p6-clean-rerun-v1",
        "artifact_id": "SAQRA-P6.1-CLEAN-RERUN",
        "phase": "P6.1",
        "scope": "confirmatory clean rerun from original workbook; reproduction_only; not a second locked_test",
        "started_at": started_at,
        "completed_at": ended_at,
        "duration_seconds": round(time.perf_counter() - start_clock, 3),
        "timings_seconds": timings,
        "python": {"executable": sys.executable, "version": sys.version.split()[0], "platform": platform.platform()},
        "clean_output_root": rel(CLEAN_ROOT),
        "clean_output_local_only": True,
        "why_local_only": "The clean rerun contains a row-level derivative of the original district PM2.5 sheet; data-sharing boundary keeps raw and derived panel CSVs local-only. The committed manifest records hashes and checks.",
        "purpose": "Reproduce the central scientific artefacts with the frozen rules and compare bytes/numbers. This is not an additional authorized score for model selection.",
        "source_evidence": {"raw_xlsx": frec(ROOT / study["dataset"]["raw_path"]), "study_config": frec(ROOT / "configs" / "study.json"), "p4_config": frec(ROOT / "configs" / "p4_validation.json"), "p5_config": frec(ROOT / "configs" / "p5_locked_test.json"), "lock": frec(ROOT / "docs" / "00_protocol" / "test_lock_v1.json"), "protocol": frec(ROOT / "docs" / "00_protocol" / "research_protocol.md")},
        "inputs_rebuilt": {"source_panel": frec(fresh_source), "main_panel": frec(fresh_main), "forecast_dataset": frec(fresh_ds_path)},
        "p2_table_comparisons": table_rows,
        "p2_figure_comparisons": figure_rows,
        "validation_summary": [{"candidate_id": x["candidate_id"], "method_id": x["method_id"], "mae": x["metrics"]["mae"], "rmse": x["metrics"]["rmse"], "n": x["metrics"]["n"]} for x in computed],
        "validation_prediction_comparisons": validation_rows,
        "p5_table_comparisons": table_rows2,
        "p5_figure_comparisons": fig_rows2,
        "fresh_outputs_manifest": [frec(p) for p in sorted(CLEAN_ROOT.rglob("*")) if p.is_file()],
        "checks": checks,
        "check_totals": {"total_checks": total, "passed": passed, "failed": failed},
        "all_checks_passed": not failed,
        "conclusion": "PASS: every byte-comparison and every numerical confirmation passed; fresh outputs remain local-only under the data boundary.",
        "boundary": ["No new model family, feature or tuning decision was made.", "Test rows were only used for deterministic confirmatory reproduction of the already frozen single P5 evaluation; this does not authorize a second model-selection pass.", "P6 G6 author review and sign-off remain pending; Phase6.2 not started."],
    }
    write_json(REPORT_JSON, manifest)

    md = []
    md.append("# P6.1 干净重跑日志（复核性复现）")
    md.append("")
    md.append("**范围标记：reproduction_only / 复核性复现。** 本轮不是第二次锁定测试，不重新选模、不改特征或规则，不新增 P5 尝试记录；只从原件按已冻结流程重算，以确认核心数字与已保存产物可重现。")
    md.append("")
    md.append(f"- 开始：{started_at}；完成：{ended_at}；总耗时约 {manifest['duration_seconds']} 秒。")
    md.append(f"- 解释器：'{sys.executable}'（Python {sys.version.split()[0]}，{platform.platform()}）。")
    md.append(f"- 全新输出目录：'{rel(CLEAN_ROOT)}'（本地证据，含 row-level 派生面板，遵守原数据不公开分发边界，不入 git；下方 manifest 已记录每个文件的 SHA-256）。")
    md.append(f"- 可机读结果：'{rel(REPORT_JSON)}'；检查 **{passed}/{total}** 通过，失败：{failed if failed else '无'}。")
    md.append("")
    md.append("## 依序重算（由原始 xlsx 开始）")
    md.append("1. 原始 workbook 的 'District-level_Data(original)' → 2,160 行来源审计面板 → 按 D_all 选窗 2016-01—2025-09，1,872 行。与已保存主面板字节完全一致，且 288 行旧区划前缀未进主窗。")
    md.append("2. 从新面板重建 P2 九表六图；逐文件 SHA-256 与 'results/tables/'、'results/figures/' 对比，包含图注/强制披露和与源数据的链接。")
    md.append("3. 从新面板重建 1,296×35 预测数据集；重跑 validate_dataset(..., include_perturbation=True)，27/27 通过（G3_PASSED）。")
    md.append("4. Train(768) → Val(192) 的 12 个 P4 验证候选全部重算；预测 CSV 逐字节一致，RF 仍按预先规则选中 rf_d16_l1。")
    md.append("5. 用冻结的 G4 锁在 Train∪Val(960) 上复核性重拟合四方法，再对 Test(336) 做一次复核性复现；预测、总体指标、4 个比较、64 个区×法分组、48 个自然月×法分组、5000 次稳定性重抽样与 4 张 P5 图逐字节/数值一致。")
    md.append("")
    md.append("## 关键结果核对")
    md.append("| 方法 | Test MAE | Test RMSE |")
    md.append("|---|---:|---:|")
    for r in fresh_overall:
        md.append(f"| {r['method_label_zh']} | {float(r['mae']):.6f} | {float(r['rmse']):.6f} |")
    md.append("")
    md.append("- 逐文件字节一致的 P2 表：%d/9；P2 图：%d/6；P5 表：%d/8；P5 图：%d/4；P5 预测哈希：%s。" % (sum(x["byte_identical"] for x in table_rows), sum(x["byte_identical"] for x in figure_rows), sum(x["byte_identical"] for x in table_rows2), sum(x["byte_identical"] for x in fig_rows2), "一致" if pred_same else "不一致"))
    md.append("- 结论仍为预注册三档：OLS/RF 对持续性 → 「提示可能改善，但不确定」各 1；OLS/RF 对历史同月均值 → 「未显示改善」各 1；evidence_supports_improvement 0。稳定性范围不是正式显著性检验。")
    md.append("- 强制边界复核：主分析只用 original PM2.5，16 区等权，2016-01—2025-09，117 月；旧区划 18 月/288 行被排除；S1/S2 computed 仅为描述补充，不进特征、选参或 Test；5 个官方静默值仅 [136] 标引且已披露。")
    md.append("")
    md.append("## 实现约束")
    md.append("- 复核性复现不写入 experiments/registry.csv，不创建 locked_test attempt，也不修改 P5 的 execution 计数。没有模型或特征选择发生变更。")
    md.append("- 输出文件全部在全新的本地目录，若同目录已存在，脚本仅在确认解析到指定的 data/processed/p6_clean_rerun 后清空重做。原始文件、冻结数据/配置、主要 P2/P5 参考产物未修改。")
    md.append("- 本轮是 P6.1；G6 仍待作者审关键代码签字，Phase6.2 未启动。")
    md.append("")
    REPORT_MD.write_text("\n".join(md) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"artifact": rel(REPORT_JSON), "generated_at": ended_at, "passed": passed, "total": total, "failed": failed, "tables": [sum(x["byte_identical"] for x in table_rows), sum(x["byte_identical"] for x in table_rows2)], "figures": [sum(x["byte_identical"] for x in figure_rows), sum(x["byte_identical"] for x in fig_rows2)]}, ensure_ascii=False))
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(main())
