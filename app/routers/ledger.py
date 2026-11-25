"""Searchable claims ledger provenance endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Query

from ..db import query_all, query_one
from ..schemas import LedgerResponse

router = APIRouter(prefix="/api", tags=["ledger"])


@router.get("/ledger", response_model=LedgerResponse)
def get_ledger(
    q: str = Query(default=""),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
) -> LedgerResponse:
    pattern = f"%{q.strip()}%"
    total_row = query_one(
        "SELECT COUNT(*) AS cnt FROM claims_ledger "
        "WHERE number_key LIKE ? OR script LIKE ? OR sql_ref LIKE ?",
        (pattern, pattern, pattern),
    )
    rows = query_all(
        "SELECT number_key, value, unit, script, function, sql_ref FROM claims_ledger "
        "WHERE number_key LIKE ? OR script LIKE ? OR sql_ref LIKE ? "
        "ORDER BY number_key LIMIT ? OFFSET ?",
        (pattern, pattern, pattern, limit, offset),
    )
    return LedgerResponse(
        total=int(total_row["cnt"]) if total_row else 0,
        limit=limit,
        offset=offset,
        entries=rows,
    )
