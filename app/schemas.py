"""Pydantic v2 response schemas for every FastAPI endpoint."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    db_exists: bool
    reproduce_command: str
    message: str


class MetaResponse(BaseModel):
    items: dict[str, str]


class MemoResponse(BaseModel):
    q2_revenue: str
    q3_revenue: str
    pct_change: str
    canonical_definition: str
    decisions: list[dict[str, Any]]
    watch_items: list[dict[str, Any]]
    not_done: list[dict[str, Any]]


class RevenueDefinitionItem(BaseModel):
    id: str
    label: str
    description: str
    q2_revenue: float
    q3_revenue: float
    pct_change: float
    is_canonical: bool
    matches_dashboard: bool


class BridgeRow(BaseModel):
    definition_id: str
    order_idx: int
    cause: str
    pp: float
    low: float | None
    high: float | None
    confidence: str
    evidence: str
    direction: str
    kind: str


class BridgeResponse(BaseModel):
    definition_id: str
    rows: list[BridgeRow]
    sum_pp: float
    total_pp: float
    sums_to_total: bool


class BridgeSensitivityResponse(BaseModel):
    rows: list[dict[str, Any]]


class ClaimsCheckResponse(BaseModel):
    claims: list[dict[str, Any]]


class RetentionVariantsResponse(BaseModel):
    variants: list[dict[str, Any]]


class OnboardingResponse(BaseModel):
    summary: list[dict[str, Any]]
    balance: list[dict[str, Any]]


class PriceEuropeResponse(BaseModel):
    event_study: list[dict[str, Any]]
    did: list[dict[str, Any]]


class ReferralsResponse(BaseModel):
    funnel: list[dict[str, Any]]
    unit_econ: list[dict[str, Any]]
    partners: list[dict[str, Any]]


class InitiativesResponse(BaseModel):
    decisions: list[dict[str, Any]]


class WatchResponse(BaseModel):
    items: list[dict[str, Any]]


class DataQualityResponse(BaseModel):
    checks: list[dict[str, Any]]


class LedgerResponse(BaseModel):
    total: int
    limit: int
    offset: int
    entries: list[dict[str, Any]]


class DecisionsLogResponse(BaseModel):
    entries: list[dict[str, Any]]


class NotDoneResponse(BaseModel):
    items: list[dict[str, Any]]


class SignupRequest(BaseModel):
    full_name: str
    email: str
    role: str = "Analyst"
    password: str


class LoginRequest(BaseModel):
    email: str
    password: str


class AuthUser(BaseModel):
    id: int
    full_name: str
    email: str
    role: str
    created_at: str


class AuthMeResponse(BaseModel):
    authenticated: bool
    user: AuthUser | None = None
