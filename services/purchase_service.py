"""Ingredient purchase management service with atomic stock-in updates."""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional

from config.app_config import PAYMENT_METHODS, now_str, today_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.units import convert_unit, normalize_unit
from utils.validators import parse_non_negative_float, parse_positive_float, validate_date_str


class PurchaseService:
    """Records supplier purchases and updates ingredient stock & weighted average cost."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def _next_purchase_number_conn(self, conn: sqlite3.Connection) -> str:
        row = conn.execute(
            "SELECT COALESCE(MAX(id), 0) + 1 FROM purchases"
        ).fetchone()
        seq = int(row[0])
        while True:
            candidate = f"PO-{seq:05d}"
            exists = conn.execute(
                "SELECT 1 FROM purchases WHERE purchase_number = ?", (candidate,)
            ).fetchone()
            if not exists:
                return candidate
            seq += 1

    def create_purchase(
        self,
        items: List[Dict],
        supplier_id: Optional[int] = None,
        purchase_date: Optional[str] = None,
        payment_method: str = "Cash",
        payment_status: str = "Paid",
        paid_amount: Optional[object] = None,
        confirm_stock_update: bool = True,
        notes: str = "",
    ) -> int:
        """Create a purchase order and optionally update inventory atomically.

        Each item dict: `ingredient_id`, `quantity`, `unit`, `unit_cost`.
        """
        if not items:
            raise ValueError("Add at least one ingredient item to the purchase.")
        pdate = validate_date_str(purchase_date or today_str(), "Purchase date")
        if payment_method not in PAYMENT_METHODS:
            raise ValueError(f"Unsupported payment method: {payment_method}")
        if payment_status not in ("Paid", "Unpaid", "Partial"):
            raise ValueError("Payment status must be Paid, Unpaid, or Partial.")

        parsed_items = []
        total_amount = 0.0
        for row in items:
            ing_id = int(row["ingredient_id"])
            qty = parse_positive_float(row["quantity"], "Purchase quantity")
            unit = normalize_unit(row["unit"])
            unit_cost = parse_non_negative_float(row["unit_cost"], "Unit cost")
            line_total = round(qty * unit_cost, 2)
            total_amount += line_total
            parsed_items.append((ing_id, qty, unit, unit_cost, line_total))

        total_amount = round(total_amount, 2)
        if payment_status == "Paid":
            paid_val = total_amount
        elif payment_status == "Unpaid":
            paid_val = 0.0
        else:
            paid_val = parse_non_negative_float(paid_amount or 0, "Paid amount")
            if paid_val > total_amount:
                raise ValueError("Paid amount cannot exceed purchase total.")
            if paid_val >= total_amount and total_amount > 0:
                payment_status = "Paid"
            elif paid_val == 0:
                payment_status = "Unpaid"

        ts = now_str()
        with self.db.transaction() as conn:
            if supplier_id is not None:
                sup = conn.execute(
                    "SELECT id FROM suppliers WHERE id = ?", (int(supplier_id),)
                ).fetchone()
                if sup is None:
                    raise ValueError("Selected supplier does not exist.")

            po_number = self._next_purchase_number_conn(conn)
            cur = conn.execute(
                """
                INSERT INTO purchases
                (purchase_number, supplier_id, purchase_date, total_amount, paid_amount,
                 payment_method, payment_status, stock_updated, notes, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?)
                """,
                (
                    po_number,
                    int(supplier_id) if supplier_id else None,
                    pdate,
                    total_amount,
                    paid_val,
                    payment_method,
                    payment_status,
                    (notes or "").strip(),
                    ts,
                    ts,
                ),
            )
            purchase_id = int(cur.lastrowid)

            for ing_id, qty, unit, unit_cost, line_total in parsed_items:
                ing = conn.execute(
                    "SELECT * FROM ingredients WHERE id = ?", (ing_id,)
                ).fetchone()
                if ing is None:
                    raise ValueError("Selected ingredient does not exist.")
                # Verify unit compatibility
                convert_unit(qty, unit, ing["unit"])
                conn.execute(
                    """
                    INSERT INTO purchase_items
                    (purchase_id, ingredient_id, quantity, unit, unit_cost, line_total)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (purchase_id, ing_id, qty, unit, unit_cost, line_total),
                )

            if confirm_stock_update:
                self._apply_stock_in_conn(conn, purchase_id, po_number)

            log_audit_conn(
                conn,
                "PURCHASE_CREATED",
                "purchases",
                purchase_id,
                f"{po_number}, total={total_amount}, status={payment_status}, stock_updated={confirm_stock_update}",
            )
            return purchase_id

    def confirm_stock_update(self, purchase_id: int) -> None:
        """Confirm stock receipt for a previously unconfirmed purchase."""
        with self.db.transaction() as conn:
            pu = conn.execute(
                "SELECT * FROM purchases WHERE id = ?", (int(purchase_id),)
            ).fetchone()
            if pu is None:
                raise ValueError("Purchase not found.")
            if pu["stock_updated"] == 1:
                raise ValueError("Stock for this purchase has already been added.")
            self._apply_stock_in_conn(conn, purchase_id, pu["purchase_number"])
            log_audit_conn(
                conn,
                "PURCHASE_STOCK_CONFIRMED",
                "purchases",
                purchase_id,
                pu["purchase_number"],
            )

    def _apply_stock_in_conn(
        self, conn: sqlite3.Connection, purchase_id: int, po_number: str
    ) -> None:
        items = conn.execute(
            "SELECT * FROM purchase_items WHERE purchase_id = ?", (int(purchase_id),)
        ).fetchall()
        ts = now_str()
        for item in items:
            ing = conn.execute(
                "SELECT * FROM ingredients WHERE id = ?", (item["ingredient_id"],)
            ).fetchone()
            if ing is None:
                continue
            qty_in_base = convert_unit(item["quantity"], item["unit"], ing["unit"])
            old_stock = float(ing["current_stock"])
            old_cost = float(ing["cost_per_unit"])
            line_total = float(item["line_total"])
            cost_per_base = (line_total / qty_in_base) if qty_in_base > 0 else old_cost

            # Weighted average cost update (safe if old stock <= 0)
            if old_stock > 0 and cost_per_base > 0:
                new_cost = ((old_stock * old_cost) + (qty_in_base * cost_per_base)) / (
                    old_stock + qty_in_base
                )
            elif cost_per_base > 0:
                new_cost = cost_per_base
            else:
                new_cost = old_cost

            new_balance = round(old_stock + qty_in_base, 4)
            conn.execute(
                """
                UPDATE ingredients
                SET current_stock = ?, cost_per_unit = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_balance, round(new_cost, 4), ts, ing["id"]),
            )
            conn.execute(
                """
                INSERT INTO stock_movements
                (ingredient_id, movement_type, quantity_change, unit, unit_cost, total_cost,
                 balance_after, reference_type, reference_id, reason, created_at)
                VALUES (?, 'PURCHASE', ?, ?, ?, ?, ?, 'PURCHASE', ?, ?, ?)
                """,
                (
                    ing["id"],
                    round(qty_in_base, 4),
                    ing["unit"],
                    round(cost_per_base, 4),
                    round(line_total, 2),
                    new_balance,
                    int(purchase_id),
                    f"Purchase {po_number}",
                    ts,
                ),
            )
        conn.execute(
            "UPDATE purchases SET stock_updated = 1, updated_at = ? WHERE id = ?",
            (ts, int(purchase_id)),
        )

    def record_purchase_payment(
        self, purchase_id: int, amount: object, payment_method: str = "Cash"
    ) -> None:
        pay_val = parse_positive_float(amount, "Payment amount")
        if payment_method not in PAYMENT_METHODS:
            raise ValueError(f"Unsupported payment method: {payment_method}")
        ts = now_str()
        with self.db.transaction() as conn:
            pu = conn.execute(
                "SELECT * FROM purchases WHERE id = ?", (int(purchase_id),)
            ).fetchone()
            if pu is None:
                raise ValueError("Purchase not found.")
            remaining = round(float(pu["total_amount"]) - float(pu["paid_amount"]), 2)
            if pay_val > remaining + 0.01:
                raise ValueError(f"Payment exceeds remaining due ({remaining:.2f}).")
            new_paid = min(float(pu["total_amount"]), round(float(pu["paid_amount"]) + pay_val, 2))
            new_status = "Paid" if new_paid >= float(pu["total_amount"]) - 0.01 else "Partial"
            conn.execute(
                """
                UPDATE purchases
                SET paid_amount = ?, payment_method = ?, payment_status = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_paid, payment_method, new_status, ts, int(purchase_id)),
            )
            log_audit_conn(
                conn,
                "PURCHASE_PAYMENT",
                "purchases",
                purchase_id,
                f"{pu['purchase_number']}: +{pay_val} via {payment_method} -> {new_status}",
            )

    def list_purchases(
        self,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        supplier_id: Optional[int] = None,
        payment_status: Optional[str] = None,
    ) -> List[sqlite3.Row]:
        clauses = []
        params: list = []
        if date_from:
            clauses.append("pu.purchase_date >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("pu.purchase_date <= ?")
            params.append(date_to)
        if supplier_id is not None:
            clauses.append("pu.supplier_id = ?")
            params.append(int(supplier_id))
        if payment_status:
            clauses.append("pu.payment_status = ?")
            params.append(payment_status)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        return self.db.fetch_all(
            f"""
            SELECT pu.*, COALESCE(s.name, 'Walk-in / General') AS supplier_name,
                   (SELECT COUNT(*) FROM purchase_items pi WHERE pi.purchase_id = pu.id) AS item_count
            FROM purchases pu
            LEFT JOIN suppliers s ON s.id = pu.supplier_id
            {where}
            ORDER BY pu.purchase_date DESC, pu.id DESC
            """,
            params,
        )

    def get_purchase_details(self, purchase_id: int) -> Optional[Dict]:
        pu = self.db.fetch_one(
            """
            SELECT pu.*, COALESCE(s.name, 'Walk-in / General') AS supplier_name
            FROM purchases pu
            LEFT JOIN suppliers s ON s.id = pu.supplier_id
            WHERE pu.id = ?
            """,
            (int(purchase_id),),
        )
        if pu is None:
            return None
        items = self.db.fetch_all(
            """
            SELECT pi.*, i.name AS ingredient_name
            FROM purchase_items pi
            JOIN ingredients i ON i.id = pi.ingredient_id
            WHERE pi.purchase_id = ?
            ORDER BY pi.id ASC
            """,
            (int(purchase_id),),
        )
        return {**dict(pu), "items": [dict(r) for r in items]}
