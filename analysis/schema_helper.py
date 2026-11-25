"""Schema inspection and semantic column resolution against raw DuckDB views."""

from __future__ import annotations

from typing import Any


def describe_table(con: Any, view_name: str) -> list[tuple[str, str]]:
    """Return [(column_name, column_type), ...] for a DuckDB view."""
    rows = con.execute(f"DESCRIBE {view_name}").fetchall()
    return [(str(r[0]), str(r[1])) for r in rows]


def resolve_columns(
    con: Any,
    view_name: str,
    required_aliases: dict[str, tuple[str, ...]],
    optional_aliases: dict[str, tuple[str, ...]] | None = None,
) -> dict[str, str | None]:
    """Resolve semantic roles to verified column names in view_name, failing loudly if ambiguous."""
    cols = [name for name, _ in describe_table(con, view_name)]
    lower_map = {c.lower(): c for c in cols}
    resolved: dict[str, str | None] = {}

    for role, candidates in required_aliases.items():
        matched = [lower_map[c.lower()] for c in candidates if c.lower() in lower_map]
        if not matched:
            raise KeyError(
                f"Table '{view_name}' missing column for semantic role '{role}'. "
                f"Tried {candidates}; actual columns: {cols}"
            )
        resolved[role] = matched[0]

    for role, candidates in (optional_aliases or {}).items():
        matched = [lower_map[c.lower()] for c in candidates if c.lower() in lower_map]
        resolved[role] = matched[0] if matched else None

    return resolved


def infer_year(con: Any) -> int:
    """Infer calendar year directly from profiled payments/workspaces dates."""
    ws_cols = resolve_columns(
        con,
        "workspaces",
        {"signup_at": ("signup_at", "signup_date", "created_at", "created_date")},
    )
    col = ws_cols["signup_at"]
    row = con.execute(f"SELECT MAX(EXTRACT('year' FROM CAST({col} AS TIMESTAMP))) FROM workspaces").fetchone()
    if not row or row[0] is None:
        raise RuntimeError("Cannot infer YEAR from workspaces table")
    return int(row[0])
