"""Read-only DuckDB connection and raw-file view builder with strict RAM/disk limits."""

from __future__ import annotations

import importlib
from pathlib import Path
from typing import Any

from . import config as C

EXPECTED_FILES = {
    "workspaces": ("workspaces.parquet", "parquet"),
    "subscriptions": ("subscriptions.csv", "csv"),
    "payments": ("payments.csv", "csv"),
    "experiment": ("experiment.csv", "csv"),
    "referrals": ("referrals.csv", "csv"),
    "tickets": ("support_tickets.csv", "csv"),
}


def detect_events_glob(events_dir: Path) -> tuple[str, str]:
    """Detect daily event file format in data/events/ without assuming file extension."""
    if not events_dir.exists():
        raise FileNotFoundError(f"Missing events directory: {events_dir}")
    for ext, reader in (
        ("parquet", "read_parquet"),
        ("csv", "read_csv_auto"),
        ("csv.gz", "read_csv_auto"),
        ("jsonl", "read_json_auto"),
        ("json", "read_json_auto"),
    ):
        matches = sorted(events_dir.glob(f"*.{ext}"))
        if matches:
            glob_path = (events_dir / f"*.{ext}").as_posix()
            return glob_path, reader
    raise FileNotFoundError(f"No recognized daily event files found in {events_dir}")


def connect(data_dir: Path | None = None) -> Any:
    """Create an in-memory DuckDB connection with bounded RAM/temp spill and read-only views."""
    try:
        duckdb = importlib.import_module("duckdb")
    except ModuleNotFoundError as exc:
        raise RuntimeError(
            "DuckDB is not installed in this Python environment. "
            "Run inside the test environment where pandas and duckdb are pre-installed."
        ) from exc

    d_path = Path(data_dir) if data_dir is not None else C.DATA
    if not d_path.exists():
        raise FileNotFoundError(
            f"Raw data directory not found at {d_path}. "
            "Place the test repository raw files into data/ before running analysis."
        )

    C.TEMP_DIR.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(":memory:")
    for stmt in (
        f"PRAGMA memory_limit='{C.DUCKDB_MEMORY_LIMIT}'",
        f"PRAGMA threads={C.DUCKDB_THREADS}",
        "SET preserve_insertion_order = false",
        f"SET temp_directory = '{C.TEMP_DIR.as_posix()}'",
        f"SET max_temp_directory_size = '{C.DUCKDB_MAX_TEMP}'",
    ):
        con.execute(stmt)

    for view_name, (rel_file, fmt) in EXPECTED_FILES.items():
        file_path = d_path / rel_file
        if not file_path.exists():
            raise FileNotFoundError(f"Required raw file missing: {file_path}")
        reader = "read_parquet" if fmt == "parquet" else "read_csv_auto"
        con.execute(
            f"CREATE VIEW {view_name} AS SELECT * FROM {reader}('{file_path.as_posix()}')"
        )

    events_glob, events_reader = detect_events_glob(d_path / "events")
    if events_reader == "read_parquet":
        con.execute(
            f"CREATE VIEW events AS SELECT * FROM read_parquet('{events_glob}', union_by_name = true, filename = true)"
        )
    else:
        con.execute(
            f"CREATE VIEW events AS SELECT * FROM {events_reader}('{events_glob}', union_by_name = true, filename = true)"
        )

    return con
