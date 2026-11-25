"""Authentication endpoints (sign up, login, logout, session status)."""

from __future__ import annotations

import re

from fastapi import APIRouter, Cookie, HTTPException, Response

from ..auth_db import authenticate_user, create_session, create_user, delete_session, get_session_user
from ..schemas import AuthMeResponse, AuthUser, LoginRequest, SignupRequest

router = APIRouter(prefix="/api/auth", tags=["auth"])

SESSION_COOKIE = "nexgile_session"
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ALLOWED_ROLES = {"Analyst", "Finance Lead", "Growth Lead", "Executive / CEO"}


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=SESSION_COOKIE,
        value=token,
        httponly=True,
        samesite="lax",
        path="/",
        max_age=7 * 24 * 3600,
    )


@router.post("/signup", response_model=AuthMeResponse, status_code=201)
def signup(payload: SignupRequest, response: Response) -> AuthMeResponse:
    if len(payload.full_name.strip()) < 2:
        raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")
    if not EMAIL_RE.match(payload.email.strip()):
        raise HTTPException(status_code=400, detail="Enter a valid work email address.")
    if len(payload.password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    role = payload.role.strip() if payload.role.strip() in ALLOWED_ROLES else "Analyst"

    try:
        user = create_user(payload.full_name, payload.email, role, payload.password)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    token = create_session(user["id"])
    _set_session_cookie(response, token)
    return AuthMeResponse(authenticated=True, user=AuthUser(**user))


@router.post("/login", response_model=AuthMeResponse)
def login(payload: LoginRequest, response: Response) -> AuthMeResponse:
    user = authenticate_user(payload.email, payload.password)
    if user is None:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_session(user["id"])
    _set_session_cookie(response, token)
    return AuthMeResponse(authenticated=True, user=AuthUser(**user))


@router.post("/logout", response_model=AuthMeResponse)
def logout(
    response: Response,
    nexgile_session: str | None = Cookie(default=None),
) -> AuthMeResponse:
    delete_session(nexgile_session)
    response.delete_cookie(key=SESSION_COOKIE, path="/")
    return AuthMeResponse(authenticated=False, user=None)


@router.get("/me", response_model=AuthMeResponse)
def me(nexgile_session: str | None = Cookie(default=None)) -> AuthMeResponse:
    user = get_session_user(nexgile_session)
    if user is None:
        return AuthMeResponse(authenticated=False, user=None)
    return AuthMeResponse(authenticated=True, user=AuthUser(**user))
