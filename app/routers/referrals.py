"""Partner referral programme funnel, unit economics, and concentration endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from ..db import query_all
from ..schemas import ReferralsResponse

router = APIRouter(prefix="/api", tags=["referrals"])


@router.get("/referrals", response_model=ReferralsResponse)
def get_referrals() -> ReferralsResponse:
    funnel = query_all("SELECT stage, referred, organic FROM referral_funnel")
    unit_econ = query_all(
        "SELECT horizon_days, net_revenue, payout, net_after_payout, ci_low, ci_high "
        "FROM referral_unit_econ ORDER BY horizon_days"
    )
    partners = query_all(
        "SELECT partner_rank, share_of_referred, share_zero_event, share_paid "
        "FROM referral_partners ORDER BY partner_rank"
    )
    return ReferralsResponse(funnel=funnel, unit_econ=unit_econ, partners=partners)
