"""Supplier directory and purchase history service."""

from __future__ import annotations

import sqlite3
from typing import List, Optional

from config.app_config import now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.validators import require_text, validate_optional_phone


class SupplierService:
    """Manages ingredient suppliers and their purchase history summaries."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_suppliers(self, search: str = "", active_only: bool = False) -> List[sqlite3.Row]:
        clauses = []
        params: list = []
        if search and search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(s.name LIKE ? OR s.phone LIKE ? OR s.address LIKE ?)")
            params.extend([like, like, like])
        if active_only:
            clauses.append("s.is_active = 1")
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        return self.db.fetch_all(
            f"""
            SELECT s.*,
                   COUNT(pu.id) AS purchase_count,
                   COALESCE(SUM(pu.total_amount), 0) AS total_purchased,
                   COALESCE(SUM(pu.total_amount - pu.paid_amount), 0) AS balance_due
            FROM suppliers s
            LEFT JOIN purchases pu ON pu.supplier_id = s.id
            {where}
            GROUP BY s.id
            ORDER BY s.name ASC
            """,
            params,
        )

    def get_supplier(self, supplier_id: int) -> Optional[sqlite3.Row]:
        return self.db.fetch_one("SELECT * FROM suppliers WHERE id = ?", (int(supplier_id),))

    def create_supplier(
        self, name: str, phone: str = "", address: str = "", notes: str = ""
    ) -> int:
        sname = require_text(name, "Supplier name", max_len=120)
        sphone = validate_optional_phone(phone)
        ts = now_str()
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO suppliers (name, phone, address, notes, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 1, ?, ?)
                    """,
                    (sname, sphone, (address or "").strip(), (notes or "").strip(), ts, ts),
                )
                sid = int(cur.lastrowid)
                log_audit_conn(conn, "SUPPLIER_CREATED", "suppliers", sid, sname)
                return sid
        except sqlite3.IntegrityError:
            raise ValueError(f"Supplier '{sname}' already exists.")

    def update_supplier(
        self,
        supplier_id: int,
        name: str,
        phone: str = "",
        address: str = "",
        notes: str = "",
        is_active: bool = True,
    ) -> None:
        sname = require_text(name, "Supplier name", max_len=120)
        sphone = validate_optional_phone(phone)
        ts = now_str()
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    UPDATE suppliers
                    SET name = ?, phone = ?, address = ?, notes = ?, is_active = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (sname, sphone, (address or "").strip(), (notes or "").strip(), 1 if is_active else 0, ts, int(supplier_id)),
                )
                if cur.rowcount == 0:
                    raise ValueError("Supplier not found.")
                log_audit_conn(conn, "SUPPLIER_UPDATED", "suppliers", supplier_id, sname)
        except sqlite3.IntegrityError:
            raise ValueError(f"Another supplier named '{sname}' already exists.")

    def get_supplier_history(self, supplier_id: int) -> List[sqlite3.Row]:
        return self.db.fetch_all(
            """
            SELECT * FROM purchases
            WHERE supplier_id = ?
            ORDER BY purchase_date DESC, id DESC
            """,
            (int(supplier_id),),
        )
