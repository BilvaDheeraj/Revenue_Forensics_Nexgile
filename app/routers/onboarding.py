"""Onboarding randomized experiment endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from ..db import query_all
from ..schemas import OnboardingResponse

router = APIRouter(prefix="/api", tags=["onboarding"])


@router.get("/onboarding", response_model=OnboardingResponse)
def get_onboarding() -> OnboardingResponse:
    summary = query_all(
        "SELECT metric, control, treatment, diff, ci_low, ci_high, n_control, n_treatment, srm_p, plain_words "
        "FROM onboarding_summary"
    )
    balance = query_all("SELECT covariate, control, treatment, std_diff FROM onboarding_balance")
    return OnboardingResponse(summary=summary, balance=balance)
