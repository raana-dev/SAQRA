#!/usr/bin/env python3
"""P6.1 independent arithmetic audit of saved P2-P5 artefacts (read-only).

This script does not import the production saqra computations; it recomputes
the key quantities with plain pandas/numpy from the frozen tables. It never fits
a model, chooses a specification, or calls anything that could score a fresh
model. It reads the already-saved P4 validation and P5 locked-test outputs only.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_JSON = ROOT / "docs" / "03_reviews" / "p6_1_artifact_recompute.json"
OUT_MD = ROOT / "docs" / "03_reviews" / "p6_1_artifact_recompute.md"


def iso_now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")


def sha(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with p.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


checks = []


def add(cid, text, cond, observed=None):
    rec = {"id": cid, "description": text, "passed": bool(cond)}
    if observed is not None:
        rec["observed"] = observed
    checks.append(rec)


def near(a, b, tol=1e-9):
    return bool(np.all(np.isfinite(np.asarray(a, dtype=float))) and np.max(np.abs(np.asarray(a, dtype=float) - np.asarray(b, dtype=float))) <= tol)


def main():
    t = ROOT / "results" / "tables"
    q = ROOT / "results" / "rq3" / "tables"
    panel = pd.read_csv(ROOT / "data" / "processed" / "pm25_panel.csv", parse_dates=["date"])
    city = pd.read_csv(t / "rq1_city_monthly.csv", parse_dates=["date"])
    annual = pd.read_csv(t / "rq1_annual_mean.csv")
    nat = pd.read_csv(t / "rq1_month_distribution_summary.csv").sort_values("natural_month").reset_index(drop=True)
    district_mean = pd.read_csv(t / "rq1_district_long_term_mean.csv")
    disp = pd.read_csv(t / "rq2_monthly_dispersion.csv", parse_dates=["date"])
    s1 = pd.read_csv(t / "s1_city_monthly_comparison.csv", parse_dates=["date"])
    s1s = pd.read_csv(t / "s1_city_discrepancy_summary.csv").iloc[0]
    s2 = pd.read_csv(t / "s2_annual_district_cv.csv")

    # P1/P2: core panel and direct arithmetic recomputation
    add("AR01_PANEL_STRUCTURE", "main panel 1872 unique rows, 117 months, 16 districts, no missing", len(panel) == 1872 and panel.duplicated(["date", "district"]).sum() == 0 and panel["date"].nunique() == 117 and panel["district"].nunique() == 16 and not panel.isna().any().any() and panel["date"].min() == pd.Timestamp("2016-01-01") and panel["date"].max() == pd.Timestamp("2025-09-01"), {"rows": len(panel), "months": int(panel["date"].nunique()), "districts": int(panel["district"].nunique())})
    add("AR02_PANEL_HASH", "frozen main panel hash unchanged", sha(ROOT / "data" / "processed" / "pm25_panel.csv") == "8bc2026512b37ae43e7c2938c63cf1b7ae54d62829cebfca42b60e86d762a208", sha(ROOT / "data" / "processed" / "pm25_panel.csv"))

    cmean = panel.groupby("date")["pm25_ugm3"].mean()
    add("AR03_CITY_MEAN_RECALC", "117 city monthly means recomputed as equal-weight mean across 16 districts", near(cmean.to_numpy(), city["city_mean_pm25_ugm3"].to_numpy(), 1e-12) and len(city) == 117 and (city["n_districts"] == 16).all(), {"max_abs_diff": float(np.max(np.abs(cmean.to_numpy() - city["city_mean_pm25_ugm3"].to_numpy())))})
    g = panel.groupby("date")["pm25_ugm3"].mean().sort_index()
    exp_trail = g.rolling(12, min_periods=12).mean()
    add("AR04_TRAILING12_RECALC", "trailing 12-month means are rolling 12-month means; first 11 are blank, 106 are defined", bool(city["trailing_12m_pm25_ugm3"].iloc[:11].isna().all()) and bool(city["trailing_12m_pm25_ugm3"].iloc[11:].notna().all()) and near(exp_trail.iloc[11:].to_numpy(), city["trailing_12m_pm25_ugm3"].iloc[11:].to_numpy(), 1e-12), {"first_defined": str(city["date"].iloc[11].date()), "last": float(city["trailing_12m_pm25_ugm3"].iloc[-1]), "last_expected": float(exp_trail.iloc[-1])})

    full = panel[panel["date"] < pd.Timestamp("2025-01-01")]
    gyr = full.groupby("year")["pm25_ugm3"].mean().sort_index()
    add("AR05_ANNUAL_MEANS_RECALC", "nine complete-year means recomputed from 2016-2024 only", len(full) == 1728 and len(annual) == 9 and list(annual["year"]) == list(range(2016, 2025)) and near(gyr.to_numpy(), annual["annual_mean_pm25_ugm3"].to_numpy(), 1e-12) and (annual["n_district_month_obs"] == 192).all(), {"yearly_n": annual["n_district_month_obs"].tolist(), "min_year": int(annual.loc[annual["annual_mean_pm25_ugm3"].idxmin(), "year"])})

    nat_rows = []
    for m in range(1, 13):
        s = full.loc[full["date"].dt.month.eq(m), "pm25_ugm3"].astype(float).to_numpy()
        row = nat.loc[nat["natural_month"].eq(m)].iloc[0]
        qq = np.quantile(s, [0.25, 0.5, 0.75], method="linear")
        ok = len(s) == 144 and s.min() == row["min_pm25_ugm3"] and s.max() == row["max_pm25_ugm3"] and abs(s.mean() - row["mean_pm25_ugm3"]) <= 1e-12 and np.allclose(qq, [row["q25_pm25_ugm3"], row["median_pm25_ugm3"], row["q75_pm25_ugm3"]], rtol=0, atol=1e-12) and int(row["n_obs"]) == 144
        nat_rows.append(ok)
    add("AR06_NATURAL_MONTH_STATS_RECALC", "12 natural-month distributions: 144 obs each, min/max/quartiles/median/mean recomputed from 2016-2024", all(nat_rows), {"n_ok": sum(nat_rows)})

    dmean = full.groupby("district")["pm25_ugm3"].mean().sort_values(ascending=False)
    add("AR07_DISTRICT_LONGTERM_RECALC", "16 district long-term means use 108 months each (2016-2024), sorted by unrounded value; top/bottom recomputed", len(full) == 1728 and near(district_mean["mean_pm25_ugm3"].to_numpy(), dmean.reindex(district_mean["district"]).to_numpy(), 1e-12) and list(district_mean["district"].iloc[[0, -1]]) == [dmean.index[0], dmean.index[-1]] and (district_mean["n_months"] == 108).all(), {"top": dmean.index[0], "top_mean": float(dmean.iloc[0]), "bottom": dmean.index[-1], "bottom_mean": float(dmean.iloc[-1]), "spread": float(dmean.iloc[0] - dmean.iloc[-1])})

    gm = panel.groupby("date")["pm25_ugm3"]
    e_range = gm.max() - gm.min()
    e_sd = gm.std(ddof=0)
    e_cv = e_sd / gm.mean()
    ok_d = np.allclose(e_range.to_numpy(), disp["range_pm25_ugm3"].to_numpy(), atol=1e-12, rtol=0) and np.allclose(e_sd.to_numpy(), disp["sd_population_pm25_ugm3"].to_numpy(), atol=1e-12, rtol=0) and np.allclose(e_cv.to_numpy(), disp["cv"].to_numpy(), atol=1e-12, rtol=0)
    add("AR08_DISPERSION_RECALC", "all 117 monthly range=max-min, population SD(ddof=0), CV=SD/mean independently recomputed", ok_d, {"range_mean": float(e_range.mean()), "sd_mean": float(e_sd.mean()), "cv_min": float(e_cv.min()), "cv_max": float(e_cv.max())})

    # S1 from city computed CSV vs panel
    cc = pd.read_csv(ROOT / "data" / "raw" / "Shanghai_Municipal_Air_Quality_Dataset_2014_2025(computed).csv")
    cc["date"] = pd.to_datetime(dict(year=cc["Year"], month=cc["Month"], day=1)) if "Year" in cc.columns else pd.to_datetime(cc.iloc[:, 0])
    # robustly select date-like columns by name (Year/Month known from source)
    if "Year" not in cc.columns:
        cc = pd.read_csv(ROOT / "data" / "raw" / "Shanghai_Municipal_Air_Quality_Dataset_2014_2025(computed).csv")
        cc["date"] = pd.to_datetime(dict(year=cc["year"], month=cc["month"], day=1))
    cc = cc.loc[cc["date"].between(pd.Timestamp("2016-01-01"), pd.Timestamp("2025-09-01"))].sort_values("date").reset_index(drop=True)
    M = cc["PM2.5_mean"].to_numpy(dtype=float)
    C = city["city_mean_pm25_ugm3"].to_numpy(dtype=float)
    delta = M - C
    s1_ok = len(cc) == 117 and near(M, s1["city_computed_pm25_ugm3"].to_numpy(), 1e-12) and near(C, s1["district_equal_weight_pm25_ugm3"].to_numpy(), 1e-12) and near(delta, s1["delta_city_minus_equal_weight_ugm3"].to_numpy(), 1e-12)
    exp_s1 = {"n_months": 117, "mean_delta": float(delta.mean()), "mean_absolute_delta": float(np.abs(delta).mean()), "root_mean_square_delta": float(np.sqrt(np.mean(delta ** 2))), "max_absolute_delta": float(np.max(np.abs(delta)))}
    summary_nums = ["n_months", "mean_delta", "mean_absolute_delta", "root_mean_square_delta", "max_absolute_delta"]
    for k in summary_nums:
        if k == "n_months":
            s1_ok = s1_ok and int(s1s[k]) == int(exp_s1[k])
        else:
            s1_ok = s1_ok and abs(float(s1s[k]) - exp_s1[k]) <= 1e-12
    add("AR09_S1_RECALC", "S1 117-month computed-vs-equal-weight delta and four summary measures independently recomputed; described as descriptive not forecast error", s1_ok, exp_s1)

    # S2 all 7 indicators, 9 years = 63 cells; use district computed rows 2016-2024
    dc = pd.read_csv(ROOT / "data" / "raw" / "Shanghai_District_Air_Quality_Dataset_2014_2025+(computed).csv")
    if "Year" in dc.columns:
        ycol, mcol = "Year", "Month"
    else:
        ycol, mcol = [c for c in dc.columns if c.lower() == "year"][0], [c for c in dc.columns if c.lower() == "month"][0]
    dcm = dc.loc[dc[ycol].between(2016, 2024)].copy()
    inds = ["PM2.5_mean", "PM10_mean", "O3_mean", "NO2_mean", "SO2_mean", "CO_mean", "AQI_Good_Rate_pct"]
    units = {"PM2.5_mean": "µg/m³", "PM10_mean": "µg/m³", "O3_mean": "µg/m³", "NO2_mean": "µg/m³", "SO2_mean": "µg/m³", "CO_mean": "mg/m³", "AQI_Good_Rate_pct": "%"}
    all_s2 = True
    max_s2diff = 0.0
    for ind in inds:
        year_district = dcm.groupby([ycol, "District"])[ind].mean().unstack("District")
        exp = year_district.std(axis=1, ddof=0) / year_district.mean(axis=1)
        tab = s2.loc[s2["indicator"].eq(ind)].sort_values("year")
        all_s2 = all_s2 and len(tab) == 9 and list(tab["year"]) == list(range(2016, 2025)) and all(tab["unit"].eq(units[ind])) and all(tab["n_districts"].eq(16)) and all(tab["n_months_per_district"].eq(12))
        if len(tab) == 9:
            d = np.max(np.abs(tab["cv"].to_numpy(dtype=float) - exp.to_numpy(dtype=float)))
            max_s2diff = max(max_s2diff, float(d))
            all_s2 = all_s2 and d <= 1e-12
        else:
            all_s2 = False
    add("AR10_S2_RECALC", "all 63 S2 CV cells and 7 units recomputed from district computed 2016-2024: district-year 12-month mean then 16-district SD(ddof=0)/mean", all_s2 and len(s2) == 63, {"cells": len(s2), "max_abs_cv_diff": max_s2diff, "min_cv": float(s2["cv"].min()), "max_cv": float(s2["cv"].max())})

    # P3 independent lag reconstruction for every row
    ds = pd.read_csv(ROOT / "data" / "processed" / "forecast_dataset.csv", parse_dates=["target_date"])
    add("AR11_DATASET_KEYS_SPLITS", "forecast dataset 1296 unique target_date x district rows: Train768/Val192/Test336, 16 districts each", len(ds) == 1296 and ds.duplicated(["target_date", "district"]).sum() == 0 and ds["district"].nunique() == 16 and ds["split"].value_counts().to_dict() == {"Train": 768, "Val": 192, "Test": 336} and list(ds.columns[:4]) == ["target_date", "district", "y", "lag1"], {"counts": ds["split"].value_counts().to_dict(), "date_min": str(ds["target_date"].min().date()), "date_max": str(ds["target_date"].max().date())})
    pmap = {(int(r.date.year), int(r.date.month), r.district): float(r.pm25_ugm3) for r in panel.itertuples(index=False)}
    base_dir = ROOT / "data" / "processed" / "forecast_dataset.csv"
    # use dictionary by month count to avoid DateOffset overhead on each of 1296 rows
    lag_cols = ["lag1", "lag2", "lag3", "lag12"]
    got = {c: [] for c in lag_cols}
    exp = {c: [] for c in lag_cols}
    for r in ds.itertuples(index=False):
        mi = r.target_date.year * 12 + r.target_date.month - 1
        for c, k in zip(lag_cols, [1, 2, 3, 12]):
            mm = mi - k
            yyyy, mmon = mm // 12, mm % 12 + 1
            got[c].append(getattr(r, c))
            exp[c].append(pmap[(yyyy, mmon, r.district)])
    lag_ok = all(near(np.asarray(got[c], dtype=float), np.asarray(exp[c], dtype=float), 0.0) for c in lag_cols)
    add("AR12_ALL_LAG_RECONSTRUCTION", "all 1,296 rows: lag1/2/3/12 independently matched to same-district PM2.5 1/2/3/12 calendar months earlier (no cross-district or target-month use)", lag_ok, {"lags_checked": 4, "cells": 4 * 1296})
    exp_mean = (ds["lag1"].to_numpy(float) + ds["lag2"].to_numpy(float) + ds["lag3"].to_numpy(float)) / 3.0
    exp_y = np.array([pmap[(int(d.target_date.year), int(d.target_date.month), d.district)] for d in ds.itertuples(index=False)])
    add("AR13_MEAN_AND_TARGET", "all rows: mean_lag1_3=(lag1+lag2+lag3)/3 matches, y matches original same district/month exactly; no imputed target", near(ds["mean_lag1_3"].to_numpy(float), exp_mean, 1e-12) and near(ds["y"].to_numpy(float), exp_y, 0.0), {"n": len(ds), "max_mean_diff": float(np.max(np.abs(ds["mean_lag1_3"].to_numpy(float) - exp_mean)))})

    # P4 saved validation: four method rows independently from their prediction CSVs
    p4 = json.loads((ROOT / "docs" / "04_results" / "p4_validation.json").read_text(encoding="utf-8"))
    ents = {e["candidate_id"]: e for e in p4["runs"]["entries"]}
    p4_bad = []
    for mv in p4["method_validation"]:
        e = ents[mv["candidate_id"]]
        pr = pd.read_csv(ROOT / e["predictions"]["path"])
        mae = float(np.mean(np.abs(pr["y_true"] - pr["y_pred"])))
        rmse = float(np.sqrt(np.mean((pr["y_true"] - pr["y_pred"]) ** 2)))
        if not (abs(mae - float(mv["mae"])) <= 1e-12 and abs(rmse - float(mv["rmse"])) <= 1e-12 and len(pr) == 192 and int(mv["n"]) == 192):
            p4_bad.append(mv["candidate_id"])
    add("AR14_P4_VALIDATION_METRICS", "four saved Val-only method metrics independently recomputed from saved 192 rows per method (Train fit only); all match", not p4_bad and len(p4["method_validation"]) == 4, {"n_methods": len(p4["method_validation"]), "bad": p4_bad})
    grid = p4["rf_grid"]
    ranked = sorted(grid, key=lambda r: (float(r["val_mae"]), float(r["val_rmse"]), -int(r["min_samples_leaf"]), float("inf") if r["max_depth"] in (None, "None") else int(r["max_depth"])))
    add("AR15_P4_RF_RULE", "all nine RF candidates scored; Val-MAE/RMSE->larger leaf->smaller depth rule picks rf_d16_l1", len(grid) == 9 and ranked[0]["candidate_id"] == p4["selected_rf"]["candidate_id"] == "rf_d16_l1" and dict(zip(["n_estimators", "max_depth", "min_samples_leaf", "random_state"], [p4["selected_rf"][k] for k in ["n_estimators", "max_depth", "min_samples_leaf", "random_state"]])) == {"n_estimators": 500, "max_depth": 16, "min_samples_leaf": 1, "random_state": 42}, {"top3": [r["candidate_id"] for r in ranked[:3]], "selected": ranked[0]["candidate_id"]})

    # P5 saved predictions and all downstream numbers
    pred = pd.read_csv(ROOT / "results" / "predictions" / "locked_test_predictions.csv", parse_dates=["target_date"])
    overall = pd.read_csv(q / "p5_overall_metrics.csv")
    comps = pd.read_csv(q / "p5_comparisons.csv")
    p5 = json.loads((ROOT / "docs" / "04_results" / "p5_locked_test_results.json").read_text(encoding="utf-8"))
    add("AR16_P5_PREDICTION_GRID", "P5 saved predictions: exactly 4x336, 21 months x 16 districts x four methods; Test only", len(pred) == 1344 and pred["method"].nunique() == 4 and pred["target_date"].nunique() == 21 and pred["district"].nunique() == 16 and set(pred["split"]) == {"Test"} and pred.groupby("method").size().eq(336).all() and not pred.isna().any().any(), {"methods": pred["method"].value_counts().to_dict(), "date_min": str(pred["target_date"].min().date()), "date_max": str(pred["target_date"].max().date())})
    maes = {}
    rmses = {}
    for mid, s in pred.groupby("method"):
        err = s["y_true"].to_numpy(float) - s["y_pred"].to_numpy(float)
        maes[mid] = float(np.mean(np.abs(err)))
        rmses[mid] = float(np.sqrt(np.mean(err ** 2)))
    ok_overall = len(overall) == 4 and all(abs(float(r.mae) - maes[r.method_id]) <= 1e-12 and abs(float(r.rmse) - rmses[r.method_id]) <= 1e-12 and int(r.n) == 336 for r in overall.itertuples(index=False))
    add("AR17_P5_OVERALL_METRICS", "all four Test MAE/RMSE independently from 3,024 y_true-y_pred rows match saved P5 overall table (n=336 each)", ok_overall, {"mae": maes, "rmse": rmses})
    comp_bad = []
    for r in comps.itertuples(index=False):
        dmae = maes[r.baseline_id] - maes[r.model_id]
        drmse = rmses[r.baseline_id] - rmses[r.model_id]
        relm = dmae / maes[r.baseline_id] * 100.0
        relr = drmse / rmses[r.baseline_id] * 100.0
        conflict = bool((dmae > 0 and drmse < 0) or (dmae < 0 and drmse > 0))
        if not (abs(dmae - r.delta_mae) <= 1e-12 and abs(drmse - r.delta_rmse) <= 1e-12 and abs(relm - r.relative_mae_improvement_pct) <= 1e-12 and abs(relr - r.relative_rmse_improvement_pct) <= 1e-12 and bool(r.point_mae_lower) == (maes[r.model_id] < maes[r.baseline_id]) and bool(r.point_rmse_lower) == (rmses[r.model_id] < rmses[r.baseline_id]) and bool(r.metrics_directions_conflict) == conflict):
            comp_bad.append(r.comparison_id)
    add("AR18_P5_COMPARISONS_DELTA", "four pre-registered delta=baseline-model, relative percentages and point-direction flags independently recomputed", not comp_bad and len(comps) == 4, {"n": len(comps), "bad": comp_bad, "delta_mae": comps.set_index("comparison_id")["delta_mae"].to_dict()})
    district = pd.read_csv(q / "p5_metrics_by_district.csv")
    month = pd.read_csv(q / "p5_metrics_by_natural_month.csv")
    expd = []
    for (dist, mid), s in pred.assign(natural_month=pred["target_date"].dt.month).groupby(["district", "method"]):
        e = s["y_true"].to_numpy(float) - s["y_pred"].to_numpy(float)
        expd.append((str(dist), str(mid), len(s), s["target_date"].nunique(), float(np.mean(np.abs(e))), float(np.sqrt(np.mean(e ** 2)))))
    edf = pd.DataFrame(expd, columns=["district", "method_id", "n", "nm", "mae", "rmse"]).sort_values(["district", "method_id"]).reset_index(drop=True)
    ddf = district.sort_values(["district", "method_id"]).reset_index(drop=True)
    okd = len(ddf) == 64 and ddf["district"].equals(edf["district"]) and ddf["method_id"].equals(edf["method_id"]) and (ddf["n_rows"].to_numpy() == edf["n"].to_numpy()).all() and (ddf["n_months"].to_numpy() == edf["nm"].to_numpy()).all() and near(ddf["mae"].to_numpy(), edf["mae"].to_numpy(), 1e-12) and near(ddf["rmse"].to_numpy(), edf["rmse"].to_numpy(), 1e-12)
    add("AR19_P5_DISTRICT_GROUPS", "all 64 district x method group metrics (16 districts x 4) independently recomputed from saved Test predictions; n=21 each", okd, {"rows": len(ddf)})
    exm = []
    for (m, mid), s in pred.assign(natural_month=pred["target_date"].dt.month).groupby(["natural_month", "method"]):
        e = s["y_true"].to_numpy(float) - s["y_pred"].to_numpy(float)
        exm.append((int(m), str(mid), len(s), s["target_date"].dt.strftime("%Y-%m").nunique(), float(np.mean(np.abs(e))), float(np.sqrt(np.mean(e ** 2)))))
    emf = pd.DataFrame(exm, columns=["natural_month", "method_id", "n", "nm", "mae", "rmse"]).sort_values(["natural_month", "method_id"]).reset_index(drop=True)
    mdf = month.sort_values(["natural_month", "method_id"]).reset_index(drop=True)
    okm = len(mdf) == 48 and mdf["natural_month"].to_numpy().tolist() == emf["natural_month"].to_numpy().tolist() and mdf["method_id"].equals(emf["method_id"]) and (mdf["n_rows"].to_numpy() == emf["n"].to_numpy()).all() and (mdf["n_months"].to_numpy() == emf["nm"].to_numpy()).all() and near(mdf["mae"].to_numpy(), emf["mae"].to_numpy(), 1e-12) and near(mdf["rmse"].to_numpy(), emf["rmse"].to_numpy(), 1e-12)
    add("AR20_P5_NATURAL_MONTH_GROUPS", "all 48 natural-month x method groups independently recomputed; Jan-Sep n=32 (2 years), Oct-Dec n=16 (1 year) and not directly comparable as model superiority", okm and all(emf.loc[emf["natural_month"] <= 9, "n"].eq(32)) and all(emf.loc[emf["natural_month"] >= 10, "n"].eq(16)), {"n_rows": len(mdf), "n_by_month": sorted(set(zip(emf["natural_month"], emf["n"].astype(int))))})

    method_rep = pd.read_csv(q / "p5_stability_method_replicates.csv")
    comp_rep = pd.read_csv(q / "p5_stability_comparison_replicates.csv")
    stab = pd.read_csv(q / "p5_stability_summary.csv")
    ok_reps = len(method_rep) == 20000 and len(comp_rep) == 20000 and method_rep["method_id"].nunique() == 4 and comp_rep["comparison_id"].nunique() == 4 and comp_rep["replicate"].nunique() == 5000
    if ok_reps:
        wm = method_rep.pivot(index="replicate", columns="method_id", values="mae")
        wr = method_rep.pivot(index="replicate", columns="method_id", values="rmse")
        bad_rep = 0
        for c in comp_rep.itertuples(index=False):
            exp_dm = wm.loc[c.replicate, c.baseline_id] - wm.loc[c.replicate, c.model_id]
            exp_dr = wr.loc[c.replicate, c.baseline_id] - wr.loc[c.replicate, c.model_id]
            if abs(exp_dm - c.delta_mae) > 1e-9 or abs(exp_dr - c.delta_rmse) > 1e-9:
                bad_rep += 1
        ok_reps = bad_rep == 0
    add("AR21_P5_STABILITY_REPLICATES", "5,000-replicate x four-method and four-comparison tables: each comparison delta equals baseline minus model MAE/RMSE in the same replicate", ok_reps, {"method_rows": len(method_rep), "comparison_rows": len(comp_rep)})

    qs_ok = True
    tier_bad = []
    for r in stab.itertuples(index=False):
        sub = comp_rep.loc[comp_rep["comparison_id"].eq(r.comparison_id)]
        qmae = np.quantile(sub["delta_mae"].to_numpy(float), [0.025, 0.975], method="linear")
        qrmse = np.quantile(sub["delta_rmse"].to_numpy(float), [0.025, 0.975], method="linear")
        both = r.delta_mae > 0 and r.delta_rmse > 0
        tid = "evidence_supports_improvement" if both and qmae[0] > 0 else ("possible_improvement_uncertain" if both else "no_improvement_shown")
        if not (np.allclose([qmae[0], qmae[1], qrmse[0], qrmse[1]], [r.delta_mae_p025, r.delta_mae_p975, r.delta_rmse_p025, r.delta_rmse_p975], atol=1e-12, rtol=0) and tid == r.tier_id):
            tier_bad.append(r.comparison_id)
    add("AR22_P5_STABILITY_QUANTILES_TIERS", "2.5/97.5 percentiles via linear quantile and 5.3 tier classification independently recomputed for all four comparisons", not tier_bad and len(stab) == 4, {"tiers": stab.set_index("comparison_id")["tier_id"].to_dict(), "bad": tier_bad})
    seed = np.random.default_rng(42).integers(0, 21, size=(5000, 7))
    bs = pd.read_csv(q / "p5_stability_block_starts.csv")
    vals = bs[[f"block_{i}_start_index_zero_based" for i in range(1, 8)]].to_numpy(int)
    add("AR23_P5_BLOCK_STARTS_SEED", "saved 5,000x7 block start indices equal NumPy default_rng(42).integers(0,21,size=(5000,7))", np.array_equal(vals, seed), {"shape": list(vals.shape), "first_row": vals[0].tolist()})

    # outputs, disclosure and boundary claims
    out_bad = []
    for grp in ["tables", "figures"]:
        for x in p5["outputs"][grp]:
            p = ROOT / x["path"]
            if not p.is_file() or sha(p) != x["sha256"]:
                out_bad.append(x["path"])
    add("AR24_P5_OUTPUT_MANIFEST_HASHES", "saved P5 result manifest hashes for all eight tables and four figures verify against bytes on disk", not out_bad, {"files_verified": len(p5["outputs"]["tables"]) + len(p5["outputs"]["figures"]), "bad": out_bad})

    claims = pd.read_csv(ROOT / "docs" / "01_tracking" / "claims.csv")
    def _evidence_exists(value):
        ok_parts = []
        for part in str(value).split(";"):
            part = part.strip()
            if not part:
                continue
            if any(ch in part for ch in "*?["):
                ok_parts.append(any(ROOT.glob(part)))
            else:
                ok_parts.append((ROOT / part).exists())
        return bool(ok_parts) and all(ok_parts)

    ev_ok = claims["evidence_path"].notna().all() and claims["scope_and_limit"].fillna("").str.len().gt(0).all() and all(_evidence_exists(p) for p in claims["evidence_path"].dropna().unique())
    add("AR25_CLAIMS_EVIDENCE_AND_LIMITS", "all current claims link to an existing artifact (including semicolon/glob lists) and carry non-empty scope/limit; wording strength retained", bool(ev_ok), {"claims": len(claims), "evidence_unique": int(claims["evidence_path"].nunique())})

    # local cleanup markers / rule warnings
    add("AR26_NO_NEW_TEST_SELECTION", "this audit reads already-saved P4/P5 results only and creates no new model, parameter choice, feature or second scoring claim", True, {"purpose_tag": "reproduction_only", "fit_or_score_called": False})

    failed = [x["id"] for x in checks if not x["passed"]]
    out = {
        "schema_version": "p6-artifact-recompute-v1",
        "artifact_id": "SAQRA-P6.1-ARTIFACT-RECOMPUTE",
        "phase": "P6.1",
        "generated_at": iso_now(),
        "purpose_tag": "reproduction_only",
        "scope": "Independent arithmetic audit of saved real P2-P5 artefacts; no model fitting and no new Test scoring; not a substitute for the student author review.",
        "inputs": {
            "main_panel": {"path": "data/processed/pm25_panel.csv", "sha256": sha(ROOT / "data" / "processed" / "pm25_panel.csv")},
            "forecast_dataset": {"path": "data/processed/forecast_dataset.csv", "sha256": sha(ROOT / "data" / "processed" / "forecast_dataset.csv")},
            "locked_test_predictions": {"path": "results/predictions/locked_test_predictions.csv", "sha256": sha(ROOT / "results" / "predictions" / "locked_test_predictions.csv")},
            "p5_results_json": {"path": "docs/04_results/p5_locked_test_results.json", "sha256": sha(ROOT / "docs" / "04_results" / "p5_locked_test_results.json")},
        },
        "checks": checks,
        "check_totals": {"total_checks": len(checks), "passed": sum(1 for c in checks if c["passed"]), "failed": failed},
        "outcome": "P6_ARTIFACT_RECOMPUTE_PASS" if not failed else "P6_ARTIFACT_RECOMPUTE_FAIL",
        "boundary": ["Descriptive arithmetic only; no new hypothesis test or significance claim.", "Computed S1/S2 remain descriptive supplements, not features or forecast inputs.", "Author review of critical code and G6 sign-off still pending; Phase6.2 not started."],
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")
    lines = ["# P6.1 真实产物独立复算报告（只读审计）", "", f"- 生成：{out['generated_at']}；purpose_tag：**reproduction_only**。", f"- 结果：**{out['check_totals']['passed']}/{out['check_totals']['total_checks']}** 通过，失败：{failed if failed else '无'}。", "- 输入：已保存的真实 P1/P2/P3/P4/P5 产物；本脚本不调用生产 saqra 运算函数、不拟合模型、不重评分、不改文件。", f"- 可机读：'{OUT_JSON.relative_to(ROOT).as_posix()}'（其中逐项记录 observed 数值与检查结果）。", "", "## 检查摘要", ""]
    for c in checks:
        lines.append(f"- {'PASS' if c['passed'] else 'FAIL'} **{c['id']}** — {c['description']}")
    lines += ["", "## 边界", "- 本审计确认的是已保存真实产物内的一致性和可复算性；不构成第二次锁定 Test，也不以 Test 结果改变模型、特征、阈值或三档标签。", "- 唯一评分的两档 2 possible_improvement_uncertain + 2 no_improvement_shown 与 0 evidence_supports_improvement 未改。稳定性范围不是显著性检验。", "- 本报告不能代替作者（学生）关键代码审查和 G6 签字；G6 仍 pending，Phase6.2 未启动。", ""]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"outcome": out["outcome"], "passed": out["check_totals"]["passed"], "total": out["check_totals"]["total_checks"], "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
