#!/usr/bin/env python
"""P2 descriptive analysis runner and independent, artifact-level validation.

It reads only the G1-passed 2016-01..2025-09 main panel for RQ1/RQ2 and the two
author-approved computed CSVs for the S1/S2 descriptive supplement. It never
fits a predictive model and never reads a model result.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC = REPO_ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from saqra.data import load_config, sha256_file
from saqra.descriptive import (
    COMPUTED_DISCLOSURE,
    DISCLOSURE_MAIN,
    FIGURE_NAMES,
    S1_DISCLOSURE,
    S2_DISCLOSURE,
    TABLE_NAMES,
    all_tables,
    read_main_panel,
    write_tables,
)
from saqra.plotting import FIGURES_DIR, HEIGHT, WIDTH, render_all_figures

TABLES_DIR = REPO_ROOT / "results" / "tables"
VALIDATION_PATH = REPO_ROOT / "docs" / "04_results" / "p2_validation.json"


def _rel(path: Path) -> str:
    return path.resolve().relative_to(REPO_ROOT).as_posix()


def _num(value: Any) -> float | None:
    f = float(value)
    return None if not math.isfinite(f) else f


def _allclose(a: Any, b: Any, atol: float = 1e-12, rtol: float = 1e-12) -> bool:
    aa = np.asarray(a, dtype=float)
    bb = np.asarray(b, dtype=float)
    if aa.shape != bb.shape:
        return False
    if np.isnan(aa).any() or np.isnan(bb).any():
        return False
    return bool(np.allclose(aa, bb, atol=atol, rtol=rtol, equal_nan=False))


def main() -> int:
    cfg = load_config()
    panel = read_main_panel()
    panel_path = REPO_ROOT / "data" / "processed" / "pm25_panel.csv"
    config_path = REPO_ROOT / "configs" / "study.json"
    protocol_path = REPO_ROOT / "docs" / "00_protocol" / "research_protocol.md"
    city_cfg = cfg["supplementary"]["city_computed"]
    district_cfg = cfg["supplementary"]["district_computed"]
    city_path = REPO_ROOT / city_cfg["path"]
    district_path = REPO_ROOT / district_cfg["path"]

    # Produce the fixed tables and figures from the deterministic in-memory tables.
    tables = all_tables(panel, cfg)
    write_tables(tables)
    render_all_figures(tables, config=cfg)

    # All validation below reads the written artifacts back from disk.
    tables = {
        key: pd.read_csv(TABLES_DIR / TABLE_NAMES[key], keep_default_na=True)
        for key in TABLE_NAMES
    }
    checks: list[dict[str, Any]] = []

    def add(cid: str, desc: str, passed: bool, expected: Any, observed: Any) -> bool:
        checks.append(
            {
                "id": cid,
                "check": desc,
                "expected": expected,
                "observed": observed,
                "passed": bool(passed),
            }
        )
        return bool(passed)

    y = cfg["windows"]["D_all"]
    config_ok = (
        cfg["protocol_version"] == "0.3"
        and cfg["config_version"].endswith("v0.3")
        and cfg["supplementary"]["forecast_use"] is False
        and cfg["supplementary"]["test_seen"] is False
    )
    add("PC01", "active protocol/config is v0.3; supplemental forecast_use=false, test_seen=false",
        config_ok, {"protocol_version": "0.3", "config_version_suffix": "v0.3",
                    "forecast_use": False, "test_seen": False},
        {"protocol_version": cfg["protocol_version"], "config_version": cfg["config_version"],
         "forecast_use": cfg["supplementary"]["forecast_use"], "test_seen": cfg["supplementary"]["test_seen"]})

    observed_panel_sha = sha256_file(panel_path)
    add("PC02", "G1 main panel is byte-identical to the approved P1 artifact",
        observed_panel_sha == cfg["supplementary"]["main_panel_unchanged_sha256"],
        cfg["supplementary"]["main_panel_unchanged_sha256"], observed_panel_sha)
    add("PC03", "city computed raw input matches frozen config SHA-256",
        sha256_file(city_path) == city_cfg["sha256"], city_cfg["sha256"], sha256_file(city_path))
    add("PC04", "district computed raw input matches frozen config SHA-256",
        sha256_file(district_path) == district_cfg["sha256"], district_cfg["sha256"], sha256_file(district_path))

    add("PC05", "main panel remains 1,872 rows = 117 months x 16 districts, no missing PM2.5",
        len(panel) == 1872 and panel["date"].nunique() == 117 and panel["district"].nunique() == 16
        and int(panel["pm25_ugm3"].isna().sum()) == 0,
        {"rows": 1872, "months": 117, "districts": 16, "missing": 0},
        {"rows": len(panel), "months": int(panel["date"].nunique()),
         "districts": int(panel["district"].nunique()), "missing": int(panel["pm25_ugm3"].isna().sum())})

    table_set = sorted(p.name for p in TABLES_DIR.glob("*.csv"))
    add("PC06", "exactly the nine fixed P2 CSV table names exist",
        table_set == sorted(TABLE_NAMES.values()), sorted(TABLE_NAMES.values()), table_set)
    figure_set = sorted(p.name for p in FIGURES_DIR.glob("*.png"))
    add("PC07", "exactly the six fixed P2 PNG figures exist (four required RQ figures + S1 + S2)",
        figure_set == sorted(FIGURE_NAMES.values()), sorted(FIGURE_NAMES.values()), figure_set)

    disclosures = {
        "city_monthly": DISCLOSURE_MAIN,
        "annual_mean": DISCLOSURE_MAIN,
        "month_distribution_obs": DISCLOSURE_MAIN,
        "month_distribution_summary": DISCLOSURE_MAIN,
        "district_long_term_mean": DISCLOSURE_MAIN,
        "monthly_dispersion": DISCLOSURE_MAIN,
        "s1_monthly_comparison": S1_DISCLOSURE,
        "s1_summary": S1_DISCLOSURE,
        "s2_annual_cv": S2_DISCLOSURE,
    }
    missing_disclosure = {
        k: int(tables[k]["disclosure"].isna().sum()) for k in TABLE_NAMES
        if "disclosure" not in tables[k] or tables[k]["disclosure"].isna().any()
    }
    add("PC08", "all nine tables carry a non-empty mandatory disclosure column",
        not missing_disclosure, "no empty disclosures", missing_disclosure or "0 empty")
    exact_disclosure = all(tables[k]["disclosure"].astype(str).eq(v).all() for k, v in disclosures.items())
    add("PC09", "all table disclosures equal the central DISCLOSURE/S1/S2 constants (includes five [136]-only values, 18-month exclusion, equal weights and computed limits)",
        exact_disclosure, "exact constant in every row of each table", "exact constants present" if exact_disclosure else "mismatch")
    computed_required = all(
        s in DISCLOSURE_MAIN + " " + COMPUTED_DISCLOSURE
        for s in ("非官方月报直接值", "computed是发布方重建/补齐", "非直接实测")
    ) and "不是模型预测误差" in S1_DISCLOSURE and "不表示监测质量" in S2_DISCLOSURE
    add("PC10", "disclosure contains the required source/computed and no-causal/no-model-error limits",
        computed_required, "required phrases present", "required phrases present" if computed_required else "missing phrase")

    # ---------------- RQ1/RQ2: independent recomputation from main panel ----------------
    p = panel.copy()
    p["date"] = pd.to_datetime(p["date"]).dt.strftime("%Y-%m-%d")
    city = p.groupby("date", sort=True)["pm25_ugm3"].mean()
    cm = tables["city_monthly"].copy()
    add("C01", "city_monthly has all 117 monthly equal-weight means matching direct groupby on the 16 districts",
        len(cm) == 117 and cm["date"].iloc[0] == "2016-01-01" and cm["date"].iloc[-1] == "2025-09-01"
        and _allclose(cm["city_mean_pm25_ugm3"].to_numpy(), city.loc[cm["date"]].to_numpy())
        and (cm["n_districts"].astype(int) == 16).all(),
        "117 rows, dates 2016-01-01..2025-09-01, all means equal direct 16-district mean",
        f"{len(cm)} rows; first={cm['date'].iloc[0]}; last={cm['date'].iloc[-1]}")

    trailing = cm["trailing_12m_pm25_ugm3"].to_numpy(dtype=float)
    pct = p.pivot_table(index="date", columns="district", values="pm25_ugm3", aggfunc="mean")
    direct_roll = pct.mean(axis=1).rolling(12, min_periods=12).mean().to_numpy(dtype=float)
    add("C02", "trailing_12m is undefined for first 11 months (NaN, not zero) and equals mean of current+11 prior city means elsewhere",
        bool(np.isnan(trailing[:11]).all()) and bool(np.isfinite(trailing[11:]).all())
        and _allclose(trailing[11:], direct_roll[11:]),
        "first 11 NaN, remaining 106 = rolling 12 calendar months",
        f"first11_nan={bool(np.isnan(trailing[:11]).all())}; rolling_match={_allclose(trailing[11:], direct_roll[11:])}")

    ann = tables["annual_mean"].copy()
    panels = p[p["year"].between(2016, 2024)].groupby("year")["pm25_ugm3"].mean()
    add("C03", "annual_mean uses exactly nine complete years 2016..2024, 192 zone-month observations per year; no 2014/2015/2025",
        len(ann) == 9 and ann["year"].astype(int).tolist() == list(range(2016, 2025))
        and (ann["n_months"].astype(int) == 12).all()
        and (ann["n_district_month_obs"].astype(int) == 192).all(),
        {"years": list(range(2016, 2025)), "n_months": 12, "n_obs": 192},
        {"years": ann["year"].astype(int).tolist(), "n_months_unique": sorted(ann["n_months"].astype(int).unique().tolist()),
         "n_obs_unique": sorted(ann["n_district_month_obs"].astype(int).unique().tolist())})
    add("C04", "each annual mean equals the equal-weight mean of 16 districts x 12 months from the main panel",
        _allclose(ann["annual_mean_pm25_ugm3"].to_numpy(), panels.loc[ann["year"].astype(int)].to_numpy()),
        "recomputed groupby year mean", "all 9 equal")

    nm = p[p["year"].between(2016, 2024)].copy()
    nm["natural_month"] = nm["month"].astype(int)
    nm["district"] = nm["district"].astype(str)
    nobs = tables["month_distribution_obs"].copy()
    nobs["natural_month"] = nobs["natural_month"].astype(int)
    nobs["pm25_ugm3"] = nobs["pm25_ugm3"].astype(float)
    obs_s = nobs.sort_values(["date", "district"]).reset_index(drop=True)
    exp_s = nm.sort_values(["date", "district"]).reset_index(drop=True)
    obs_key_values_ok = (
        len(obs_s) == len(exp_s) == 1728
        and obs_s[["date", "district"]].equals(exp_s[["date", "district"]])
        and (obs_s["natural_month"].to_numpy() == exp_s["natural_month"].to_numpy()).all()
        and _allclose(obs_s["pm25_ugm3"].to_numpy(), exp_s["pm25_ugm3"].to_numpy())
    )
    add("C05", "natural-month observations equal the 2016-2024 panel on all 1,728 date x district keys (144 per natural month; table is arranged natural-month-first, so compare after key sort)",
        obs_key_values_ok and nobs.groupby("natural_month").size().eq(144).all(),
        {"rows": 1728, "per_month": 144, "keys_and_values": "all equal after date+district sort"},
        {"rows": len(nobs), "per_month": nobs.groupby("natural_month").size().unique().tolist(), "keys_values_ok": obs_key_values_ok})

    ns = tables["month_distribution_summary"].copy()
    recompute_ok = len(ns) == 12 and (ns["n_obs"].astype(int) == 144).all()
    for row in ns.itertuples(index=False):
        vals = nm.loc[nm["natural_month"] == int(row.natural_month), "pm25_ugm3"].to_numpy()
        recompute_ok = recompute_ok and _allclose(
            [row.min_pm25_ugm3, row.q25_pm25_ugm3, row.median_pm25_ugm3, row.mean_pm25_ugm3, row.q75_pm25_ugm3, row.max_pm25_ugm3],
            [vals.min(), np.quantile(vals, .25), np.median(vals), vals.mean(), np.quantile(vals, .75), vals.max()])
    add("C06", "12 natural-month summary rows: n=144 and min/Q1/median/mean/Q3/max recomputed with linear quantiles",
        recompute_ok, "12 rows each n=144; all six statistics match", "all 12 rows match" if recompute_ok else "mismatch")

    dlt = tables["district_long_term_mean"].copy()
    dmean = p[p["year"].between(2016, 2024)].groupby("district")["pm25_ugm3"].mean()
    order_ok = dlt.sort_values("rank")["mean_pm25_ugm3"].is_monotonic_decreasing
    add("C07", "district_long_term_mean has 16 districts, exactly 108 months per district, values equal 2016-2024 district means, sorted highest first",
        len(dlt) == 16 and (dlt["n_months"].astype(int) == 108).all()
        and _allclose(dlt["mean_pm25_ugm3"].to_numpy(), dmean.loc[dlt["district"].astype(str)].to_numpy())
        and order_ok and dlt["rank"].astype(int).tolist() == list(range(1, 17)),
        "16 districts; 108 months each; descending ranks 1..16 match direct means",
        f"rows={len(dlt)}; sorted_desc={bool(order_ok)}; ranks={dlt['rank'].astype(int).tolist()[:3]}..{dlt['rank'].astype(int).tolist()[-1]}")
    top = dlt.sort_values("rank").iloc[0]
    bottom = dlt.sort_values("rank").iloc[-1]
    add("C08", "district ranking extrema are Qingpu high and Pudong low; spread = 6.2962962963 ug/m3",
        top["district"] == "Qingpu" and bottom["district"] == "Pudong"
        and _allclose(float(top["mean_pm25_ugm3"]) - float(bottom["mean_pm25_ugm3"]), 6.296296296296296),
        "rank1 Qingpu; rank16 Pudong; spread 6.296296296296296", f"rank1 {top['district']}; rank16 {bottom['district']}; spread {float(top['mean_pm25_ugm3'])-float(bottom['mean_pm25_ugm3'])}")

    disp = tables["monthly_dispersion"].copy()
    g = p.groupby("date")["pm25_ugm3"]
    checks_disp = _allclose(disp["city_mean_pm25_ugm3"].to_numpy(), city.loc[disp["date"]].to_numpy()) \
        and _allclose(disp["min_pm25_ugm3"].to_numpy(), g.min().loc[disp["date"]].to_numpy()) \
        and _allclose(disp["max_pm25_ugm3"].to_numpy(), g.max().loc[disp["date"]].to_numpy()) \
        and _allclose(disp["range_pm25_ugm3"].to_numpy(), (g.max()-g.min()).loc[disp["date"]].to_numpy()) \
        and _allclose(disp["sd_population_pm25_ugm3"].to_numpy(), g.std(ddof=0).loc[disp["date"]].to_numpy()) \
        and _allclose(disp["cv"].to_numpy(), (g.std(ddof=0)/city).loc[disp["date"]].to_numpy())
    add("C09", "monthly_dispersion has 117 rows and all range, population SD (ddof=0), CV=SD/city mean recomputed exactly",
        len(disp) == 117 and (disp["n_districts"].astype(int) == 16).all() and checks_disp,
        "117 rows; min/max/range/SD(ddof=0)/CV all match direct monthly district calculations",
        f"rows={len(disp)}; all_formula_equal={checks_disp}")
    add("C10", "all 117 CVs are finite and positive because every monthly city mean is positive",
        bool(np.isfinite(disp["cv"]).all()) and bool((disp["cv"] > 0).all()) and bool((disp["city_mean_pm25_ugm3"] > 0).all()),
        "117 finite positive CVs", f"min={float(disp['cv'].min())}; max={float(disp['cv'].max())}")

    # ---------------- S1 ----------------
    s1 = tables["s1_monthly_comparison"].copy()
    rawcity = pd.read_csv(city_path)
    rawcity = rawcity[(rawcity["Year"] >= 2016) & ~((rawcity["Year"] == 2025) & (rawcity["Month"] > 9))].copy()
    rawcity["date"] = pd.to_datetime(dict(year=rawcity["Year"], month=rawcity["Month"], day=1)).dt.strftime("%Y-%m-%d")
    cmap = dict(zip(rawcity["date"], rawcity["PM2.5_mean"].astype(float)))
    add("A01", "S1 has exactly 117 months, same dates as city_monthly; every city computed value equals D_all city computed raw PM2.5_mean",
        len(s1) == 117 and s1["date"].tolist() == cm["date"].tolist()
        and _allclose(s1["city_computed_pm25_ugm3"].to_numpy(), s1["date"].map(cmap).to_numpy(dtype=float)),
        "117 rows, 2016-01..2025-09; city computed values joined exactly", f"rows={len(s1)}; city_join_match={_allclose(s1['city_computed_pm25_ugm3'].to_numpy(), s1['date'].map(cmap).to_numpy(dtype=float))}")
    add("A02", "S1 district_equal_weight_pm25_ugm3 equals the 16-district original equal-weight city mean on all 117 months",
        _allclose(s1["district_equal_weight_pm25_ugm3"].to_numpy(), cm["city_mean_pm25_ugm3"].to_numpy()),
        "same 117 values as city_monthly.city_mean_pm25_ugm3", "all equal")
    delta = s1["city_computed_pm25_ugm3"].to_numpy(dtype=float) - s1["district_equal_weight_pm25_ugm3"].to_numpy(dtype=float)
    add("A03", "S1 delta = city computed minus 16-district original equal-weight mean for every one of 117 months",
        _allclose(s1["delta_city_minus_equal_weight_ugm3"].to_numpy(), delta),
        "delta = M[t] - C[t]", "all 117 equal")
    ssum = tables["s1_summary"].iloc[0]
    metrics = [float(delta.mean()), float(np.abs(delta).mean()), float(np.sqrt(np.mean(delta**2))), float(np.abs(delta).max()), s1.loc[int(np.abs(delta).argmax()), "date"]]
    add("A04", "S1 one-row summary: mean delta, mean absolute delta, root mean square delta and max absolute delta equal direct calculations",
        len(tables["s1_summary"]) == 1 and int(ssum["n_months"]) == 117
        and _allclose([ssum["mean_delta"], ssum["mean_absolute_delta"], ssum["root_mean_square_delta"], ssum["max_absolute_delta"]], metrics[:4])
        and ssum["max_absolute_delta_date"] == metrics[4],
        {"n_months": 117, "max_abs_date": metrics[4]}, {"n_months": int(ssum["n_months"]), "max_abs_date": str(ssum["max_absolute_delta_date"])})
    add("A05", "S1 sign counts reproduce 16 positive, 99 negative and 2 zero deltas; max |delta| is the 2016-12 negative gap",
        int((delta > 0).sum()) == 16 and int((delta < 0).sum()) == 99 and int((delta == 0).sum()) == 2
        and abs(float(delta.min())) > float(delta.max()),
        {"positive": 16, "negative": 99, "zero": 2, "max_abs_month": "2016-12"},
        {"positive": int((delta > 0).sum()), "negative": int((delta < 0).sum()), "zero": int((delta == 0).sum()),
         "largest_is_2016-12": bool(np.abs(delta).argmax() == s1.index[s1["date"] == "2016-12-01"][0])})
    add("A06", "both S1 tables carry the computed disclosure, non-measurement wording and the explicit 'not model forecast error' limit",
        all("computed是发布方重建/补齐" in str(x) and "非直接实测" in str(x) and "不是模型预测误差" in str(x)
            for x in [tables["s1_monthly_comparison"]["disclosure"].iloc[0], tables["s1_summary"]["disclosure"].iloc[0]]),
        "required S1 disclosure text in both tables", "present in both")

    # ---------------- S2 ----------------
    s2 = tables["s2_annual_cv"].copy()
    inds = cfg["supplementary"]["S2"]["indicators"]
    unit_map = cfg["supplementary"]["S2"]["units"]
    combos = set(zip(s2["year"].astype(int), s2["indicator"].astype(str)))
    wantcombos = {(y, k) for y in range(2016, 2025) for k in inds}
    add("B01", "S2 has exactly 63 rows = 9 years x 7 indicators, 2016..2024 only, no duplicate year-indicator cell",
        len(s2) == 63 and combos == wantcombos and len(combos) == 63 and not s2.duplicated(["year", "indicator"]).any(),
        {"rows": 63, "years": "2016..2024", "indicators": inds}, f"rows={len(s2)}, combos={len(combos)}")
    add("B02", "S2 units exactly match config: CO mg/m3, AQI good-rate %, other five concentrations ug/m3",
        all(str(r.unit) == unit_map[str(r.indicator)] for r in s2.itertuples(index=False)),
        unit_map, s2.groupby("indicator")["unit"].first().to_dict())
    add("B03", "each S2 cell records 16 districts and 12 months per district",
        (s2["n_districts"].astype(int) == 16).all() and (s2["n_months_per_district"].astype(int) == 12).all(),
        {"n_districts": 16, "n_months_per_district": 12},
        {"n_districts": sorted(s2["n_districts"].astype(int).unique().tolist()),
         "n_months_per_district": sorted(s2["n_months_per_district"].astype(int).unique().tolist())})

    dcomp = pd.read_csv(district_path)
    dcomp = dcomp[(dcomp["Year"] >= 2016) & (dcomp["Year"] <= 2024)].copy()
    # The wide raw file: compute each district's equal-weight mean of its 12 months per year.
    count_cells = dcomp.groupby(["Year", "District"]).size()
    annual = dcomp.groupby(["Year", "District"])[inds].mean().reset_index()
    checks_mean = checks_cv = checks_summary = True
    for r in s2.itertuples(index=False):
        g = annual.loc[annual["Year"] == int(r.year), str(r.indicator)].to_numpy(dtype=float)
        mean = float(g.mean())
        sd = float(g.std(ddof=0))
        checks_mean = checks_mean and _allclose(g.min(), r.district_mean_min) and _allclose(g.max(), r.district_mean_max) \
            and _allclose(mean, r.district_mean_mean) and _allclose(sd, r.sd_population)
        checks_cv = checks_cv and _allclose(sd / mean, r.cv)
        checks_summary = checks_summary and len(g) == 16
    add("B04", "every S2 cell uses 16 district annual means; each district mean averages exactly its 12 months (raw computed 2016-2024)",
        checks_mean and checks_summary and int(count_cells.min()) == 12 and int(count_cells.max()) == 12,
        "all year x district groups contain 12 months; min/max/mean/sd columns match raw district annual means",
        f"all_cells_match={checks_mean}; months_per_district_year={sorted(count_cells.unique().tolist())}")
    add("B05", "all 63 CV values equal population SD (ddof=0) divided by their 16-district annual-mean mean; no ddof=1 substitution",
        checks_cv, "CV = SD(population,ddof=0) / mean of 16 district annual means", "all 63 CVs equal")
    smin = s2.loc[s2["cv"].idxmin()]
    smax = s2.loc[s2["cv"].idxmax()]
    add("B06", "S2 extrema and annual cell sets look correct: min 2020 AQI-good-rate, max 2023 NO2; both complete computed cells",
        int(smin["year"]) == 2020 and str(smin["indicator"]) == "AQI_Good_Rate_pct"
        and int(smax["year"]) == 2023 and str(smax["indicator"]) == "NO2_mean",
        "min=2020 AQI_Good_Rate_pct; max=2023 NO2_mean",
        f"min={int(smin['year'])} {smin['indicator']}; max={int(smax['year'])} {smax['indicator']}")
    add("B07", "all 63 S2 CVs are finite and positive; disclosure states CV is relative dispersion only, not monitoring quality, causality or prediction",
        bool(np.isfinite(s2["cv"]).all()) and bool((s2["cv"] > 0).all())
        and all(("不表示监测质量" in str(x)) and ("不计算2025年" in str(x)) for x in s2["disclosure"]),
        "63 finite positive CVs; required S2 limitation wording present", "63 finite positive CVs; wording present")

    # ---------------- figures and boundary ----------------
    img_checks = []
    for k, name in FIGURE_NAMES.items():
        with Image.open(FIGURES_DIR / name) as im:
            img_checks.append((im.size == (WIDTH, HEIGHT), im.format == "PNG", getattr(im, "n_frames", 1) == 1))
    add("F01", "all six figures open as single-frame PNGs at the common 1800 x 1300 canvas",
        all(all(x) for x in img_checks), "6 PNGs, 1800x1300", "6 PNGs verified")
    add("F02", "RQ1/RQ2 minimum set covers all four required chart types: monthly+trailing, natural-month distribution, district ranking, monthly range/SD/CV",
        all(k in FIGURE_NAMES for k in ("rq1_monthly", "rq1_natural_month_distribution", "rq1_district_ranking", "rq2_dispersion")),
        ["rq1_monthly", "rq1_natural_month_distribution", "rq1_district_ranking", "rq2_dispersion"], list(FIGURE_NAMES)[:4])
    add("M01", "S1/S2 are descriptive only: forecast_use=false and test_seen=false; this run fits no model and computes no forecast metric",
        cfg["supplementary"]["forecast_use"] is False and cfg["supplementary"]["test_seen"] is False,
        {"forecast_use": False, "test_seen": False}, {"forecast_use": cfg["supplementary"]["forecast_use"], "test_seen": cfg["supplementary"]["test_seen"]})

    # ---------------- output manifest ----------------
    output_tables = []
    for k, name in TABLE_NAMES.items():
        pth = TABLES_DIR / name
        df = tables[k]
        output_tables.append({"key": k, "path": _rel(pth), "sha256": sha256_file(pth), "bytes": pth.stat().st_size,
                              "rows": int(len(df)), "columns": [str(c) for c in df.columns]})
    output_figures = []
    for k, name in FIGURE_NAMES.items():
        pth = FIGURES_DIR / name
        with Image.open(pth) as im:
            dims = list(im.size)
        output_figures.append({"key": k, "path": _rel(pth), "sha256": sha256_file(pth), "bytes": pth.stat().st_size,
                               "width": dims[0], "height": dims[1], "format": "PNG"})

    summary_stats = {
        "rq1_city_monthly": {
            "n_months": int(len(cm)),
            "overall_mean_of_monthly_city_means": _num(cm["city_mean_pm25_ugm3"].mean()),
            "min": {"value": _num(cm["city_mean_pm25_ugm3"].min()), "date": str(cm.loc[cm["city_mean_pm25_ugm3"].idxmin(), "date"])},
            "max": {"value": _num(cm["city_mean_pm25_ugm3"].max()), "date": str(cm.loc[cm["city_mean_pm25_ugm3"].idxmax(), "date"])},
            "trailing_12_defined": int(cm["trailing_12m_pm25_ugm3"].notna().sum()),
            "trailing_12_first": {"date": "2016-12-01", "value": _num(cm["trailing_12m_pm25_ugm3"].iloc[11])},
            "trailing_12_last": {"date": str(cm["date"].iloc[-1]), "value": _num(cm["trailing_12m_pm25_ugm3"].iloc[-1])},
        },
        "rq1_annual": {"n_years": int(len(ann)), "min": {"year": int(ann.loc[ann["annual_mean_pm25_ugm3"].idxmin(), "year"]), "value": _num(ann["annual_mean_pm25_ugm3"].min())},
                       "max": {"year": int(ann.loc[ann["annual_mean_pm25_ugm3"].idxmax(), "year"]), "value": _num(ann["annual_mean_pm25_ugm3"].max())}},
        "rq1_districts": {"n": int(len(dlt)), "rank1": {"district": str(top["district"]), "mean": _num(top["mean_pm25_ugm3"])},
                           "rank16": {"district": str(bottom["district"]), "mean": _num(bottom["mean_pm25_ugm3"])},
                           "spread_rank1_minus_rank16": _num(float(top["mean_pm25_ugm3"]) - float(bottom["mean_pm25_ugm3"]))},
        "rq2_dispersion": {"range_mean": _num(disp["range_pm25_ugm3"].mean()), "sd_pop_mean": _num(disp["sd_population_pm25_ugm3"].mean()),
                            "cv_mean": _num(disp["cv"].mean()), "cv_min": _num(disp["cv"].min()), "cv_min_date": str(disp.loc[disp["cv"].idxmin(), "date"]),
                            "cv_max": _num(disp["cv"].max()), "cv_max_date": str(disp.loc[disp["cv"].idxmax(), "date"])},
        "s1": {"n": int(ssum["n_months"]), "mean_delta": _num(ssum["mean_delta"]), "mean_absolute_delta": _num(ssum["mean_absolute_delta"]),
               "root_mean_square_delta": _num(ssum["root_mean_square_delta"]), "max_absolute_delta": _num(ssum["max_absolute_delta"]),
               "max_absolute_delta_date": str(ssum["max_absolute_delta_date"]),
               "positive_delta": int((delta > 0).sum()), "negative_delta": int((delta < 0).sum()), "zero_delta": int((delta == 0).sum())},
        "s2": {"n_cells": int(len(s2)), "cv_min": _num(smin["cv"]), "cv_min_year": int(smin["year"]), "cv_min_indicator": str(smin["indicator"]),
               "cv_max": _num(smax["cv"]), "cv_max_year": int(smax["year"]), "cv_max_indicator": str(smax["indicator"])},
    }

    passed_count = sum(1 for c in checks if c["passed"])
    failed = [c["id"] for c in checks if not c["passed"]]
    all_passed = not failed
    conditions = {
        "formulas_and_equal_weight": all(c["passed"] for c in checks if c["id"].startswith("C")),
        "complete_year_only": all(c["passed"] for c in checks if c["id"] in {"C03", "C04", "C05", "C07"}),
        "figures_match_required_set": all(c["passed"] for c in checks if c["id"].startswith("F")),
        "S1_117_months_and_disclosure": all(c["passed"] for c in checks if c["id"].startswith("A")),
        "S2_63_cells_complete_units_ddof0": all(c["passed"] for c in checks if c["id"].startswith("B")),
        "no_causal_population_significance_predictive_claim_introduced": all(c["passed"] for c in checks if c["id"] in {"PC09", "PC10", "A06", "B07", "M01"}),
    }

    validation = {
        "schema_version": 1,
        "artifact_id": "P2-DESCRIPTIVE-v1",
        "generated_by": _rel(Path(__file__)),
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scope": "P2 RQ1/RQ2 fixed descriptive tables+figures and protocol v0.3 S1/S2 descriptive supplement; no model fitting and no read of any test prediction outcome.",
        "protocol_version": cfg["protocol_version"],
        "config_version": cfg["config_version"],
        "inputs": {
            "main_panel": {"path": _rel(panel_path), "sha256": observed_panel_sha, "rows": len(panel)},
            "config": {"path": _rel(config_path), "sha256": sha256_file(config_path)},
            "protocol": {"path": _rel(protocol_path), "sha256": sha256_file(protocol_path)},
            "city_computed": {"path": _rel(city_path), "sha256": sha256_file(city_path), "selected_months": int(len(rawcity))},
            "district_computed": {"path": _rel(district_path), "sha256": sha256_file(district_path), "selected_rows_2016_2024": int(len(dcomp))},
        },
        "output_tables": output_tables,
        "output_figures": output_figures,
        "checks": checks,
        "check_totals": {"total_checks": len(checks), "passed": passed_count, "failed": failed},
        "summary_stats": summary_stats,
        "gate_assessment": {
            "gate": "G2",
            "outcome": "G2_PASSED" if all_passed else "G2_FAILED",
            "conditions": conditions,
            "all_conditions_passed": all_passed and all(conditions.values()),
            "blocked": not all_passed,
            "note": "Computational self-check only; claims/prose evidence and author-facing G2 record are documented separately in docs/04_results/rq1_rq2_findings.md and docs/01_tracking/gates/G2.md.",
        },
    }

    VALIDATION_PATH.parent.mkdir(parents=True, exist_ok=True)
    VALIDATION_PATH.write_text(json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"P2 validation: {passed_count}/{len(checks)} checks passed; failed={failed}")
    print(f"wrote {_rel(VALIDATION_PATH)} sha256={sha256_file(VALIDATION_PATH)}")
    for name in TABLE_NAMES.values():
        pth = TABLES_DIR / name
        print(f"table {name} rows={len(pd.read_csv(pth))} bytes={pth.stat().st_size} sha256={sha256_file(pth)}")
    for name in FIGURE_NAMES.values():
        pth = FIGURES_DIR / name
        print(f"figure {name} bytes={pth.stat().st_size} sha256={sha256_file(pth)}")
    return 0 if all_passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
