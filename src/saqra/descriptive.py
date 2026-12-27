"""Protocol v0.3 fixed P2 computations: RQ1/RQ2 plus accepted S1/S2 supplements.

All calculations here are descriptive. They use the D_all main panel only for
city means, trailing-12-month means and monthly cross-district dispersion;
D_full (2016--2024) alone is used for annual means, natural-month distributions
and district long-term means. S1/S2 use the publisher-reconstructed computed
CSV files only for the two approved descriptive supplements. No Test-period
predictive reading or model fitting occurs in this module.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .data import REPO_ROOT, load_config, panel_path, sha256_file


TABLES_DIR = REPO_ROOT / "results" / "tables"

# Canonical names are kept in one place so the script, tests, docs and manifest
# refer to the same generated files.
TABLE_NAMES = {
    "city_monthly": "rq1_city_monthly.csv",
    "annual_mean": "rq1_annual_mean.csv",
    "month_distribution_obs": "rq1_month_distribution_obs.csv",
    "month_distribution_summary": "rq1_month_distribution_summary.csv",
    "district_long_term_mean": "rq1_district_long_term_mean.csv",
    "monthly_dispersion": "rq2_monthly_dispersion.csv",
    "s1_monthly_comparison": "s1_city_monthly_comparison.csv",
    "s1_summary": "s1_city_discrepancy_summary.csv",
    "s2_annual_cv": "s2_annual_district_cv.csv",
}

DISCLOSURE_MAIN = (
    "口径：2016-01—2025-09，117个月×16区等权（1872个区—月值）；"
    "2014-07—2015-12的18月/288行旧区划口径已排除；"
    "仅[136]标引，非官方月报直接值：2022-04 Changning 18.4、Hongkou 24.8、Chongming 26.1；"
    "2022-06 Hongkou 20.7；2022-07 Hongkou 20.7（µg/m³），保留原值未插补；"
    "16区等权均值不是人口加权暴露或官方全市统计指标。"
)

COMPUTED_DISCLOSURE = (
    "computed披露：computed是发布方重建/补齐的时空连续数据，非直接实测；"
    "仅用于v0.3批准的S1/S2描述性补充，不替换主面板original PM2.5，"
    "不进入预测特征、模型、选参或Test，不作因果解释。"
)

S1_DISCLOSURE = DISCLOSURE_MAIN + " " + COMPUTED_DISCLOSURE + (
    " S1：delta=全市computed PM2.5−16区original PM2.5等权月均；"
    "mean_delta、平均绝对差、均方根差和最大绝对差是两聚合口径的描述性差异，不是模型预测误差。"
)

S2_DISCLOSURE = DISCLOSURE_MAIN + " " + COMPUTED_DISCLOSURE + (
    " S2：只用2016—2024九个完整年、16区computed、7指标；"
    "每区先对12月等权平均，再对16区年度均值计算CV=SD(ddof=0)/mean（无量纲）；"
    "CV仅表示各区年度均值的相对离散程度，不表示监测质量、因果或预测性能；不计算2025年。"
)

FIGURE_NAMES = {
    "rq1_monthly": "rq1_city_monthly_and_trailing_12m.png",
    "rq1_natural_month_distribution": "rq1_natural_month_distribution.png",
    "rq1_district_ranking": "rq1_district_long_term_mean_ranking.png",
    "rq2_dispersion": "rq2_monthly_range_sd_cv.png",
    "s1_comparison": "s1_city_computed_vs_equal_weight.png",
    "s2_cv_heatmap": "s2_annual_cv_heatmap.png",
}


def require(condition: bool, message: str) -> None:
    """Raise ValueError with a clear message when a fixed contract breaks."""
    if not condition:
        raise ValueError(message)


def read_main_panel() -> pd.DataFrame:
    """Read the v0.2/v0.3 1,872-row original-PM2.5 panel with parsed dates."""
    assert panel_path().exists(), f"missing main panel: {panel_path()}"
    panel = pd.read_csv(panel_path(), parse_dates=["date"])
    require(len(panel) == 1872, f"expected 1,872 main rows, got {len(panel)}")
    require(panel["date"].nunique() == 117, "expected 117 main months")
    require(panel["district"].nunique() == 16, "expected 16 districts")
    require(int(panel.isna().sum().sum()) == 0, "main panel contains missing values")
    return panel


def rq1_rq2_tables(panel: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """Compute all fixed P2 tables from the main original-PM2.5 panel."""
    require(panel["date"].min() == pd.Timestamp("2016-01-01"), "main window start changed")
    require(panel["date"].max() == pd.Timestamp("2025-09-01"), "main window end changed")
    require(int(panel.groupby("date").size().min()) == 16, "not all months have 16 districts")

    # 1) City monthly mean and trailing 12-month mean, all 117 months.
    city = (
        panel.groupby("date", as_index=False, sort=True)["pm25_ugm3"]
        .agg(city_mean_pm25_ugm3="mean", n_districts="size")
        .sort_values("date", kind="mergesort")
        .reset_index(drop=True)
    )
    require(len(city) == 117, "city month table must have 117 rows")
    city["trailing_12m_pm25_ugm3"] = city["city_mean_pm25_ugm3"].rolling(12, min_periods=12).mean()
    require(city["trailing_12m_pm25_ugm3"].iloc[:11].isna().all(), "first 11 trailing means must be blank")
    require(city["trailing_12m_pm25_ugm3"].iloc[11:].notna().all(), "trailing mean missing after month 12")
    require("year" not in city.columns and "month" not in city.columns, "unexpected duplicate field")
    city.insert(1, "year", city["date"].dt.year.astype("int64"))
    city.insert(2, "month", city["date"].dt.month.astype("int64"))
    city["disclosure"] = DISCLOSURE_MAIN
    city = city[["date", "year", "month", "n_districts", "city_mean_pm25_ugm3", "trailing_12m_pm25_ugm3", "disclosure"]]

    # D_full is explicitly 2016--2024; 2025 (partial) cannot enter any annual or
    # natural-month comparison. These are still only 16*108 = 1,728 rows.
    full = panel.loc[panel["year"].between(2016, 2024)].copy()
    require(len(full) == 1728, "D_full must have 1,728 district-month rows")
    require(full["date"].nunique() == 108, "D_full must have 108 months")
    require(full["year"].nunique() == 9, "D_full must have 9 complete years")
    require(int(full.groupby("year")["date"].nunique().min()) == 12, "a D_full year is incomplete")

    # 2) Annual mean of 16*12 district-month values, equal weight.
    annual = (
        full.groupby("year", as_index=False, sort=True)["pm25_ugm3"]
        .agg(annual_mean_pm25_ugm3="mean")
    )
    month_counts = full.groupby("year", as_index=False)["date"].nunique().rename(columns={"date": "n_months"})
    obs_counts = full.groupby("year")["pm25_ugm3"].size().reset_index(name="n_district_month_obs")
    extra = month_counts.merge(obs_counts, on="year", validate="one_to_one")
    annual = annual.merge(extra, on="year", validate="one_to_one")
    annual = annual[["year", "n_months", "n_district_month_obs", "annual_mean_pm25_ugm3"]]
    annual["disclosure"] = DISCLOSURE_MAIN
    require(len(annual) == 9, "annual table must have 9 rows")

    # 3) Natural-month distribution: preserve the 1,728 underlying district-year values.
    month_obs = full.copy()
    month_obs["natural_month"] = month_obs["month"].astype("int64")
    order = {name: i for i, name in enumerate(sorted(month_obs["date"].unique()))}
    month_obs["_date_order"] = month_obs["date"].map(order)
    month_obs = month_obs.sort_values(["natural_month", "_date_order", "district"], kind="mergesort")
    month_obs = month_obs[["date", "year", "month", "natural_month", "district", "pm25_ugm3"]].reset_index(drop=True)
    month_obs["disclosure"] = DISCLOSURE_MAIN
    require(len(month_obs) == 1728, "natural-month observation table must have 1,728 rows")
    require((month_obs.groupby("natural_month").size() == 144).all(), "each month needs 144 observations")
    require((month_obs.groupby("natural_month")["year"].nunique() == 9).all(), "each month needs 9 years")

    month_summary = full.groupby("month", as_index=True)["pm25_ugm3"].agg(
        n_obs="size",
        min_pm25_ugm3="min",
        q25_pm25_ugm3=lambda s: s.quantile(0.25),
        median_pm25_ugm3="median",
        mean_pm25_ugm3="mean",
        q75_pm25_ugm3=lambda s: s.quantile(0.75),
        max_pm25_ugm3="max",
    ).reset_index().rename(columns={"month": "natural_month"})
    month_summary["disclosure"] = DISCLOSURE_MAIN
    require(len(month_summary) == 12, "natural-month summary must have 12 rows")
    require((month_summary["n_obs"] == 144).all(), "month summaries require n=144")

    # 4) District long-term means: each district has exactly 108 complete-year months.
    district = (
        full.groupby("district", as_index=False)["pm25_ugm3"]
        .agg(n_months=("size"), mean_pm25_ugm3="mean")
    )
    district = district.sort_values(["mean_pm25_ugm3", "district"], ascending=[False, True], kind="mergesort").reset_index(drop=True)
    district.insert(0, "rank", np.arange(1, len(district) + 1, dtype="int64"))
    district["disclosure"] = DISCLOSURE_MAIN
    require(len(district) == 16, "district long-term table must have 16 rows")
    require((district["n_months"] == 108).all(), "district long-term mean must use 108 months, not 117")

    # 5) Cross-district dispersion for all 117 months. SD is population SD (ddof=0).
    grouped = panel.groupby("date", sort=True)["pm25_ugm3"]
    disp = grouped.agg(
        n_districts="size",
        city_mean_pm25_ugm3="mean",
        min_pm25_ugm3="min",
        max_pm25_ugm3="max",
    ).reset_index()
    disp["range_pm25_ugm3"] = disp["max_pm25_ugm3"] - disp["min_pm25_ugm3"]
    disp["sd_population_pm25_ugm3"] = grouped.std(ddof=0).to_numpy()
    disp["cv"] = np.where(disp["city_mean_pm25_ugm3"] > 0, disp["sd_population_pm25_ugm3"] / disp["city_mean_pm25_ugm3"], np.nan)
    disp.insert(1, "year", disp["date"].dt.year.astype("int64"))
    disp.insert(2, "month", disp["date"].dt.month.astype("int64"))
    disp["disclosure"] = DISCLOSURE_MAIN
    disp = disp[
        [
            "date", "year", "month", "n_districts", "city_mean_pm25_ugm3",
            "min_pm25_ugm3", "max_pm25_ugm3", "range_pm25_ugm3",
            "sd_population_pm25_ugm3", "cv", "disclosure",
        ]
    ]
    require(len(disp) == 117, "dispersion table must have 117 rows")
    require((disp["n_districts"] == 16).all(), "dispersion requires 16 districts per month")
    require(disp["cv"].notna().all(), "CV undefined for a positive-mean month")

    return {
        "city_monthly": city,
        "annual_mean": annual,
        "month_distribution_obs": month_obs,
        "month_distribution_summary": month_summary,
        "district_long_term_mean": district,
        "monthly_dispersion": disp,
    }


def s1_tables(panel: pd.DataFrame, config: dict[str, Any]) -> dict[str, pd.DataFrame]:
    """S1: city computed PM2.5 vs 16-district original equal-weight mean, 117 months."""
    s1cfg = config["supplementary"]["S1"]
    city_source = REPO_ROOT / config["supplementary"]["city_computed"]["path"]
    require(sha256_file(city_source) == config["supplementary"]["city_computed"]["sha256"], "S1 computed SHA mismatch")
    city_raw = pd.read_csv(city_source)
    require(list(city_raw.columns) == ["Year", "Month", "District", "PM2.5_mean", "PM10_mean", "O3_mean", "NO2_mean", "SO2_mean", "CO_mean", "AQI_Good_Rate_pct"], "S1 city columns changed")
    require(len(city_raw) == 135, "city computed source must have 135 monthly rows")
    require(city_raw["District"].nunique() == 1, "city computed should have one city label")
    require(int(city_raw.duplicated(["Year", "Month"]).sum()) == 0, "duplicate city computed month")

    city = panel.groupby("date", as_index=False, sort=True)["pm25_ugm3"].mean().rename(columns={"pm25_ugm3": "district_equal_weight_pm25_ugm3"})
    city["year"] = city["date"].dt.year.astype("int64")
    city["month"] = city["date"].dt.month.astype("int64")
    lookup = city_raw[["Year", "Month", s1cfg["city_field"]]].copy()
    lookup.columns = ["year", "month", "city_computed_pm25_ugm3"]
    lookup["year"] = lookup["year"].astype("int64")
    lookup["month"] = lookup["month"].astype("int64")
    out = city.merge(lookup, on=["year", "month"], how="left", validate="one_to_one")
    require(len(out) == s1cfg["expected_months"], f"S1 must have exactly {s1cfg["expected_months"]} rows")
    require(out["city_computed_pm25_ugm3"].notna().all(), "S1 city computed join left missing values")
    out["delta_city_minus_equal_weight_ugm3"] = out["city_computed_pm25_ugm3"] - out["district_equal_weight_pm25_ugm3"]
    out["disclosure"] = S1_DISCLOSURE
    out = out[["date", "year", "month", "city_computed_pm25_ugm3", "district_equal_weight_pm25_ugm3", "delta_city_minus_equal_weight_ugm3", "disclosure"]]

    delta = out["delta_city_minus_equal_weight_ugm3"].astype("float64")
    iarg = int(delta.abs().to_numpy().argmax())
    summary = pd.DataFrame([{
        "n_months": int(len(out)),
        "mean_delta": float(delta.mean()),
        "mean_absolute_delta": float(delta.abs().mean()),
        "root_mean_square_delta": float(np.sqrt(np.mean(delta.to_numpy() ** 2))),
        "max_absolute_delta": float(delta.abs().max()),
        "max_absolute_delta_date": out.iloc[iarg]["date"].strftime("%Y-%m-%d"),
        "disclosure": S1_DISCLOSURE,
    }])
    return {"s1_monthly_comparison": out, "s1_summary": summary}


def s2_table(config: dict[str, Any]) -> dict[str, pd.DataFrame]:
    """S2: 2016--2024, 7 indicators, 16-district CV of annual district means."""
    s2cfg = config["supplementary"]["S2"]
    src = REPO_ROOT / config["supplementary"]["district_computed"]["path"]
    require(sha256_file(src) == config["supplementary"]["district_computed"]["sha256"], "S2 computed SHA mismatch")
    raw = pd.read_csv(src)
    need = ["Year", "Month", "District", *s2cfg["indicators"]]
    require(list(raw.columns) == need, "S2 district columns changed")
    require(len(raw) == 2160, "S2 district source must have 2,160 rows")
    require(int(raw["Year"].min()) == 2014 and int(raw["Year"].max()) == 2025, "S2 source years changed")
    data = raw.loc[raw["Year"].between(s2cfg["start_year"], s2cfg["end_year"])].copy()
    require(len(data) == 1728, "S2 must use exactly 9 full years × 12 months × 16 districts")
    require(data["Year"].nunique() == s2cfg["expected_years"], "S2 year count changed")
    require(data["District"].nunique() == s2cfg["districts_per_cell"], "S2 district count changed")
    require(int(data.groupby(["Year", "District"]).size().min()) == 12, "S2 district-year must have 12 months")
    require(data["Month"].between(1, 12).all(), "S2 invalid month")
    for indicator in s2cfg["indicators"]:
        require(data[indicator].notna().all(), f"S2 missing computed value: {indicator}")
        require(np.isfinite(data[indicator].to_numpy()).all(), f"S2 nonfinite computed value: {indicator}")

    annual = data.groupby(["Year", "District"], as_index=False)[list(s2cfg["indicators"])].mean()
    rows = []
    for year in range(s2cfg["start_year"], s2cfg["end_year"] + 1):
        block = annual.loc[annual["Year"] == year]
        for indicator in s2cfg["indicators"]:
            values = block[indicator].astype("float64")
            mean = float(values.mean())
            sd = float(values.std(ddof=s2cfg["cv_ddof"]))
            cv = sd / mean if mean > 0 else np.nan
            rows.append({
                "year": int(year),
                "indicator": indicator,
                "unit": s2cfg["units"][indicator],
                "n_districts": int(values.size),
                "n_months_per_district": int(s2cfg["months_per_district_year"]),
                "district_mean_min": float(values.min()),
                "district_mean_max": float(values.max()),
                "district_mean_mean": mean,
                "sd_population": sd,
                "cv": cv,
                "disclosure": S2_DISCLOSURE,
            })
    out = pd.DataFrame(rows)
    require(len(out) == s2cfg["expected_cv_cells"], "S2 must have exactly 63 CV cells")
    require(out["cv"].notna().all(), "S2 mean must be positive for all cells")
    return {"s2_annual_cv": out}


def all_tables(panel: pd.DataFrame, config: dict[str, Any]) -> dict[str, pd.DataFrame]:
    """Return the nine fixed tables in manifest/name order."""
    out = rq1_rq2_tables(panel)
    out.update(s1_tables(panel, config))
    out.update(s2_table(config))
    missing = set(TABLE_NAMES) - set(out)
    require(not missing, f"missing table computations: {sorted(missing)}")
    return {key: out[key] for key in TABLE_NAMES}


def write_tables(tables: dict[str, pd.DataFrame], out_dir: Path = TABLES_DIR) -> list[Path]:
    """Write CSV tables deterministically (ISO dates, no index)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for key, filename in TABLE_NAMES.items():
        frame = tables[key].copy()
        if "date" in frame.columns:
            frame["date"] = pd.to_datetime(frame["date"]).dt.strftime("%Y-%m-%d")
        dest = out_dir / filename
        frame.to_csv(dest, index=False, encoding="utf-8", lineterminator="\n")
        paths.append(dest)
    return paths


if __name__ == "__main__":
    cfg = load_config()
    p = read_main_panel()
    t = all_tables(p, cfg)
    paths = write_tables(t)
    print(f"Wrote {len(paths)} tables under {TABLES_DIR}")
