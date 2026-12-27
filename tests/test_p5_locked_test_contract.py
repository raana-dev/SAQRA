"""P5 locked-test contract: one pre-registered Test scoring pass, via synthetic smoke fixtures."""
from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from PIL import Image
from saqra.data import sha256_file
from saqra.modeling import METHOD_IDS, make_ols, make_random_forest
from saqra.p5_evaluation import (
    COMPARISON_IDS, PREDICTION_COLUMNS, bootstrap_method_replicates,
    circular_block_bootstrap_indices, classify_improvement_tier,
    comparison_metrics_table, get_locked_fit_frame, get_locked_test_frame,
    group_metrics_tables, make_locked_predictions, overall_metrics_table,
    stability_summary_and_tiers,
)
from saqra.p5_plots import render_p5_figures

STATE_PATH = ROOT / "docs/01_tracking/state.json"
CONFIG_PATH = ROOT / "configs/p5_locked_test.json"
LOCK_PATH = ROOT / "docs/00_protocol/test_lock_v1.json"
RESULTS_PATH = ROOT / "docs/04_results/p5_locked_test_results.json"
EXEC_PATH = ROOT / "docs/04_results/p5_locked_test_execution.json"
ATTEMPT_PATH = ROOT / "experiments/p5_locked_test_attempt.json"
REGISTRY_PATH = ROOT / "experiments/registry.csv"


def _load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _synthetic_dataset(lock):
    cols = list(lock["feature_matrix"]["feature_columns"])
    districts = sorted(
        [c.split("_", 1)[1] for c in cols if c.startswith("district_")] + ["Baoshan"]
    )
    rng = np.random.default_rng(7)
    months = list(pd.period_range("2019-01", "2025-09", freq="M"))
    rows = []
    for p in months:
        split = "Test" if p >= pd.Period("2024-01", "M") else ("Val" if p >= pd.Period("2023-01", "M") else "Train")
        for j, d in enumerate(districts):
            y = 30 + 3 * np.sin(2 * np.pi * p.month / 12) + j * 0.07 + rng.normal(0, 0.3)
            fs = {c: 0.0 for c in cols}
            fs["lag1"] = y + rng.normal(0, 0.5)
            fs["lag2"] = y + rng.normal(0, 0.6)
            fs["lag3"] = y + rng.normal(0, 0.7)
            fs["lag12"] = y + rng.normal(0, 0.8)
            fs["mean_lag1_3"] = (fs["lag1"] + fs["lag2"] + fs["lag3"]) / 3.0
            if p.month >= 2:
                fs["month_%02d" % p.month] = 1.0
            if d != "Baoshan":
                fs["district_" + d] = 1.0
            rows.append({"target_date": p.to_timestamp().strftime("%Y-%m-%d"), "district": d, "split": split, "y": float(y), **fs})
    return pd.DataFrame(rows), cols


class P5LockedTestContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = _load(CONFIG_PATH)
        cls.lock = _load(LOCK_PATH)
        cls.state = _load(STATE_PATH)
        cls.dataset, cls.cols = _synthetic_dataset(cls.lock)
        cls.fit = get_locked_fit_frame(cls.dataset, cls.lock)
        cls.test = get_locked_test_frame(cls.dataset, cls.lock)
        cls.combined, cls.frames = make_locked_predictions(
            cls.dataset, cls.cols, cls.lock, make_ols=make_ols, make_random_forest=make_random_forest
        )
        cls.overall = overall_metrics_table(cls.combined)
        cls.comparisons = comparison_metrics_table(cls.overall, rf_candidate_id="rf_d16_l1")
        cls.district, cls.month = group_metrics_tables(cls.combined)
        cls.indices = circular_block_bootstrap_indices(
            n_months=21, block_length_months=3, draws_per_replicate=7, replicates=5000, seed=42
        )
        cls.rep_methods, cls.rep_comparisons = bootstrap_method_replicates(cls.combined, cls.indices)
        cls.stability = stability_summary_and_tiers(cls.comparisons, cls.rep_comparisons)
        cls._tmp = tempfile.TemporaryDirectory(prefix="saqra-p5-synthetic-")
        cls.figs = render_p5_figures(
            cls.overall, cls.stability, cls.district, cls.month, Path(cls._tmp.name)
        )

    @classmethod
    def tearDownClass(cls):
        cls._tmp.cleanup()

    def test_01_config_is_pre_scoring_and_locked_design_complete(self):
        c = self.cfg
        self.assertEqual(c["protocol_version"], "0.3")
        self.assertIs(c["made_before_scoring"], True)
        self.assertIs(c["test_seen"], False)
        self.assertEqual(c["test_lock"]["sha256"], sha256_file(LOCK_PATH))
        self.assertEqual(c["methods"], list(METHOD_IDS))
        self.assertEqual([x["comparison_id"] for x in c["comparison_specs"]], list(COMPARISON_IDS))
        self.assertEqual(c["stability"]["block_length_months"], 3)
        self.assertEqual(c["stability"]["possible_start_months"], 21)
        self.assertEqual(c["stability"]["draws_per_replicate"], 7)
        self.assertEqual(c["stability"]["replicates"], 5000)
        self.assertEqual(c["stability"]["seed"], 42)
        self.assertEqual(c["outputs"]["predictions_combined"]["rows"], 1344)
        self.assertEqual(sum(x["rows"] for x in c["outputs"]["tables"]), 4 + 4 + 64 + 48 + 4 + 20000 + 20000 + 5000)
        self.assertEqual(len(c["outputs"]["tables"]), 8)
        self.assertEqual(len(c["outputs"]["figures"]), 4)
        bad = []
        for rel, expected in self.lock["file_fingerprints"].items():
            if rel == "experiments/registry.csv":
                continue
            if sha256_file(ROOT / rel) != expected["sha256"]:
                bad.append(rel)
        self.assertEqual(bad, [], "all 21 non-registry G4-frozen files must remain unchanged through P5")

    def test_02_synthetic_prediction_contract_and_all_four_methods(self):
        self.assertEqual(self.fit.shape[0], 960)
        self.assertEqual(self.test.shape[0], 336)
        self.assertEqual(self.combined.shape, (1344, 9))
        self.assertEqual(list(self.combined.columns), PREDICTION_COLUMNS)
        for mid in METHOD_IDS:
            f = self.frames[mid]
            self.assertEqual(len(f), 336)
            self.assertEqual(set(f["method"]), {mid})
            self.assertEqual(set(f["split"]), {"Test"})
            self.assertTrue(np.isfinite(f["y_pred"]).all())
            self.assertTrue(np.array_equal(f["y_true"].to_numpy(), self.test["y"].to_numpy()))
        np.testing.assert_allclose(self.frames["persistence"]["y_pred"].to_numpy(), self.test["lag1"].to_numpy(), rtol=0, atol=0)
        # The fixed historical same-month mean is defined from the 960-row fit only.
        for (d, m), sub in self.test.assign(natural_month=pd.to_datetime(self.test["target_date"]).dt.month).groupby(["district", "natural_month"]):
            expect = self.fit.assign(natural_month=pd.to_datetime(self.fit["target_date"]).dt.month).loc[
                lambda z: z["district"].eq(d) & z["natural_month"].eq(m), "y"
            ].mean()
            got = self.frames["historical_same_month_mean"].loc[sub.index, "y_pred"].to_numpy()
            np.testing.assert_allclose(got, expect, rtol=1e-12, atol=1e-12)
        self.assertTrue(np.allclose(self.combined["abs_error"], np.abs(self.combined["residual_true_minus_pred"])))
        self.assertTrue(np.allclose(self.combined["squared_error"], np.square(self.combined["residual_true_minus_pred"])))

    def test_03_overall_and_comparison_metrics_recompute(self):
        self.assertEqual(self.overall["method_id"].tolist(), list(METHOD_IDS))
        self.assertEqual(self.overall["n"].unique().tolist(), [336])
        for _, r in self.overall.iterrows():
            s = self.combined.loc[self.combined["method"].eq(r["method_id"])]
            err = s["y_true"].to_numpy(dtype=float) - s["y_pred"].to_numpy(dtype=float)
            self.assertAlmostEqual(float(r["mae"]), float(np.mean(np.abs(err))), places=12)
            self.assertAlmostEqual(float(r["rmse"]), float(np.sqrt(np.mean(err ** 2))), places=12)
        self.assertEqual(self.comparisons["comparison_id"].tolist(), list(COMPARISON_IDS))
        for _, r in self.comparisons.iterrows():
            self.assertAlmostEqual(r["delta_mae"], r["baseline_mae"] - r["model_mae"], places=12)
            self.assertAlmostEqual(r["delta_rmse"], r["baseline_rmse"] - r["model_rmse"], places=12)
            self.assertAlmostEqual(r["relative_mae_improvement_pct"], r["delta_mae"] / r["baseline_mae"] * 100.0, places=10)
            self.assertAlmostEqual(r["relative_rmse_improvement_pct"], r["delta_rmse"] / r["baseline_rmse"] * 100.0, places=10)
        self.assertEqual(self.district.shape, (64, 8))
        self.assertEqual(self.month.shape, (48, 8))
        self.assertTrue((self.district["n_rows"] == 21).all())
        self.assertEqual(sorted(self.month["n_rows"].unique().tolist()), [16, 32])
        self.assertEqual(sorted(self.month["n_months"].unique().tolist()), [1, 2])

    def test_04_bootstrap_contract_quantiles_and_tiers(self):
        ind = self.indices
        self.assertEqual(ind.shape, (5000, 21))
        self.assertTrue(((ind >= 0) & (ind < 21)).all())
        starts = ind.reshape(5000, 7, 3)[:, :, 0]
        for rep in [0, 1, 4999]:
            for k in range(21):
                self.assertEqual(int(ind[rep, k]), (int(starts[rep, k // 3]) + k % 3) % 21)
        again = circular_block_bootstrap_indices(n_months=21, block_length_months=3, draws_per_replicate=7, replicates=5000, seed=42)
        self.assertTrue(np.array_equal(ind, again))
        self.assertEqual(self.rep_methods.shape[0], 20000)
        self.assertEqual(self.rep_comparisons.shape[0], 20000)
        for cid in COMPARISON_IDS:
            rr = self.stability.loc[self.stability["comparison_id"].eq(cid)].iloc[0]
            sub = self.rep_comparisons.loc[self.rep_comparisons["comparison_id"].eq(cid)]
            for col, src, prob in [("delta_mae_p025", "delta_mae", .025), ("delta_mae_p975", "delta_mae", .975), ("delta_rmse_p025", "delta_rmse", .025), ("delta_rmse_p975", "delta_rmse", .975)]:
                self.assertAlmostEqual(float(rr[col]), float(np.quantile(sub[src].to_numpy(dtype=float), prob, method="linear")), places=12)
            self.assertEqual(rr["tier_id"], classify_improvement_tier(rr, float(rr["delta_mae_p025"]))["tier_id"])
        c1 = classify_improvement_tier({"delta_mae": 1.0, "delta_rmse": 1.0}, 0.1)
        self.assertEqual(c1["tier_id"], "evidence_supports_improvement")
        c2 = classify_improvement_tier({"delta_mae": 1.0, "delta_rmse": 1.0}, 0.0)
        self.assertEqual(c2["tier_id"], "possible_improvement_uncertain")
        c3 = classify_improvement_tier({"delta_mae": 1.0, "delta_rmse": -1.0}, 0.0)
        self.assertEqual(c3["tier_id"], "no_improvement_shown")
        self.assertTrue(c3["metrics_directions_conflict"])
        self.assertEqual(classify_improvement_tier({"delta_mae": -1.0, "delta_rmse": -1.0}, 0.2)["tier_id"], "no_improvement_shown")

    def test_05_synthetic_figures_are_four_pngs(self):
        want = [x["path"].split("/")[-1] for x in self.cfg["outputs"]["figures"]]
        self.assertEqual([p.name for p in self.figs], want)
        self.assertEqual(len(want), 4)
        for p in self.figs:
            self.assertTrue(p.is_file())
            self.assertGreater(p.stat().st_size, 10000)
            with Image.open(p) as im:
                self.assertEqual(im.size, (1800, 1300))
                self.assertEqual(im.format, "PNG")

    def test_06_final_locked_test_evidence_gate_and_ledger(self):
        self.assertTrue(RESULTS_PATH.is_file(), "P5 locked-test results not yet executed")
        res = _load(RESULTS_PATH)
        ex = _load(EXEC_PATH)
        attempt = _load(ATTEMPT_PATH)
        self.assertIs(res["test_seen"], True)
        self.assertEqual(res["gate_assessment"]["outcome"], "G5_PASSED")
        t = res["check_totals"]
        self.assertEqual((t["total_checks"], t["passed"], t["failed"]), (27, 27, []))
        self.assertTrue(all(c["passed"] for c in res["checks"]))
        self.assertEqual(res["check_scope_note"], "27 recovered artifact-only postchecks. The 18 live-run preflight checks were not persisted as individual objects and are not counted here.")
        self.assertEqual(res["recovery"]["original_command_exit_code"], 1)
        self.assertIs(res["recovery"]["no_second_scoring_pass"], True)
        self.assertEqual(res["recovery"]["recovered_postcheck_total"], 27)
        self.assertEqual(res["recovery"]["record"]["sha256"], sha256_file(ROOT / res["recovery"]["record"]["path"]))
        rec = _load(ROOT / res["recovery"]["record"]["path"])
        self.assertEqual(rec["status"], "RECOVERED_ARTIFACT_ONLY_VALIDATION")
        self.assertEqual(rec["validation"]["postcheck_totals"], {"total_checks": 27, "passed": 27, "failed": []})
        self.assertEqual(rec["validation"]["scoring_passes"], 1)
        self.assertEqual(rec["validation"]["locked_test_registry_rows"], 4)
        self.assertEqual(rec["validation"]["fingerprint_audit"]["matched"], 21)
        self.assertEqual(rec["validation"]["fingerprint_audit"]["changed"], ["experiments/registry.csv"])
        self.assertEqual(rec["correction"]["lines_changed"], [274, 275])
        self.assertIs(rec["correction"]["only_postcheck_predicate_changed"], True)
        for key in ("model_fit_called", "prediction_recomputed", "bootstrap_resampled"):
            self.assertIs(rec["correction"][key], False)
        self.assertTrue(res["gate_assessment"]["all_conditions_passed"])
        self.assertEqual(set(res["gate_assessment"]["conditions"].values()), {True})
        self.assertEqual(ex["execution_index"], 1)
        self.assertEqual(ex["locked_test_runs_allowed"], 1)
        self.assertEqual(ex["locked_test_runs_completed"], 1)
        self.assertIs(ex["test_seen"], True)
        self.assertIs(ex["single_scoring_batch"], True)
        self.assertEqual(ex["scoring_passes"], 1)
        self.assertEqual(len(ex["run_records"]), 4)
        self.assertEqual(attempt["allowed_locked_test_scoring_passes"], 1)
        reg = pd.read_csv(REGISTRY_PATH, dtype=str, keep_default_na=False)
        locked = reg.loc[reg["stage"] == "locked_test"]
        self.assertEqual(len(reg), 16)
        self.assertEqual(len(locked), 4)
        self.assertEqual(set(locked["model"]), set(METHOD_IDS))
        self.assertTrue(locked["worktree_dirty"].eq("0").all())
        self.assertEqual(locked["git_commit"].nunique(), 1)
        self.assertEqual(locked["git_commit"].iloc[0], ex["clean_git_commit"])
        self.assertEqual(set(locked["run_id"]), set(ex["run_ids"]))
        combined = pd.read_csv(ROOT / res["outputs"]["predictions"]["path"])
        self.assertEqual(len(combined), 1344)
        self.assertEqual(list(combined.columns), PREDICTION_COLUMNS)
        self.assertEqual(sha256_file(ROOT / res["outputs"]["predictions"]["path"]), res["outputs"]["predictions"]["sha256"])
        got = overall_metrics_table(combined).set_index("method_id")
        want = pd.DataFrame(res["overall_metrics"]).set_index("method_id")
        for mid in METHOD_IDS:
            self.assertAlmostEqual(float(got.loc[mid, "mae"]), float(want.loc[mid, "mae"]), places=10)
            self.assertAlmostEqual(float(got.loc[mid, "rmse"]), float(want.loc[mid, "rmse"]), places=10)
            # The frozen results JSON stores ten decimals; recomputation is full precision.
            self.assertLess(abs(float(got.loc[mid, "mae"]) - float(want.loc[mid, "mae"])), 1e-9)
            self.assertLess(abs(float(got.loc[mid, "rmse"]) - float(want.loc[mid, "rmse"])), 1e-9)
        self.assertEqual(len(res["outputs"]["tables"]), 8)
        self.assertEqual(len(res["outputs"]["figures"]), 4)
        self.assertTrue(all((ROOT / x["path"]).is_file() for x in res["outputs"]["tables"]))
        self.assertTrue(all((ROOT / x["path"]).is_file() for x in res["outputs"]["figures"]))
        self.assertEqual([x["path"] for x in res["post_run_fingerprint_changes"]], ["experiments/registry.csv"])
        self.assertEqual(res["recovery"]["post_scoring_presentation_repair"]["changed_analysis_logic"], False)
        self.assertEqual(res["recovery"]["post_scoring_presentation_repair"]["tables_or_predictions_changed"], False)

    def test_07_final_state_g5_closed_and_p6_phase6_1_in_progress(self):
        self.assertEqual(self.state["current_phase"], "P6")
        p5 = self.state["phases"]["P5"]
        p6 = self.state["phases"]["P6"]
        self.assertEqual(p5["status"], "done")
        self.assertEqual(p5["gate_status"], "passed")
        self.assertTrue(p5["evidence"])
        self.assertEqual(p6["status"], "in_progress")
        self.assertEqual(p6["gate_status"], "pending")
        self.assertTrue(p6["evidence"])
        self.assertEqual(self.state["blocked_by"], [])
        self.assertEqual(self.state["awaiting_student"], [])
        self.assertTrue((ROOT / "docs/01_tracking/gates/G5.md").is_file())
        self.assertTrue((ROOT / "docs/04_results/rq3_findings.md").is_file())
        self.assertTrue((ROOT / "docs/04_results/p5_validation_report.md").is_file())


if __name__ == "__main__":
    unittest.main()
