"""Pillow-only P5 locked-test figures.

The four figures are drawn only from the fixed P5 result tables.  They show
point-error summaries, the circular-block stability ranges, district-level
errors, and natural-month errors.  None is a significance test or causality
claim.
"""
from __future__ import annotations

from functools import lru_cache
import math
import os
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

WIDTH, HEIGHT = 1800, 1300
PAPER = (247, 245, 239)
INK = (23, 37, 54)
MUTED = (83, 96, 112)
GRID = (210, 218, 226)
AXIS = (100, 116, 132)
ACCENT = (15, 118, 110)
COLORS = {
    "persistence": (100, 116, 132),
    "historical_same_month_mean": (13, 148, 136),
    "ols": (37, 99, 235),
    "random_forest": (194, 78, 0),
}
SHORT = {
    "persistence": "持续性(lag1)",
    "historical_same_month_mean": "历史同月均值",
    "ols": "OLS",
    "random_forest": "随机森林",
}
METHOD_ORDER = ["persistence", "historical_same_month_mean", "ols", "random_forest"]
COMP_SHORT = {
    "ols_vs_persistence": "OLS 对 持续性",
    "ols_vs_historical_same_month_mean": "OLS 对 同月均值",
    "random_forest_vs_persistence": "随机森林 对 持续性",
    "random_forest_vs_historical_same_month_mean": "随机森林 对 同月均值",
}
DISTRICT_ZH = {
    "Changning": "长宁区", "Chongming": "崇明区", "Fengxian": "奉贤区",
    "Hongkou": "虹口区", "Huangpu": "黄浦区", "Jiading": "嘉定区",
    "Jingan": "静安区", "Jing'an": "静安区", "Jinshan": "金山区", "Minhang": "闵行区",
    "Pudong": "浦东新区", "Putuo": "普陀区", "Qingpu": "青浦区",
    "Songjiang": "松江区", "Xuhui": "徐汇区", "Yangpu": "杨浦区",
    "Baoshan": "宝山区",
}


@lru_cache(maxsize=None)
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    fdir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    candidates = ([fdir / "msyhbd.ttc", fdir / "msyh.ttc", fdir / "simhei.ttf"]
                  if bold else [fdir / "msyh.ttc", fdir / "simhei.ttf", fdir / "segoeui.ttf"])
    for p in candidates:
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except OSError:
                pass
    raise RuntimeError("No usable CJK font found")


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont,
          max_width: int) -> list[str]:
    words: list[str] = []
    token = ""
    for ch in text:
        if ord(ch) > 127 or ch.isspace():
            if token:
                words.append(token)
                token = ""
            words.append(ch)
        else:
            token += ch
    if token:
        words.append(token)
    lines: list[str] = []
    current = ""
    for word in words:
        trial = current + word
        if current and draw.textlength(trial, font=font) > max_width:
            lines.append(current.rstrip())
            current = word.lstrip()
        else:
            current = trial
    if current:
        lines.append(current.rstrip())
    return lines


def _canvas(title: str, subtitle: str, notes: Sequence[str]) -> tuple[Image.Image, ImageDraw.ImageDraw, int, int]:
    img = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(img)
    draw.rectangle((0, 0, WIDTH, 12), fill=ACCENT)
    draw.text((70, 44), title, font=_font(44, True), fill=INK)
    ff = _font(22)
    y = 108
    sub_lines = _wrap(draw, subtitle, ff, WIDTH - 140)
    for line in sub_lines:
        draw.text((70, y), line, font=ff, fill=MUTED)
        y += 30
    content_top = y + 16
    note_lines: list[str] = []
    for n in notes:
        note_lines.extend(_wrap(draw, n, _font(19), WIDTH - 140))
    foot_top = HEIGHT - 30 - len(note_lines) * 25
    draw.line((70, foot_top - 14, WIDTH - 70, foot_top - 14), fill=GRID, width=2)
    yy = foot_top
    for line in note_lines:
        draw.text((70, yy), line, font=_font(19), fill=MUTED)
        yy += 25
    return img, draw, content_top, foot_top - 22


FOOTNOTES = [
    "口径：锁定 Test=2024-01—2025-09，21月×16区=336个区—月（每区21、每月16）；最终重拟在 Train∪Val=2019-01—2023-12 的60月960区—月。四方法全部进入唯一一次锁定 Test，不因结果删区、删月或改口径。",
    "模型：持续性=lag1；历史同月均值=同一区×自然月的最终拟合期目标均值；OLS=带截距普通最小二乘；随机森林=G4选定 rf_d16_l1（500树，max_depth=16，min_samples_leaf=1，random_state=42，31特征，其余 sklearn1.8.0 默认）。",
    "边界：本页数字为锁定 Test 的一次性点估计与固定稳定性检查；按区/自然月分组只作描述，未作正式显著性检验或因果解释。环块bootstrap 95%稳定性范围不是正式置信区间。",
    "数据源：data/processed/forecast_dataset.csv；冻结锁：docs/00_protocol/test_lock_v1.json；SAQRA P5 · 2026-12-27 (Asia/Shanghai)",
]


def _nice_ceiling(value: float, target: int = 5) -> float:
    if not np.isfinite(value) or value <= 0:
        return 1.0
    raw = value / target
    e = math.floor(math.log10(raw))
    b = 10.0 ** e
    for m in (1.0, 2.0, 2.5, 5.0, 10.0):
        if m * b >= raw:
            return m * b * target
    return 10.0 * b * target


def _fmt_tick(v: float) -> str:
    return f"{v:.2f}".rstrip("0").rstrip(".")


def _legend(draw: ImageDraw.ImageDraw, y: int, items: Sequence[tuple[str, tuple[int, int, int]]]) -> None:
    x = 70
    for label, color in items:
        draw.rounded_rectangle((x, y + 3, x + 22, y + 19), radius=3, fill=color)
        draw.text((x + 30, y), label, font=_font(20), fill=INK)
        x += int(draw.textlength(label, font=_font(20))) + 72


def _panel_axes(draw: ImageDraw.ImageDraw, x0: int, y0: int, x1: int, y1: int, vmax: float, nticks: int = 5) -> None:
    for i in range(nticks + 1):
        val = vmax * i / nticks
        yy = y1 - (y1 - y0) * i / nticks
        draw.line((x0, yy, x1, yy), fill=GRID, width=1)
        draw.text((x0 - 14, yy), _fmt_tick(val), font=_font(18), fill=MUTED, anchor="rm")
    draw.line((x0, y0, x0, y1), fill=AXIS, width=2)
    draw.line((x0, y1, x1, y1), fill=AXIS, width=2)


def _overall_figure(overall: pd.DataFrame, out_dir: Path) -> Path:
    title = "P5锁定Test总体误差：四方法 MAE（主）与 RMSE"
    subtitle = "同一336个区—月等权；条值为点估计，不比较 Validation。MAE 主指标；RMSE 同时报告。误差单位 µg/m³。"
    img, draw, top, foot = _canvas(title, subtitle, FOOTNOTES)
    by = {str(r["method_id"]): r for r in overall.to_dict("records")}
    panels = [("mae", "MAE（主指标）"), ("rmse", "RMSE")]
    for pi, (metric, ptitle) in enumerate(panels):
        x0 = 120 if pi == 0 else 1010
        x1 = 840 if pi == 0 else 1730
        py0 = top + 110
        py1 = foot - 90
        vmax = _nice_ceiling(max(float(by[m][metric]) for m in METHOD_ORDER), 5)
        draw.text((x0, py0 - 46), ptitle + "（µg/m³）", font=_font(26, True), fill=INK)
        _panel_axes(draw, x0, py0, x1, py1, vmax)
        bw = 110
        gap = (x1 - x0) / 4
        for j, m in enumerate(METHOD_ORDER):
            cx = x0 + gap * (j + 0.5)
            val = float(by[m][metric])
            ytop = py1 - (py1 - py0) * val / vmax
            color = COLORS[m]
            draw.rectangle((cx - bw / 2, ytop, cx + bw / 2, py1), fill=color)
            draw.text((cx, ytop - 10), f"{val:.3f}", font=_font(21, True), fill=INK, anchor="mb")
            draw.text((cx, py1 + 10), SHORT[m], font=_font(19), fill=INK, anchor="ma")
    path = out_dir / "p5_overall_error.png"
    img.save(path, format="PNG")
    return path


def _stability_figure(st: pd.DataFrame, out_dir: Path) -> Path:
    title = "P5稳定性：Δ指标点估计与95%稳定性范围"
    subtitle = "Δ=基线−模型，大于0表示模型误差较低。21月起点的连续3月块，5000次重抽样，每次有放回抽7块（seed=42）。"
    img, draw, top, foot = _canvas(title, subtitle, FOOTNOTES)
    # The table uses comparison_id order as generated by p5_evaluation.
    rows = list(st["comparison_id"].astype(str))
    panels = [("delta_mae", "delta_mae_p025", "delta_mae_p975", "ΔMAE"),
              ("delta_rmse", "delta_rmse_p025", "delta_rmse_p975", "ΔRMSE")]
    x0 = 530
    widths = 525
    for pi, (pt, lo, hi, ptitle) in enumerate(panels):
        a = x0 + pi * (widths + 70)
        b = a + widths
        py0 = top + 95
        py1 = foot - 110
        vals = st[pt].astype(float).to_numpy()
        lows = st[lo].astype(float).to_numpy()
        highs = st[hi].astype(float).to_numpy()
        gmin = min(0.0, float(lows.min()))
        gmax = max(0.0, float(highs.max()))
        span = gmax - gmin
        if span == 0:
            span = 1.0
        gmin -= 0.10 * span
        gmax += 0.10 * span
        draw.text((a, py0 - 48), ptitle + "（µg/m³）", font=_font(26, True), fill=INK)
        # vertical grid and axis labels
        for k in range(5):
            vv = gmin + (gmax - gmin) * k / 4
            xx = a + (b - a) * k / 4
            draw.line((xx, py0, xx, py1), fill=GRID, width=1)
            draw.text((xx, py1 + 12), _fmt_tick(vv), font=_font(18), fill=MUTED, anchor="ma")
        xzero = a + (b - a) * (0 - gmin) / (gmax - gmin)
        draw.line((xzero, py0, xzero, py1), fill=INK, width=2)
        for i, cid in enumerate(rows):
            cy = py0 + (py1 - py0) * (i + 0.5) / len(rows)
            if pi == 0:
                draw.text((x0 - 24, cy), COMP_SHORT.get(cid, cid), font=_font(20), fill=INK, anchor="rm")
            model_id = str(st.iloc[i]["model_id"])
            color = COLORS.get(model_id, INK)
            xl = a + (b - a) * (float(lows[i]) - gmin) / (gmax - gmin)
            xh = a + (b - a) * (float(highs[i]) - gmin) / (gmax - gmin)
            xp = a + (b - a) * (float(vals[i]) - gmin) / (gmax - gmin)
            draw.line((xl, cy, xh, cy), fill=color, width=6)
            draw.line((xl, cy - 12, xl, cy + 12), fill=color, width=4)
            draw.line((xh, cy - 12, xh, cy + 12), fill=color, width=4)
            draw.ellipse((xp - 9, cy - 9, xp + 9, cy + 9), fill=color, outline=INK, width=2)
            label = f"{float(vals[i]):.3f}"
            label_font = _font(17, True)
            tw = draw.textlength(label, font=label_font)
            gap = 15
            # Place the numeric label on the side away from zero so the solid
            # reference line and the marker do not cut through the digits.
            if float(vals[i]) >= 0:
                if xp + gap + tw <= b - 2:
                    tx, anchor = xp + gap, "lb"
                else:
                    tx, anchor = xp - gap, "rb"
            else:
                if xp - gap - tw >= a + 2:
                    tx, anchor = xp - gap, "rb"
                else:
                    tx, anchor = xp + gap, "lb"
            draw.text((tx, cy - 12), label, font=label_font, fill=color, anchor=anchor,
                      stroke_width=3, stroke_fill=PAPER)
    draw.text((70, foot - 54), "● 点估计；横线端点为 Δ 的2.5%与97.5%分位。稳定性范围不是显著性检验或正式置信区间。", font=_font(20), fill=MUTED)
    path = out_dir / "p5_stability_ranges.png"
    img.save(path, format="PNG")
    return path


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def _heat_color(t: float) -> tuple[int, int, int]:
    return _mix((239, 247, 255), (20, 81, 144), min(1.0, max(0.0, t)))


def _district_figure(district: pd.DataFrame, out_dir: Path) -> Path:
    title = "P5按区描述：16区 × 四方法 MAE 与 RMSE（Test）"
    subtitle = "每区21个Test区—月；每格为该区同方法的等行平均误差。按区不作显著性比较或优胜区裁决。格内显示四舍五入一位小数，精确值见表。"
    img, draw, top, foot = _canvas(title, subtitle, FOOTNOTES)
    districts = list(dict.fromkeys(district["district"].astype(str)))
    grid_top = top + 70
    grid_bot = foot - 56
    left_labels_x = 70
    table_x = 270
    cell_w = 142
    row_h = (grid_bot - grid_top) / len(districts)
    for pi, (metric, ptitle) in enumerate([("mae", "MAE（主指标）"), ("rmse", "RMSE")]):
        x = table_x + pi * 4 * (cell_w + 14)
        draw.text((x, top - 4), ptitle, font=_font(24, True), fill=INK)
        vals = district[metric].astype(float).to_numpy()
        lo, hi = float(vals.min()), float(vals.max())
        for j, mid in enumerate(METHOD_ORDER):
            draw.text((x + j * cell_w + cell_w / 2, grid_top - 34), ["持续性", "同月均值", "OLS", "RF"][j], font=_font(19, True), fill=INK, anchor="ma")
        for i, d in enumerate(districts):
            yy = grid_top + i * row_h
            if pi == 0:
                nm = DISTRICT_ZH.get(d, d)
                draw.text((left_labels_x, yy + row_h / 2), nm + "  " + d, font=_font(18), fill=INK, anchor="lm")
            for j, mid in enumerate(METHOD_ORDER):
                row = district.loc[district["district"].eq(d) & district["method_id"].eq(mid)]
                q = float(row.iloc[0][metric])
                t = (q - lo) / (hi - lo) if hi > lo else 0.5
                fill = _heat_color(t)
                xx = x + j * cell_w
                inset = 3
                draw.rectangle((xx + inset, yy + inset, xx + cell_w - inset, yy + row_h - inset), fill=fill)
                txt = f"{q:.1f}"
                tf = _font(19, True)
                # dark backgrounds need white text
                draw.text((xx + cell_w / 2, yy + row_h / 2), txt, font=tf,
                          fill=(255, 255, 255) if t > 0.55 else INK, anchor="mm")
    path = out_dir / "p5_district_errors.png"
    img.save(path, format="PNG")
    return path


def _month_figure(month: pd.DataFrame, out_dir: Path) -> Path:
    title = "P5按自然月描述：四方法 MAE 与 RMSE（Test）"
    subtitle = "自然月来自目标月份。1–9月各32行（2024与2025各一年），10–12月各16行（仅2024）；样本覆盖不同，不能把月际差异当模型优劣或作显著性结论。"
    img, draw, top, foot = _canvas(title, subtitle, FOOTNOTES)
    _legend(draw, top + 6, [(SHORT[m], COLORS[m]) for m in METHOD_ORDER])
    for pi, (metric, ptitle) in enumerate([("mae", "MAE（主指标）"), ("rmse", "RMSE")]):
        x0 = 120 if pi == 0 else 1000
        x1 = 850 if pi == 0 else 1730
        y0 = top + 104
        y1 = foot - 88
        vals = month[metric].astype(float).to_numpy()
        vmax = _nice_ceiling(float(vals.max()), 5)
        draw.text((x0, y0 - 44), ptitle + "（µg/m³）", font=_font(25, True), fill=INK)
        _panel_axes(draw, x0, y0, x1, y1, vmax)
        # Shade 10-12 months (last three) to flag different n.
        xm = lambda m: x0 + (x1 - x0) * (float(m) - 1) / 11.0
        draw.rectangle((xm(9.5), y0, x1, y1), fill=(233, 237, 241))
        # redraw grid to keep lines visible over the shade
        for i in range(6):
            yy = y1 - (y1 - y0) * i / 5
            draw.line((x0, yy, x1, yy), fill=GRID, width=1)
        draw.line((x0, y1, x1, y1), fill=AXIS, width=2)
        draw.text((x0 + 6, y0 + 8), "10–12月 n=16/月", font=_font(17), fill=MUTED)
        for mid in METHOD_ORDER:
            sub = month.loc[month["method_id"].eq(mid)].sort_values("natural_month")
            mm = sub["natural_month"].astype(int).to_list()
            vv = sub[metric].astype(float).to_list()
            pts = [(xm(m), y1 - (y1 - y0) * v / vmax) for m, v in zip(mm, vv)]
            draw.line(pts, fill=COLORS[mid], width=4, joint="curve")
            for (px, py) in pts:
                draw.ellipse((px - 4, py - 4, px + 4, py + 4), fill=COLORS[mid])
        for m in range(1, 13):
            draw.text((xm(m), y1 + 8), str(m), font=_font(18), fill=INK, anchor="ma")
        draw.text((x0, y1 + 38), "自然月", font=_font(19), fill=MUTED)
    path = out_dir / "p5_month_errors.png"
    img.save(path, format="PNG")
    return path


def render_p5_figures(overall: pd.DataFrame, stability: pd.DataFrame,
                      district: pd.DataFrame, month: pd.DataFrame,
                      out_dir: str | Path) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    return [
        _overall_figure(overall, out),
        _stability_figure(stability, out),
        _district_figure(district, out),
        _month_figure(month, out),
    ]
