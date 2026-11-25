"""Central configuration, deterministic seeds, resource bounds, and quarter helpers."""

from __future__ import annotations

import os
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(os.environ.get("NEXGILE_DATA_DIR", str(ROOT / "data")))
DASHBOARDS = ROOT / "dashboards"
SCRIPTS = ROOT / "scripts"
OUT = Path(os.environ.get("NEXGILE_OUT_DIR", str(ROOT / "outputs")))
TEMPLATES = ROOT / "templates"
REPORT_PATH = ROOT / "REPORT.md"

TEMP_DIR = Path(tempfile.gettempdir()) / "nexgile_duckdb_spill"

SEED = 20260101
BOOT_N = 1000

DUCKDB_MEMORY_LIMIT = "2GB"
DUCKDB_THREADS = 2
DUCKDB_MAX_TEMP = "500MB"

# Auto-detected from profiled raw data; never guessed or hardcoded.
YEAR: int | None = None

PRICE_INCREASE_PCT = 0.15
BREAK_EVEN_VOLUME_LOSS = 1.0 - 1.0 / (1.0 + PRICE_INCREASE_PCT)  # ~0.130435


def quarter_bounds(year: int, q: int) -> tuple[str, str]:
    """Return half-open [start, end) ISO date bounds for calendar quarter q."""
    if q not in (1, 2, 3, 4):
        raise ValueError(f"Invalid quarter {q}; expected 1..4")
    start_month = (q - 1) * 3 + 1
    end_year = year + (1 if q == 4 else 0)
    end_month = 1 if q == 4 else start_month + 3
    return f"{year}-{start_month:02d}-01", f"{end_year}-{end_month:02d}-01"


def launch_dates(year: int) -> dict[str, str]:
    """Return key initiative launch cutoffs for the inferred data year."""
    return {
        "onboarding_global": f"{year}-08-01",
        "referrals_launch": f"{year}-08-01",
        "europe_price_rise": f"{year}-09-01",
    }
