"""Phase 1 read-only reconnaissance: schemas, row counts, null rates, key checks, and repo docs."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import config as C
from .schema_helper import describe_table

TABLES = ("workspaces", "subscriptions", "payments", "experiment", "referrals", "tickets", "events")


def _profile_table(con: Any, view_name: str) -> dict[str, Any]:
    cols = describe_table(con, view_name)
    row_count = int(con.execute(f"SELECT COUNT(*) FROM {view_name}").fetchone()[0])
    col_stats: list[dict[str, Any]] = []

    for col_name, col_type in cols:
        upper_type = col_type.upper()
        is_temporal = any(tok in upper_type for tok in ("DATE", "TIMESTAMP", "TIME"))
        is_text = any(tok in upper_type for tok in ("VARCHAR", "TEXT", "STRING"))
        exprs = [
            f"SUM(CASE WHEN {col_name} IS NULL THEN 1 ELSE 0 END) AS nulls",
            f"COUNT(DISTINCT {col_name}) AS n_distinct",
        ]
        if is_temporal:
            exprs.extend([f"MIN({col_name})::VARCHAR AS min_v", f"MAX({col_name})::VARCHAR AS max_v"])
        elif not is_text:
            exprs.extend([f"MIN({col_name})::VARCHAR AS min_v", f"MAX({col_name})::VARCHAR AS max_v"])

        res = con.execute(f"SELECT {', '.join(exprs)} FROM {view_name}").fetchone()
        entry: dict[str, Any] = {
            "name": col_name,
            "type": col_type,
            "null_count": int(res[0] or 0),
            "null_rate": float((res[0] or 0) / row_count) if row_count > 0 else 0.0,
            "distinct_count": int(res[1] or 0),
        }
        if len(res) == 4:
            entry["min"] = res[2]
            entry["max"] = res[3]
        col_stats.append(entry)

    return {"row_count": row_count, "columns": col_stats}


def _inventory_repo_docs() -> dict[str, list[str]]:
    docs: dict[str, list[str]] = {"readmes": [], "dashboards": [], "scripts": []}
    for p in (C.ROOT / "README.md", C.DATA / "README.md"):
        if p.exists():
            docs["readmes"].append(p.relative_to(C.ROOT).as_posix())
    if C.DASHBOARDS.exists():
        docs["dashboards"] = sorted(
            p.relative_to(C.ROOT).as_posix() for p in C.DASHBOARDS.rglob("*") if p.is_file()
        )
    if C.SCRIPTS.exists():
        docs["scripts"] = sorted(
            p.relative_to(C.ROOT).as_posix() for p in C.SCRIPTS.rglob("*") if p.is_file()
        )
    return docs


def run(con: Any, _results: dict[str, Any] | None = None) -> dict[str, Any]:
    """Profile all raw views without computing any period totals or outcome comparisons."""
    C.OUT.mkdir(parents=True, exist_ok=True)
    profile: dict[str, Any] = {
        "tables": {name: _profile_table(con, name) for name in TABLES},
        "repo_files": _inventory_repo_docs(),
    }

    events_dir = C.DATA / "events"
    if events_dir.exists():
        event_files = sorted(p.name for p in events_dir.iterdir() if p.is_file())
        profile["events_files"] = {
            "count": len(event_files),
            "first_file": event_files[0] if event_files else None,
            "last_file": event_files[-1] if event_files else None,
        }

    (C.OUT / "recon.json").write_text(json.dumps(profile, indent=2, sort_keys=True), encoding="utf-8")
    return profile
