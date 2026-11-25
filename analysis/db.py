"""Read-only analytics database connection: DuckDB primary with bounded SQLite fallback."""

from __future__ import annotations

import importlib
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

from . import config as C

EXPECTED_FILES = {
    "workspaces": ("workspaces.parquet", "parquet"),
    "subscriptions": ("subscriptions.csv", "csv"),
    "payments": ("payments.csv", "csv"),
    "experiment": ("experiment.csv", "csv"),
    "referrals": ("referrals.csv", "csv"),
    "tickets": ("support_tickets.csv", "csv"),
}


def detect_events_glob(events_dir: Path) -> tuple[str, str, list[Path]]:
    """Detect daily event file format in data/events/ without assuming extension."""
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
            return glob_path, reader, matches
    raise FileNotFoundError(f"No recognized daily event files found in {events_dir}")


def _parse_dt(val: Any) -> datetime | None:
    if val is None:
        return None
    s = str(val).strip()
    if not s or s.lower() in ("nat", "nan", "none"):
        return None
    s = s.replace("T", " ").replace("Z", "")
    if "." in s:
        s = s.split(".", 1)[0]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _fn_ts_iso(val: Any) -> str | None:
    dt = _parse_dt(val)
    return dt.strftime("%Y-%m-%d %H:%M:%S") if dt else None


def _fn_extract_year(val: Any) -> int | None:
    dt = _parse_dt(val)
    return dt.year if dt else None


def _fn_add_days(val: Any, n_days: int) -> str | None:
    dt = _parse_dt(val)
    return (dt + timedelta(days=int(n_days))).strftime("%Y-%m-%d %H:%M:%S") if dt else None


def _fn_week_trunc(val: Any) -> str | None:
    dt = _parse_dt(val)
    if not dt:
        return None
    monday = dt - timedelta(days=dt.weekday())
    return monday.strftime("%Y-%m-%d")


class _SqliteResult:
    def __init__(self, cur: sqlite3.Cursor) -> None:
        self._cur = cur

    def fetchall(self) -> list[tuple[Any, ...]]:
        return self._cur.fetchall()

    def fetchone(self) -> tuple[Any, ...] | None:
        return self._cur.fetchone()

    def fetchdf(self) -> pd.DataFrame:
        cols = [d[0] for d in (self._cur.description or [])]
        rows = self._cur.fetchall()
        return pd.DataFrame.from_records(rows, columns=cols)


class _SqliteAnalyticsCon:
    """SQLite-backed adapter mimicking DuckDB execute/DESCRIBE/fetchdf with bounded RAM."""

    engine = "sqlite"

    def __init__(self, db_file: Path) -> None:
        if db_file.exists():
            db_file.unlink()
        self._db_file = db_file
        self._con = sqlite3.connect(str(db_file))
        self._con.create_function("ts_iso", 1, _fn_ts_iso, deterministic=True)
        self._con.create_function("extract_year", 1, _fn_extract_year, deterministic=True)
        self._con.create_function("add_days", 2, _fn_add_days, deterministic=True)
        self._con.create_function("week_trunc", 1, _fn_week_trunc, deterministic=True)

    def execute(self, sql: str) -> Any:
        clean = sql.strip()
        if clean.upper().startswith("DESCRIBE "):
            tbl = clean.split(None, 1)[1].strip().rstrip(";")
            rows = self._con.execute(f"PRAGMA table_info({tbl})").fetchall()
            norm = [(r[1], r[2] or "TEXT") for r in rows]

            class _DescRes:
                def fetchall(self_inner) -> list[tuple[str, str]]:
                    return norm

            return _DescRes()
        return _SqliteResult(self._con.execute(clean))

    def load_all(self, d_path: Path) -> None:
        for view_name, (rel_file, fmt) in EXPECTED_FILES.items():
            fpath = d_path / rel_file
            if not fpath.exists():
                raise FileNotFoundError(f"Required raw file missing: {fpath}")
            if fmt == "parquet":
                df = pd.read_parquet(fpath)
                for col in df.select_dtypes(include=["datetime64[ns]", "datetimetz"]).columns:
                    df[col] = df[col].dt.strftime("%Y-%m-%d %H:%M:%S")
                df.to_sql(view_name, self._con, if_exists="replace", index=False)
            else:
                first = True
                for chunk in pd.read_csv(fpath, chunksize=50_000):
                    chunk.to_sql(view_name, self._con, if_exists="replace" if first else "append", index=False)
                    first = False
                if first:
                    pd.read_csv(fpath, nrows=0).to_sql(view_name, self._con, if_exists="replace", index=False)

        _, reader, files = detect_events_glob(d_path / "events")
        first = True
        known_cols: set[str] = set()
        for fpath in files:
            if reader == "read_parquet":
                df = pd.read_parquet(fpath)
                for col in df.select_dtypes(include=["datetime64[ns]", "datetimetz"]).columns:
                    df[col] = df[col].dt.strftime("%Y-%m-%d %H:%M:%S")
                df["filename"] = fpath.name
                if first:
                    known_cols = set(df.columns)
                    df.to_sql("events", self._con, if_exists="replace", index=False)
                    first = False
                else:
                    for col in df.columns:
                        if col not in known_cols:
                            self._con.execute(f"ALTER TABLE events ADD COLUMN {col} TEXT")
                            known_cols.add(col)
                    df.to_sql("events", self._con, if_exists="append", index=False)
            else:
                for chunk in pd.read_csv(fpath, chunksize=50_000):
                    chunk["filename"] = fpath.name
                    chunk.to_sql("events", self._con, if_exists="replace" if first else "append", index=False)
                    first = False

        # Index core join keys on SQLite so 200k-500k event joins finish in sub-second time.
        self._con.execute("CREATE INDEX IF NOT EXISTS idx_ev_ws ON events(workspace_id)")
        self._con.execute("CREATE INDEX IF NOT EXISTS idx_pay_ws ON payments(workspace_id)")
        self._con.commit()

    def close(self) -> None:
        self._con.close()


def _install_duckdb_macros(con: Any) -> None:
    for stmt in (
        "CREATE MACRO ts_iso(x) AS strftime(CAST(x AS TIMESTAMP), '%Y-%m-%d %H:%M:%S')",
        "CREATE MACRO extract_year(x) AS CAST(EXTRACT('year' FROM CAST(x AS TIMESTAMP)) AS INTEGER)",
        "CREATE MACRO add_days(x, n) AS strftime(CAST(x AS TIMESTAMP) + to_days(CAST(n AS INTEGER)), '%Y-%m-%d %H:%M:%S')",
        "CREATE MACRO week_trunc(x) AS strftime(DATE_TRUNC('week', CAST(x AS TIMESTAMP)), '%Y-%m-%d')",
    ):
        con.execute(stmt)


def connect(data_dir: Path | None = None) -> Any:
    """Create bounded DuckDB connection over raw files, falling back cleanly to SQLite if DuckDB is missing."""
    d_path = Path(data_dir) if data_dir is not None else C.DATA
    if not d_path.exists():
        raise FileNotFoundError(
            f"Raw data directory not found at {d_path}. "
            "Place raw files into data/ (or run scripts/generate_demo_data.py) before running analysis."
        )

    C.TEMP_DIR.mkdir(parents=True, exist_ok=True)
    try:
        duckdb = importlib.import_module("duckdb")
    except ModuleNotFoundError:
        wrapper = _SqliteAnalyticsCon(C.TEMP_DIR / "analysis_fallback.sqlite")
        wrapper.load_all(d_path)
        return wrapper

    con = duckdb.connect(":memory:")
    for stmt in (
        f"PRAGMA memory_limit='{C.DUCKDB_MEMORY_LIMIT}'",
        f"PRAGMA threads={C.DUCKDB_THREADS}",
        "SET preserve_insertion_order = false",
        f"SET temp_directory = '{C.TEMP_DIR.as_posix()}'",
        f"SET max_temp_directory_size = '{C.DUCKDB_MAX_TEMP}'",
    ):
        con.execute(stmt)
    _install_duckdb_macros(con)

    for view_name, (rel_file, fmt) in EXPECTED_FILES.items():
        file_path = d_path / rel_file
        if not file_path.exists():
            raise FileNotFoundError(f"Required raw file missing: {file_path}")
        reader = "read_parquet" if fmt == "parquet" else "read_csv_auto"
        con.execute(
            f"CREATE VIEW {view_name} AS SELECT * FROM {reader}('{file_path.as_posix()}')"
        )

    events_glob, events_reader, _ = detect_events_glob(d_path / "events")
    con.execute(
        f"CREATE VIEW events AS SELECT * FROM {events_reader}('{events_glob}', union_by_name = true, filename = true)"
    )
    return con
