"""Strictly read-only SQLite connection helpers for FastAPI routes."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator

from .config import get_db_path


class DatabaseNotReadyError(Exception):
    """Raised when outputs/results.sqlite has not been generated yet."""


@contextmanager
def open_ro() -> Iterator[sqlite3.Connection]:
    """Open SQLite in strict read-only URI mode with PRAGMA query_only = ON."""
    db_path = get_db_path()
    if not db_path.exists():
        raise DatabaseNotReadyError(
            "outputs/results.sqlite not found. Place raw dataset in data/ and run: python analysis/run_all.py"
        )
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    con = sqlite3.connect(uri, uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    try:
        con.execute("PRAGMA query_only = ON")
        yield con
    finally:
        con.close()


def query_all(sql: str, params: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
    """Execute a read-only SELECT returning a list of dicts."""
    with open_ro() as con:
        rows = con.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


def query_one(sql: str, params: tuple[Any, ...] = ()) -> dict[str, Any] | None:
    """Execute a read-only SELECT returning one dict or None."""
    with open_ro() as con:
        row = con.execute(sql, params).fetchone()
    return dict(row) if row is not None else None
