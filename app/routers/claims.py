"""Headline claims verification and retention definition variants endpoints."""

from __future__ import annotations

from fastapi import APIRouter

from ..db import query_all
from ..schemas import ClaimsCheckResponse, RetentionVariantsResponse

router = APIRouter(prefix="/api", tags=["claims"])


@router.get("/claims-check", response_model=ClaimsCheckResponse)
def get_claims_check() -> ClaimsCheckResponse:
    rows = query_all("SELECT claim, dashboard_value, our_value, status, definition_used, note FROM claims_check")
    return ClaimsCheckResponse(claims=rows)


@router.get("/retention-variants", response_model=RetentionVariantsResponse)
def get_retention_variants() -> RetentionVariantsResponse:
    rows = query_all("SELECT variant, q2_value, q3_value, note FROM retention_variants")
    return RetentionVariantsResponse(variants=rows)
