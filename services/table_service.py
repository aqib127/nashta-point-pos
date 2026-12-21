"""Restaurant dine-in table management service."""

from __future__ import annotations

import sqlite3
from typing import List, Optional

from config.app_config import ACTIVE_ORDER_STATUSES, now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.validators import parse_positive_int, require_text


class TableService:
    """Manages dine-in tables and prevents double-assigning active orders."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_tables(self, active_only: bool = False, available_only: bool = False) -> List[sqlite3.Row]:
        clauses = []
        if active_only:
            clauses.append("t.is_active = 1")
        if available_only:
            clauses.append("t.status = 'Available' AND t.is_active = 1")
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        placeholders = ",".join("?" for _ in ACTIVE_ORDER_STATUSES)
        return self.db.fetch_all(
            f"""
            SELECT t.*,
                   (SELECT o.id FROM orders o
                    WHERE o.table_id = t.id AND o.status IN ({placeholders})
                    ORDER BY o.id DESC LIMIT 1) AS active_order_id,
                   (SELECT o.bill_number FROM orders o
                    WHERE o.table_id = t.id AND o.status IN ({placeholders})
                    ORDER BY o.id DESC LIMIT 1) AS active_bill_number,
                   (SELECT o.total_amount FROM orders o
                    WHERE o.table_id = t.id AND o.status IN ({placeholders})
                    ORDER BY o.id DESC LIMIT 1) AS active_order_total,
                   (SELECT o.status FROM orders o
                    WHERE o.table_id = t.id AND o.status IN ({placeholders})
                    ORDER BY o.id DESC LIMIT 1) AS active_order_status
            FROM restaurant_tables t
            {where}
            ORDER BY t.table_number ASC
            """,
            ACTIVE_ORDER_STATUSES * 4,
        )

    def get_table(self, table_id: int) -> Optional[sqlite3.Row]:
        return self.db.fetch_one("SELECT * FROM restaurant_tables WHERE id = ?", (int(table_id),))

    def get_active_order_for_table(self, table_id: int) -> Optional[sqlite3.Row]:
        placeholders = ",".join("?" for _ in ACTIVE_ORDER_STATUSES)
        return self.db.fetch_one(
            f"""
            SELECT * FROM orders
            WHERE table_id = ? AND status IN ({placeholders})
            ORDER BY id DESC LIMIT 1
            """,
            (int(table_id), *ACTIVE_ORDER_STATUSES),
        )

    def create_table(
        self, table_number: str, display_name: str = "", capacity: object = 4, notes: str = ""
    ) -> int:
        tnum = require_text(table_number, "Table number", max_len=20)
        dname = (display_name or "").strip() or f"Table {tnum}"
        cap = parse_positive_int(capacity, "Capacity")
        ts = now_str()
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO restaurant_tables
                    (table_number, display_name, capacity, status, is_active, notes, created_at, updated_at)
                    VALUES (?, ?, ?, 'Available', 1, ?, ?, ?)
                    """,
                    (tnum, dname, cap, (notes or "").strip(), ts, ts),
                )
                tid = int(cur.lastrowid)
                log_audit_conn(conn, "TABLE_CREATED", "restaurant_tables", tid, f"{tnum} ({dname}, cap={cap})")
                return tid
        except sqlite3.IntegrityError:
            raise ValueError(f"Table '{tnum}' already exists.")

    def update_table(
        self,
        table_id: int,
        table_number: str,
        display_name: str = "",
        capacity: object = 4,
        is_active: bool = True,
        notes: str = "",
    ) -> None:
        tnum = require_text(table_number, "Table number", max_len=20)
        dname = (display_name or "").strip() or f"Table {tnum}"
        cap = parse_positive_int(capacity, "Capacity")
        if not is_active and self.get_active_order_for_table(table_id) is not None:
            raise ValueError("Cannot deactivate a table that has an active dine-in order.")
        ts = now_str()
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    UPDATE restaurant_tables
                    SET table_number = ?, display_name = ?, capacity = ?, is_active = ?, notes = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (tnum, dname, cap, 1 if is_active else 0, (notes or "").strip(), ts, int(table_id)),
                )
                if cur.rowcount == 0:
                    raise ValueError("Table not found.")
                log_audit_conn(
                    conn,
                    "TABLE_UPDATED",
                    "restaurant_tables",
                    table_id,
                    f"{tnum} ({dname}, cap={cap}, active={is_active})",
                )
        except sqlite3.IntegrityError:
            raise ValueError(f"Another table with number '{tnum}' already exists.")

    def release_table(self, table_id: int, force: bool = False) -> None:
        active = self.get_active_order_for_table(table_id)
        if active is not None and not force:
            raise ValueError(
                f"Table still has active order {active['bill_number']} ({active['status']}). "
                "Complete or cancel that order first."
            )
        ts = now_str()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE restaurant_tables SET status = 'Available', updated_at = ? WHERE id = ?",
                (ts, int(table_id)),
            )
            log_audit_conn(conn, "TABLE_RELEASED", "restaurant_tables", table_id, f"force={force}")

    def sync_table_status_conn(self, conn: sqlite3.Connection, table_id: Optional[int]) -> None:
        """Recalculate a table's Occupied/Available state inside an active transaction."""
        if not table_id:
            return
        placeholders = ",".join("?" for _ in ACTIVE_ORDER_STATUSES)
        cnt = conn.execute(
            f"""
            SELECT COUNT(*) FROM orders
            WHERE table_id = ? AND status IN ({placeholders})
            """,
            (int(table_id), *ACTIVE_ORDER_STATUSES),
        ).fetchone()[0]
        new_status = "Occupied" if cnt > 0 else "Available"
        conn.execute(
            "UPDATE restaurant_tables SET status = ?, updated_at = ? WHERE id = ?",
            (new_status, now_str(), int(table_id)),
        )
