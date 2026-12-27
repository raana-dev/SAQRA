"""P4 validation contract: 12 logged runs, nine RF candidates, lock evidence, author-only G4."""
from __future__ import annotations

import json
import math
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from saqra.data import load_config, sha256_file  # noqa: E402
from saqra.experiment_log import REGISTRY_COLUMNS  # noqa: E402
from saqra.forecast_data import allowed_feature_columns, read_forecast_dataset  # noqa: E402
from saqra.modeling import (  # noqa: E402
    METHOD_IDS,
    RF_GRID_DEPTHS,
    RF_GRID_MIN_LEAVES,
    RF_N_ESTIMATORS,
    RF_RANDOM_STATE,
    rf_candidate_id,
)

P4_PATH = ROOT / "docs/04_results/p4_validation.json"
LEAK_PATH = ROOT / "docs/04_results/p4_leakage_recheck.json"
LOCK_JSON_PATH = ROOT / "docs/00_protocol/test_lock_v1.json"
LOCK_MD_PATH = ROOT / "docs/00_protocol/test_lock_v1.md"
STATE_PATH = ROOT / "docs/01_tracking/state.json"
PRED_COLUMNS = [
    "target_date",
    "district",
    "split",
    "method",
    "y_true",
    "y_pred",
    "residual_true_minus_pred",
    "abs_error",
    "squared_error",
]
EXPECTED_METHOD_METRICS = {
    "persistence": (5.723958333333333, 7.160001745809843),
    "historical_same_month_mean": (3.9009114583333333, 4.615248376645075),
    "ols": (2.452511701799716, 3.03133792646314),
    "rf_d16_l1": (4.6091348857383565, 5.4300295792109115),
}


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _metrics(frame: pd.DataFrame) -> tuple[float, float]:
    err = frame["y_true"].to_numpy(dtype=float) - frame["y_pred"].to_numpy(dtype=float)
    return float(np.mean(np.abs(err))), float(np.sqrt(np.mean(err ** 2)))


class P4ValidationContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config()
        cls.p4 = _read_json(P4_PATH)
        cls.leak = _read_json(LEAK_PATH)
        cls.lock = _read_json(LOCK_JSON_PATH)
        cls.state = _read_json(STATE_PATH)
        cls.forecast = read_forecast_dataset()
        cls.val = cls.forecast[cls.forecast["split"] == "Val"].reset_index(drop=True)
        cls.registry = pd.read_csv(
            ROOT / "experiments/registry.csv", dtype=str, keep_default_na=False
        )
        cls.entries = cls.p4["runs"]["entries"]
        cls.pred = {}
        cls.metrics = {}
        cls.run_json = {}
        for entry in cls.entries:
            key = entry["candidate_id"]
            frame = pd.read_csv(
                ROOT / entry["predictions"]["path"],
                dtype={"target_date": str, "district": str, "split": str, "method": str},
            )
            cls.pred[key] = frame
            cls.metrics[key] = _metrics(frame)
            cls.run_json[key] = _read_json(ROOT / entry["run_json"]["path"])

    def test_validation_evidence_counts_scope_and_gate(self):
        p = self.p4
        self.assertEqual(p["phase"], "P4")
        self.assertEqual(p["protocol_version"], "0.3")
        self.assertIs(p["validation_only"], True)
        self.assertIs(p["test_seen"], False)
        self.assertIs(p["test_metrics_computed"], False)
        self.assertIs(p["design"]["test_evaluated"], False)
        self.assertEqual(p["check_totals"], {"total_checks": 21, "passed": 21, "failed": []})
        self.assertEqual(p["validation_assessment"]["outcome"], "P4_VALIDATION_PASSED")
        self.assertTrue(p["validation_assessment"]["all_checks_passed"])
        self.assertTrue(all(c["passed"] for c in p["checks"]))
        self.assertEqual(
            [c["id"] for c in p["checks"]],
            [
                "V01_DATASET_SHA",
                "V02_FEATURES_31",
                "V03_SPLIT_SIZES",
                "V04_LEAKAGE_RECHECK",
                "V05_PERTURBATION_NONE",
                "V06_RUN_COUNT",
                "V07_REGISTRY_COLUMNS",
                "V08_RUN_IDS",
                "V09_PREDICTION_ROWS",
                "V10_METRICS_RECOMPUTE",
                "V11_PERSISTENCE",
                "V12_HSM",
                "V13_RF_GRID",
                "V14_SELECTION",
                "V15_ALL_FOUR",
                "V16_VAL_ONLY",
                "V17_COMPARISON_ARITHMETIC",
                "V18_CONFIG_SHA_ROWS",
                "V19_WIP_MARKED",
                "V20_ENV_PIN",
                "V21_LOCK_NOT_ASSERTED",
            ],
        )
        gate = p["gate_assessment"]
        self.assertEqual(gate["outcome"], "G4_AWAITING_AUTHOR_SIGNOFF")
        self.assertIs(gate["agent_can_sign"], False)
        self.assertIs(gate["blocked"], True)
        self.assertIn("G4", p["scope"])
        self.assertEqual(p["design"]["fit_split"], "Train")
        self.assertEqual(p["design"]["evaluate_split"], "Val")
        self.assertEqual(p["design"]["fit_rows"], 768)
        self.assertEqual(p["design"]["evaluate_rows"], 192)
        self.assertEqual(p["design"]["n_features"], 31)
        self.assertIs(p["design"]["all_four_methods_entered_final_test"], True)
        self.assertEqual(p["check_totals"]["passed"], 21)
        self.assertFalse(any(c["id"].startswith("TEST") for c in p["checks"]))

    def test_input_fingerprints_and_validation_code_snapshot(self):
        p = self.p4
        expected = {
            "protocol": "docs/00_protocol/research_protocol.md",
            "study_config": "configs/study.json",
            "p4_config": "configs/p4_validation.json",
            "forecast_dataset": "data/processed/forecast_dataset.csv",
            "main_panel": "data/processed/pm25_panel.csv",
        }
        self.assertEqual(set(p["inputs"]), set(expected))
        for key, rel in expected.items():
            rec = p["inputs"][key]
            target = ROOT / rel
            self.assertEqual(rec["path"], rel)
            self.assertEqual(rec["sha256"], sha256_file(target))
            self.assertEqual(rec["bytes"], target.stat().st_size)
        f = p["fingerprints"]
        self.assertEqual(f["p4_config_sha256"], sha256_file(ROOT / "configs/p4_validation.json"))
        self.assertEqual(f["dataset_version"], "saqra-forecast-dataset-v1")
        self.assertEqual(f["feature_version"], "saqra-forecast-features-v1")
        self.assertEqual(
            f["split_version"],
            "forecast_split_manifest:" + sha256_file(ROOT / "docs/05_data/forecast_split_manifest.json"),
        )
        self.assertEqual(len(f["feature_definition_sha256"]), 64)
        for req, rec in f["code_fingerprints"].items():
            self.assertEqual(rec["path"], req)
            target = ROOT / req
            self.assertTrue(target.exists())
            if req == "requirements.txt":
                # The validation snapshot predates the post-run environment-pin edit.
                self.assertEqual(rec["bytes"], 138)
                self.assertEqual(rec["sha256"], "686ea787ce3003f570d44c3b4cc99b6dd3c5609f1c262f5ae290dd60d9a5ade3")
                self.assertNotEqual(rec["sha256"], sha256_file(target))
                text = target.read_text(encoding="utf-8")
                self.assertIn("scikit-learn==1.8.0", text)
            else:
                self.assertEqual(rec["bytes"], target.stat().st_size)
                self.assertEqual(rec["sha256"], sha256_file(target))

    def test_registry_columns_and_twelve_immutable_validation_runs(self):
        reg = self.registry
        self.assertEqual(list(reg.columns), list(REGISTRY_COLUMNS))
        self.assertEqual(len(reg), 16)
        self.assertEqual(reg["run_id"].nunique(), 16)
        val = reg[reg["stage"] == "validation"].reset_index(drop=True)
        self.assertEqual(len(val), 12)
        self.assertEqual(set(val["stage"]), {"validation"})
        self.assertEqual(set(val["status"]), {"success"})
        self.assertEqual(set(val["phase"]), {"P4"})
        self.assertTrue((val["worktree_dirty"] == "1").all())
        self.assertTrue((val["git_commit"] == "81d6d877e6853ec43ee46ed3205e23ffd9ac2e84").all())
        locked = reg[reg["stage"] == "locked_test"]
        self.assertEqual(len(locked), 4)
        self.assertEqual(set(locked["phase"]), {"P5"})
        self.assertEqual(set(locked["status"]), {"success"})
        self.assertTrue((locked["worktree_dirty"] == "0").all())
        self.assertEqual(
            set(val["run_id"]),
            {e["run_id"] for e in self.entries},
        )
        self.assertEqual(len(list((ROOT / "experiments/runs").iterdir())), 16)
        for e in self.entries:
            rd = ROOT / e["run_dir"]
            for name in [
                "run.json", "parameters.json", "config_snapshot.json", "data_fingerprint.json",
                "git_state.json", "environment.json", "command.txt", "log.txt",
                "fit_summary.json", "metrics.json", "predictions.csv",
            ]:
                self.assertTrue((rd / name).is_file(), f"missing {name} in {rd}")
            for rec_key in ["run_json", "metrics_json", "predictions"]:
                rec = e[rec_key]
                self.assertEqual(rec["sha256"], sha256_file(ROOT / rec["path"]))
                self.assertEqual(rec["bytes"], (ROOT / rec["path"]).stat().st_size)
            rj = self.run_json[e["candidate_id"]]
            self.assertEqual(rj["stage"], "validation")
            self.assertEqual(rj["status"], "success")
            self.assertEqual(rj["phase"], "P4")
            self.assertIs(rj["git"]["wip"], True)
            self.assertEqual(rj["run_id"], e["run_id"])
            self.assertEqual(rj["metrics"]["split"], "Val")
            self.assertIs(rj["metrics"]["test_evaluated"], False)
            self.assertIs(rj["metrics"]["validation_only"], True)
            self.assertEqual(rj["environment"]["python"], "3.12.14")
            self.assertEqual(rj["environment"]["scikit-learn"], "1.8.0")
            self.assertEqual(rj["seed"], 42 if e["method_id"] == "random_forest" else None)
            row = val.set_index("run_id").loc[e["run_id"]]
            self.assertEqual(json.loads(row["metrics_json"]), rj["metrics"])
            self.assertEqual(row["predictions_path"], e["predictions"]["path"])

    def test_predictions_are_val_only_192_rows_and_metrics_recompute(self):
        self.assertEqual(
            list(self.pred["persistence"].columns),
            PRED_COLUMNS,
        )
        truth = {
            (r.target_date, r.district): float(r.y)
            for r in self.val.itertuples(index=False)
        }
        self.assertEqual(len(truth), 192)
        for e in self.entries:
            key = e["candidate_id"]
            frame = self.pred[key]
            self.assertEqual(len(frame), 192)
            self.assertEqual(frame.duplicated(["target_date", "district"]).sum(), 0)
            self.assertEqual(set(frame["split"]), {"Val"})
            self.assertEqual(set(frame["method"]), {key})
            self.assertEqual(len(frame["target_date"].unique()), 12)
            self.assertEqual(frame["district"].nunique(), 16)
            self.assertEqual(
                set(zip(frame["target_date"], frame["district"])),
                set(truth),
            )
            for i, r in frame.iterrows():
                self.assertAlmostEqual(r["y_true"], truth[(r["target_date"], r["district"])], places=12)
                resid = r["y_true"] - r["y_pred"]
                self.assertAlmostEqual(r["residual_true_minus_pred"], resid, places=10)
                self.assertAlmostEqual(r["abs_error"], abs(resid), places=10)
                self.assertAlmostEqual(r["squared_error"], resid * resid, places=10)
            self.assertTrue(np.isfinite(frame[["y_true", "y_pred", "abs_error"]].to_numpy()).all())
            mae, rmse = _metrics(frame)
            self.assertAlmostEqual(mae, self.run_json[key]["metrics"]["mae"], places=12)
            self.assertAlmostEqual(rmse, self.run_json[key]["metrics"]["rmse"], places=12)
            self.assertEqual(self.run_json[key]["metrics"]["n"], 192)
        for key, (mae, rmse) in EXPECTED_METHOD_METRICS.items():
            self.assertAlmostEqual(self.metrics[key][0], mae, places=12)
            self.assertAlmostEqual(self.metrics[key][1], rmse, places=12)

    def test_all_nine_rf_candidates_recorded_and_selection_rule_reapplied(self):
        grid = self.p4["rf_grid"]
        expected_ids = [
            rf_candidate_id(depth, leaf)
            for depth in RF_GRID_DEPTHS
            for leaf in RF_GRID_MIN_LEAVES
        ]
        self.assertEqual(len(grid), 9)
        self.assertEqual({c["candidate_id"] for c in grid}, set(expected_ids))
        self.assertEqual(RF_N_ESTIMATORS, 500)
        self.assertEqual(RF_RANDOM_STATE, 42)
        for c in grid:
            self.assertEqual(c["n_estimators"], 500)
            self.assertEqual(c["random_state"], 42)
            self.assertEqual(c["n_train"], 768)
            self.assertEqual(c["n_val"], 192)
            mae, rmse = self.metrics[c["candidate_id"]]
            self.assertAlmostEqual(c["val_mae"], mae, places=12)
            self.assertAlmostEqual(c["val_rmse"], rmse, places=12)
        ranked = sorted(
            grid,
            key=lambda c: (
                c["val_mae"],
                c["val_rmse"],
                -c["min_samples_leaf"],
                math.inf if c["max_depth"] is None else c["max_depth"],
            ),
        )
        self.assertEqual([c["candidate_id"] for c in ranked], [c["candidate_id"] for c in sorted(grid, key=lambda x: x["selection_rank"])])
        self.assertEqual([c["candidate_id"] for c in ranked], self.p4["selected_rf"]["ranking"])
        for i, c in enumerate(ranked, start=1):
            self.assertEqual(c["selection_rank"], i)
            self.assertEqual(c["selected"], i == 1)
        chosen = ranked[0]
        self.assertEqual(chosen["candidate_id"], "rf_d16_l1")
        self.assertEqual((chosen["max_depth"], chosen["min_samples_leaf"]), (16, 1))
        sr = self.p4["selected_rf"]
        self.assertEqual(sr["candidate_id"], "rf_d16_l1")
        self.assertEqual(sr["max_depth"], 16)
        self.assertEqual(sr["min_samples_leaf"], 1)
        self.assertEqual(sr["n_estimators"], 500)
        self.assertEqual(sr["random_state"], 42)
        self.assertEqual(sr["selection_key"], [chosen["val_mae"], chosen["val_rmse"], -1, 16])
        self.assertEqual(len(self.p4["method_validation"]), 4)
        self.assertEqual(
            {m["method_id"] for m in self.p4["method_validation"]},
            set(METHOD_IDS),
        )

    def test_csv_tables_match_json_comparisons_and_deltas(self):
        mv = pd.read_csv(ROOT / "docs/04_results/p4_method_validation.csv", keep_default_na=False)
        self.assertEqual(len(mv), 4)
        self.assertEqual(
            list(mv.columns),
            ["method_id", "method_label_zh", "candidate_id", "n", "mae", "rmse", "validation_only"],
        )
        self.assertEqual(set(mv["method_id"]), set(METHOD_IDS))
        for row in mv.to_dict("records"):
            cand = row["candidate_id"]
            self.assertEqual(int(row["n"]), 192)
            self.assertEqual(row["validation_only"], True)
            self.assertAlmostEqual(float(row["mae"]), self.metrics[cand][0], places=12)
            self.assertAlmostEqual(float(row["rmse"]), self.metrics[cand][1], places=12)
        grid_csv = pd.read_csv(ROOT / "docs/04_results/p4_rf_grid.csv", keep_default_na=False)
        self.assertEqual(len(grid_csv), 9)
        self.assertEqual(set(grid_csv["candidate_id"]), {c["candidate_id"] for c in self.p4["rf_grid"]})
        self.assertEqual(int(grid_csv["selection_rank"].min()), 1)
        self.assertEqual(int(grid_csv["selection_rank"].max()), 9)
        self.assertEqual(int(grid_csv["selected"].astype(str).str.lower().eq("true").sum()), 1)

        comps = self.p4["comparisons"]
        self.assertEqual(len(comps), 4)
        pairs = {(c["model_id"], c["baseline_id"]) for c in comps}
        self.assertEqual(
            pairs,
            {
                ("ols", "persistence"),
                ("ols", "historical_same_month_mean"),
                ("random_forest", "persistence"),
                ("random_forest", "historical_same_month_mean"),
            },
        )
        for c in comps:
            model_mae, model_rmse = self.metrics[c["candidate_id"]]
            base_mae, base_rmse = self.metrics[c["baseline_id"]]
            self.assertAlmostEqual(c["model_mae"], model_mae, places=12)
            self.assertAlmostEqual(c["model_rmse"], model_rmse, places=12)
            self.assertAlmostEqual(c["baseline_mae"], base_mae, places=12)
            self.assertAlmostEqual(c["baseline_rmse"], base_rmse, places=12)
            self.assertAlmostEqual(c["delta_mae"], base_mae - model_mae, places=12)
            self.assertAlmostEqual(c["delta_rmse"], base_rmse - model_rmse, places=12)
            self.assertAlmostEqual(c["relative_mae_improvement_pct"], (base_mae - model_mae) / base_mae * 100.0, places=10)
            self.assertAlmostEqual(c["relative_rmse_improvement_pct"], (base_rmse - model_rmse) / base_rmse * 100.0, places=10)
            self.assertIn("Validation-only", c["note"])
            self.assertIn("not a formal significance claim", c["note"])
        csv_comps = pd.read_csv(ROOT / "docs/04_results/p4_validation_comparisons.csv", keep_default_na=False)
        self.assertEqual(set(csv_comps["model_id"]), {"ols", "random_forest"})
        self.assertEqual(len(csv_comps), 4)
        comp_by_pair = {(c["model_id"], c["baseline_id"]): c for c in comps}
        self.assertEqual(set(zip(csv_comps["model_id"], csv_comps["baseline_id"])), set(comp_by_pair))
        for row in csv_comps.to_dict("records"):
            c = comp_by_pair[(row["model_id"], row["baseline_id"])]
            for field in ["model_mae", "baseline_mae", "delta_mae", "relative_mae_improvement_pct", "model_rmse", "baseline_rmse", "delta_rmse", "relative_rmse_improvement_pct"]:
                self.assertAlmostEqual(float(row[field]), c[field], places=10)

    def test_leakage_recheck_27_of_27_and_no_test_read_scoring(self):
        lk = self.leak
        self.assertEqual(lk["check_totals"]["total_checks"], 27)
        self.assertEqual(lk["check_totals"]["passed"], 27)
        self.assertEqual(lk["check_totals"]["failed"], [])
        self.assertTrue(all(c["passed"] for c in lk["checks"]))
        self.assertEqual(lk["gate_assessment"]["outcome"], "G3_PASSED")
        self.assertTrue(lk["gate_assessment"]["all_conditions_passed"])
        self.assertFalse(lk["gate_assessment"]["blocked"])
        sm = lk["summary"]["perturbation"]
        self.assertEqual(sm["cutoffs_tested"], 81)
        self.assertEqual(sm["feature_cells_compared"], 40176)
        self.assertEqual(sm["feature_cells_changed"], 0)
        self.assertEqual(sm["future_cutoffs_with_feature_change"], 80)
        self.assertEqual(sm["future_feature_cells_changed"], 242176)
        self.assertEqual(lk["check_totals"], self.p4["leakage_recheck"]["check_totals"])
        self.assertEqual(lk["gate_assessment"]["outcome"], self.p4["leakage_recheck"]["outcome"])
        self.assertEqual(sha256_file(LEAK_PATH), self.p4["leakage_recheck"]["sha256"])
        self.assertIs(self.p4["test_seen"], False)
        locked = self.registry[self.registry["stage"] == "locked_test"]
        self.assertEqual(len(locked), 4)
        self.assertEqual(set(locked["phase"]), {"P5"})
        for e in self.entries:
            frame = self.pred[e["candidate_id"]]
            self.assertTrue(frame["target_date"].str.startswith("2023-").all())
            self.assertTrue((pd.to_datetime(frame["target_date"]).dt.month.isin(range(1, 13))).all())
        # No per-method record claims to include Test rows, and the report states Test not run.
        for m in self.p4["method_validation"]:
            self.assertIs(m["validation_only"], True)
        report = (ROOT / "docs/04_results/p4_validation_report.md").read_text(encoding="utf-8")
        self.assertIn("G4", report)
        self.assertIn("locked_test", report)

    def test_p4_outputs_exist_and_locked_hashes_are_current(self):
        for rec in self.p4["outputs"]:
            path = ROOT / rec["path"]
            self.assertTrue(path.is_file(), rec["path"])
            self.assertEqual(sha256_file(path), rec["sha256"])
            self.assertEqual(path.stat().st_size, rec["bytes"])
        self.assertEqual({r["path"] for r in self.p4["outputs"]}, {
            "docs/04_results/p4_rf_grid.csv",
            "docs/04_results/p4_method_validation.csv",
            "docs/04_results/p4_validation_comparisons.csv",
            "docs/04_results/p4_validation_report.md",
            "docs/04_results/p4_leakage_recheck.json",
        })
        for rel in ["p4_validation.json", "p4_validation_report.md", "p4_rf_grid.csv", "p4_method_validation.csv", "p4_validation_comparisons.csv", "p4_leakage_recheck.json"]:
            self.assertTrue((ROOT / "docs/04_results" / rel).exists())
        for rel in ["src/saqra/modeling.py", "src/saqra/experiment_log.py", "scripts/p04_validate_models.py"]:
            self.assertTrue((ROOT / rel).exists())

    def test_state_records_p4_done_after_author_g4_with_p6_phase6_1_in_progress(self):
        st = self.state
        self.assertEqual(st["current_phase"], "P6")
        self.assertEqual(st["protocol_version"], "0.3")
        p4 = st["phases"]["P4"]
        p5 = st["phases"]["P5"]
        self.assertEqual(p4["status"], "done")
        self.assertEqual(p4["gate_status"], "passed")
        self.assertTrue(p4["evidence"])
        for rel in p4["evidence"]:
            self.assertTrue((ROOT / rel).exists(), rel)
        self.assertEqual(p5["status"], "done")
        self.assertEqual(p5["gate_status"], "passed")
        self.assertTrue(p5["evidence"])
        self.assertEqual(st["phases"]["P6"]["status"], "in_progress")
        self.assertEqual(st["phases"]["P6"]["gate_status"], "pending")
        self.assertTrue(st["phases"]["P6"]["evidence"])
        self.assertEqual(st["blocked_by"], [])
        self.assertEqual(st["awaiting_student"], [])
        g4 = [s for s in st["signoffs"] if s["id"] == "G4-test-lock"][0]
        self.assertEqual(g4["status"], "confirmed")
        self.assertEqual(g4["required_by"], "author")
        self.assertIs(g4["author_confirmed"], True)
        self.assertEqual(g4["confirmed_by"], "author")
        self.assertEqual(g4["confirmed_at"], "2026-12-27T18:23:02+08:00")
        self.assertTrue((ROOT / g4["expected_record"]).is_file())
        self.assertTrue((ROOT / g4["record"]).is_file())

    def test_signed_test_lock_is_complete_and_author_confirmed(self):
        lk = self.lock
        self.assertEqual(lk["status"], "author_confirmed")
        self.assertEqual(lk["protocol_version"], "0.3")
        self.assertEqual(lk["protocol_sha256"], sha256_file(ROOT / "docs/00_protocol/research_protocol.md"))
        self.assertIs(lk["test_seen"], False)
        self.assertIs(lk["author_confirmation"]["author_confirmed"], True)
        self.assertEqual(lk["author_confirmation"]["status"], "confirmed")
        self.assertEqual(lk["author_confirmation"]["required_by"], "author")
        self.assertEqual(lk["author_confirmation"]["confirmed_by"], "author")
        self.assertEqual(lk["author_confirmation"]["confirmed_at"], "2026-12-27T18:23:02+08:00")
        self.assertTrue(LOCK_MD_PATH.is_file())
        lock_md = LOCK_MD_PATH.read_text(encoding="utf-8")
        self.assertIn("author_confirmed", lock_md)
        self.assertIn("作者已确认", lock_md)
        self.assertNotIn("待作者", lock_md)
        self.assertEqual(lk["test_window"]["start"], "2024-01-01")
        self.assertEqual(lk["test_window"]["end"], "2025-09-01")
        self.assertEqual(lk["test_window"]["months"], 21)
        self.assertEqual(lk["test_window"]["rows"], 336)
        self.assertEqual(lk["final_fit"]["start"], "2019-01-01")
        self.assertEqual(lk["final_fit"]["end"], "2023-12-01")
        self.assertEqual(lk["final_fit"]["rows"], 960)
        self.assertEqual(lk["final_fit"]["months"], 60)
        cols = lk["feature_matrix"]["feature_columns"]
        self.assertEqual(len(cols), 31)
        self.assertEqual(len(set(cols)), 31)
        self.assertEqual(cols, list(allowed_feature_columns(self.cfg)))
        self.assertEqual(len(lk["methods"]), 4)
        self.assertEqual({m["method_id"] for m in lk["methods"]}, set(METHOD_IDS))
        sr = lk["selected_random_forest"]
        self.assertEqual(sr["candidate_id"], "rf_d16_l1")
        self.assertEqual(sr["max_depth"], 16)
        self.assertEqual(sr["min_samples_leaf"], 1)
        self.assertEqual(sr["n_estimators"], 500)
        self.assertEqual(sr["random_state"], 42)
        self.assertEqual(lk["stability"]["replicates"], 5000)
        self.assertEqual(lk["stability"]["seed"], 42)
        self.assertEqual(lk["stability"]["block_length_months"], 3)
        self.assertEqual(lk["stability"]["possible_start_months"], 21)
        self.assertEqual(lk["stability"]["draws_per_replicate"], 7)
        self.assertEqual(len(lk["conclusion_tiers"]), 3)
        self.assertEqual(lk["baseline_fit_periods"]["validation"], "Train only: 2019-01-01 to 2022-12-01")
        self.assertEqual(lk["baseline_fit_periods"]["locked_test_refit"], "Train union Val: 2019-01-01 to 2023-12-01")
        for rel, rec in lk["file_fingerprints"].items():
            path = ROOT / rel
            self.assertTrue(path.is_file(), rel)
            if rel == "experiments/registry.csv":
                # The signed lock captured 12 validation rows; P5 added the four allowed locked_test rows.
                self.assertEqual(rec["sha256"], "0a8827b04eb7b93a6c2f083bde41ed5bf9999771eecb15cb9330eea015e94d6b")
                self.assertEqual(rec["bytes"], 14863)
                self.assertEqual(sha256_file(path), "4c5f70137e93fde80a7409a9ba0bca4292e7036fd62481c64642e95f46be89ba")
                self.assertEqual(path.stat().st_size, 21008)
                continue
            self.assertEqual(sha256_file(path), rec["sha256"], rel)
            self.assertEqual(path.stat().st_size, rec["bytes"], rel)
        self.assertEqual(lk["file_fingerprints"]["configs/p4_validation.json"]["sha256"], sha256_file(ROOT / "configs/p4_validation.json"))
        self.assertEqual(lk["file_fingerprints"]["requirements.txt"]["sha256"], sha256_file(ROOT / "requirements.txt"))


if __name__ == "__main__":
    unittest.main()
