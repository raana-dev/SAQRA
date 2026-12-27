"""P1 data contract for the SAQRA primary panel (protocol v0.2).

This module reads ONLY the NESDC workbook sheet
``District-level_Data(original)`` and standardizes its PM2.5 monthly mean.
The computed sheet is deliberately never read here. The full 2,160-row
standardized source-audit artifact preserves the original-sheet extent; the
main analysis panel is the configured D_all window beginning 2016-01-01.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = REPO_ROOT / "configs" / "study.json"
STANDARD_COLUMNS = ("date", "year", "month", "district", "pm25_ugm3")


def load_config(path: str | Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Load the frozen P1 study configuration."""
    with Path(path).open("r", encoding="utf-8") as handle:
        return json.load(handle)


def sha256_file(path: str | Path) -> str:
    """Return the lowercase SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def raw_path(config: dict[str, Any]) -> Path:
    """Resolve the configured raw file relative to the repository root."""
    return REPO_ROOT / config["dataset"]["raw_path"]


def panel_path() -> Path:
    """The main-analysis panel written only from the configured D_all window."""
    return REPO_ROOT / "data" / "processed" / "pm25_panel.csv"


def source_panel_path() -> Path:
    """The full source-extent standardized audit artifact (never for analysis)."""
    return REPO_ROOT / "data" / "processed" / "pm25_panel_source_audit.csv"


def read_original_district(config: dict[str, Any]) -> pd.DataFrame:
    """Read the five source fields needed for the panel from the original sheet.

    The whole sheet is never mutated. The returned frame has exactly the four
    raw columns named in ``config["raw_fields"]``, in their workbook order.
    """
    fields = config["raw_fields"]
    columns = [fields["year"], fields["month"], fields["district"], fields["pm25"]]
    frame = pd.read_excel(
        raw_path(config),
        sheet_name=config["dataset"]["raw_sheet"],
        engine="openpyxl",
        usecols=columns,
    )
    if list(frame.columns) != columns:
        raise ValueError(f"raw fields changed: {list(frame.columns)!r} != {columns!r}")
    return frame.copy()


def build_standard_panel(raw: pd.DataFrame, config: dict[str, Any]) -> pd.DataFrame:
    """Convert the original-sheet fields to the fixed five-column P1 panel.

    ``date`` is the first day of the target month as an ISO string. Rows are
    sorted by date ascending and then by the official district order. Values
    are converted but never rounded, imputed, interpolated, or dropped.
    """
    fields = config["raw_fields"]
    required = [fields["year"], fields["month"], fields["district"], fields["pm25"]]
    missing = [name for name in required if name not in raw.columns]
    if missing:
        raise ValueError(f"missing raw columns: {missing!r}")

    year = pd.to_numeric(raw[fields["year"]], errors="raise").astype("int64")
    month = pd.to_numeric(raw[fields["month"]], errors="raise").astype("int64")
    if not year.between(1900, 2100).all():
        raise ValueError("year outside 1900..2100")
    if not month.between(1, 12).all():
        raise ValueError("month outside 1..12")

    district = raw[fields["district"]].astype("string").str.strip()
    if district.isna().any():
        raise ValueError("missing district label")
    allowed = set(config["district_order"])
    unknown = sorted(set(district) - allowed)
    if unknown:
        raise ValueError(f"district labels outside the frozen codebook: {unknown!r}")

    pm25 = pd.to_numeric(raw[fields["pm25"]], errors="raise").astype("float64")
    date = pd.to_datetime({"year": year, "month": month, "day": 1})
    panel = pd.DataFrame(
        {
            "date": date.dt.strftime("%Y-%m-%d"),
            "year": year.to_numpy(copy=True),
            "month": month.to_numpy(copy=True),
            "district": district.astype(object).to_numpy(),
            "pm25_ugm3": pm25.to_numpy(copy=True),
        }
    )
    order = {name: i for i, name in enumerate(config["district_order"])}
    panel["_district_order"] = panel["district"].map(order).astype("int64")
    panel = panel.sort_values(["date", "_district_order"], kind="mergesort", ignore_index=True)
    panel = panel.drop(columns="_district_order")
    if tuple(panel.columns) != STANDARD_COLUMNS:
        raise AssertionError(f"unexpected standard columns: {tuple(panel.columns)!r}")
    return panel


def select_window(panel: pd.DataFrame, spec: dict[str, Any]) -> pd.DataFrame:
    """Return rows in an inclusive ISO-date range from the study config."""
    mask = panel["date"].between(spec["start"], spec["end"], inclusive="both")
    return panel.loc[mask].copy()
