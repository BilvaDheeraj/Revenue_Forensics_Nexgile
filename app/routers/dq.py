"""Data-quality audit endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from ..db import query_all
from ..schemas import DataQualityResponse

router = APIRouter(prefix="/api", tags=["data-quality"])


@router.get("/data-quality", response_model=DataQualityResponse)
def get_data_quality() -> DataQualityResponse:
    rows = query_all(
        "SELECT id, area, check_name, severity, rows_affected, share_affected, treatment, evidence_ref "
        "FROM dq_checks ORDER BY id"
    )
    return DataQualityResponse(checks=rows)
