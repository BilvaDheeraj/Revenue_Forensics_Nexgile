"""Health, metadata, and CEO memo endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from ..config import get_db_path
from ..db import query_all
from ..schemas import HealthResponse, MemoResponse, MetaResponse

router = APIRouter(prefix="/api", tags=["meta"])


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    exists = get_db_path().exists()
    return HealthResponse(
        status="ready" if exists else "awaiting_data",
        db_exists=exists,
        reproduce_command="python analysis/run_all.py",
        message="Database ready." if exists else "Awaiting outputs/results.sqlite. Run python analysis/run_all.py.",
    )


@router.get("/meta", response_model=MetaResponse)
def get_meta() -> MetaResponse:
    rows = query_all("SELECT key, value FROM meta")
    return MetaResponse(items={r["key"]: r["value"] for r in rows})


@router.get("/memo", response_model=MemoResponse)
def get_memo() -> MemoResponse:
    meta = {r["key"]: r["value"] for r in query_all("SELECT key, value FROM meta")}
    decisions = query_all("SELECT initiative, verdict, rule_applied, reason, confidence FROM initiative_decisions")
    watch_items = query_all("SELECT initiative, metric, threshold, why FROM watch_items")
    not_done = query_all("SELECT item, reason, kind FROM not_done")
    return MemoResponse(
        q2_revenue=meta.get("q2_revenue", ""),
        q3_revenue=meta.get("q3_revenue", ""),
        pct_change=meta.get("pct_change", ""),
        canonical_definition=meta.get("canonical_definition", ""),
        decisions=decisions,
        watch_items=watch_items,
        not_done=not_done,
    )
