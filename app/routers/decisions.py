"""Initiative verdicts, watch items, decisions log, and not-done endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from ..db import query_all
from ..schemas import DecisionsLogResponse, InitiativesResponse, NotDoneResponse, WatchResponse

router = APIRouter(prefix="/api", tags=["decisions"])


@router.get("/initiatives", response_model=InitiativesResponse)
def get_initiatives() -> InitiativesResponse:
    rows = query_all("SELECT initiative, verdict, rule_applied, reason, confidence FROM initiative_decisions")
    return InitiativesResponse(decisions=rows)


@router.get("/watch", response_model=WatchResponse)
def get_watch() -> WatchResponse:
    rows = query_all("SELECT initiative, metric, threshold, why FROM watch_items")
    return WatchResponse(items=rows)


@router.get("/decisions-log", response_model=DecisionsLogResponse)
def get_decisions_log() -> DecisionsLogResponse:
    rows = query_all("SELECT entry_id, ts, kind, trigger, changed, doing, stopping FROM decisions_log ORDER BY entry_id")
    return DecisionsLogResponse(entries=rows)


@router.get("/not-done", response_model=NotDoneResponse)
def get_not_done() -> NotDoneResponse:
    rows = query_all("SELECT item, reason, kind FROM not_done")
    return NotDoneResponse(items=rows)
