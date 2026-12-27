"""P1 data-contract tests. Run from the repository root with unittest discover."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from saqra.data import (  # noqa: E402
    STANDARD_COLUMNS,
    build_standard_panel,
    load_config,
    panel_path,
    raw_path,
    read_original_district,
    select_window,
    sha256_file,
)


class P1DataContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config()
        cls.raw = read_original_district(cls.cfg)
        cls.panel = pd.read_csv(panel_path(), parse_dates=["date"])
        cls.path_qc = ROOT / "docs/05_data/qc_results.json"
        cls.path_audit = ROOT / "docs/05_data/official_report_audit.json"
        cls.qc = json.loads(cls.path_qc.read_text(encoding="utf-8"))
        cls.audit = json.loads(cls.path_audit.read_text(encoding="utf-8"))

    def test_raw_identity_and_read_only_source_sheet(self):
        self.assertEqual(sha256_file(raw_path(self.cfg)), self.cfg["dataset"]["raw_sha256"])
        self.assertEqual(len(self.raw), 2160)
        self.assertEqual(list(self.raw.columns), ["Year", "Month", "District", "PM2.5_mean"])
        self.assertEqual(sha256_file(raw_path(self.cfg)), self.qc["input"]["sha256"])

    def test_standard_columns_dtypes_units_and_order(self):
        self.assertEqual(tuple(self.panel.columns), STANDARD_COLUMNS)
        self.assertTrue(pd.api.types.is_datetime64_any_dtype(self.panel["date"]))
        self.assertTrue(pd.api.types.is_integer_dtype(self.panel["year"]))
        self.assertTrue(pd.api.types.is_integer_dtype(self.panel["month"]))
        self.assertTrue(pd.api.types.is_float_dtype(self.panel["pm25_ugm3"]))
        self.assertTrue((self.panel["date"].dt.day == 1).all())
        self.assertTrue((self.panel["date"].dt.year == self.panel["year"]).all())
        self.assertTrue((self.panel["date"].dt.month == self.panel["month"]).all())
        self.assertEqual(self.cfg["units"]["pm25_ugm3"], "µg/m³")
        for _, block in self.panel.groupby("date", sort=True):
            self.assertEqual(block["district"].tolist(), list(self.cfg["district_order"]))

    def test_grid_completeness_uniqueness_and_continuity(self):
        self.assertEqual(len(self.panel), 2160)
        self.assertEqual(self.panel["district"].nunique(), 16)
        self.assertEqual(self.panel["date"].nunique(), 135)
        self.assertEqual(int(self.panel.duplicated(["date", "district"]).sum()), 0)
        self.assertTrue((self.panel.groupby("date").size() == 16).all())
        self.assertTrue((self.panel.groupby("district").size() == 135).all())
        months = set(self.panel["date"].dt.strftime("%Y-%m"))
        self.assertEqual(months, set(pd.period_range("2014-07", "2025-09", freq="M").astype(str)))
        self.assertEqual(self.panel["date"].min().date().isoformat(), "2014-07-01")
        self.assertEqual(self.panel["date"].max().date().isoformat(), "2025-09-01")

    def test_panel_values_are_exactly_the_original_district_pm25_values(self):
        expected = pd.DataFrame({
            "date": pd.to_datetime(dict(year=self.raw["Year"], month=self.raw["Month"], day=1)),
            "year": self.raw["Year"].astype("int64"),
            "month": self.raw["Month"].astype("int64"),
            "district": self.raw["District"].astype(str),
            "pm25_ugm3": self.raw["PM2.5_mean"].astype(float),
        })
        expected = expected.sort_values(["date", "district"], kind="stable").reset_index(drop=True)
        got = self.panel.sort_values(["date", "district"], kind="stable").reset_index(drop=True)
        pd.testing.assert_frame_equal(got, expected, check_dtype=False)
        self.assertEqual(int(self.panel["pm25_ugm3"].isna().sum()), 0)
        self.assertTrue((self.panel["pm25_ugm3"] > 0).all())
        self.assertAlmostEqual(float(self.panel["pm25_ugm3"].min()), 11.8)
        self.assertAlmostEqual(float(self.panel["pm25_ugm3"].max()), 99.0)
        rebuilt = build_standard_panel(self.raw.copy(), self.cfg)
        # Builder keeps ISO date strings for CSV output; parsed panel uses datetime64.
        rebuilt["date"] = pd.to_datetime(rebuilt["date"])
        pd.testing.assert_frame_equal(rebuilt.reset_index(drop=True), self.panel, check_dtype=False)

    def test_declared_design_windows(self):
        for name, expected in self.cfg["windows"].items():
            subset = select_window(self.panel, expected)
            self.assertEqual(len(subset), expected["expected_rows"], name)
            self.assertEqual(subset["date"].nunique(), expected["expected_months"], name)
            self.assertEqual(subset["district"].nunique(), 16, name)
            self.assertEqual(int(subset.duplicated(["date", "district"]).sum()), 0, name)

    def test_qc_counts_and_authoritative_artifacts(self):
        self.assertEqual(self.qc["check_totals"]["total_checks"], 38)
        self.assertEqual(self.qc["check_totals"]["passed"], 38)
        self.assertEqual(self.qc["check_totals"]["failed"], [])
        self.assertEqual(self.qc["output"]["sha256"], sha256_file(panel_path()))
        self.assertEqual(self.qc["gate_assessment"]["outcome"], "NOT_PASSED_BLOCKED_AWAITING_AUTHOR")
        self.assertEqual(self.qc["gate_assessment"]["state_gate_status"], "pending")
        self.assertTrue(self.qc["gate_assessment"]["must_not_start_P2"])

    def test_official_monthly_report_audit_summary(self):
        s = self.audit["summary"]
        self.assertEqual(len(self.audit["monthly_report_audit"]), 135)
        self.assertEqual(s["official_report_values_compared"], 2139)
        self.assertEqual(s["official_report_values_matched"], 2139)
        self.assertEqual(s["official_report_values_mismatched"], 0)
        self.assertEqual(s["official_pm25_values_not_reported_by_any_readable_official_monthly_report"], 5)
        self.assertEqual(s["dataset_values_supported_only_by_source_136"], 5)
        self.assertEqual(s["legacy_17_unit_months"], 18)
        self.assertEqual(s["legacy_17_unit_dataset_rows"], 288)
        self.assertEqual(self.audit["source_metadata_anomaly"]["month"], "2014-10")
        self.assertEqual(self.audit["source_metadata_anomaly"]["affected_district"], "Yangpu")

    def test_state_records_blocked_g1_not_pass(self):
        state = json.loads((ROOT / "docs/01_tracking/state.json").read_text(encoding="utf-8"))
        self.assertEqual(state["protocol_version"], "0.1")
        self.assertEqual(state["current_phase"], "P1")
        self.assertEqual(state["phases"]["P1"]["status"], "blocked")
        self.assertEqual(state["phases"]["P1"]["gate_status"], "pending")
        self.assertTrue(state["blocked_by"])
        self.assertGreaterEqual(len(state["awaiting_student"]), 3)
        self.assertTrue(state["phases"]["P1"]["evidence"])
        self.assertEqual(state["phases"]["P2"]["status"], "planned")


if __name__ == "__main__":
    unittest.main(verbosity=2)
