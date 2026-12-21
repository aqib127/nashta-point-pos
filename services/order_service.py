"""Core POS billing, order lifecycle, cancellation, refund, and kitchen service."""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional

from config.app_config import (
    ACTIVE_ORDER_STATUSES,
    ORDER_STATUSES,
    ORDER_TYPES,
    PAYMENT_METHODS,
    now_str,
)
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from services.inventory_service import InventoryService
from services.payment_service import compute_payment_allocations
from services.settings_service import SettingsService
from services.table_service import TableService
from utils.validators import (
    parse_non_negative_float,
    parse_positive_float,
    require_text,
    validate_optional_phone,
)


class OrderService:
    """Handles atomic order creation, billing math, status transitions, and reversals."""

    def __init__(
        self,
        db: DatabaseManager,
        settings: SettingsService,
        inventory: InventoryService,
        tables: TableService,
    ) -> None:
        self.db = db
        self.settings = settings
        self.inventory = inventory
        self.tables = tables

    def calculate_totals(
        self,
        items: List[Dict],
        discount_amount: object = 0,
        additional_charges: object = 0,
    ) -> Dict[str, float]:
        """Calculate and validate subtotal, discount, tax, charges, and final total."""
        subtotal = 0.0
        for item in items:
            qty = parse_positive_float(item.get("quantity", 0), "Item quantity")
            price = parse_non_negative_float(item.get("unit_price", 0), "Unit price")
            subtotal += qty * price
        subtotal = round(subtotal, 2)

        discount = parse_non_negative_float(discount_amount or 0, "Discount")
        if discount > subtotal:
            raise ValueError("Discount cannot exceed the subtotal.")

        charges = parse_non_negative_float(additional_charges or 0, "Additional charges")

        tax_enabled = self.settings.get_bool("tax_enabled", False)
        tax_pct = self.settings.get_float("tax_percent", 0.0) if tax_enabled else 0.0
        taxable_base = max(0.0, subtotal - discount)
        tax_amount = round(taxable_base * (tax_pct / 100.0), 2) if tax_enabled and tax_pct > 0 else 0.0

        final_total = round(subtotal - discount + tax_amount + charges, 2)
        return {
            "subtotal": subtotal,
            "discount_amount": discount,
            "tax_amount": tax_amount,
            "tax_percent": tax_pct,
            "additional_charges": charges,
            "total_amount": final_total,
        }

    def _next_bill_number_conn(self, conn: sqlite3.Connection) -> str:
        prefix = (self.settings.get("bill_prefix", "NP").strip() or "NP").upper()
        seq = int(conn.execute("SELECT COALESCE(MAX(id), 0) + 1 FROM orders").fetchone()[0])
        while True:
            bill_no = f"{prefix}-{seq:06d}"
            exists = conn.execute(
                "SELECT 1 FROM orders WHERE bill_number = ?", (bill_no,)
            ).fetchone()
            if not exists:
                return bill_no
            seq += 1

    def create_order(
        self,
        items: List[Dict],
        order_type: str = "Takeaway",
        table_id: Optional[int] = None,
        customer_name: str = "",
        customer_phone: str = "",
        order_notes: str = "",
        discount_amount: object = 0,
        additional_charges: object = 0,
        payments: Optional[List[Dict]] = None,
        initial_status: str = "Pending",
    ) -> Dict:
        """Save an order, its line items, payments, table lock, and stock deduction atomically."""
        if not items:
            raise ValueError("Cannot save an empty order. Add at least one product.")
        if order_type not in ORDER_TYPES:
            raise ValueError(f"Invalid order type '{order_type}'.")
        if initial_status not in ORDER_STATUSES or initial_status == "Cancelled":
            raise ValueError(f"Invalid initial status '{initial_status}'.")

        cname = (customer_name or "").strip()
        cphone = validate_optional_phone(customer_phone)
        onotes = (order_notes or "").strip()

        if order_type == "Dine-in" and not table_id:
            raise ValueError("Please select an available table for a Dine-in order.")
        if order_type == "Takeaway":
            table_id = None

        # Normalize line items & verify prices/quantities
        normalized_items = []
        for item in items:
            qty = parse_positive_float(item.get("quantity", 0), "Quantity")
            price = parse_non_negative_float(item.get("unit_price", 0), "Unit price")
            pname = require_text(str(item.get("product_name", "")), "Product name", max_len=120)
            pid = item.get("product_id")
            normalized_items.append(
                {
                    "product_id": int(pid) if pid is not None else None,
                    "product_name": pname,
                    "quantity": qty,
                    "unit_price": price,
                    "line_total": round(qty * price, 2),
                    "notes": str(item.get("notes", "")).strip(),
                }
            )

        totals = self.calculate_totals(
            normalized_items,
            discount_amount=discount_amount,
            additional_charges=additional_charges,
        )
        allow_partial = self.settings.get_bool("allow_partial_payments", True)
        allocated_payments, total_applied, total_change, pay_status = (
            compute_payment_allocations(
                totals["total_amount"],
                payments or [],
                allow_partial=allow_partial,
            )
        )

        stock_event = self.settings.get("stock_deduction_event", "on_complete")
        ts = now_str()
        completed_at = ts if initial_status == "Completed" else None

        with self.db.transaction() as conn:
            # Verify table exists, is active, and has NO other active dine-in order
            if table_id is not None:
                tbl = conn.execute(
                    "SELECT * FROM restaurant_tables WHERE id = ?", (int(table_id),)
                ).fetchone()
                if tbl is None or not tbl["is_active"]:
                    raise ValueError("Selected table does not exist or is inactive.")
                placeholders = ",".join("?" for _ in ACTIVE_ORDER_STATUSES)
                conflict = conn.execute(
                    f"""
                    SELECT bill_number FROM orders
                    WHERE table_id = ? AND status IN ({placeholders})
                    LIMIT 1
                    """,
                    (int(table_id), *ACTIVE_ORDER_STATUSES),
                ).fetchone()
                if conflict is not None:
                    raise ValueError(
                        f"Table {tbl['table_number']} is already occupied by order {conflict['bill_number']}."
                    )

            bill_number = self._next_bill_number_conn(conn)
            cur = conn.execute(
                """
                INSERT INTO orders
                (bill_number, order_type, table_id, customer_name, customer_phone, order_notes,
                 status, subtotal, discount_amount, tax_amount, additional_charges, total_amount,
                 paid_amount, refunded_amount, change_amount, payment_status,
                 cogs_amount, cogs_is_estimated, stock_deducted, stock_reversed,
                 completed_at, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, 0, 1, 0, 0, ?, ?, ?)
                """,
                (
                    bill_number,
                    order_type,
                    int(table_id) if table_id else None,
                    cname,
                    cphone,
                    onotes,
                    initial_status,
                    totals["subtotal"],
                    totals["discount_amount"],
                    totals["tax_amount"],
                    totals["additional_charges"],
                    totals["total_amount"],
                    total_applied,
                    total_change,
                    pay_status,
                    completed_at,
                    ts,
                    ts,
                ),
            )
            order_id = int(cur.lastrowid)

            for line in normalized_items:
                conn.execute(
                    """
                    INSERT INTO order_items
                    (order_id, product_id, product_name, quantity, unit_price, line_total, notes)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        line["product_id"],
                        line["product_name"],
                        line["quantity"],
                        line["unit_price"],
                        line["line_total"],
                        line["notes"],
                    ),
                )

            for p in allocated_payments:
                conn.execute(
                    """
                    INSERT INTO payments
                    (order_id, payment_method, amount_received, amount_applied, change_given,
                     reference_no, entry_type, notes, paid_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'PAYMENT', ?, ?)
                    """,
                    (
                        order_id,
                        p["method"],
                        p["amount_received"],
                        p["amount_applied"],
                        p["change_given"],
                        p["reference_no"],
                        p["notes"],
                        ts,
                    ),
                )

            # Consistent stock deduction event (never double-deducts)
            if stock_event == "on_create" or initial_status == "Completed":
                self.inventory.deduct_for_order_conn(conn, order_id, bill_number)

            # Sync dine-in table Occupied / Available status
            self.tables.sync_table_status_conn(conn, table_id)

            log_audit_conn(
                conn,
                "ORDER_CREATED",
                "orders",
                order_id,
                f"{bill_number} ({order_type}), total={totals['total_amount']}, paid={total_applied}, status={initial_status}",
            )

        return self.get_order_details(order_id) or {"id": order_id, "bill_number": bill_number}

    def update_order_status(self, order_id: int, new_status: str, kitchen_mode: bool = False) -> None:
        """Update order preparation/lifecycle status.

        When `kitchen_mode=True`, this strictly updates only preparation status
        and never alters payment records or financial totals.
        """
        if new_status not in ORDER_STATUSES:
            raise ValueError(f"Invalid status '{new_status}'.")
        if new_status == "Cancelled":
            raise ValueError("Use cancel_order() with a cancellation reason to cancel an order.")

        ts = now_str()
        with self.db.transaction() as conn:
            order = conn.execute(
                "SELECT * FROM orders WHERE id = ?", (int(order_id),)
            ).fetchone()
            if order is None:
                raise ValueError("Order not found.")
            if order["status"] == "Cancelled":
                raise ValueError("Cancelled orders cannot be reopened.")

            completed_at = order["completed_at"]
            if new_status == "Completed" and not completed_at:
                completed_at = ts

            conn.execute(
                "UPDATE orders SET status = ?, completed_at = ?, updated_at = ? WHERE id = ?",
                (new_status, completed_at, ts, int(order_id)),
            )

            # Deduct ingredient stock on completion if not already deducted
            if new_status == "Completed":
                self.inventory.deduct_for_order_conn(conn, order_id, order["bill_number"])

            # Release dine-in table when Completed
            self.tables.sync_table_status_conn(conn, order["table_id"])

            log_audit_conn(
                conn,
                "KITCHEN_STATUS_UPDATED" if kitchen_mode else "ORDER_STATUS_UPDATED",
                "orders",
                order_id,
                f"{order['bill_number']}: {order['status']} -> {new_status}",
            )

    def cancel_order(self, order_id: int, reason: str) -> None:
        """Cancel an order while preserving its record, reversing stock, and releasing table."""
        reason_text = require_text(reason, "Cancellation reason", max_len=250)
        ts = now_str()
        with self.db.transaction() as conn:
            order = conn.execute(
                "SELECT * FROM orders WHERE id = ?", (int(order_id),)
            ).fetchone()
            if order is None:
                raise ValueError("Order not found.")
            if order["status"] == "Cancelled":
                raise ValueError("Order is already cancelled.")

            # If money was already collected, recommend refunding too
            conn.execute(
                """
                UPDATE orders
                SET status = 'Cancelled', cancel_reason = ?, cancelled_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (reason_text, ts, ts, int(order_id)),
            )
            # Reverse deducted ingredient stock safely (no double reversal)
            self.inventory.reverse_for_order_conn(conn, order_id, order["bill_number"], reason_text)
            # Release dine-in table
            self.tables.sync_table_status_conn(conn, order["table_id"])

            log_audit_conn(
                conn,
                "ORDER_CANCELLED",
                "orders",
                order_id,
                f"{order['bill_number']}: {reason_text}",
            )

    def refund_order(
        self,
        order_id: int,
        refund_amount: object,
        payment_method: str,
        reason: str,
        reverse_stock: bool = True,
    ) -> None:
        """Record an authorized refund without deleting the historical sale."""
        amount = parse_positive_float(refund_amount, "Refund amount")
        reason_text = require_text(reason, "Refund reason", max_len=250)
        if payment_method not in PAYMENT_METHODS:
            raise ValueError(f"Unsupported payment method '{payment_method}'.")
        ts = now_str()
        with self.db.transaction() as conn:
            order = conn.execute(
                "SELECT * FROM orders WHERE id = ?", (int(order_id),)
            ).fetchone()
            if order is None:
                raise ValueError("Order not found.")
            refundable = round(float(order["paid_amount"]) - float(order["refunded_amount"]), 2)
            if amount > refundable + 0.01:
                raise ValueError(f"Refund cannot exceed net paid amount ({refundable:.2f}).")

            new_refunded = round(float(order["refunded_amount"]) + amount, 2)
            new_pay_status = (
                "Refunded" if new_refunded >= float(order["paid_amount"]) - 0.01 else order["payment_status"]
            )
            conn.execute(
                """
                INSERT INTO payments
                (order_id, payment_method, amount_received, amount_applied, change_given,
                 reference_no, entry_type, notes, paid_at)
                VALUES (?, ?, ?, ?, 0, '', 'REFUND', ?, ?)
                """,
                (int(order_id), payment_method, amount, -amount, reason_text, ts),
            )
            conn.execute(
                """
                UPDATE orders
                SET refunded_amount = ?, payment_status = ?, refund_reason = ?, refunded_at = ?, updated_at = ?
                WHERE id = ?
                """,
                (new_refunded, new_pay_status, reason_text, ts, ts, int(order_id)),
            )
            if reverse_stock and new_pay_status == "Refunded":
                self.inventory.reverse_for_order_conn(conn, order_id, order["bill_number"], reason_text)

            log_audit_conn(
                conn,
                "ORDER_REFUNDED",
                "orders",
                order_id,
                f"{order['bill_number']}: refund={amount} via {payment_method} ({reason_text})",
            )

    def list_orders(
        self,
        status: Optional[str] = None,
        order_type: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        search: str = "",
        limit: int = 300,
    ) -> List[sqlite3.Row]:
        clauses = []
        params: list = []
        if status:
            clauses.append("o.status = ?")
            params.append(status)
        if order_type:
            clauses.append("o.order_type = ?")
            params.append(order_type)
        if date_from:
            clauses.append("substr(o.created_at, 1, 10) >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("substr(o.created_at, 1, 10) <= ?")
            params.append(date_to)
        if search and search.strip():
            like = f"%{search.strip()}%"
            clauses.append(
                "(o.bill_number LIKE ? OR o.customer_name LIKE ? OR o.customer_phone LIKE ? OR COALESCE(t.table_number,'') LIKE ?)"
            )
            params.extend([like, like, like, like])
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        params.append(int(limit))
        return self.db.fetch_all(
            f"""
            SELECT o.*, t.table_number, t.display_name AS table_name,
                   (SELECT COUNT(*) FROM order_items oi WHERE oi.order_id = o.id) AS item_count
            FROM orders o
            LEFT JOIN restaurant_tables t ON t.id = o.table_id
            {where}
            ORDER BY o.id DESC
            LIMIT ?
            """,
            params,
        )

    def list_kitchen_orders(self, include_completed: bool = False) -> List[Dict]:
        if include_completed:
            statuses = ("Pending", "Preparing", "Ready", "Served", "Completed")
        else:
            statuses = ("Pending", "Preparing", "Ready")
        placeholders = ",".join("?" for _ in statuses)
        orders = self.db.fetch_all(
            f"""
            SELECT o.id, o.bill_number, o.order_type, o.status, o.order_notes,
                   o.customer_name, o.created_at, o.updated_at,
                   t.table_number, t.display_name AS table_name
            FROM orders o
            LEFT JOIN restaurant_tables t ON t.id = o.table_id
            WHERE o.status IN ({placeholders})
            ORDER BY CASE o.status
                        WHEN 'Pending' THEN 1
                        WHEN 'Preparing' THEN 2
                        WHEN 'Ready' THEN 3
                        WHEN 'Served' THEN 4
                        ELSE 5
                     END,
                     o.id ASC
            """,
            statuses,
        )
        result = []
        for o in orders:
            items = self.db.fetch_all(
                "SELECT product_name, quantity, notes FROM order_items WHERE order_id = ? ORDER BY id ASC",
                (o["id"],),
            )
            result.append({**dict(o), "items": [dict(i) for i in items]})
        return result

    def get_order_details(self, order_id: int) -> Optional[Dict]:
        order = self.db.fetch_one(
            """
            SELECT o.*, t.table_number, t.display_name AS table_name
            FROM orders o
            LEFT JOIN restaurant_tables t ON t.id = o.table_id
            WHERE o.id = ?
            """,
            (int(order_id),),
        )
        if order is None:
            return None
        items = self.db.fetch_all(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC",
            (int(order_id),),
        )
        payments = self.db.fetch_all(
            "SELECT * FROM payments WHERE order_id = ? ORDER BY id ASC",
            (int(order_id),),
        )
        return {
            **dict(order),
            "items": [dict(i) for i in items],
            "payments": [dict(p) for p in payments],
        }
