"""FastAPI application factory with strict read-only security headers and static SPA mount."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .config import STATIC_DIR, docs_enabled
from .db import DatabaseNotReadyError
from .routers import auth, bridge, claims, decisions, dq, ledger, meta, onboarding, price, referrals

CSP_HEADER = (
    "default-src 'self'; "
    "style-src 'self'; "
    "script-src 'self'; "
    "img-src 'self' data:; "
    "font-src 'self'; "
    "connect-src 'self'; "
    "frame-ancestors 'none'; "
    "base-uri 'self'"
)


def create_app() -> FastAPI:
    """Construct the local read-only FastAPI application."""
    enable_docs = docs_enabled()
    application = FastAPI(
        title="Revenue Forensics Workbench",
        version="1.0.0",
        docs_url="/docs" if enable_docs else None,
        redoc_url="/redoc" if enable_docs else None,
        openapi_url="/openapi.json" if enable_docs else None,
    )
    application.add_middleware(GZipMiddleware, minimum_size=500)

    @application.middleware("http")
    async def security_and_cache_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = CSP_HEADER
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-cache"
        elif request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-cache, must-revalidate"
        else:
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(DatabaseNotReadyError)
    async def db_missing_handler(_request: Request, exc: DatabaseNotReadyError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={
                "error": "database_not_ready",
                "detail": str(exc),
                "reproduce_command": "python analysis/run_all.py",
            },
        )

    @application.exception_handler(HTTPException)
    async def http_error_handler(_request: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": f"http_{exc.status_code}", "detail": str(exc.detail)},
        )

    for router in (
        auth.router,
        meta.router,
        bridge.router,
        claims.router,
        onboarding.router,
        price.router,
        referrals.router,
        decisions.router,
        dq.router,
        ledger.router,
    ):
        application.include_router(router)

    if STATIC_DIR.exists():
        application.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @application.get("/", include_in_schema=False)
    def serve_landing() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "landing.html"))

    @application.get("/auth", include_in_schema=False)
    @application.get("/login", include_in_schema=False)
    @application.get("/signup", include_in_schema=False)
    def serve_auth() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "auth.html"))

    @application.get("/workbench", include_in_schema=False)
    def serve_workbench() -> FileResponse:
        return FileResponse(str(STATIC_DIR / "workbench.html"))

    @application.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        return Response(status_code=204)

    return application


app = create_app()
