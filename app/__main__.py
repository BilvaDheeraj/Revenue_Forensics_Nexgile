"""Revenue Forensics Workbench web application (local read-only FastAPI + static SPA)."""

from __future__ import annotations

import os

import uvicorn

from .config import HOST, PORT


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Run Revenue Forensics Workbench locally.")
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--docs", action="store_true", help="Enable /docs OpenAPI UI.")
    args = parser.parse_args()

    if args.docs:
        os.environ["NEXGILE_ENABLE_DOCS"] = "1"

    uvicorn.run("app.main:app", host=HOST, port=args.port, reload=False, log_level="info")


if __name__ == "__main__":
    main()
