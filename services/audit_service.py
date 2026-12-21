"""Audit logging service for tracking sensitive and important operations."""

from __future__ import annotations

import sqlite3
from typing import Any, List, Optional

from config.app_config import now_str
from database.db import DatabaseManager


def log_audit_conn(
    conn: sqlite3.Connection,
    action: str,
    entity_type: str,
    entity_id: Any = "",
    details: str = "",
) -> None:
    """Insert an audit log row using an existing active DB transaction connection."""
    conn.execute(
        """
        INSERT INTO audit_logs (action, entity_type, entity_id, details, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (str(action), str(entity_type), str(entity_id or ""), str(details or ""), now_str()),
    )


class AuditService:
    """Provides standalone audit logging and history queries."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def log(
        self,
        action: str,
        entity_type: str,
        entity_id: Any = "",
        details: str = "",
    ) -> None:
        with self.db.transaction() as conn:
            log_audit_conn(conn, action, entity_type, entity_id, details)

    def list_recent(
        self, limit: int = 100, entity_type: Optional[str] = None
    ) -> List[sqlite3.Row]:
        if entity_type:
            return self.db.fetch_all(
                """
                SELECT * FROM audit_logs
                WHERE entity_type = ?
                ORDER BY id DESC LIMIT ?
                """,
                (entity_type, int(limit)),
            )
        return self.db.fetch_all(
            "SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (int(limit),)
        )
