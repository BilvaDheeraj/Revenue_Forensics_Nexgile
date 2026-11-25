"""Local SQLite authentication store (stdlib sqlite3 + hashlib.pbkdf2_hmac only)."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Iterator

from .config import get_auth_db_path

SESSION_TTL_DAYS = 7
PBKDF2_ITERATIONS = 120_000


def _hash_password(password: str, salt_hex: str | None = None) -> tuple[str, str]:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return salt.hex(), digest.hex()


def _verify_password(password: str, salt_hex: str, expected_hex: str) -> bool:
    _, actual_hex = _hash_password(password, salt_hex)
    return hmac.compare_digest(actual_hex, expected_hex)


@contextmanager
def open_auth_db() -> Iterator[sqlite3.Connection]:
    """Open or initialize the separate local auth SQLite database."""
    db_path = get_auth_db_path()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(db_path), check_same_thread=False)
    con.row_factory = sqlite3.Row
    try:
        con.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                role TEXT NOT NULL,
                salt_hex TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );
            """
        )
        yield con
        con.commit()
    finally:
        con.close()


def create_user(full_name: str, email: str, role: str, password: str) -> dict[str, Any]:
    """Create a user record with salted PBKDF2 hash; raises ValueError on duplicate email."""
    clean_email = email.strip().lower()
    clean_name = full_name.strip()
    clean_role = role.strip() or "Analyst"
    salt_hex, pw_hash = _hash_password(password)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    with open_auth_db() as con:
        existing = con.execute("SELECT id FROM users WHERE email = ?", (clean_email,)).fetchone()
        if existing is not None:
            raise ValueError("An account with this email already exists.")
        cur = con.execute(
            "INSERT INTO users (full_name, email, role, salt_hex, password_hash, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (clean_name, clean_email, clean_role, salt_hex, pw_hash, now),
        )
        user_id = int(cur.lastrowid)
    return {"id": user_id, "full_name": clean_name, "email": clean_email, "role": clean_role, "created_at": now}


def authenticate_user(email: str, password: str) -> dict[str, Any] | None:
    """Verify credentials and return user dict or None."""
    clean_email = email.strip().lower()
    with open_auth_db() as con:
        row = con.execute(
            "SELECT id, full_name, email, role, salt_hex, password_hash, created_at FROM users WHERE email = ?",
            (clean_email,),
        ).fetchone()
    if row is None:
        return None
    if not _verify_password(password, row["salt_hex"], row["password_hash"]):
        return None
    return {
        "id": int(row["id"]),
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def create_session(user_id: int) -> str:
    """Create a new opaque session token and store only its SHA-256 hash in SQLite."""
    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    expires = now + timedelta(days=SESSION_TTL_DAYS)
    with open_auth_db() as con:
        con.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at) VALUES (?, ?, ?, ?)",
            (token_hash, user_id, now.isoformat(timespec="seconds"), expires.isoformat(timespec="seconds")),
        )
    return raw_token


def get_session_user(raw_token: str | None) -> dict[str, Any] | None:
    """Resolve an active non-expired session cookie to its user dict."""
    if not raw_token:
        return None
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open_auth_db() as con:
        row = con.execute(
            """
            SELECT u.id, u.full_name, u.email, u.role, u.created_at, s.expires_at
            FROM sessions s
            JOIN users u ON u.id = s.user_id
            WHERE s.token_hash = ?
            """,
            (token_hash,),
        ).fetchone()
        if row is None:
            return None
        if row["expires_at"] < now_iso:
            con.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            return None
    return {
        "id": int(row["id"]),
        "full_name": row["full_name"],
        "email": row["email"],
        "role": row["role"],
        "created_at": row["created_at"],
    }


def delete_session(raw_token: str | None) -> None:
    """Revoke a session token from SQLite."""
    if not raw_token:
        return
    token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
    with open_auth_db() as con:
        con.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
