"""Phase 6.1 review-contract tests: independent checks of features, isolation, metrics and evidence."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from saqra.data import load_config, sha256_file
from saqra.forecast_data import build_forecast_dataset, read_forecast_dataset
from saqra.p5_evaluation import classify_improvement_tier


class P6ReviewContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.study = load_config(ROOT / "configs/study.json")
        cls.panel = pd.read_csv(ROOT / "data/processed/pm25_panel.csv", parse_dates=["date"])
        cls.ds = read_forecast_dataset(ROOT / "data/processed/forecast_dataset.csv")
        cls.p4 = json.loads((ROOT / "docs/04_results/p4_validation.json").read_text(encoding="utf-8"))
        cls.pred = pd.read_csv(ROOT / "results/predictions/locked_test_predictions.csv", parse_dates=["target_date"])
        cls.overall = pd.read_csv(ROOT / "results/rq3/tables/p5_overall_metrics.csv")
        cls.comparisons = pd.read_csv(ROOT / "results/rq3/tables/p5_comparisons.csv")
        cls.stability = pd.read_csv(ROOT / "results/rq3/tables/p5_stability_summary.csv")
        cls.district = pd.read_csv(ROOT / "results/rq3/tables/p5_metrics_by_district.csv")
        cls.natural_month = pd.read_csv(ROOT / "results/rq3/tables/p5_metrics_by_natural_month.csv")
        cls.audit = json.loads((ROOT / "docs/03_reviews/p6_1_artifact_recompute.json").read_text(encoding="utf-8"))
        cls.manifest = json.loads((ROOT / "docs/03_reviews/p6_1_clean_rerun_manifest.json").read_text(encoding="utf-8"))
        cls.state = json.loads((ROOT / "docs/01_tracking/state.json").read_text(encoding="utf-8"))
        cls.dates = pd.to_datetime(cls.ds["target_date"], errors="raise")
        cls.feature_cols = [c for c in cls.ds.columns if c not in ("target_date", "district", "y", "split")]

    def test_01_feature_formulas_from_original_panel_and_dummies(self):
        self.assertEqual(len(self.feature_cols), 31)
        self.assertEqual(self.ds.duplicated(["target_date", "district"]).sum(), 0)
        self.assertEqual(len(self.ds), 1296)
        self.assertEqual(self.ds["district"].nunique(), 16)
        self.assertEqual(self.dates.nunique(), 81)
        self.assertTrue((self.ds.groupby(self.dates).size() == 16).all())
        ym = self.dates.dt.year * 12 + self.dates.dt.month - 1
        p = self.panel.assign(ym=self.panel["date"].dt.year * 12 + self.panel["date"].dt.month - 1)
        lookup = p.set_index(["district", "ym"])["pm25_ugm3"]
        for k in (1, 2, 3, 12):
            expected = np.array([lookup[(d, t - k)] for d, t in zip(self.ds["district"], ym)], dtype=float)
            np.testing.assert_allclose(self.ds[f"lag{k}"].to_numpy(dtype=float), expected, rtol=0, atol=1e-12)
        manual_mean = (self.ds["lag1"] + self.ds["lag2"] + self.ds["lag3"]).to_numpy(dtype=float) / 3.0
        np.testing.assert_allclose(self.ds["mean_lag1_3"].to_numpy(dtype=float), manual_mean, rtol=0, atol=1e-12)
        expected_y = np.array([lookup[(d, t)] for d, t in zip(self.ds["district"], ym)], dtype=float)
        np.testing.assert_allclose(self.ds["y"].to_numpy(dtype=float), expected_y, rtol=0, atol=1e-12)
        # Month dummies: exactly one of month_02..month_12, or all zero for January.
        mc = [c for c in self.ds.columns if c.startswith("month_")]
        self.assertEqual(mc, [f"month_{m:02d}" for m in range(2, 13)])
        self.assertTrue((self.ds[mc].sum(axis=1) == self.dates.dt.month.ne(1).astype(int)).all())
        for m in range(2, 13):
            self.assertTrue(self.ds[f"month_{m:02d}"].eq(self.dates.dt.month.eq(m).astype(int)).all())
        # District dummies: 15 columns, reference is Baoshan (all zero).
        dc = [c for c in self.ds.columns if c.startswith("district_")]
        self.assertEqual(len(dc), 15)
        self.assertTrue((self.ds[dc].sum(axis=1) == self.ds["district"].ne("Baoshan").astype(int)).all())
        for col in dc:
            name = col.split("district_", 1)[1].replace("Jingan", "Jing\u0027an")
            self.assertTrue(self.ds[col].eq(self.ds["district"].eq(name).astype(int)).all(), col)
        self.assertNotIn("district_Baoshan", self.ds.columns)
        self.assertNotIn("y", self.feature_cols)

    def test_02_split_contract_and_complete_keys(self):
        expected = {
            "Train": (768, 48, "2019-01-01", "2022-12-01"),
            "Val": (192, 12, "2023-01-01", "2023-12-01"),
            "Test": (336, 21, "2024-01-01", "2025-09-01"),
        }
        for split, (rows, months, start, end) in expected.items():
            z = self.ds[self.ds["split"].eq(split)]
            self.assertEqual(len(z), rows)
            self.assertEqual(z["target_date"].nunique(), months)
            self.assertEqual(z["target_date"].min(), start)
            self.assertEqual(z["target_date"].max(), end)
            self.assertEqual(z["district"].nunique(), 16)
            self.assertEqual(z.duplicated(["target_date", "district"]).sum(), 0)
            self.assertEqual(len(z), 16 * months)
        self.assertTrue((self.ds.groupby("district").size() == 81).all())
        self.assertEqual(sorted(self.ds["split"].unique()), ["Test", "Train", "Val"])
        self.assertLess(self.ds.loc[self.ds["split"].eq("Train"), "target_date"].max(), self.ds.loc[self.ds["split"].eq("Val"), "target_date"].min())
        self.assertLess(self.ds.loc[self.ds["split"].eq("Val"), "target_date"].max(), self.ds.loc[self.ds["split"].eq("Test"), "target_date"].min())

    def test_03_future_and_target_counterfactuals_do_not_change_its_features(self):
        cutoff = pd.Timestamp("2022-06-01")
        d = self.dates
        changed_future = self.panel.copy()
        fm = changed_future["date"].gt(cutoff)
        self.assertGreater(int(fm.sum()), 0)
        changed_future.loc[fm, "pm25_ugm3"] = changed_future.loc[fm, "pm25_ugm3"] * 1.6 + 25.0
        ds_future = build_forecast_dataset(changed_future, self.study)
        dsf_dates = pd.to_datetime(ds_future["target_date"], errors="raise")
        keep = dsf_dates.le(cutoff)
        pd.testing.assert_frame_equal(ds_future.loc[keep, self.feature_cols].reset_index(drop=True), self.ds.loc[keep, self.feature_cols].reset_index(drop=True), check_exact=False, check_dtype=False, rtol=0, atol=1e-12)
        # Also the target of rows at/before the cutoff is untouched; future targets changed.
        self.assertTrue(ds_future.loc[keep, "y"].reset_index(drop=True).equals(self.ds.loc[keep, "y"].reset_index(drop=True)))
        self.assertFalse(ds_future.loc[~keep, self.feature_cols].reset_index(drop=True).equals(self.ds.loc[~keep, self.feature_cols].reset_index(drop=True)))
        # First target whose lag1 uses July 2022 (future) must change.
        r = (dsf_dates.eq(pd.Timestamp("2022-08-01")) & ds_future["district"].eq("Huangpu"))
        self.assertEqual(len(ds_future.loc[r]), 1)
        self.assertNotAlmostEqual(float(ds_future.loc[r, "lag1"].iloc[0]), float(self.ds.loc[r, "lag1"].iloc[0]), places=6)
        # Changing only the target value must never change that row\u0027s own features.
        target_date = pd.Timestamp("2024-07-01")
        target_district = "Huangpu"
        p_target = self.panel.copy()
        tm = p_target["date"].eq(target_date) & p_target["district"].eq(target_district)
        self.assertEqual(int(tm.sum()), 1)
        old = float(p_target.loc[tm, "pm25_ugm3"].iloc[0])
        p_target.loc[tm, "pm25_ugm3"] = old + 100.0
        ds_target = build_forecast_dataset(p_target, self.study)
        r = ds_target["target_date"].eq("2024-07-01") & ds_target["district"].eq(target_district)
        q = self.ds["target_date"].eq("2024-07-01") & self.ds["district"].eq(target_district)
        self.assertEqual(len(ds_target.loc[r]), 1)
        pd.testing.assert_series_equal(ds_target.loc[r, self.feature_cols].reset_index(drop=True).iloc[0], self.ds.loc[q, self.feature_cols].reset_index(drop=True).iloc[0], check_exact=False, check_dtype=False, rtol=0, atol=1e-12)
        self.assertAlmostEqual(float(ds_target.loc[r, "y"].iloc[0]) - old, 100.0, places=10)
        self.assertEqual(int((ds_target.loc[r, "y"].to_numpy() != self.ds.loc[q, "y"].to_numpy()).sum()), 1)
        # Rows before the changed target also remain identical.
        before = d.lt(target_date)
        pd.testing.assert_frame_equal(ds_target.loc[before, self.feature_cols].reset_index(drop=True), self.ds.loc[before, self.feature_cols].reset_index(drop=True), check_exact=False, check_dtype=False, rtol=0, atol=1e-12)

    def test_04_training_isolation_from_val_test_labels_and_hsm_train_only(self):
        import p04_validate_models as p04
        val = self.ds[self.ds["split"].eq("Val")].reset_index(drop=True)
        # Independent historical same-month mean: only Train target values, no expanding window.
        tr = self.ds[self.ds["split"].eq("Train")].copy()
        tr["natural_month"] = pd.to_datetime(tr["target_date"]).dt.month
        lookup = tr.groupby(["district", "natural_month"])["y"].mean()
        exp = np.array([lookup[(d, m)] for d, m in zip(val["district"], pd.to_datetime(val["target_date"]).dt.month)], dtype=float)
        ent = next(e for e in self.p4["runs"]["entries"] if e["candidate_id"] == "historical_same_month_mean")
        saved = pd.read_csv(ROOT / ent["predictions"]["path"])
        np.testing.assert_allclose(saved["y_pred"].to_numpy(dtype=float), exp, rtol=0, atol=1e-12)
        # Poison only Val and Test labels; Train labels, features and split stay fixed.
        self.assertIs(self.p4["test_seen"], False)
        poison = self.ds.copy()
        pm = poison["split"].ne("Train")
        poison.loc[pm, "y"] = poison.loc[pm, "y"].to_numpy(dtype=float) + 1000.0 + np.arange(int(pm.sum()), dtype=float)
        computed, _ = p04._compute_all(poison, self.study)
        self.assertEqual(len(computed), 12)
        ref = {e["candidate_id"]: pd.read_csv(ROOT / e["predictions"]["path"])["y_pred"].to_numpy(dtype=float) for e in self.p4["runs"]["entries"]}
        for c in computed:
            np.testing.assert_allclose(c["y_pred"], ref[c["candidate_id"]], rtol=0, atol=1e-12, err_msg=str(c["candidate_id"]))
            self.assertGreater(float(c["metrics"]["mae"]), 100.0)
        # Kept Train-only arithmetic still has the training window exactly 768 rows.
        self.assertEqual(len(tr), 768)

    def test_05_manual_locked_test_metrics_comparisons_and_groups(self):
        self.assertEqual(len(self.pred), 1344)
        self.assertEqual(list(self.pred["method"].drop_duplicates()), ["persistence", "historical_same_month_mean", "ols", "random_forest"])
        self.assertEqual(set(self.pred["split"]), {"Test"})
        for row in self.overall.to_dict("records"):
            s = self.pred[self.pred["method"].eq(row["method_id"])]
            e = s["y_true"].to_numpy(dtype=float) - s["y_pred"].to_numpy(dtype=float)
            self.assertEqual(len(s), 336)
            self.assertEqual(int(row["n"]), 336)
            self.assertAlmostEqual(float(row["mae"]), float(np.mean(np.abs(e))), places=11)
            self.assertAlmostEqual(float(row["rmse"]), float(np.sqrt(np.mean(e ** 2))), places=11)
        for row in self.comparisons.to_dict("records"):
            mm = self.overall.set_index("method_id").loc[row["model_id"]]
            bb = self.overall.set_index("method_id").loc[row["baseline_id"]]
            if row["model_id"] == "random_forest":
                self.assertEqual(row["candidate_id"], "rf_d16_l1")
            else:
                self.assertEqual(row["candidate_id"], row["model_id"])
            self.assertAlmostEqual(float(row["delta_mae"]), float(bb["mae"] - mm["mae"]), places=11)
            self.assertAlmostEqual(float(row["delta_rmse"]), float(bb["rmse"] - mm["rmse"]), places=11)
            self.assertAlmostEqual(float(row["relative_mae_improvement_pct"]), float(bb["mae"] - mm["mae"]) / float(bb["mae"]) * 100.0, places=10)
            self.assertAlmostEqual(float(row["relative_rmse_improvement_pct"]), float(bb["rmse"] - mm["rmse"]) / float(bb["rmse"]) * 100.0, places=10)
        self.assertEqual(len(self.district), 64)
        self.assertEqual(len(self.natural_month), 48)
        # Exact group arithmetic from saved predictions, not from group tables alone.
        self.assertTrue((self.district["n_rows"] == 21).all())
        for row in self.district.to_dict("records"):
            s = self.pred[(self.pred["method"].eq(row["method_id"])) & (self.pred["district"].eq(row["district"]))]
            e = s["y_true"].to_numpy(dtype=float) - s["y_pred"].to_numpy(dtype=float)
            self.assertEqual(len(s), 21)
            self.assertAlmostEqual(float(row["mae"]), float(np.mean(np.abs(e))), places=11)
            self.assertAlmostEqual(float(row["rmse"]), float(np.sqrt(np.mean(e ** 2))), places=11)
        self.assertTrue((self.natural_month.loc[self.natural_month["natural_month"].le(9), "n_rows"] == 32).all())
        self.assertTrue((self.natural_month.loc[self.natural_month["natural_month"].ge(10), "n_rows"] == 16).all())
        for row in self.natural_month.to_dict("records"):
            s = self.pred[(self.pred["method"].eq(row["method_id"])) & (self.pred["target_date"].dt.month.eq(int(row["natural_month"])))]
            e = s["y_true"].to_numpy(dtype=float) - s["y_pred"].to_numpy(dtype=float)
            self.assertEqual(len(s), int(row["n_rows"]))
            self.assertAlmostEqual(float(row["mae"]), float(np.mean(np.abs(e))), places=11)
        # Main test claim directions: no evidence_supports_improvement tier.
        counts = self.stability["tier_id"].value_counts().to_dict()
        self.assertEqual(counts.get("possible_improvement_uncertain", 0), 2)
        self.assertEqual(counts.get("no_improvement_shown", 0), 2)
        self.assertEqual(counts.get("evidence_supports_improvement", 0), 0)

    def test_06_stability_quantiles_tiers_and_artifact_checks(self):
        reps = pd.read_csv(ROOT / "results/rq3/tables/p5_stability_comparison_replicates.csv")
        self.assertEqual(len(reps), 20000)
        for row in self.stability.to_dict("records"):
            x = reps[reps["comparison_id"].eq(row["comparison_id"])]
            self.assertEqual(len(x), 5000)
            for got, src, q in [("delta_mae_p025", "delta_mae", .025), ("delta_mae_p975", "delta_mae", .975), ("delta_rmse_p025", "delta_rmse", .025), ("delta_rmse_p975", "delta_rmse", .975)]:
                self.assertAlmostEqual(float(row[got]), float(np.quantile(x[src].to_numpy(dtype=float), q, method="linear")), places=11)
            self.assertEqual(row["tier_id"], classify_improvement_tier(row, float(row["delta_mae_p025"]))["tier_id"])
        self.assertTrue((self.stability["bootstrap_replicates"] == 5000).all())
        # Independent artifact audit and clean rerun status.
        self.assertEqual(self.audit["outcome"], "P6_ARTIFACT_RECOMPUTE_PASS")
        self.assertEqual(self.audit["check_totals"], {"total_checks": 26, "passed": 26, "failed": []})
        self.assertEqual(self.manifest["check_totals"], {"total_checks": 19, "passed": 19, "failed": []})
        self.assertTrue(self.manifest["all_checks_passed"])
        self.assertEqual(self.manifest["scope"].split(";")[1].strip(), "reproduction_only") if ";" in self.manifest["scope"] else self.assertIn("reproduction_only", self.manifest["scope"])
        self.assertIn("not a second locked_test", self.manifest["scope"])
        self.assertIn("no model fitting and no new Test scoring", self.audit["scope"])
        for key in ("p6_1_artifact_recompute.json", "p6_1_artifact_recompute.md", "p6_1_clean_rerun_manifest.json", "p6_1_clean_rerun_log.md", "p6_1_leakage_recheck.json"):
            self.assertTrue((ROOT / "docs/03_reviews" / key).is_file(), key)

    def test_07_phase6_1_tracking_is_uncommitted_pending_author_not_self_signed(self):
        self.assertEqual(self.state["current_phase"], "P6")
        p6 = self.state["phases"]["P6"]
        self.assertEqual(p6["status"], "in_progress")
        self.assertEqual(p6["gate_status"], "pending")
        self.assertEqual(self.state["phases"]["P5"]["status"], "done")
        self.assertEqual(self.state["phases"]["P5"]["gate_status"], "passed")
        self.assertTrue(p6.get("evidence"))
        self.assertIn("6.1", str(p6.get("scope_note", "")) + json.dumps(p6, ensure_ascii=False))
        self.assertIn("6.2", str(self.state.get("next_action", "")) + json.dumps(p6, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
