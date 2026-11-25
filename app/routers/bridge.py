"""Revenue definitions, bridge decomposition, and sensitivity endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from ..db import query_all, query_one
from ..schemas import (
    BridgeResponse,
    BridgeRow,
    BridgeSensitivityResponse,
    RevenueDefinitionItem,
)

router = APIRouter(prefix="/api", tags=["bridge"])


@router.get("/revenue-definitions", response_model=list[RevenueDefinitionItem])
def get_revenue_definitions() -> list[RevenueDefinitionItem]:
    rows = query_all(
        "SELECT id, label, description, q2_revenue, q3_revenue, pct_change, "
        "is_canonical, matches_dashboard FROM revenue_definitions ORDER BY is_canonical DESC, id"
    )
    return [
        RevenueDefinitionItem(
            **{
                **r,
                "is_canonical": bool(r["is_canonical"]),
                "matches_dashboard": bool(r["matches_dashboard"]),
            }
        )
        for r in rows
    ]


@router.get("/bridge", response_model=BridgeResponse)
def get_bridge(definition: str | None = Query(default=None)) -> BridgeResponse:
    def_id = definition
    if not def_id:
        canon = query_one("SELECT value FROM meta WHERE key = 'canonical_definition'")
        def_id = canon["value"] if canon else "net_cash"

    rows = query_all(
        "SELECT definition_id, order_idx, cause, pp, low, high, confidence, evidence, direction, kind "
        "FROM bridge WHERE definition_id = ? ORDER BY order_idx",
        (def_id,),
    )
    if not rows:
        raise HTTPException(status_code=404, detail=f"Bridge definition '{def_id}' not found")

    cause_rows = [r for r in rows if r["kind"] in ("cause", "unexplained")]
    total_row = next((r for r in rows if r["kind"] == "total"), None)
    sum_pp = float(sum(r["pp"] for r in cause_rows))
    total_pp = float(total_row["pp"]) if total_row else sum_pp
    sums_to_total = abs(sum_pp - total_pp) < 1e-6

    return BridgeResponse(
        definition_id=def_id,
        rows=[BridgeRow(**r) for r in rows],
        sum_pp=sum_pp,
        total_pp=total_pp,
        sums_to_total=sums_to_total,
    )


@router.get("/bridge/sensitivity", response_model=BridgeSensitivityResponse)
def get_bridge_sensitivity() -> BridgeSensitivityResponse:
    rows = query_all("SELECT definition_id, cause, pp_min, pp_max FROM bridge_sensitivity ORDER BY definition_id, cause")
    return BridgeSensitivityResponse(rows=rows)
