"""P1 main-panel and v0.3 supplementary-contract tests."""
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
    source_panel_path,
)


class P1DataContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config()
        cls.raw = read_original_district(cls.cfg)
        cls.panel = pd.read_csv(panel_path(), parse_dates=["date"])
        cls.source = pd.read_csv(source_panel_path(), parse_dates=["date"])
        cls.path_qc = ROOT / "docs/05_data/qc_results.json"
        cls.path_audit = ROOT / "docs/05_data/official_report_audit.json"
        cls.qc = json.loads(cls.path_qc.read_text(encoding="utf-8"))
        cls.audit = json.loads(cls.path_audit.read_text(encoding="utf-8"))
        cls.state = json.loads((ROOT / "docs/01_tracking/state.json").read_text(encoding="utf-8"))

    def test_raw_identity_and_read_only_source_sheet(self):
        self.assertEqual(sha256_file(raw_path(self.cfg)), self.cfg["dataset"]["raw_sha256"])
        self.assertEqual(len(self.raw), 2160)
        self.assertEqual(len(self.raw), self.cfg["source_extent"]["expected_rows"])
        self.assertEqual(list(self.raw.columns), ["Year", "Month", "District", "PM2.5_mean"])
        self.assertEqual(sha256_file(raw_path(self.cfg)), self.qc["input"]["sha256"])
        self.assertEqual(self.cfg["dataset"]["raw_sheet"], "District-level_Data(original)")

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

    def test_main_grid_is_v02_window_and_excludes_legacy_prefix(self):
        self.assertEqual(len(self.panel), 1872)
        self.assertEqual(self.panel["district"].nunique(), 16)
        self.assertEqual(self.panel["date"].nunique(), 117)
        self.assertEqual(int(self.panel.duplicated(["date", "district"]).sum()), 0)
        self.assertTrue((self.panel.groupby("date").size() == 16).all())
        self.assertTrue((self.panel.groupby("district").size() == 117).all())
        months = set(self.panel["date"].dt.strftime("%Y-%m"))
        self.assertEqual(months, set(pd.period_range("2016-01", "2025-09", freq="M").astype(str)))
        self.assertEqual(self.panel["date"].min().date().isoformat(), "2016-01-01")
        self.assertEqual(self.panel["date"].max().date().isoformat(), "2025-09-01")
        excluded = self.panel["date"].between("2014-07-01", "2015-12-01").sum()
        self.assertEqual(int(excluded), 0)

    def test_source_audit_is_full_extent_but_not_the_main_panel(self):
        self.assertEqual(len(self.source), 2160)
        self.assertEqual(self.source["date"].nunique(), 135)
        self.assertEqual(self.source["district"].nunique(), 16)
        self.assertEqual(self.source["date"].min().date().isoformat(), "2014-07-01")
        self.assertEqual(self.source["date"].max().date().isoformat(), "2025-09-01")
        self.assertEqual(int(self.source.duplicated(["date", "district"]).sum()), 0)
        self.assertEqual(len(self.source.loc[self.source["date"].between("2014-07-01", "2015-12-01")]), 288)
        self.assertEqual(tuple(self.source.columns), STANDARD_COLUMNS)

    def test_panel_values_are_exactly_the_original_district_pm25_values(self):
        rebuilt = build_standard_panel(self.raw.copy(), self.cfg)
        rebuilt["date"] = pd.to_datetime(rebuilt["date"])
        rebuilt_main = select_window(rebuilt, self.cfg["windows"]["D_all"]).reset_index(drop=True)
        pd.testing.assert_frame_equal(rebuilt_main, self.panel, check_dtype=False)
        pd.testing.assert_frame_equal(self.panel, rebuilt_main, check_dtype=False)
        self.assertEqual(int(self.panel["pm25_ugm3"].isna().sum()), 0)
        self.assertTrue((self.panel["pm25_ugm3"] > 0).all())
        self.assertAlmostEqual(float(self.panel["pm25_ugm3"].min()), 11.8)
        self.assertAlmostEqual(float(self.panel["pm25_ugm3"].max()), 78.0)
        self.assertAlmostEqual(float(self.panel["pm25_ugm3"].mean()), 33.20176282051282)
        self.assertEqual(self.source["pm25_ugm3"].nunique(), 154)
        self.assertEqual(len(self.source["pm25_ugm3"]), len(self.raw))

    def test_declared_design_windows(self):
        for name, expected in self.cfg["windows"].items():
            subset = select_window(self.panel, expected)
            self.assertEqual(len(subset), expected["expected_rows"], name)
            self.assertEqual(subset["date"].nunique(), expected["expected_months"], name)
            self.assertEqual(subset["district"].nunique(), 16, name)
            self.assertEqual(int(subset.duplicated(["date", "district"]).sum()), 0, name)
        self.assertEqual(self.cfg["windows"]["D_all"]["expected_rows"], 1872)
        self.assertEqual(self.cfg["windows"]["D_full"]["expected_rows"], 1728)
        self.assertEqual(self.cfg["windows"]["Train"]["expected_rows"], 768)
        self.assertEqual(self.cfg["windows"]["Val"]["expected_rows"], 192)
        self.assertEqual(self.cfg["windows"]["Test"]["expected_rows"], 336)

    def test_qc_counts_and_authoritative_artifacts(self):
        self.assertEqual(self.qc["check_totals"]["total_checks"], 46)
        self.assertEqual(self.qc["check_totals"]["passed"], 46)
        self.assertEqual(self.qc["check_totals"]["failed"], [])
        self.assertEqual(self.qc["output"]["sha256"], sha256_file(panel_path()))
        self.assertEqual(self.qc["source_audit_output"]["sha256"], sha256_file(source_panel_path()))
        self.assertEqual(self.qc["gate_assessment"]["outcome"], "G1_PASSED")
        self.assertEqual(self.qc["gate_assessment"]["state_gate_status"], "passed")
        self.assertFalse(self.qc["gate_assessment"]["must_not_start_P2"])
        self.assertEqual(self.qc["gate_assessment"]["blockers"], [])
        self.assertTrue(all(c["passed"] for c in self.qc["gate_assessment"]["g1_conditions"]))
        self.assertEqual(self.qc["excluded_prefix"]["in_main_rows"], 0)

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
        m = self.audit["main_window_summary"]
        self.assertEqual(m["months"], 117)
        self.assertEqual(m["official_report_values_compared"], 1867)
        self.assertEqual(m["official_report_values_matched"], 1867)
        self.assertEqual(m["official_report_values_mismatched"], 0)
        self.assertEqual(m["official_pm25_values_not_reported"], 5)
        self.assertEqual(m["total_dataset_values"], 1872)
        self.assertEqual(m["months_with_any_official_missing"], ["2022-04", "2022-06", "2022-07"])
        self.assertEqual(m["verification_basis_counts"], {"direct_monthly_report": 112, "official_alternate_page": 1, "header_aware_reparse": 4})

    def test_config_records_v02_rulings_and_mandatory_disclosures(self):
        self.assertEqual(self.cfg["protocol_version"], "0.3")
        self.assertEqual(self.cfg["config_version"], "p1-20261227-v0.3")
        self.assertEqual(self.cfg["excluded_prefix"]["expected_rows"], 288)
        self.assertEqual(self.cfg["excluded_prefix"]["expected_months"], 18)
        self.assertEqual([x["id"] for x in self.cfg["author_rulings"]], ["G1-Q1", "G1-Q2", "G1-Q3"])
        self.assertEqual(self.cfg["author_rulings"][0]["author_quote"], "Q1: 主分析从 2016-01 起")
        self.assertEqual(self.cfg["author_rulings"][1]["author_quote"], "Q2: 保留 original 原值，持续披露来源限制")
        self.assertEqual(self.cfg["author_rulings"][2]["author_quote"], "Q3: 本地分析继续，已确认公开共享，CC BY-NC 4.0")
        self.assertEqual(len(self.cfg["mandatory_disclosures"]["official_silent_values"]), 5)
        statement = self.cfg["mandatory_disclosures"]["official_silent_statement"]
        self.assertIn("[136]", statement)
        self.assertIn("not directly from a readable official monthly report", statement)
        self.assertIn("without imputation", statement)

    def test_state_records_prior_gates_done_and_p6_phase6_1_in_progress(self):
        self.assertEqual(self.state["protocol_version"], "0.3")
        self.assertEqual(self.state["current_phase"], "P6")
        self.assertEqual(self.state["phases"]["P6"]["status"], "in_progress")
        self.assertEqual(self.state["phases"]["P6"]["gate_status"], "pending")
        self.assertTrue(self.state["phases"]["P6"]["evidence"])
        self.assertEqual(self.state["phases"]["P1"]["status"], "done")
        self.assertEqual(self.state["phases"]["P1"]["gate_status"], "passed")
        self.assertEqual(self.state["blocked_by"], [])
        self.assertEqual(self.state["awaiting_student"], [])
        self.assertEqual(self.state["phases"]["P2"]["status"], "done")
        self.assertEqual(self.state["phases"]["P2"]["gate_status"], "passed")
        self.assertTrue(self.state["phases"]["P2"]["evidence"])
        self.assertEqual(self.state["phases"]["P3"]["status"], "done")
        self.assertEqual(self.state["phases"]["P3"]["gate_status"], "passed")
        self.assertEqual(self.state["phases"]["P4"]["status"], "done")
        self.assertEqual(self.state["phases"]["P4"]["gate_status"], "passed")
        self.assertTrue(self.state["phases"]["P4"]["evidence"])
        self.assertEqual(self.state["phases"]["P5"]["status"], "done")
        self.assertEqual(self.state["phases"]["P5"]["gate_status"], "passed")
        self.assertEqual(self.state["phases"]["P0"]["status"], "done")
        self.assertEqual(self.state["phases"]["P0"]["gate_status"], "passed")

    def test_v03_supplementary_sources_and_descriptive_only_boundaries(self):
        supplement = self.cfg["supplementary"]
        self.assertEqual(supplement["status"], "approved_for_P2")
        self.assertFalse(supplement["forecast_use"])
        self.assertFalse(supplement["imputation_by_this_study"])
        self.assertFalse(supplement["test_seen"])
        self.assertEqual(sha256_file(panel_path()), supplement["main_panel_unchanged_sha256"])
        for key in ("district_computed", "city_computed"):
            source = supplement[key]
            self.assertEqual(sha256_file(ROOT / source["path"]), source["sha256"])
        self.assertEqual(supplement["S1"]["expected_months"], 117)
        self.assertEqual(supplement["S1"]["window"], "D_all")
        self.assertEqual(supplement["S2"]["expected_years"], 9)
        self.assertEqual(supplement["S2"]["expected_cv_cells"], 63)
        self.assertEqual(supplement["S2"]["months_per_district_year"], 12)
        self.assertEqual(supplement["S2"]["cv_ddof"], 0)
        self.assertEqual(len(supplement["S2"]["indicators"]), 7)
        protocol = (ROOT / "docs/00_protocol/research_protocol.md").read_text(encoding="utf-8")
        self.assertIn("v0.3（生效版", protocol)
        self.assertIn("### 3.1 v0.3 描述性补充包（S1/S2）", protocol)


if __name__ == "__main__":
    unittest.main(verbosity=2)
