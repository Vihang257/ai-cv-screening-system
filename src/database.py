import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List
from src.config import settings
from src.models import CandidateResult


def compute_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def init_db(db_path: str = settings.DB_PATH) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS screening_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                jd_hash TEXT NOT NULL,
                file_hash TEXT NOT NULL,
                file_name TEXT NOT NULL,
                candidate_name TEXT,
                candidate_email TEXT,
                overall_score REAL,
                category TEXT,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS email_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                jd_hash TEXT NOT NULL,
                candidate_email TEXT NOT NULL,
                candidate_name TEXT,
                file_hash TEXT NOT NULL,
                internal_sent INTEGER NOT NULL DEFAULT 0,
                candidate_sent INTEGER NOT NULL DEFAULT 0,
                mode TEXT NOT NULL,
                sent_at TEXT NOT NULL,
                UNIQUE(jd_hash, candidate_email)
            )
            """
        )
        conn.commit()


def save_screening_result(
    jd_hash: str, result: CandidateResult, db_path: str = settings.DB_PATH
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO screening_results (
                jd_hash, file_hash, file_name, candidate_name, candidate_email,
                overall_score, category, result_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                jd_hash,
                result.file_hash,
                result.file_name,
                result.extracted_info.candidate_name,
                result.extracted_info.email,
                result.overall_score,
                result.category,
                result.model_dump_json(),
                now,
            ),
        )
        conn.commit()


def has_email_been_sent(
    jd_hash: str, candidate_email: str, db_path: str = settings.DB_PATH
) -> bool:
    """Safeguard: returns True if notifications were already sent for this candidate + JD."""
    normalized_email = candidate_email.strip().lower()
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            SELECT 1 FROM email_logs
            WHERE jd_hash = ? AND lower(candidate_email) = ?
              AND (internal_sent = 1 OR candidate_sent = 1)
            LIMIT 1
            """,
            (jd_hash, normalized_email),
        )
        return cur.fetchone() is not None


def log_email_sent(
    jd_hash: str,
    candidate_email: str,
    candidate_name: str,
    file_hash: str,
    internal_sent: bool,
    candidate_sent: bool,
    mode: str,
    db_path: str = settings.DB_PATH,
) -> None:
    now = datetime.now(timezone.utc).isoformat()
    normalized_email = candidate_email.strip().lower()
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO email_logs (
                jd_hash, candidate_email, candidate_name, file_hash,
                internal_sent, candidate_sent, mode, sent_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                jd_hash,
                normalized_email,
                candidate_name,
                file_hash,
                int(internal_sent),
                int(candidate_sent),
                mode,
                now,
            ),
        )
        conn.commit()


def fetch_email_logs(db_path: str = settings.DB_PATH) -> List[Dict]:
    with sqlite3.connect(db_path) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT candidate_name, candidate_email, internal_sent, candidate_sent, mode, sent_at
            FROM email_logs
            ORDER BY id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def clear_email_logs(db_path: str = settings.DB_PATH) -> None:
    with sqlite3.connect(db_path) as conn:
        conn.execute("DELETE FROM email_logs")
        conn.commit()