"""SQLite persistence for Talent Market Scout analysis runs and reports."""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import secrets
import sqlite3
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from app.schemas.jobs import JobPosting
from app.schemas.report import AnalysisHistoryItem, MarketReport

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32
    )
    return f"{salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt_hex, digest_hex = stored_hash.split("$", 1)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(digest_hex)
    except (ValueError, TypeError):
        return False
    candidate = hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=16384, r=8, p=1, dklen=32
    )
    return hmac.compare_digest(candidate, expected)


class AnalysisRepository:
    """Thread-safe SQLite repository for storing analysis history, reports, and postings."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            try:
                Path(db_path).parent.mkdir(parents=True, exist_ok=True)
                self._init_schema()
                return
            except (PermissionError, OSError, sqlite3.Error) as exc:
                fallback = (
                    Path(tempfile.gettempdir())
                    / "talent_market_scout"
                    / Path(db_path).name
                )
                fallback.parent.mkdir(parents=True, exist_ok=True)
                logger.warning(
                    "Database path '%s' is not writable (%s); falling back to '%s'.",
                    db_path,
                    exc,
                    fallback,
                )
                self.db_path = str(fallback)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS analyses (
                    analysis_id TEXT PRIMARY KEY,
                    thread_id TEXT UNIQUE NOT NULL,
                    user_id TEXT,
                    role TEXT NOT NULL,
                    location TEXT NOT NULL,
                    request_json TEXT NOT NULL,
                    status TEXT NOT NULL,
                    current_step TEXT NOT NULL,
                    completed_steps_json TEXT NOT NULL DEFAULT '[]',
                    fetch_attempts INTEGER NOT NULL DEFAULT 0,
                    broadening_retries INTEGER NOT NULL DEFAULT 0,
                    total_postings INTEGER NOT NULL DEFAULT 0,
                    hiring_outlook TEXT,
                    interrupt_json TEXT,
                    report_json TEXT,
                    report_markdown TEXT,
                    jobs_json TEXT NOT NULL DEFAULT '[]',
                    warnings_json TEXT NOT NULL DEFAULT '[]',
                    errors_json TEXT NOT NULL DEFAULT '[]',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )
                """
            )
            # Safely migrate existing DBs missing user_id
            cols = {
                r["name"]
                for r in conn.execute("PRAGMA table_info(analyses)").fetchall()
            }
            if "user_id" not in cols:
                conn.execute("ALTER TABLE analyses ADD COLUMN user_id TEXT")

            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    role_title TEXT,
                    created_at TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    token TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
                )
                """
            )
            conn.commit()

    def create_user(
        self,
        *,
        name: str,
        email: str,
        password: str,
        role_title: str | None = None,
    ) -> dict[str, Any]:
        norm_email = email.strip().lower()
        user_id = f"usr_{uuid.uuid4().hex[:12]}"
        created_at = _utc_now_iso()
        pw_hash = _hash_password(password)
        with self._connect() as conn:
            existing = conn.execute(
                "SELECT user_id FROM users WHERE email = ?", (norm_email,)
            ).fetchone()
            if existing is not None:
                raise ValueError("An account with this email already exists.")
            conn.execute(
                """
                INSERT INTO users (user_id, name, email, password_hash, role_title, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, name.strip(), norm_email, pw_hash, role_title, created_at),
            )
            conn.commit()
        return {
            "user_id": user_id,
            "name": name.strip(),
            "email": norm_email,
            "role_title": role_title,
            "created_at": created_at,
        }

    def authenticate_user(self, *, email: str, password: str) -> dict[str, Any] | None:
        norm_email = email.strip().lower()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE email = ?", (norm_email,)
            ).fetchone()
        if row is None or not _verify_password(password, row["password_hash"]):
            return None
        return {
            "user_id": row["user_id"],
            "name": row["name"],
            "email": row["email"],
            "role_title": row["role_title"],
            "created_at": row["created_at"],
        }

    def create_session(self, user_id: str, ttl_days: int = 7) -> str:
        token = secrets.token_urlsafe(32)
        now = datetime.now(timezone.utc)
        expires = now + timedelta(days=ttl_days)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (token, user_id, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                """,
                (token, user_id, now.isoformat(), expires.isoformat()),
            )
            conn.commit()
        return token

    def get_user_by_token(self, token: str) -> dict[str, Any] | None:
        if not token:
            return None
        with self._connect() as conn:
            row = conn.execute(
                """
                SELECT u.user_id, u.name, u.email, u.role_title, u.created_at, s.expires_at
                FROM sessions s
                JOIN users u ON u.user_id = s.user_id
                WHERE s.token = ?
                """,
                (token,),
            ).fetchone()
            if row is None:
                return None
            try:
                exp = datetime.fromisoformat(row["expires_at"])
                if exp < datetime.now(timezone.utc):
                    conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
                    conn.commit()
                    return None
            except ValueError:
                return None
        return {
            "user_id": row["user_id"],
            "name": row["name"],
            "email": row["email"],
            "role_title": row["role_title"],
            "created_at": row["created_at"],
        }

    def delete_session(self, token: str) -> None:
        if not token:
            return
        with self._connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token = ?", (token,))
            conn.commit()

    def create_run(
        self,
        *,
        analysis_id: str,
        thread_id: str,
        role: str,
        location: str,
        request_payload: dict[str, Any],
        status: str = "running",
        current_step: str = "intake_request",
        user_id: str | None = None,
    ) -> None:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO analyses (
                    analysis_id, thread_id, user_id, role, location, request_json,
                    status, current_step, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    analysis_id,
                    thread_id,
                    user_id,
                    role,
                    location,
                    json.dumps(request_payload),
                    status,
                    current_step,
                    now,
                    now,
                ),
            )
            conn.commit()

    def update_run(
        self,
        thread_id: str,
        *,
        status: str,
        current_step: str,
        role: str | None = None,
        location: str | None = None,
        completed_steps: list[str] | None = None,
        fetch_attempts: int | None = None,
        broadening_retries: int | None = None,
        total_postings: int | None = None,
        hiring_outlook: str | None = None,
        interrupt_payload: dict[str, Any] | None = None,
        clear_interrupt: bool = False,
        report: MarketReport | dict[str, Any] | None = None,
        report_markdown: str | None = None,
        jobs: list[JobPosting] | list[dict[str, Any]] | None = None,
        warnings: list[str] | None = None,
        errors: list[str] | None = None,
    ) -> None:
        fields: list[str] = ["status = ?", "current_step = ?", "updated_at = ?"]
        values: list[Any] = [status, current_step, _utc_now_iso()]

        if role is not None:
            fields.append("role = ?")
            values.append(role)
        if location is not None:
            fields.append("location = ?")
            values.append(location)

        if completed_steps is not None:
            fields.append("completed_steps_json = ?")
            values.append(json.dumps(completed_steps))
        if fetch_attempts is not None:
            fields.append("fetch_attempts = ?")
            values.append(fetch_attempts)
        if broadening_retries is not None:
            fields.append("broadening_retries = ?")
            values.append(broadening_retries)
        if total_postings is not None:
            fields.append("total_postings = ?")
            values.append(total_postings)
        if hiring_outlook is not None:
            fields.append("hiring_outlook = ?")
            values.append(hiring_outlook)
        if interrupt_payload is not None:
            fields.append("interrupt_json = ?")
            values.append(json.dumps(interrupt_payload))
        elif clear_interrupt:
            fields.append("interrupt_json = NULL")
        if report is not None:
            report_dict = (
                report.model_dump() if isinstance(report, MarketReport) else report
            )
            fields.append("report_json = ?")
            values.append(json.dumps(report_dict))
        if report_markdown is not None:
            fields.append("report_markdown = ?")
            values.append(report_markdown)
        if jobs is not None:
            jobs_dicts = [
                j.model_dump() if isinstance(j, JobPosting) else j for j in jobs
            ]
            fields.append("jobs_json = ?")
            values.append(json.dumps(jobs_dicts))
        if warnings is not None:
            fields.append("warnings_json = ?")
            values.append(json.dumps(warnings))
        if errors is not None:
            fields.append("errors_json = ?")
            values.append(json.dumps(errors))

        values.append(thread_id)
        sql = f"UPDATE analyses SET {', '.join(fields)} WHERE thread_id = ?"
        with self._connect() as conn:
            conn.execute(sql, tuple(values))
            conn.commit()

    def get_by_thread_id(self, thread_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM analyses WHERE thread_id = ?", (thread_id,)
            ).fetchone()
        if row is None:
            return None
        return self._row_to_dict(row)

    def list_recent(
        self, limit: int = 20, user_id: str | None = None
    ) -> list[AnalysisHistoryItem]:
        with self._connect() as conn:
            if user_id:
                rows = conn.execute(
                    """
                    SELECT analysis_id, thread_id, role, location, status,
                           total_postings, hiring_outlook, created_at, updated_at
                    FROM analyses
                    WHERE user_id = ? OR user_id IS NULL
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (user_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT analysis_id, thread_id, role, location, status,
                           total_postings, hiring_outlook, created_at, updated_at
                    FROM analyses
                    WHERE user_id IS NULL
                    ORDER BY created_at DESC
                    LIMIT ?
                    """,
                    (limit,),
                ).fetchall()
        return [
            AnalysisHistoryItem(
                analysis_id=r["analysis_id"],
                thread_id=r["thread_id"],
                role=r["role"],
                location=r["location"],
                status=r["status"],
                total_postings=r["total_postings"],
                hiring_outlook=r["hiring_outlook"],
                created_at=r["created_at"],
                updated_at=r["updated_at"],
            )
            for r in rows
        ]

    def _row_to_dict(self, row: sqlite3.Row) -> dict[str, Any]:
        return {
            "analysis_id": row["analysis_id"],
            "thread_id": row["thread_id"],
            "role": row["role"],
            "location": row["location"],
            "request": json.loads(row["request_json"]),
            "status": row["status"],
            "current_step": row["current_step"],
            "completed_steps": json.loads(row["completed_steps_json"]),
            "fetch_attempts": row["fetch_attempts"],
            "broadening_retries": row["broadening_retries"],
            "total_postings": row["total_postings"],
            "hiring_outlook": row["hiring_outlook"],
            "interrupt_payload": json.loads(row["interrupt_json"])
            if row["interrupt_json"]
            else None,
            "report": json.loads(row["report_json"]) if row["report_json"] else None,
            "report_markdown": row["report_markdown"],
            "jobs": json.loads(row["jobs_json"]),
            "warnings": json.loads(row["warnings_json"]),
            "errors": json.loads(row["errors_json"]),
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
        }
