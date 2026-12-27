"""Pillow-only figures for the P2 descriptive deliverables.

Every figure is drawn from the in-memory fixed tables so image and CSV cannot
diverge. The environment used for P2 has Pillow (12.3.0) but no Matplotlib or
Seaborn, so these are deliberately explicit, dependency-light PNG drawings.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import math
import os
from typing import Any, Iterable

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

from .data import REPO_ROOT, load_config
from .descriptive import (
    DISCLOSURE_MAIN,
    FIGURE_NAMES,
    S1_DISCLOSURE,
    S2_DISCLOSURE,
)

FIGURES_DIR = REPO_ROOT / "results" / "figures"
WIDTH, HEIGHT = 1800, 1300

PAPER = (247, 245, 239)
INK = (23, 37, 54)
MUTED = (83, 96, 112)
GRID = (210, 218, 226)
AXIS = (100, 116, 132)
BLUE = (37, 99, 235)
LIGHT_BLUE = (96, 165, 250)
TEAL = (13, 148, 136)
ORANGE = (194, 78, 0)
RED = (185, 28, 28)
LEGEND_BG = (239, 245, 252)
ACCENT = (15, 118, 110)


@lru_cache(maxsize=None)
def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """Load Microsoft YaHei (Chinese) and fail clearly if no usable font exists."""
    font_dir = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts"
    candidates = (
        [font_dir / "msyhbd.ttc", font_dir / "msyh.ttc", font_dir / "simhei.ttf"]
        if bold
        else [font_dir / "msyh.ttc", font_dir / "simhei.ttf", font_dir / "segoeui.ttf"]
    )
    for candidate in candidates:
        if candidate.exists():
            try:
                return ImageFont.truetype(str(candidate), size=size)
            except OSError:
                continue
    raise RuntimeError("No usable CJK font found under the Windows font directory")


def _wrap(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    """Character-wise wrap that also keeps Latin runs together where possible."""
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


def _draw_footer(draw: ImageDraw.ImageDraw, kind: str) -> int:
    """Draw mandatory disclosure and source footnote; return its top pixel."""
    if kind == "s1":
        disclosure = S1_DISCLOSURE
        source = (
            "数据源：v0.3 批准的全市 computed PM2.5_mean 与主面板16区 original PM2.5 等权月均。"
            "数据：邓伟、杨海霖、上海海事大学（2026），NESDC；论文 DOI 10.1038/s41597-026-07922-9；"
            "Zenodo record 18017958；许可依据：作者确认 CC BY-NC 4.0。"
        )
    elif kind == "s2":
        disclosure = S2_DISCLOSURE
        source = (
            "数据源：v0.3 批准的区县 computed CSV（2016—2024，7指标）及主面板的强制口径披露。"
            "数据：邓伟、杨海霖、上海海事大学（2026），NESDC；论文 DOI 10.1038/s41597-026-07922-9；"
            "Zenodo record 18017958；许可依据：作者确认 CC BY-NC 4.0。"
        )
    else:
        disclosure = DISCLOSURE_MAIN
        source = (
            "数据源：District-level_Data(original) 的 PM2.5_mean 月均，主分析面板2016-01—2025-09。"
            "数据：邓伟、杨海霖、上海海事大学（2026），NESDC；论文 DOI 10.1038/s41597-026-07922-9；"
            "Zenodo record 18017958；许可依据：作者确认 CC BY-NC 4.0。"
        )
    footnote = _font(19)
    lines: list[str] = []
    for paragraph in (disclosure, source, "SAQRA · P2 描述性结果 · 2026-12-27（Asia/Shanghai）"):
        lines.extend(_wrap(draw, paragraph, footnote, WIDTH - 140))
        lines.append("")
    if lines and lines[-1] == "":
        lines.pop()
    line_h = 27
    top = HEIGHT - 26 - len(lines) * line_h
    draw.line([(70, top - 12), (WIDTH - 70, top - 12)], fill=(158, 158, 150), width=2)
    for i, line in enumerate(lines):
        draw.text((70, top + i * line_h), line, font=footnote, fill=MUTED)
    return top


def _canvas(title: str, subtitle: str, footer_kind: str = "main") -> tuple[Image.Image, ImageDraw.ImageDraw, int]:
    """Create a page with a title, subtitle, and mandatory bottom footnote."""
    img = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rectangle([0, 0, WIDTH, 12], fill=ACCENT)
    draw.text((70, 48), title, font=_font(38, bold=True), fill=INK)
    sub_font = _font(24)
    sub_lines = _wrap(draw, subtitle, sub_font, WIDTH - 140)
    for i, line in enumerate(sub_lines):
        draw.text((70, 108 + i * 32), line, font=sub_font, fill=MUTED)
    footer_top = _draw_footer(draw, footer_kind)
    return img, draw, footer_top


def _fmt_num(value: float, digits: int = 2) -> str:
    return f"{value:.{digits}f}"


def _draw_polyline(draw: ImageDraw.ImageDraw, pts: list[tuple[float, float]], fill: tuple[int, ...], width: int) -> None:
    if len(pts) >= 2:
        draw.line(pts, fill=fill, width=width, joint="curve")


def _segments(n: int, lo: int = 0) -> range:
    return range(lo, lo + n)


def _x_positions(n: int, left: int, right: int) -> list[float]:
    return [left + (right - left) * i / (n - 1) for i in range(n)]


def _y_scale(v: float, lo: float, hi: float, top: int, bottom: int) -> float:
    return bottom - (v - lo) / (hi - lo) * (bottom - top)


def _grid_and_yticks(draw: ImageDraw.ImageDraw, left: int, right: int, top: int, bottom: int,
                     ylo: float, yhi: float, ticks: Iterable[float], label_fmt: str) -> None:
    tick_font = _font(21)
    for tick in ticks:
        y = _y_scale(float(tick), ylo, yhi, top, bottom)
        draw.line([(left, y), (right, y)], fill=GRID, width=1)
        draw.text((left - 16, y), label_fmt.format(tick), font=tick_font, fill=MUTED, anchor="rm")


def _year_xticks(draw: ImageDraw.ImageDraw, dates: pd.Series, left: int, right: int, bottom: int,
                 every: int = 1) -> None:
    dates = pd.to_datetime(dates).reset_index(drop=True)
    f = _font(20)
    pos = _x_positions(len(dates), left, right)
    last_i = len(dates) - 1
    last_date = dates.iloc[last_i]
    for i in range(0, len(dates), 12 * every):
        if dates.iloc[i].month != 1:
            continue
        # When the last month is not January, its YYYY-MM label below replaces
        # the colliding January tick for the same (partial) year.
        if dates.iloc[i].year == last_date.year and last_date.month != 1:
            continue
        draw.text((pos[i], bottom + 18), str(dates.iloc[i].year), font=f, fill=MUTED, anchor="mt")
    if last_i % (12 * every) != 0:
        draw.text((pos[last_i], bottom + 18), str(dates.iloc[last_i].strftime("%Y-%m")), font=f, fill=MUTED, anchor="rt")


def _legend_item(draw: ImageDraw.ImageDraw, x: int, y: int, label: str, color: tuple[int, ...],
                 line: bool = True, dot: bool = False) -> int:
    """Draw one legend item and return the next x position."""
    f = _font(22)
    if line:
        draw.line([(x, y), (x + 42, y)], fill=color, width=5)
        text_x = x + 48
    elif dot:
        draw.ellipse([(x + 4, y - 7), (x + 18, y + 7)], fill=color)
        text_x = x + 28
    else:
        text_x = x
    w = int(draw.textlength(label, font=f))
    draw.text((text_x, y), label, font=f, fill=INK, anchor="lm")
    return text_x + w + 38


def _rq1_monthly(tables: dict[str, pd.DataFrame]) -> Image.Image:
    df = tables["city_monthly"]
    img, draw, foot_top = _canvas(
        "上海16区等权 PM2.5 月均及尾随12月平均（2016-01—2025-09）",
        "月均 = 每月16区 original PM2.5 等权均值；尾随12月只含截至当月及之前12个月。前11个月留空，不填0。单位：µg/m³。",
    )
    left, right, top = 120, 1700, 255
    bottom = min(880, foot_top - 120)
    ylo, yhi = 0.0, 80.0
    _grid_and_yticks(draw, left, right, top, bottom, ylo, yhi, range(0, 81, 20), "{:.0f}")
    xs = _x_positions(len(df), left, right)

    def ypt(v: float) -> float:
        return _y_scale(float(v), ylo, yhi, top, bottom)

    # city monthly line
    pts = [(xs[i], ypt(df.city_mean_pm25_ugm3.iloc[i])) for i in range(len(df))]
    _draw_polyline(draw, pts, BLUE, 4)
    # trailing line starts at index 11; NaN prefix is not drawn and not zeroed.
    tpts = [(xs[i], ypt(df.trailing_12m_pm25_ugm3.iloc[i])) for i in range(11, len(df))]
    _draw_polyline(draw, tpts, ORANGE, 5)
    _year_xticks(draw, df.date, left, right, bottom, every=1)

    lx = 1020
    _legend_item(draw, lx, top - 32, "城市月均（16区等权）", BLUE)
    _legend_item(draw, lx + 360, top - 32, "尾随12月平均", ORANGE)

    imax = int(df.city_mean_pm25_ugm3.idxmax())
    imin = int(df.city_mean_pm25_ugm3.idxmin())
    callouts = [
        (imax, f"最高 {df.city_mean_pm25_ugm3.iloc[imax]:.2f}（2016-01）", 12, -34),
        (imin, f"最低 {df.city_mean_pm25_ugm3.iloc[imin]:.2f}（2025-07）", -125, 28),
    ]
    for i, lab, dx, dy in callouts:
        x, y = xs[i], ypt(df.city_mean_pm25_ugm3.iloc[i])
        draw.ellipse([(x - 7, y - 7), (x + 7, y + 7)], fill=INK)
        draw.text((x + dx, y + dy), lab, font=_font(21, bold=True), fill=INK)

    note = f"117个月城市月均的总均值 {df.city_mean_pm25_ugm3.mean():.2f} µg/m³ · 尾随12月从2016-12起 · 末月2025-09={df.trailing_12m_pm25_ugm3.iloc[-1]:.2f}"
    draw.text((left, bottom + 66), note, font=_font(22), fill=INK)
    return img


def _rq1_natural_month(tables: dict[str, pd.DataFrame]) -> Image.Image:
    obs = tables["month_distribution_obs"]
    summ = tables["month_distribution_summary"].sort_values("natural_month")
    img, draw, foot_top = _canvas(
        "2016—2024年自然月 PM2.5 分布（每月 n=144：16区 × 9年）",
        "每点=一个区—年值（144/月）；箱体=Q1–Q3，粗线=中位数，须=最小值—最大值，菱形=均值。单位：µg/m³。只描述分布，不作因果。",
    )
    left, right, top = 120, 1700, 270
    bottom = min(890, foot_top - 120)
    ylo, yhi = 10.0, 82.0
    _grid_and_yticks(draw, left, right, top, bottom, ylo, yhi, range(10, 81, 10), "{:.0f}")
    step = (right - left) / 12.0
    centers = [left + (i + 0.5) * step for i in range(12)]
    half = step * 0.23

    def ypt(v: float) -> float:
        return _y_scale(float(v), ylo, yhi, top, bottom)

    # individual observations with deterministic horizontal jitter
    for m in range(1, 13):
        block = obs.loc[obs["natural_month"] == m]
        rng = np.random.default_rng(20261227 + m)
        jitter = rng.uniform(-0.27, 0.27, size=len(block)) * step
        cx = centers[m - 1]
        for j, val in enumerate(block["pm25_ugm3"].to_numpy()):
            x = cx + float(jitter[j])
            y = ypt(val)
            draw.ellipse([(x - 4, y - 4), (x + 4, y + 4)], fill=(37, 99, 235, 55))

    for i, row in summ.reset_index(drop=True).iterrows():
        cx = centers[i]
        q1 = ypt(row["q25_pm25_ugm3"])
        q3 = ypt(row["q75_pm25_ugm3"])
        med = ypt(row["median_pm25_ugm3"])
        lo = ypt(row["min_pm25_ugm3"])
        hi = ypt(row["max_pm25_ugm3"])
        draw.line([(cx, lo), (cx, hi)], fill=INK, width=2)
        draw.line([(cx - 12, lo), (cx + 12, lo)], fill=INK, width=2)
        draw.line([(cx - 12, hi), (cx + 12, hi)], fill=INK, width=2)
        draw.rectangle([(cx - half, q3), (cx + half, q1)], fill=(191, 219, 254, 170), outline=BLUE, width=3)
        draw.line([(cx - half, med), (cx + half, med)], fill=INK, width=4)
        mv = ypt(row["mean_pm25_ugm3"])
        draw.polygon([(cx, mv - 9), (cx + 9, mv), (cx, mv + 9), (cx - 9, mv)], fill=ORANGE, outline=ORANGE)

    for i in range(12):
        draw.text((centers[i], bottom + 18), f"{i + 1}月", font=_font(21), fill=MUTED, anchor="mt")
        draw.text((centers[i], bottom + 48), f"均值 {summ.iloc[i].mean_pm25_ugm3:.1f}", font=_font(18), fill=MUTED, anchor="mt")

    # legend line under the subtitle
    _legend_item(draw, 100, top - 40, "144个区—年观测/月", BLUE, line=False, dot=True)
    _legend_item(draw, 460, top - 40, "中位数粗线 / Q1–Q3箱体 / min–max须", INK)
    _legend_item(draw, 980, top - 40, "均值（橙色菱形）", ORANGE, line=False, dot=True)
    return img


def _rq1_district_ranking(tables: dict[str, pd.DataFrame], config: dict[str, Any]) -> Image.Image:
    df = tables["district_long_term_mean"].sort_values("rank")
    zh = config.get("district_zh_names", {})
    img, draw, foot_top = _canvas(
        "16区 PM2.5 长期均值排序（2016—2024，9个完整年）",
        "每区108个月等权平均。排序用未舍入均值，条形标签显示两位小数；最高与最低相差6.30 µg/m³。单位：µg/m³。",
    )
    left, right, top = 360, 1570, 240
    bottom = min(920, foot_top - 110)
    xmax = 42.0
    n = len(df)
    row_h = (bottom - top) / n
    bar_h = row_h * 0.65

    def xpos(v: float) -> float:
        return left + (float(v) / xmax) * (right - left)

    for tick in range(0, 41, 10):
        x = xpos(tick)
        draw.line([(x, top - 12), (x, bottom)], fill=GRID, width=1)
        draw.text((x, bottom + 18), str(tick), font=_font(20), fill=MUTED, anchor="mt")
    for i, row in df.iterrows():
        cy = top + (i + 0.5) * row_h
        y1, y2 = cy - bar_h / 2, cy + bar_h / 2
        label = f"{zh.get(row.district, row.district)} {row.district}"
        draw.text((left - 15, cy), label, font=_font(21), fill=INK, anchor="rm")
        # emphasise the top three with a deeper blue; all bars share the same scale
        color = (30, 64, 175) if int(row["rank"]) <= 3 else (96, 165, 250)
        draw.rectangle([(left, y1), (xpos(row.mean_pm25_ugm3), y2)], fill=color)
        draw.text((xpos(row.mean_pm25_ugm3) + 10, cy), f"{row.mean_pm25_ugm3:.2f}",
                  font=_font(21, bold=True), fill=INK, anchor="lm")
    draw.text((70, bottom + 62), "长期均值仅用2016—2024九个完整年（非117月）；2025年不完整段不入内。", font=_font(21), fill=INK)
    return img


def _rq2_dispersion(tables: dict[str, pd.DataFrame]) -> Image.Image:
    df = tables["monthly_dispersion"]
    img, draw, foot_top = _canvas(
        "逐月跨区差异：极差、总体标准差与变异系数（2016-01—2025-09，117月）",
        "每月16区。极差=max−min；总体标准差 SD=sqrt(Σ(16区−均值)²/16)，ddof=0；CV=SD÷城市月均。仅描述，不作显著性判断或因果解释。",
    )
    left, right, top = 120, 1700, 245
    bottom_limit = min(950, foot_top - 100)
    gap, panel_h = 62, (bottom_limit - top - 2 * 62) / 3
    panels = [
        ("range_pm25_ugm3", 0.0, 22.0, [0.0, 10.0, 20.0], "极差（µg/m³）", BLUE, "{:.0f}"),
        ("sd_population_pm25_ugm3", 0.0, 6.0, [0.0, 2.0, 4.0, 6.0], "总体标准差 SD（µg/m³，ddof=0）", TEAL, "{:.0f}"),
        ("cv", 0.0, 0.13, [0.0, 0.05, 0.10], "变异系数 CV（无量纲）", ORANGE, "{:.2f}"),
    ]
    xs = _x_positions(len(df), left, right)
    for j, (col, ylo, yhi, ticks, label, color, fmt) in enumerate(panels):
        ptop = top + j * (panel_h + gap)
        pbot = ptop + panel_h
        _grid_and_yticks(draw, left, right, ptop, pbot, ylo, yhi, ticks, fmt)
        pts = [(xs[i], _y_scale(float(df[col].iloc[i]), ylo, yhi, ptop, pbot)) for i in range(len(df))]
        _draw_polyline(draw, pts, color, 4)
        imax = int(df[col].idxmax())
        xmx = xs[imax]
        ymx = _y_scale(float(df[col].iloc[imax]), ylo, yhi, ptop, pbot)
        draw.ellipse([(xmx - 5, ymx - 5), (xmx + 5, ymx + 5)], fill=INK)
        draw.text((left + 8, ptop - 36), label, font=_font(24, bold=True), fill=INK)
        mn = float(df[col].mean())
        draw.line([(right - 420, ptop - 26), (right - 395, ptop - 26)], fill=MUTED, width=2)
        draw.text((right - 388, ptop - 26), f"均值 {mn:.4g} · 最大 {df[col].max():.4g}（{df.loc[imax, 'date'].strftime('%Y-%m')}）",
                  font=_font(19), fill=MUTED, anchor="lm")
    _year_xticks(draw, df.date, left, right, ptop + panel_h, every=2)
    return img


def _s1_comparison(tables: dict[str, pd.DataFrame]) -> Image.Image:
    df = tables["s1_monthly_comparison"]
    summ = tables["s1_summary"].iloc[0]
    img, draw, foot_top = _canvas(
        "S1 全市 computed PM2.5 与16区 original 等权月均（117月）",
        "同一月连接：上=月序列，下=delta；delta = 全市 computed PM2.5_mean − 16区 original 等权月均。描述性口径对照，不是模型预测误差。",
        "s1",
    )
    left, right = 120, 1700
    top1, bot1 = 255, 585
    top2, bot2 = 653, 918
    xs = _x_positions(len(df), left, right)
    ylo, yhi = 10.0, 75.0
    _grid_and_yticks(draw, left, right, top1, bot1, ylo, yhi, range(10, 76, 20), "{:.0f}")
    cpts = [(xs[i], _y_scale(df.city_computed_pm25_ugm3.iloc[i], ylo, yhi, top1, bot1)) for i in range(len(df))]
    epts = [(xs[i], _y_scale(df.district_equal_weight_pm25_ugm3.iloc[i], ylo, yhi, top1, bot1)) for i in range(len(df))]
    _draw_polyline(draw, epts, BLUE, 5)
    _draw_polyline(draw, cpts, ORANGE, 3)
    lx = 700
    lx = _legend_item(draw, lx, top1 - 27, "16区 original 等权月均（µg/m³）", BLUE)
    _legend_item(draw, lx, top1 - 27, "全市 computed PM2.5（µg/m³）", ORANGE)

    ylo2, yhi2 = -5.0, 2.5
    _grid_and_yticks(draw, left, right, top2, bot2, ylo2, yhi2, [-4, -2, 0, 2], "{:.0f}")
    zero = _y_scale(0.0, ylo2, yhi2, top2, bot2)
    draw.line([(left, zero), (right, zero)], fill=AXIS, width=2)
    bar_w = max(4, (right - left) / len(df) * 0.6)
    for i, d in enumerate(df.delta_city_minus_equal_weight_ugm3.to_numpy()):
        y = _y_scale(float(d), ylo2, yhi2, top2, bot2)
        color = (59, 130, 246) if d < 0 else (220, 38, 38)
        draw.rectangle([(xs[i] - bar_w / 2, min(y, zero)), (xs[i] + bar_w / 2, max(y, zero))], fill=color)
    # The summary banner carries mean/max|delta| and its date; no annotation is
    # drawn over the bars, where dark text would lose contrast against a bar.
    _year_xticks(draw, df.date, left, right, bot2, every=1)
    draw.text((left + 8, top2 - 39), "delta（µg/m³）：负=computed低于16区等权；正=computed高于16区等权", font=_font(22, bold=True), fill=INK)

    box = " · ".join([
        "n=117",
        f"mean(delta)={summ.mean_delta:+.4f}",
        f"mean|delta|={summ.mean_absolute_delta:.4f}",
        f"RMSE={summ.root_mean_square_delta:.4f}",
        f"max|delta|={summ.max_absolute_delta:.4f}（{summ.max_absolute_delta_date[:7]}）",
    ])
    draw.rounded_rectangle([(70, 156), (1730, 205)], radius=10, fill=LEGEND_BG, outline=(191, 213, 236), width=1)
    draw.text((92, 181), box + "  · 差值单位 µg/m³", font=_font(20), fill=INK, anchor="lm")
    return img

    box = " · ".join([
        f"mean(delta)={summ.mean_delta:.4f}",
        f"mean|delta|={summ.mean_absolute_delta:.4f}",
        f"RMSE={summ.root_mean_square_delta:.4f}",
        f"max|delta|={summ.max_absolute_delta:.4f}",
    ])
    draw.rounded_rectangle([(980, 86), (1730, 133)], radius=10, fill=LEGEND_BG, outline=(191, 213, 236), width=1)
    draw.text((1000, 110), box + "  （µg/m³）", font=_font(20), fill=INK, anchor="lm")
    return img


def _blues(value: float, lo: float, hi: float) -> tuple[int, int, int]:
    """A small colour ramp from pale cream-looking blue to dark navy."""
    stops = [
        (247, 251, 255), (222, 235, 247), (198, 219, 239), (158, 202, 225),
        (107, 174, 214), (66, 146, 198), (33, 113, 181), (8, 81, 156), (8, 48, 107),
    ]
    t = max(0.0, min(1.0, (value - lo) / (hi - lo)))
    p = t * (len(stops) - 1)
    i = min(int(p), len(stops) - 2)
    f = p - i
    return tuple(int(round(stops[i][c] + f * (stops[i + 1][c] - stops[i][c]))) for c in range(3))


def _s2_cv_heatmap(tables: dict[str, pd.DataFrame]) -> Image.Image:
    df = tables["s2_annual_cv"]
    order = ["PM2.5_mean", "PM10_mean", "O3_mean", "NO2_mean", "SO2_mean", "CO_mean", "AQI_Good_Rate_pct"]
    years = list(range(2016, 2025))
    labels = {
        "PM2.5_mean": "PM2.5_mean (µg/m³)", "PM10_mean": "PM10_mean (µg/m³)",
        "O3_mean": "O3_mean (µg/m³)", "NO2_mean": "NO2_mean (µg/m³)",
        "SO2_mean": "SO2_mean (µg/m³)", "CO_mean": "CO_mean (mg/m³)",
        "AQI_Good_Rate_pct": "AQI_Good_Rate_pct (%)",
    }
    img, draw, foot_top = _canvas(
        "S2 年度跨区 CV 热力图：7指标 × 9完整年 = 63格（2016—2024）",
        "每区先对12个月等权平均，再对同年16区年度均值计算 CV=SD(ddof=0)/mean；CV无量纲。行标签含原指标单位；同色标比较全表。最大 0.1577（2023 NO2），最小 0.0072（2020 AQI）。",
        "s2",
    )
    left, right = 500, 1510
    top, bottom = 300, 880
    cell_w = (right - left) / len(years)
    cell_h = (bottom - top) / len(order)
    vmin, vmax = 0.0, 0.16
    for c, year in enumerate(years):
        draw.text((left + (c + 0.5) * cell_w, top - 18), str(year), font=_font(24, bold=True), fill=INK, anchor="mb")
    for r, indicator in enumerate(order):
        row = df.loc[df.indicator == indicator].set_index("year")
        draw.text((left - 18, top + (r + 0.5) * cell_h), labels[indicator], font=_font(23), fill=INK, anchor="rm")
        for c, year in enumerate(years):
            val = float(row.loc[year, "cv"])
            x1, x2 = left + c * cell_w + 3, left + (c + 1) * cell_w - 3
            y1, y2 = top + r * cell_h + 3, top + (r + 1) * cell_h - 3
            fill = _blues(val, vmin, vmax)
            draw.rounded_rectangle([(x1, y1), (x2, y2)], radius=4, fill=fill)
            lum = 0.2126 * fill[0] + 0.7152 * fill[1] + 0.0722 * fill[2]
            draw.text(((x1 + x2) / 2, (y1 + y2) / 2), f"{val:.3f}",
                      font=_font(26, bold=True), fill=(255, 255, 255) if lum < 125 else INK, anchor="mm")
    # colorbar
    bx1, bx2 = 1570, 1625
    for k in range(100):
        v = vmax * (1 - k / 99.0)
        draw.rectangle([(bx1, top + k * (bottom - top) / 100.0), (bx2, top + (k + 1) * (bottom - top) / 100.0 + 1)], fill=_blues(v, vmin, vmax))
    for tick in [0.0, 0.04, 0.08, 0.12, 0.16]:
        yy = _y_scale(tick, 0.0, 0.16, top, bottom)
        draw.line([(bx2, yy), (bx2 + 9, yy)], fill=INK, width=1)
        draw.text((bx2 + 15, yy), f"{tick:.2f}", font=_font(20), fill=MUTED, anchor="lm")
    draw.text((bx1, top - 18), "CV（无量纲）", font=_font(20), fill=INK, anchor="lb")
    draw.text((left, bottom + 30), "每格：年×指标 的16区年度均值CV；没有2025年，没有2014–2015年。CV仅表示相对离散，并非监测质量、因果效应或预测性能。", font=_font(20), fill=MUTED)
    return img


def render_all_figures(tables: dict[str, pd.DataFrame], out_dir: Path = FIGURES_DIR,
                       config: dict[str, Any] | None = None) -> list[Path]:
    """Render all six P2 figures from fixed tables and return written paths."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if config is None:
        config = load_config()
    builders = {
        "rq1_monthly": lambda: _rq1_monthly(tables),
        "rq1_natural_month_distribution": lambda: _rq1_natural_month(tables),
        "rq1_district_ranking": lambda: _rq1_district_ranking(tables, config),
        "rq2_dispersion": lambda: _rq2_dispersion(tables),
        "s1_comparison": lambda: _s1_comparison(tables),
        "s2_cv_heatmap": lambda: _s2_cv_heatmap(tables),
    }
    paths: list[Path] = []
    for key, filename in FIGURE_NAMES.items():
        img = builders[key]()
        path = out_dir / filename
        img.save(path, format="PNG", optimize=True)
        paths.append(path)
    return paths


if __name__ == "__main__":
    from .descriptive import all_tables, read_main_panel
    from .data import load_config

    cfg = load_config()
    frames = all_tables(read_main_panel(), cfg)
    out_paths = render_all_figures(frames, config=cfg)
    for path in out_paths:
        print(path)
