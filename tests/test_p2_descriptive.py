"""P2 fixed descriptive artifacts: formulas, boundaries, disclosures, figures and G2 gate."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from saqra.data import load_config, panel_path, sha256_file  # noqa: E402
from saqra.descriptive import (  # noqa: E402
    DISCLOSURE_MAIN,
    FIGURE_NAMES,
    S1_DISCLOSURE,
    S2_DISCLOSURE,
    TABLE_NAMES,
)

TABLES_DIR = ROOT / "results" / "tables"
FIGURES_DIR = ROOT / "results" / "figures"

INDICATORS = [
    "PM2.5_mean",
    "PM10_mean",
    "O3_mean",
    "NO2_mean",
    "SO2_mean",
    "CO_mean",
    "AQI_Good_Rate_pct",
]
UNITS = {
    "PM2.5_mean": "µg/m³",
    "PM10_mean": "µg/m³",
    "O3_mean": "µg/m³",
    "NO2_mean": "µg/m³",
    "SO2_mean": "µg/m³",
    "CO_mean": "mg/m³",
    "AQI_Good_Rate_pct": "%",
}


class P2DescriptiveContractTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg = load_config()
        cls.panel = pd.read_csv(panel_path(), parse_dates=["date"])
        cls.tables = {
            key: pd.read_csv(TABLES_DIR / name)
            for key, name in TABLE_NAMES.items()
        }
        cls.validation = json.loads(
            (ROOT / "docs/04_results/p2_validation.json").read_text(encoding="utf-8")
        )
        cls.state = json.loads(
            (ROOT / "docs/01_tracking/state.json").read_text(encoding="utf-8")
        )

    def test_fixed_table_set_columns_sizes_and_hash_metadata(self):
        self.assertEqual(set(self.tables), set(TABLE_NAMES))
        self.assertEqual(
            {p.name for p in TABLES_DIR.glob("*.csv")}, set(TABLE_NAMES.values())
        )
        recs = {r["key"]: r for r in self.validation["output_tables"]}
        self.assertEqual(set(recs), set(TABLE_NAMES))
        for key, df in self.tables.items():
            rec = recs[key]
            path = ROOT / rec["path"]
            self.assertTrue(path.is_file(), key)
            self.assertEqual(path.resolve(), (TABLES_DIR / TABLE_NAMES[key]).resolve())
            self.assertEqual(rec["sha256"], sha256_file(path), key)
            self.assertEqual(rec["bytes"], path.stat().st_size, key)
            self.assertEqual(rec["rows"], len(df), key)
            self.assertEqual(rec["columns"], list(df.columns), key)

    def test_rq1_city_monthly_is_equal_weight_and_trailing_is_reserved_blank(self):
        cm = self.tables["city_monthly"]
        self.assertEqual(len(cm), 117)
        dates = pd.to_datetime(cm["date"])
        self.assertTrue(dates.is_monotonic_increasing)
        self.assertEqual(dates.iloc[0].date().isoformat(), "2016-01-01")
        self.assertEqual(dates.iloc[-1].date().isoformat(), "2025-09-01")
        self.assertEqual(dates.nunique(), 117)
        self.assertTrue((cm["n_districts"] == 16).all())
        expected = self.panel.groupby("date")["pm25_ugm3"].mean()
        np.testing.assert_allclose(
            cm["city_mean_pm25_ugm3"].to_numpy(), expected.reindex(dates).to_numpy()
        )
        trailing = expected.rolling(12).mean().reindex(dates).to_numpy()
        self.assertTrue(cm["trailing_12m_pm25_ugm3"].iloc[:11].isna().all())
        self.assertTrue(np.isnan(trailing[:11]).all())
        np.testing.assert_allclose(
            cm["trailing_12m_pm25_ugm3"].iloc[11:].to_numpy(), trailing[11:]
        )
        self.assertAlmostEqual(
            float(cm["trailing_12m_pm25_ugm3"].iloc[11]), 46.989583333333336, places=12
        )
        self.assertAlmostEqual(
            float(cm["trailing_12m_pm25_ugm3"].iloc[-1]), 27.13020833333333, places=12
        )
        self.assertAlmostEqual(float(cm["city_mean_pm25_ugm3"].mean()), 33.201762820512826)
        self.assertAlmostEqual(float(cm["city_mean_pm25_ugm3"].max()), 71.4375)
        self.assertAlmostEqual(float(cm["city_mean_pm25_ugm3"].min()), 12.65625)

    def test_rq1_annual_natural_month_and_district_tables_use_complete_years_only(self):
        p = self.panel[self.panel["year"].between(2016, 2024)].copy()
        self.assertEqual(len(p), 1728)
        am = self.tables["annual_mean"]
        self.assertEqual(am["year"].tolist(), list(range(2016, 2025)))
        self.assertTrue((am["n_months"] == 12).all())
        self.assertTrue((am["n_district_month_obs"] == 192).all())
        expected_annual = p.groupby("year")["pm25_ugm3"].mean()
        np.testing.assert_allclose(
            am["annual_mean_pm25_ugm3"].to_numpy(),
            expected_annual.reindex(am["year"]).to_numpy(),
        )
        self.assertAlmostEqual(float(am["annual_mean_pm25_ugm3"].max()), 46.989583333333336)
        self.assertAlmostEqual(float(am["annual_mean_pm25_ugm3"].min()), 25.4828125)

        obs = self.tables["month_distribution_obs"].copy()
        obs["date"] = pd.to_datetime(obs["date"])
        self.assertEqual(len(obs), 1728)
        self.assertEqual(obs["natural_month"].value_counts().sort_index().tolist(), [144] * 12)
        obs = obs.sort_values(["date", "district"]).reset_index(drop=True)
        exp = p.sort_values(["date", "district"]).reset_index(drop=True)
        self.assertTrue(np.array_equal(obs["date"].to_numpy(), exp["date"].to_numpy()))
        self.assertTrue(np.array_equal(obs["district"].to_numpy(), exp["district"].to_numpy()))
        self.assertTrue(np.array_equal(obs["natural_month"].to_numpy(), exp["month"].to_numpy()))
        np.testing.assert_allclose(obs["pm25_ugm3"].to_numpy(), exp["pm25_ugm3"].to_numpy())

        summary = self.tables["month_distribution_summary"].set_index("natural_month")
        g = obs.groupby("natural_month")["pm25_ugm3"]
        self.assertEqual(summary["n_obs"].tolist(), [144] * 12)
        np.testing.assert_allclose(summary["mean_pm25_ugm3"], g.mean().reindex(summary.index))
        np.testing.assert_allclose(summary["median_pm25_ugm3"], g.median().reindex(summary.index))
        np.testing.assert_allclose(summary["q25_pm25_ugm3"], g.quantile(0.25).reindex(summary.index))
        np.testing.assert_allclose(summary["q75_pm25_ugm3"], g.quantile(0.75).reindex(summary.index))
        np.testing.assert_allclose(summary["min_pm25_ugm3"], g.min().reindex(summary.index))
        np.testing.assert_allclose(summary["max_pm25_ugm3"], g.max().reindex(summary.index))

        dm = self.tables["district_long_term_mean"]
        self.assertEqual(len(dm), 16)
        self.assertEqual(dm["rank"].tolist(), list(range(1, 17)))
        self.assertTrue((dm["n_months"] == 108).all())
        expected_district = p.groupby("district")["pm25_ugm3"].mean().sort_values(ascending=False)
        np.testing.assert_allclose(
            dm["mean_pm25_ugm3"].to_numpy(), expected_district.reindex(dm["district"]).to_numpy()
        )
        self.assertEqual(dm.loc[dm["rank"] == 1, "district"].item(), "Qingpu")
        self.assertEqual(dm.loc[dm["rank"] == 16, "district"].item(), "Pudong")
        self.assertAlmostEqual(float(dm.iloc[0]["mean_pm25_ugm3"] - dm.iloc[-1]["mean_pm25_ugm3"]), 6.296296296296287)

    def test_rq2_dispersion_uses_range_population_sd_and_cv(self):
        disp = self.tables["monthly_dispersion"].copy()
        disp["date"] = pd.to_datetime(disp["date"])
        self.assertEqual(len(disp), 117)
        self.assertTrue((disp["n_districts"] == 16).all())
        dates = disp["date"]
        g = self.panel.groupby("date")["pm25_ugm3"]
        mean = g.mean().reindex(dates).to_numpy()
        lo = g.min().reindex(dates).to_numpy()
        hi = g.max().reindex(dates).to_numpy()
        sd = g.std(ddof=0).reindex(dates).to_numpy()
        np.testing.assert_allclose(disp["city_mean_pm25_ugm3"], mean)
        np.testing.assert_allclose(disp["min_pm25_ugm3"], lo)
        np.testing.assert_allclose(disp["max_pm25_ugm3"], hi)
        np.testing.assert_allclose(disp["range_pm25_ugm3"], hi - lo)
        np.testing.assert_allclose(disp["sd_population_pm25_ugm3"], sd)
        np.testing.assert_allclose(disp["cv"], sd / mean)
        self.assertTrue(np.isfinite(disp["cv"]).all())
        self.assertTrue((disp["cv"] > 0).all())
        self.assertAlmostEqual(float(disp["range_pm25_ugm3"].mean()), 8.021367521367521)
        self.assertAlmostEqual(float(disp["sd_population_pm25_ugm3"].mean()), 2.110525999088937)
        self.assertAlmostEqual(float(disp["cv"].mean()), 0.06553990578540358)
        self.assertEqual(disp.loc[disp["cv"].idxmax(), "date"].date().isoformat(), "2016-08-01")
        self.assertEqual(disp.loc[disp["cv"].idxmin(), "date"].date().isoformat(), "2024-01-01")

    def test_s1_joins_117_months_and_reports_descriptive_differences_not_forecast_error(self):
        cm = self.tables["city_monthly"]
        s1 = self.tables["s1_monthly_comparison"].copy()
        s1["date"] = pd.to_datetime(s1["date"])
        self.assertEqual(len(s1), 117)
        self.assertTrue(np.array_equal(s1["date"].to_numpy(), pd.to_datetime(cm["date"]).to_numpy()))
        city = pd.read_csv(ROOT / self.cfg["supplementary"]["city_computed"]["path"])
        city["date"] = pd.to_datetime(
            dict(year=city["Year"], month=city["Month"], day=1)
        )
        city = city.loc[city["date"].between("2016-01-01", "2025-09-01")].sort_values("date")
        self.assertEqual(len(city), 117)
        self.assertTrue(np.array_equal(s1["date"].to_numpy(), city["date"].to_numpy()))
        np.testing.assert_allclose(s1["city_computed_pm25_ugm3"], city["PM2.5_mean"])
        np.testing.assert_allclose(
            s1["district_equal_weight_pm25_ugm3"], cm["city_mean_pm25_ugm3"]
        )
        np.testing.assert_allclose(
            s1["delta_city_minus_equal_weight_ugm3"],
            s1["city_computed_pm25_ugm3"] - s1["district_equal_weight_pm25_ugm3"],
        )
        delta = s1["delta_city_minus_equal_weight_ugm3"].to_numpy()
        summary = self.tables["s1_summary"]
        self.assertEqual(len(summary), 1)
        r = summary.iloc[0]
        self.assertEqual(int(r["n_months"]), 117)
        self.assertAlmostEqual(float(r["mean_delta"]), delta.mean(), places=14)
        self.assertAlmostEqual(float(r["mean_absolute_delta"]), np.abs(delta).mean(), places=14)
        self.assertAlmostEqual(float(r["root_mean_square_delta"]), np.sqrt(np.mean(delta**2)), places=14)
        self.assertAlmostEqual(float(r["max_absolute_delta"]), np.abs(delta).max(), places=14)
        self.assertEqual(r["max_absolute_delta_date"], "2016-12-01")
        self.assertEqual(int((delta > 0).sum()), 16)
        self.assertEqual(int((delta < 0).sum()), 99)
        self.assertEqual(int((delta == 0).sum()), 2)
        self.assertAlmostEqual(float(r["mean_delta"]), -0.9504807692307692)
        self.assertAlmostEqual(float(r["mean_absolute_delta"]), 1.1118055555555555)
        self.assertAlmostEqual(float(r["root_mean_square_delta"]), 1.4665178983772016)
        self.assertAlmostEqual(float(r["max_absolute_delta"]), 4.1875)

    def test_s2_63_cells_recompute_from_district_computed_annual_means(self):
        s2 = self.tables["s2_annual_cv"]
        self.assertEqual(len(s2), 63)
        self.assertEqual(
            s2.duplicated(["year", "indicator"]).sum(), 0
        )
        self.assertEqual(s2["year"].min(), 2016)
        self.assertEqual(s2["year"].max(), 2024)
        self.assertEqual(set(s2["year"]), set(range(2016, 2025)))
        self.assertEqual(set(s2["indicator"]), set(INDICATORS))
        self.assertTrue((s2["n_districts"] == 16).all())
        self.assertTrue((s2["n_months_per_district"] == 12).all())
        self.assertTrue(np.isfinite(s2["cv"]).all())
        self.assertTrue((s2["cv"] > 0).all())
        for indicator, unit in UNITS.items():
            self.assertEqual(set(s2.loc[s2["indicator"] == indicator, "unit"]), {unit})

        src = pd.read_csv(ROOT / self.cfg["supplementary"]["district_computed"]["path"])
        w = src[src["Year"].between(2016, 2024)].copy()
        self.assertEqual(len(w), 1728)
        for indicator in INDICATORS:
            dy = w.groupby(["Year", "District"])[indicator].mean().groupby("Year")
            expected = pd.DataFrame(
                {
                    "mean": dy.mean(),
                    "sd": dy.std(ddof=0),
                    "min": dy.min(),
                    "max": dy.max(),
                }
            )
            sub = s2.loc[s2["indicator"] == indicator].set_index("year").sort_index()
            np.testing.assert_allclose(sub["district_mean_mean"], expected["mean"].reindex(sub.index))
            np.testing.assert_allclose(sub["sd_population"], expected["sd"].reindex(sub.index))
            np.testing.assert_allclose(sub["district_mean_min"], expected["min"].reindex(sub.index))
            np.testing.assert_allclose(sub["district_mean_max"], expected["max"].reindex(sub.index))
            np.testing.assert_allclose(sub["cv"], sub["sd_population"] / sub["district_mean_mean"])

        imin = s2["cv"].idxmin()
        imax = s2["cv"].idxmax()
        self.assertEqual((int(s2.at[imin, "year"]), s2.at[imin, "indicator"]), (2020, "AQI_Good_Rate_pct"))
        self.assertEqual((int(s2.at[imax, "year"]), s2.at[imax, "indicator"]), (2023, "NO2_mean"))
        self.assertAlmostEqual(float(s2.at[imin, "cv"]), 0.0072482255236389)
        self.assertAlmostEqual(float(s2.at[imax, "cv"]), 0.1576730518884486)

    def test_mandatory_disclosures_are_carried_by_all_tables(self):
        main_tables = [
            "city_monthly",
            "annual_mean",
            "month_distribution_obs",
            "month_distribution_summary",
            "district_long_term_mean",
            "monthly_dispersion",
        ]
        for key in main_tables:
            self.assertTrue((self.tables[key]["disclosure"] == DISCLOSURE_MAIN).all(), key)
        for key in ("s1_monthly_comparison", "s1_summary"):
            self.assertTrue((self.tables[key]["disclosure"] == S1_DISCLOSURE).all(), key)
        self.assertTrue((self.tables["s2_annual_cv"]["disclosure"] == S2_DISCLOSURE).all())
        main = DISCLOSURE_MAIN
        for phrase in (
            "仅[136]标引",
            "非官方月报直接值",
            "保留原值未插补",
            "不是人口加权暴露或官方全市统计指标",
        ):
            self.assertIn(phrase, main)
        for phrase in (
            "computed是发布方重建/补齐的时空连续数据，非直接实测",
            "不进入预测特征、模型、选参或Test",
            "不作因果解释",
            "不是模型预测误差",
        ):
            self.assertIn(phrase, S1_DISCLOSURE)
        for phrase in (
            "computed是发布方重建/补齐的时空连续数据，非直接实测",
            "不进入预测特征、模型、选参或Test",
            "不表示监测质量、因果或预测性能",
            "不计算2025年",
        ):
            self.assertIn(phrase, S2_DISCLOSURE)

    def test_figures_are_six_pngs_of_the_fixed_set_and_validation_is_green(self):
        self.assertEqual(
            {p.name for p in FIGURES_DIR.glob("*.png")}, set(FIGURE_NAMES.values())
        )
        recs = {r["key"]: r for r in self.validation["output_figures"]}
        self.assertEqual(set(recs), set(FIGURE_NAMES))
        for key, rec in recs.items():
            path = ROOT / rec["path"]
            self.assertTrue(path.is_file(), key)
            self.assertEqual(path.resolve(), (FIGURES_DIR / FIGURE_NAMES[key]).resolve())
            self.assertEqual(rec["sha256"], sha256_file(path), key)
            self.assertEqual(rec["bytes"], path.stat().st_size, key)
            self.assertEqual((rec["width"], rec["height"], rec["format"]), (1800, 1300, "PNG"))
            with Image.open(path) as im:
                self.assertEqual(im.format, "PNG", key)
                self.assertEqual(im.size, (1800, 1300), key)
                im.verify()
        self.assertEqual(
            self.validation["check_totals"],
            {"total_checks": 36, "passed": 36, "failed": []},
        )
        ids = [c["id"] for c in self.validation["checks"]]
        self.assertEqual(len(ids), 36)
        self.assertEqual(len(set(ids)), 36)
        self.assertTrue(all(c["passed"] for c in self.validation["checks"]))
        gate = self.validation["gate_assessment"]
        self.assertEqual(gate["outcome"], "G2_PASSED")
        self.assertTrue(gate["all_conditions_passed"])
        self.assertFalse(gate["blocked"])
        self.assertTrue(all(gate["conditions"].values()))
        self.assertEqual(len(gate["conditions"]), 6)
        self.assertEqual(self.validation["protocol_version"], "0.3")
        self.assertEqual(self.validation["config_version"], "p1-20261227-v0.3")
        for rec in self.validation["inputs"].values():
            self.assertEqual(rec["sha256"], sha256_file(ROOT / rec["path"]), rec["path"])

    def test_state_records_p2_g2_closed_and_p6_phase6_1_in_progress(self):
        self.assertEqual(self.state["protocol_version"], "0.3")
        self.assertEqual(self.state["current_phase"], "P6")
        self.assertEqual(self.state["phases"]["P6"]["status"], "in_progress")
        self.assertEqual(self.state["phases"]["P6"]["gate_status"], "pending")
        self.assertTrue(self.state["phases"]["P6"]["evidence"])
        self.assertEqual(self.state["phases"]["P2"]["status"], "done")
        self.assertEqual(self.state["phases"]["P2"]["gate_status"], "passed")
        self.assertGreaterEqual(len(self.state["phases"]["P2"]["evidence"]), 3)
        for rel in self.state["phases"]["P2"]["evidence"]:
            self.assertTrue((ROOT / rel).is_file(), rel)
        self.assertEqual(self.state["phases"]["P3"]["status"], "done")
        self.assertEqual(self.state["phases"]["P3"]["gate_status"], "passed")
        self.assertTrue(self.state["phases"]["P3"]["evidence"])
        self.assertEqual(self.state["phases"]["P4"]["status"], "done")
        self.assertEqual(self.state["phases"]["P4"]["gate_status"], "passed")
        self.assertTrue(self.state["phases"]["P4"]["evidence"])
        self.assertEqual(self.state["blocked_by"], [])
        self.assertEqual(self.state["awaiting_student"], [])
        self.assertEqual(self.state["phases"]["P0"]["status"], "done")
        self.assertEqual(self.state["phases"]["P1"]["gate_status"], "passed")
        self.assertEqual(self.state["phases"]["P5"]["status"], "done")
        self.assertEqual(self.state["phases"]["P5"]["gate_status"], "passed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
