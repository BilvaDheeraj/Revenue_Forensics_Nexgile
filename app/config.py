"""Application configuration for local read-only Revenue Forensics Workbench."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STATIC_DIR = Path(__file__).resolve().parent / "static"
DEFAULT_DB_PATH = ROOT / "outputs" / "results.sqlite"
DEFAULT_AUTH_DB_PATH = ROOT / "outputs" / "app_auth.sqlite"

HOST = "127.0.0.1"
PORT = int(os.environ.get("NEXGILE_PORT", "8765"))


def get_db_path() -> Path:
    """Return fixed SQLite presentation DB path (or test override)."""
    return Path(os.environ.get("NEXGILE_DB_PATH", str(DEFAULT_DB_PATH)))


def get_auth_db_path() -> Path:
    """Return separate SQLite path for workspace auth accounts and sessions."""
    return Path(os.environ.get("NEXGILE_AUTH_DB_PATH", str(DEFAULT_AUTH_DB_PATH)))


def docs_enabled() -> bool:
    """OpenAPI docs are disabled unless explicitly opted in via --docs / env."""
    return os.environ.get("NEXGILE_ENABLE_DOCS", "0") == "1"
