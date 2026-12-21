"""Operating expense management service (strictly separate from sales & purchases)."""

from __future__ import annotations

import sqlite3
from typing import List, Optional

from config.app_config import EXPENSE_CATEGORIES, PAYMENT_METHODS, now_str, today_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.validators import parse_positive_float, require_text, validate_date_str


class ExpenseService:
    """Tracks daily restaurant operating expenses."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_categories(self) -> List[str]:
        return list(EXPENSE_CATEGORIES)

    def create_expense(
        self,
        category: str,
        amount: object,
        expense_date: Optional[str] = None,
        payment_method: str = "Cash",
        description: str = "",
    ) -> int:
        cat = require_text(category, "Expense category", max_len=80)
        amt = parse_positive_float(amount, "Expense amount")
        edate = validate_date_str(expense_date or today_str(), "Expense date")
        if payment_method not in PAYMENT_METHODS:
            raise ValueError(f"Unsupported payment method '{payment_method}'.")
        desc = (description or "").strip()
        ts = now_str()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO expenses
                (category, amount, expense_date, payment_method, description, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (cat, amt, edate, payment_method, desc, ts, ts),
            )
            eid = int(cur.lastrowid)
            log_audit_conn(conn, "EXPENSE_CREATED", "expenses", eid, f"{cat}: {amt} ({edate})")
            return eid

    def update_expense(
        self,
        expense_id: int,
        category: str,
        amount: object,
        expense_date: str,
        payment_method: str = "Cash",
        description: str = "",
    ) -> None:
        cat = require_text(category, "Expense category", max_len=80)
        amt = parse_positive_float(amount, "Expense amount")
        edate = validate_date_str(expense_date, "Expense date")
        if payment_method not in PAYMENT_METHODS:
            raise ValueError(f"Unsupported payment method '{payment_method}'.")
        desc = (description or "").strip()
        ts = now_str()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                UPDATE expenses
                SET category = ?, amount = ?, expense_date = ?, payment_method = ?, description = ?, updated_at = ?
                WHERE id = ?
                """,
                (cat, amt, edate, payment_method, desc, ts, int(expense_id)),
            )
            if cur.rowcount == 0:
                raise ValueError("Expense record not found.")
            log_audit_conn(conn, "EXPENSE_UPDATED", "expenses", expense_id, f"{cat}: {amt} ({edate})")

    def list_expenses(
        self,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        category: Optional[str] = None,
        search: str = "",
    ) -> List[sqlite3.Row]:
        clauses = []
        params: list = []
        if date_from:
            clauses.append("expense_date >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("expense_date <= ?")
            params.append(date_to)
        if category:
            clauses.append("category = ?")
            params.append(category)
        if search and search.strip():
            like = f"%{search.strip()}%"
            clauses.append("(category LIKE ? OR description LIKE ?)")
            params.extend([like, like])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        return self.db.fetch_all(
            f"SELECT * FROM expenses {where} ORDER BY expense_date DESC, id DESC",
            params,
        )

    def get_expense(self, expense_id: int) -> Optional[sqlite3.Row]:
        return self.db.fetch_one("SELECT * FROM expenses WHERE id = ?", (int(expense_id),))
