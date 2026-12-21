"""Payment processing helpers: multi-method, partial payments, cash change, refunds."""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional, Tuple

from config.app_config import PAYMENT_METHODS, now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.validators import parse_non_negative_float


def compute_payment_allocations(
    order_total: float,
    payments: List[Dict],
    allow_partial: bool = True,
) -> Tuple[List[Dict], float, float, str]:
    """Validate and allocate single or split payments against an order total.

    Business rules:
    - Digital payments (JazzCash, Easypaisa, Bank Transfer) do NOT generate cash
      change; overpaying digitally raises a validation error.
    - Cash payments may exceed the remaining due; the excess becomes `change_given`.
    - Returns `(allocated_entries, total_applied, total_change, payment_status)`.
    """
    due = round(max(0.0, float(order_total)), 2)
    if not payments:
        if allow_partial:
            return [], 0.0, 0.0, "Paid" if due == 0 else "Unpaid"
        raise ValueError("Payment is required when partial payments are disabled.")

    allocated = []
    remaining = due
    total_applied = 0.0
    total_change = 0.0

    for entry in payments:
        method = str(entry.get("method", "Cash")).strip()
        if method not in PAYMENT_METHODS:
            raise ValueError(f"Unsupported payment method '{method}'.")
        received = parse_non_negative_float(entry.get("amount", 0), f"{method} amount")
        if received <= 0:
            continue
        ref = str(entry.get("reference_no", "")).strip()
        notes = str(entry.get("notes", "")).strip()

        if method == "Cash":
            applied = round(min(received, remaining), 2)
            change = round(max(0.0, received - applied), 2)
        else:
            if received > remaining + 0.01:
                raise ValueError(
                    f"{method} amount ({received:.2f}) exceeds remaining due ({remaining:.2f}). "
                    "Digital payments do not calculate cash change."
                )
            applied = round(min(received, remaining), 2)
            change = 0.0

        remaining = round(max(0.0, remaining - applied), 2)
        total_applied = round(total_applied + applied, 2)
        total_change = round(total_change + change, 2)
        allocated.append(
            {
                "method": method,
                "amount_received": round(received, 2),
                "amount_applied": applied,
                "change_given": change,
                "reference_no": ref,
                "notes": notes,
            }
        )

    if remaining > 0.01 and not allow_partial:
        raise ValueError(
            f"Full payment required. Remaining balance: {remaining:.2f}"
        )

    if due == 0 or total_applied >= due - 0.01:
        status = "Paid"
    elif total_applied > 0:
        status = "Partial"
    else:
        status = "Unpaid"

    return allocated, total_applied, total_change, status


class PaymentService:
    """Provides payment recording, settlement, and payment history queries."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def add_payment_to_order(
        self,
        order_id: int,
        payments: List[Dict],
        allow_partial: bool = True,
    ) -> Dict:
        """Add one or more payment entries to an existing unpaid/partial order."""
        ts = now_str()
        with self.db.transaction() as conn:
            order = conn.execute(
                "SELECT * FROM orders WHERE id = ?", (int(order_id),)
            ).fetchone()
            if order is None:
                raise ValueError("Order not found.")
            if order["status"] == "Cancelled":
                raise ValueError("Cannot record payment for a cancelled order.")

            already_paid = float(order["paid_amount"])
            order_total = float(order["total_amount"])
            remaining_due = round(max(0.0, order_total - already_paid), 2)
            if remaining_due <= 0.01:
                raise ValueError("This order is already fully paid.")

            allocated, applied, change, _ = compute_payment_allocations(
                remaining_due, payments, allow_partial=allow_partial
            )
            if not allocated:
                raise ValueError("Enter a payment amount greater than zero.")

            for entry in allocated:
                conn.execute(
                    """
                    INSERT INTO payments
                    (order_id, payment_method, amount_received, amount_applied, change_given,
                     reference_no, entry_type, notes, paid_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'PAYMENT', ?, ?)
                    """,
                    (
                        int(order_id),
                        entry["method"],
                        entry["amount_received"],
                        entry["amount_applied"],
                        entry["change_given"],
                        entry["reference_no"],
                        entry["notes"],
                        ts,
                    ),
                )

            new_paid = round(already_paid + applied, 2)
            new_change = round(float(order["change_amount"]) + change, 2)
            new_status = "Paid" if new_paid >= order_total - 0.01 else "Partial"
            conn.execute(
                """
                UPDATE orders
                SET paid_amount = ?, change_amount = ?, payment_status = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_paid, new_change, new_status, ts, int(order_id)),
            )
            log_audit_conn(
                conn,
                "PAYMENT_ADDED",
                "orders",
                order_id,
                f"{order['bill_number']}: applied={applied}, change={change}, status={new_status}",
            )
            return {
                "order_id": int(order_id),
                "applied": applied,
                "change": change,
                "new_paid": new_paid,
                "payment_status": new_status,
            }

    def list_payments_for_order(self, order_id: int) -> List[sqlite3.Row]:
        return self.db.fetch_all(
            "SELECT * FROM payments WHERE order_id = ? ORDER BY id ASC",
            (int(order_id),),
        )

    def list_payments(
        self,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        method: Optional[str] = None,
        entry_type: Optional[str] = None,
    ) -> List[sqlite3.Row]:
        clauses = []
        params: list = []
        if date_from:
            clauses.append("substr(p.paid_at, 1, 10) >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("substr(p.paid_at, 1, 10) <= ?")
            params.append(date_to)
        if method:
            clauses.append("p.payment_method = ?")
            params.append(method)
        if entry_type:
            clauses.append("p.entry_type = ?")
            params.append(entry_type)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        return self.db.fetch_all(
            f"""
            SELECT p.*, o.bill_number, o.order_type, o.status AS order_status
            FROM payments p
            JOIN orders o ON o.id = p.order_id
            {where}
            ORDER BY p.id DESC
            """,
            params,
        )
