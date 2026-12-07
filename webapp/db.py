"""SQLite storage for human decisions.

Drafts stay in drafts.jsonl. Decisions are stored separately and append-only.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DECISIONS = {"book_induction", "request_info", "decline"}


def connect(db_path: Path) -> sqlite3.Connection:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path) -> None:
    with connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS decision_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id TEXT NOT NULL,
                decision TEXT NOT NULL,
                reason TEXT NOT NULL DEFAULT '',
                reviewer TEXT NOT NULL DEFAULT '',
                draft_hash TEXT NOT NULL DEFAULT '',
                draft_model TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_decision_events_app_time
            ON decision_events(application_id, created_at DESC, id DESC)
            """
        )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def add_decision(
    db_path: Path,
    *,
    application_id: str,
    decision: str,
    reason: str,
    reviewer: str,
    draft_hash: str = "",
    draft_model: str = "",
) -> dict[str, Any]:
    if decision not in DECISIONS:
        raise ValueError(f"invalid decision: {decision}")
    reason = (reason or "").strip()
    reviewer = (reviewer or "").strip()
    if decision == "decline" and not reason:
        raise ValueError("decline requires a reason")
    created_at = _now()
    with connect(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO decision_events
                (application_id, decision, reason, reviewer, draft_hash, draft_model, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (application_id, decision, reason, reviewer, draft_hash, draft_model, created_at),
        )
        row_id = cur.lastrowid
        row = conn.execute("SELECT * FROM decision_events WHERE id = ?", (row_id,)).fetchone()
    return dict(row)


def latest_decisions(db_path: Path) -> dict[str, dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT d.*
            FROM decision_events d
            JOIN (
                SELECT application_id, MAX(id) AS max_id
                FROM decision_events
                GROUP BY application_id
            ) latest ON latest.max_id = d.id
            """
        ).fetchall()
    return {row["application_id"]: dict(row) for row in rows}


def history_for(db_path: Path, application_id: str) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM decision_events
            WHERE application_id = ?
            ORDER BY id DESC
            """,
            (application_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def all_history(db_path: Path) -> list[dict[str, Any]]:
    with connect(db_path) as conn:
        rows = conn.execute("SELECT * FROM decision_events ORDER BY id DESC").fetchall()
    return [dict(row) for row in rows]
