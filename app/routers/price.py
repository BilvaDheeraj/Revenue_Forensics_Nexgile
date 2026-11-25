"""Europe 15% price increase DiD and weekly event-study endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from ..db import query_all
from ..schemas import PriceEuropeResponse

router = APIRouter(prefix="/api", tags=["price"])


@router.get("/price-europe", response_model=PriceEuropeResponse)
def get_price_europe() -> PriceEuropeResponse:
    event_study = query_all("SELECT week, region, metric, value FROM price_event_study ORDER BY week, region")
    did = query_all("SELECT metric, estimate, ci_low, ci_high, plain_words FROM price_did")
    return PriceEuropeResponse(event_study=event_study, did=did)
