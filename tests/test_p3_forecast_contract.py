"""P3 forecast dataset contract: feature purity, split boundaries, leakage, G3 evidence."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from saqra.data import load_config, sha256_file  # noqa: E402
from saqra.descriptive import read_main_panel  # noqa: E402
from saqra.forecast_data import (  # noqa: E402
    FEATURE_VERSION,
    FORECAST_DATASET_PATH,
    FORECAST_DATASET_VERSION,
    FORECAST_DATASET_REL,
    LAG_OFFSETS,
    LEAKAGE_REPORT_PATH,
    MANIFEST_CSV_PATH,
    MANIFEST_JSON_PATH,
    METADATA_PATH,
    SPLIT_NAMES,
    allowed_feature_columns,
    build_forecast_dataset,
    district_dummy_columns,
    district_reference,
    expected_dataset_columns,
    feature_definition,
    feature_definition_sha256,
    month_dummy_columns,
    perturbation_leakage_check,
    read_forecast_dataset,
    unicode_sorted_districts,
    validate_dataset,
)


class P3ForecastContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config()
        cls.panel = read_main_panel()
        cls.df = read_forecast_dataset()
        cls.meta = json.loads(METADATA_PATH.read_text(encoding="utf-8"))
        cls.report = json.loads(LEAKAGE_REPORT_PATH.read_text(encoding="utf-8"))
        cls.manifest = json.loads(MANIFEST_JSON_PATH.read_text(encoding="utf-8"))
        cls.state = json.loads((ROOT / "docs/01_tracking/state.json").read_text(encoding="utf-8"))
        cls.validated = validate_dataset(cls.df, cls.panel, cls.cfg, include_perturbation=True)

    def test_dataset_columns_rows_order_and_fingerprint(self):
        self.assertEqual(self.df.shape, (1296, 35))
        self.assertEqual(list(self.df.columns), list(expected_dataset_columns(self.cfg)))
        self.assertEqual(len(allowed_feature_columns(self.cfg)), 31)
        self.assertEqual(self.df[["target_date", "district"]].duplicated().sum(), 0)
        expected = []
        for p in pd.period_range("2019-01", "2025-09", freq="M"):
            for d in self.cfg["district_order"]:
                expected.append((p.to_timestamp().strftime("%Y-%m-%d"), d))
        self.assertEqual(list(zip(self.df["target_date"], self.df["district"])), expected)
        self.assertTrue((pd.to_datetime(self.df["target_date"]).dt.day == 1).all())
        self.assertEqual(self.meta["dataset_version"], FORECAST_DATASET_VERSION)
        self.assertEqual(self.meta["feature_version"], FEATURE_VERSION)
        self.assertEqual(self.meta["dataset"]["path"], FORECAST_DATASET_REL)
        self.assertEqual(self.meta["dataset"]["sha256"], sha256_file(FORECAST_DATASET_PATH))
        self.assertEqual(self.meta["dataset"]["bytes"], FORECAST_DATASET_PATH.stat().st_size)
        self.assertEqual(self.meta["dataset"]["rows"], len(self.df))
        self.assertEqual(self.meta["dataset"]["columns"], len(self.df.columns))
        self.assertEqual(self.meta["dataset"]["column_order"], list(self.df.columns))
        self.assertEqual(self.meta["feature_definition_sha256"], feature_definition_sha256(self.cfg))
        self.assertEqual(self.meta["feature_definition"], feature_definition(self.cfg))

    def test_split_boundaries_manifest_same_month_and_no_shuffle(self):
        dts = pd.to_datetime(self.df["target_date"])
        for s in SPLIT_NAMES:
            w = self.cfg["windows"][s]
            sub = dts.loc[self.df["split"] == s]
            self.assertEqual(sub.min().strftime("%Y-%m-%d"), w["start"])
            self.assertEqual(sub.max().strftime("%Y-%m-%d"), w["end"])
            self.assertEqual(sub.dt.to_period("M").nunique(), w["expected_months"])
            self.assertEqual(int((self.df["split"] == s).sum()), w["expected_rows"])
        self.assertEqual(int((self.df.groupby("target_date")["split"].nunique() != 1).sum()), 0)
        self.assertTrue((self.df.groupby("target_date").size() == 16).all())
        self.assertTrue((self.df.groupby("district").size() == 81).all())
        man = pd.read_csv(MANIFEST_CSV_PATH, dtype="string")
        self.assertEqual(list(man.columns), ["target_date", "district", "split"])
        self.assertEqual(len(man), 1296)
        self.assertTrue(man.equals(self.df[["target_date", "district", "split"]].astype("string")))
        self.assertEqual(self.manifest["dataset_sha256"], sha256_file(FORECAST_DATASET_PATH))
        self.assertEqual(self.manifest["manifest_csv"]["sha256"], sha256_file(MANIFEST_CSV_PATH))
        self.assertEqual(self.manifest["manifest_csv"]["bytes"], MANIFEST_CSV_PATH.stat().st_size)
        self.assertFalse(self.manifest["random_assignment"])
        self.assertTrue(self.manifest["same_month_16_districts_share_split"])
        self.assertEqual(self.manifest["split_summary"]["Train"]["actual_rows"], 768)
        self.assertEqual(self.manifest["split_summary"]["Val"]["actual_rows"], 192)
        self.assertEqual(self.manifest["split_summary"]["Test"]["actual_rows"], 336)

    def test_lags_target_and_mean_match_independent_month_lookups(self):
        panel = self.panel.copy()
        panel["date"] = pd.to_datetime(panel["date"])
        wide = panel.pivot(index="date", columns="district", values="pm25_ugm3").sort_index()
        periods = pd.PeriodIndex(pd.to_datetime(self.df["target_date"]), freq="M")
        districts = self.df["district"].to_numpy()
        for col, offset in LAG_OFFSETS.items():
            expected = np.array([wide.at[(p - offset).to_timestamp(), d] for p, d in zip(periods, districts)], dtype=float)
            np.testing.assert_allclose(self.df[col].to_numpy(dtype=float), expected, rtol=0.0, atol=1e-12)
            src_dates = (periods - offset).to_timestamp().to_numpy()
            self.assertTrue((src_dates < pd.to_datetime(self.df["target_date"]).to_numpy()).all(), col)
        expected_mean = (self.df["lag1"].to_numpy(dtype=float) + self.df["lag2"].to_numpy(dtype=float) + self.df["lag3"].to_numpy(dtype=float)) / 3.0
        np.testing.assert_allclose(self.df["mean_lag1_3"].to_numpy(dtype=float), expected_mean, rtol=0.0, atol=1e-12)
        expected_y = np.array([wide.at[p.to_timestamp(), d] for p, d in zip(periods, districts)], dtype=float)
        np.testing.assert_allclose(self.df["y"].to_numpy(dtype=float), expected_y, rtol=0.0, atol=1e-12)

    def test_reference_levels_and_dummy_matrix_contract(self):
        self.assertEqual(district_reference(self.cfg), "Baoshan")
        self.assertEqual(unicode_sorted_districts(self.cfg)[0], "Baoshan")
        self.assertEqual(list(month_dummy_columns()), [f"month_{m:02d}" for m in range(2, 13)])
        self.assertEqual([c for c in self.df.columns if c.startswith("month_")], list(month_dummy_columns()))
        self.assertEqual([c for c in self.df.columns if c.startswith("district_")], list(district_dummy_columns(self.cfg)))
        self.assertNotIn("month_01", self.df.columns)
        self.assertNotIn("district_Baoshan", self.df.columns)
        m = pd.to_datetime(self.df["target_date"]).dt.month.to_numpy()
        expected_m = (m[:, None] == np.arange(2, 13)).astype(int)
        np.testing.assert_array_equal(self.df[list(month_dummy_columns())].to_numpy(dtype=int), expected_m)
        self.assertEqual(int(self.df.loc[m == 1, list(month_dummy_columns())].to_numpy(dtype=int).sum()), 0)
        dcols = list(district_dummy_columns(self.cfg))
        nonref = list(unicode_sorted_districts(self.cfg))[1:]
        expected_d = (self.df["district"].to_numpy()[:, None] == np.array(nonref)).astype(int)
        np.testing.assert_array_equal(self.df[dcols].to_numpy(dtype=int), expected_d)
        self.assertEqual(int(self.df.loc[self.df["district"] == "Baoshan", dcols].to_numpy(dtype=int).sum()), 0)
        nonref = self.df["district"].ne("Baoshan")
        self.assertTrue((self.df.loc[nonref, dcols].sum(axis=1) == 1).all())
        self.assertEqual(int(self.df.loc[~nonref, dcols].sum().sum()), 0)
        self.assertTrue(set(np.unique(self.df[list(month_dummy_columns()) + dcols].to_numpy())) <= {0, 1})
        self.assertTrue((self.df.groupby("district")[dcols[0]].size() == 81).all())

    def test_validation_has_27_passes_and_three_g3_conditions(self):
        v = self.validated
        self.assertEqual(v["check_totals"]["total_checks"], 27)
        self.assertEqual(v["check_totals"]["passed"], 27)
        self.assertEqual(v["check_totals"]["failed"], [])
        self.assertTrue(all(c["passed"] for c in v["checks"]))
        self.assertEqual(len({c["id"] for c in v["checks"]}), 27)
        self.assertEqual(v["gate_assessment"]["outcome"], "G3_PASSED")
        self.assertTrue(v["gate_assessment"]["all_conditions_passed"])
        self.assertFalse(v["gate_assessment"]["blocked"])
        self.assertEqual(set(v["gate_assessment"]["conditions"]), {"feature_list_exact", "time_group_boundary_checks_passed", "test_labels_never_used_for_tuning_or_selection"})
        self.assertTrue(all(v["gate_assessment"]["conditions"].values()))
        self.assertEqual(self.report["gate_assessment"], v["gate_assessment"])
        self.assertEqual(self.report["check_totals"], v["check_totals"])
        self.assertEqual(self.report["summary"]["target_rows"], 1296)
        self.assertEqual(self.report["summary"]["target_months"], 81)
        self.assertEqual(self.report["summary"]["feature_columns"], 31)
        self.assertEqual(self.report["summary"]["splits"], {"Train": 768, "Val": 192, "Test": 336})

    def test_perturbation_results_are_nontrivial_and_cover_all_81_cutoffs(self):
        p = self.report["summary"]["perturbation"]
        self.assertEqual(p["cutoffs_tested"], 81)
        self.assertEqual(p["feature_cells_compared"], 40176)
        self.assertEqual(p["feature_cells_changed"], 0)
        self.assertEqual(p["failed_cutoffs"], [])
        self.assertEqual(p["target_label_rows_changed_min"], 16)
        self.assertEqual(p["target_label_rows_changed_max"], 16)
        self.assertGreater(p["future_cutoffs_with_feature_change"], 0)
        self.assertGreater(p["future_feature_cells_changed"], 0)
        self.assertEqual(p["comparison_tolerance_abs"], 1e-12)
        self.assertLessEqual(p["max_abs_change_among_cutoff_features"], 1e-12)
        self.assertLess(p["raw_inexact_cells_before_tolerance"], 1000)
        self.assertTrue(p["passed"])
        self.assertTrue(self.validated["summary"]["perturbation"]["passed"])

    def test_independent_single_cutoff_perturbation_changes_labels_but_not_cutoff_features(self):
        cutoff = pd.Timestamp("2024-01-01")
        changed = self.panel.copy()
        changed["date"] = pd.to_datetime(changed["date"])
        mask = changed["date"] >= cutoff
        changed.loc[mask, "pm25_ugm3"] = changed.loc[mask, "pm25_ugm3"].astype(float) * 2.75 + 137.0
        rebuilt = build_forecast_dataset(changed, self.cfg)
        dates = pd.to_datetime(self.df["target_date"]).to_numpy()
        rd = pd.to_datetime(rebuilt["target_date"]).to_numpy()
        a = self.df.loc[dates == cutoff.to_datetime64(), list(allowed_feature_columns(self.cfg))].to_numpy(dtype=float)
        b = rebuilt.loc[rd == cutoff.to_datetime64(), list(allowed_feature_columns(self.cfg))].to_numpy(dtype=float)
        self.assertEqual(a.shape, (16, 31))
        self.assertEqual(b.shape, (16, 31))
        np.testing.assert_allclose(a, b, rtol=0.0, atol=1e-12)
        y0 = self.df.loc[dates == cutoff.to_datetime64(), "y"].to_numpy(dtype=float)
        y1 = rebuilt.loc[rd == cutoff.to_datetime64(), "y"].to_numpy(dtype=float)
        self.assertEqual(int(np.sum(y0 != y1)), 16)
        after = pd.to_datetime(rebuilt["target_date"]).to_numpy() > cutoff.to_datetime64()
        self.assertTrue(np.any(rebuilt.loc[after, list(allowed_feature_columns(self.cfg))].to_numpy(dtype=float) != self.df.loc[dates > cutoff.to_datetime64(), list(allowed_feature_columns(self.cfg))].to_numpy(dtype=float)))

    def test_metadata_disclosures_inputs_cross_hashes_and_frozen_boundaries(self):
        m = self.meta
        for key in ("main_panel", "config", "protocol"):
            rec = m["inputs"][key]
            self.assertEqual(rec["sha256"], sha256_file(ROOT / rec["path"]), key)
        for key in ("main_panel", "config", "protocol"):
            rec = self.report["inputs"][key]
            self.assertEqual(rec["sha256"], sha256_file(ROOT / rec["path"]), key)
        self.assertEqual(m["leakage_validation"]["report_sha256"], sha256_file(LEAKAGE_REPORT_PATH))
        self.assertEqual(m["leakage_validation"]["outcome"], "G3_PASSED")
        self.assertEqual(m["leakage_validation"]["check_totals"]["total_checks"], 27)
        self.assertEqual(m["split_manifest"]["csv"]["sha256"], sha256_file(MANIFEST_CSV_PATH))
        self.assertEqual(m["split_manifest"]["json"]["sha256"], sha256_file(MANIFEST_JSON_PATH))
        self.assertEqual(self.report["dataset"]["sha256"], sha256_file(FORECAST_DATASET_PATH))
        self.assertEqual(m["reference_categories"]["month_number"], 1)
        self.assertEqual(m["reference_categories"]["district"], "Baoshan")
        self.assertEqual(m["missing_values"], {"count": 0, "imputation": "none"})
        self.assertFalse(m["mandatory_disclosures"]["computed_used_as_forecast_input"])
        self.assertEqual(len(m["mandatory_disclosures"]["official_silent_values"]), 5)
        self.assertIn("仅 [136] 标引，非官方月报直接值", m["mandatory_disclosures"]["statement_zh"])
        self.assertIn("not directly from a readable official monthly report", m["mandatory_disclosures"]["official_silent_statement"])
        self.assertIn("without imputation", m["mandatory_disclosures"]["official_silent_statement"])
        self.assertEqual(m["modeling_status"]["p3_models_fitted"], 0)
        self.assertFalse(m["modeling_status"]["p3_validation_or_test_metrics_computed"])
        self.assertFalse(m["modeling_status"]["test_labels_used_for_tuning_or_selection"])
        self.assertEqual(m["baseline_rules_frozen"]["persistence"]["prediction"], "lag1")
        self.assertFalse(m["baseline_rules_frozen"]["historical_same_month_mean"]["expanding_or_rolling_monthly"])
        self.assertEqual(m["random_state"], 42)
        self.assertEqual(self.report["summary"]["lag12_semantics"], "same district same natural month one year earlier; not a trailing 12-month mean")
        self.assertEqual([c["name"] for c in m["columns"]], list(self.df.columns))

    def test_p3_build_code_remains_model_free_and_p4_evidence_is_recorded(self):
        for rel in ("scripts/p03_build_forecast_dataset.py", "src/saqra/forecast_data.py"):
            text = (ROOT / rel).read_text(encoding="utf-8")
            self.assertNotIn("sklearn", text)
            self.assertNotIn(".fit(", text)
            self.assertNotIn("RandomForest", text)
            self.assertNotIn("mean_absolute_error", text)
        self.assertEqual(self.state["phases"]["P3"]["status"], "done")
        self.assertEqual(self.state["phases"]["P4"]["status"], "done")
        self.assertEqual(self.state["phases"]["P4"]["gate_status"], "passed")
        self.assertTrue(self.state["phases"]["P4"]["evidence"])

    def test_state_records_p3_g3_closed_with_p6_phase6_1_in_progress(self):
        s = self.state
        self.assertEqual(s["protocol_version"], "0.3")
        self.assertEqual(s["current_phase"], "P6")
        self.assertEqual(s["phases"]["P6"]["status"], "in_progress")
        self.assertEqual(s["phases"]["P6"]["gate_status"], "pending")
        self.assertTrue(s["phases"]["P6"]["evidence"])
        self.assertEqual(s["phases"]["P3"]["status"], "done")
        self.assertEqual(s["phases"]["P3"]["gate_status"], "passed")
        self.assertEqual(s["phases"]["P3"]["effort_pct"], 10)
        self.assertGreaterEqual(len(s["phases"]["P3"]["evidence"]), 8)
        for rel in s["phases"]["P3"]["evidence"]:
            self.assertTrue((ROOT / rel).is_file(), rel)
        self.assertEqual(s["phases"]["P4"]["status"], "done")
        self.assertEqual(s["phases"]["P4"]["gate_status"], "passed")
        self.assertTrue(s["phases"]["P4"]["evidence"])
        self.assertEqual(s["blocked_by"], [])
        self.assertEqual(s["awaiting_student"], [])
        self.assertEqual(s["phases"]["P1"]["status"], "done")
        self.assertEqual(s["phases"]["P2"]["status"], "done")
        self.assertEqual(s["phases"]["P5"]["status"], "done")
        self.assertEqual(s["phases"]["P5"]["gate_status"], "passed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
