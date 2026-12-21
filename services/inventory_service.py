"""Ingredient inventory, wastage, low-stock alerts, and movement ledger service."""

from __future__ import annotations

import sqlite3
from typing import List, Optional, Tuple

from config.app_config import now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.units import convert_unit, normalize_unit
from utils.validators import parse_non_negative_float, parse_positive_float, require_text


class InventoryService:
    """Manages raw ingredients and auditable stock movement ledger entries."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def list_ingredients(
        self, search: str = "", low_stock_only: bool = False, active_only: bool = False
    ) -> List[sqlite3.Row]:
        clauses = []
        params: list = []
        if search and search.strip():
            clauses.append("name LIKE ?")
            params.append(f"%{search.strip()}%")
        if active_only:
            clauses.append("is_active = 1")
        if low_stock_only:
            clauses.append("is_active = 1 AND current_stock <= min_stock_level")
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        return self.db.fetch_all(
            f"SELECT * FROM ingredients {where} ORDER BY name ASC", params
        )

    def get_ingredient(self, ingredient_id: int) -> Optional[sqlite3.Row]:
        return self.db.fetch_one(
            "SELECT * FROM ingredients WHERE id = ?", (int(ingredient_id),)
        )

    def list_low_stock(self) -> List[sqlite3.Row]:
        return self.list_ingredients(low_stock_only=True, active_only=True)

    def create_ingredient(
        self,
        name: str,
        unit: str,
        opening_stock: object = 0,
        min_stock_level: object = 0,
        cost_per_unit: object = 0,
        notes: str = "",
    ) -> int:
        iname = require_text(name, "Ingredient name", max_len=100)
        canon_unit = normalize_unit(unit)
        opening = parse_non_negative_float(opening_stock, "Opening stock")
        min_lvl = parse_non_negative_float(min_stock_level, "Minimum stock level")
        cost = parse_non_negative_float(cost_per_unit, "Cost per unit")
        ts = now_str()
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO ingredients
                    (name, unit, current_stock, min_stock_level, cost_per_unit, notes, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (iname, canon_unit, opening, min_lvl, cost, (notes or "").strip(), ts, ts),
                )
                ing_id = int(cur.lastrowid)
                if opening > 0:
                    conn.execute(
                        """
                        INSERT INTO stock_movements
                        (ingredient_id, movement_type, quantity_change, unit, unit_cost, total_cost,
                         balance_after, reference_type, reference_id, reason, created_at)
                        VALUES (?, 'OPENING', ?, ?, ?, ?, ?, 'OPENING', ?, 'Opening stock', ?)
                        """,
                        (ing_id, opening, canon_unit, cost, round(opening * cost, 2), opening, ing_id, ts),
                    )
                log_audit_conn(conn, "INGREDIENT_CREATED", "ingredients", ing_id, f"{iname} ({opening} {canon_unit})")
                return ing_id
        except sqlite3.IntegrityError:
            raise ValueError(f"Ingredient '{iname}' already exists.")

    def update_ingredient(
        self,
        ingredient_id: int,
        name: str,
        unit: str,
        min_stock_level: object = 0,
        cost_per_unit: object = 0,
        notes: str = "",
        is_active: bool = True,
    ) -> None:
        iname = require_text(name, "Ingredient name", max_len=100)
        canon_unit = normalize_unit(unit)
        min_lvl = parse_non_negative_float(min_stock_level, "Minimum stock level")
        cost = parse_non_negative_float(cost_per_unit, "Cost per unit")
        existing = self.get_ingredient(ingredient_id)
        if existing is None:
            raise ValueError("Ingredient not found.")
        # Prevent silent corruption if switching to incompatible unit while stock != 0
        if existing["unit"] != canon_unit:
            converted_stock = convert_unit(existing["current_stock"], existing["unit"], canon_unit)
            # Adjust cost per unit proportionally
            factor = convert_unit(1.0, canon_unit, existing["unit"])
            if float(existing["cost_per_unit"]) > 0 and cost == float(existing["cost_per_unit"]):
                cost = round(float(existing["cost_per_unit"]) * factor, 4)
        else:
            converted_stock = float(existing["current_stock"])

        ts = now_str()
        try:
            with self.db.transaction() as conn:
                conn.execute(
                    """
                    UPDATE ingredients
                    SET name = ?, unit = ?, current_stock = ?, min_stock_level = ?, cost_per_unit = ?,
                        notes = ?, is_active = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        iname,
                        canon_unit,
                        round(converted_stock, 4),
                        min_lvl,
                        cost,
                        (notes or "").strip(),
                        1 if is_active else 0,
                        ts,
                        int(ingredient_id),
                    ),
                )
                log_audit_conn(conn, "INGREDIENT_UPDATED", "ingredients", ingredient_id, f"{iname} ({canon_unit})")
        except sqlite3.IntegrityError:
            raise ValueError(f"Another ingredient named '{iname}' already exists.")

    def record_wastage(
        self, ingredient_id: int, quantity: object, unit: str, reason: str = ""
    ) -> float:
        qty = parse_positive_float(quantity, "Wastage quantity")
        reason_text = require_text(reason or "Kitchen wastage", "Reason", max_len=200)
        return self._apply_manual_movement(
            ingredient_id=ingredient_id,
            movement_type="WASTAGE",
            quantity=qty,
            unit=unit,
            sign=-1.0,
            reason=reason_text,
        )

    def adjust_stock(
        self,
        ingredient_id: int,
        quantity: object,
        unit: str,
        direction: str,  # 'in' or 'out'
        reason: str = "",
    ) -> float:
        qty = parse_positive_float(quantity, "Adjustment quantity")
        reason_text = require_text(reason, "Adjustment reason", max_len=200)
        is_in = direction.strip().lower() == "in"
        return self._apply_manual_movement(
            ingredient_id=ingredient_id,
            movement_type="ADJUSTMENT_IN" if is_in else "ADJUSTMENT_OUT",
            quantity=qty,
            unit=unit,
            sign=1.0 if is_in else -1.0,
            reason=reason_text,
        )

    def _apply_manual_movement(
        self,
        ingredient_id: int,
        movement_type: str,
        quantity: float,
        unit: str,
        sign: float,
        reason: str,
    ) -> float:
        ts = now_str()
        with self.db.transaction() as conn:
            ing = conn.execute(
                "SELECT * FROM ingredients WHERE id = ?", (int(ingredient_id),)
            ).fetchone()
            if ing is None:
                raise ValueError("Ingredient not found.")
            qty_in_base = convert_unit(quantity, unit, ing["unit"])
            delta = round(sign * qty_in_base, 4)
            new_balance = round(float(ing["current_stock"]) + delta, 4)
            unit_cost = float(ing["cost_per_unit"])
            total_cost = round(abs(delta) * unit_cost, 2)

            conn.execute(
                "UPDATE ingredients SET current_stock = ?, updated_at = ? WHERE id = ?",
                (new_balance, ts, int(ingredient_id)),
            )
            conn.execute(
                """
                INSERT INTO stock_movements
                (ingredient_id, movement_type, quantity_change, unit, unit_cost, total_cost,
                 balance_after, reference_type, reference_id, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'MANUAL', NULL, ?, ?)
                """,
                (
                    int(ingredient_id),
                    movement_type,
                    delta,
                    ing["unit"],
                    unit_cost,
                    total_cost,
                    new_balance,
                    reason,
                    ts,
                ),
            )
            log_audit_conn(
                conn,
                movement_type,
                "ingredients",
                ingredient_id,
                f"{ing['name']}: {delta:+} {ing['unit']} ({reason})",
            )
            return new_balance

    def list_movements(
        self,
        ingredient_id: Optional[int] = None,
        movement_type: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        limit: int = 300,
    ) -> List[sqlite3.Row]:
        clauses = []
        params: list = []
        if ingredient_id is not None:
            clauses.append("sm.ingredient_id = ?")
            params.append(int(ingredient_id))
        if movement_type:
            clauses.append("sm.movement_type = ?")
            params.append(movement_type)
        if date_from:
            clauses.append("substr(sm.created_at, 1, 10) >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("substr(sm.created_at, 1, 10) <= ?")
            params.append(date_to)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        params.append(int(limit))
        return self.db.fetch_all(
            f"""
            SELECT sm.*, i.name AS ingredient_name
            FROM stock_movements sm
            JOIN ingredients i ON i.id = sm.ingredient_id
            {where}
            ORDER BY sm.id DESC
            LIMIT ?
            """,
            params,
        )

    # ------------------------------------------------------------------
    # Transactional order deduction & reversal helpers (no double moves)
    # ------------------------------------------------------------------

    def deduct_for_order_conn(
        self, conn: sqlite3.Connection, order_id: int, bill_number: str
    ) -> Tuple[float, bool]:
        """Deduct ingredient stock based on recipes for an order inside a transaction.

        Returns (total_cogs_amount, cogs_is_estimated).
        Strictly idempotent: if `orders.stock_deducted == 1`, does nothing.
        """
        order = conn.execute(
            "SELECT stock_deducted, cogs_amount, cogs_is_estimated FROM orders WHERE id = ?",
            (int(order_id),),
        ).fetchone()
        if order is None:
            raise ValueError("Order not found.")
        if order["stock_deducted"] == 1:
            return float(order["cogs_amount"]), bool(order["cogs_is_estimated"])

        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (int(order_id),)
        ).fetchall()

        total_cogs = 0.0
        any_estimated = False
        ts = now_str()

        for item in items:
            product_id = item["product_id"]
            order_qty = float(item["quantity"])
            if not product_id:
                any_estimated = True
                continue

            recipe = conn.execute(
                "SELECT id, yield_qty FROM recipes WHERE product_id = ?",
                (int(product_id),),
            ).fetchone()
            if recipe is None:
                any_estimated = True
                continue

            r_items = conn.execute(
                """
                SELECT ri.ingredient_id, ri.quantity, ri.unit,
                       i.name AS ing_name, i.unit AS ing_unit,
                       i.current_stock, i.cost_per_unit
                FROM recipe_items ri
                JOIN ingredients i ON i.id = ri.ingredient_id
                WHERE ri.recipe_id = ?
                """,
                (recipe["id"],),
            ).fetchall()
            if not r_items:
                any_estimated = True
                continue

            yield_qty = float(recipe["yield_qty"] or 1.0)
            line_cogs = 0.0
            line_cost_complete = True

            for ri in r_items:
                per_unit_qty = float(ri["quantity"]) / yield_qty
                needed_recipe_unit = per_unit_qty * order_qty
                needed_ing_unit = convert_unit(
                    needed_recipe_unit, ri["unit"], ri["ing_unit"]
                )
                delta = -round(needed_ing_unit, 4)
                unit_cost = float(ri["cost_per_unit"] or 0.0)
                if unit_cost <= 0:
                    line_cost_complete = False
                    any_estimated = True
                movement_cost = round(abs(delta) * unit_cost, 2)
                line_cogs += movement_cost

                cur_ing = conn.execute(
                    "SELECT current_stock FROM ingredients WHERE id = ?",
                    (ri["ingredient_id"],),
                ).fetchone()
                new_balance = round(float(cur_ing["current_stock"]) + delta, 4)
                conn.execute(
                    "UPDATE ingredients SET current_stock = ?, updated_at = ? WHERE id = ?",
                    (new_balance, ts, ri["ingredient_id"]),
                )
                conn.execute(
                    """
                    INSERT INTO stock_movements
                    (ingredient_id, movement_type, quantity_change, unit, unit_cost, total_cost,
                     balance_after, reference_type, reference_id, reason, created_at)
                    VALUES (?, 'SALE_DEDUCTION', ?, ?, ?, ?, ?, 'ORDER', ?, ?, ?)
                    """,
                    (
                        ri["ingredient_id"],
                        delta,
                        ri["ing_unit"],
                        unit_cost,
                        movement_cost,
                        new_balance,
                        int(order_id),
                        f"Sale deduction for {bill_number} ({item['product_name']} x{order_qty:g})",
                        ts,
                    ),
                )

            unit_cost_snapshot = round(line_cogs / order_qty, 4) if order_qty > 0 else 0.0
            conn.execute(
                """
                UPDATE order_items
                SET unit_cost_snapshot = ?, cost_is_complete = ?
                WHERE id = ?
                """,
                (unit_cost_snapshot, 1 if line_cost_complete else 0, item["id"]),
            )
            total_cogs += line_cogs

        total_cogs = round(total_cogs, 2)
        conn.execute(
            """
            UPDATE orders
            SET stock_deducted = 1, cogs_amount = ?, cogs_is_estimated = ?, updated_at = ?
            WHERE id = ?
            """,
            (total_cogs, 1 if any_estimated else 0, ts, int(order_id)),
        )
        return total_cogs, any_estimated

    def reverse_for_order_conn(
        self, conn: sqlite3.Connection, order_id: int, bill_number: str, reason: str
    ) -> None:
        """Reverse previously deducted ingredient stock for a cancelled/refunded order.

        Strictly idempotent: only runs if `stock_deducted == 1` and `stock_reversed == 0`.
        """
        order = conn.execute(
            "SELECT stock_deducted, stock_reversed FROM orders WHERE id = ?",
            (int(order_id),),
        ).fetchone()
        if order is None:
            return
        if order["stock_deducted"] != 1 or order["stock_reversed"] == 1:
            return

        deductions = conn.execute(
            """
            SELECT * FROM stock_movements
            WHERE reference_type = 'ORDER' AND reference_id = ? AND movement_type = 'SALE_DEDUCTION'
            """,
            (int(order_id),),
        ).fetchall()
        ts = now_str()
        for mov in deductions:
            restore_qty = round(abs(float(mov["quantity_change"])), 4)
            cur_ing = conn.execute(
                "SELECT current_stock FROM ingredients WHERE id = ?",
                (mov["ingredient_id"],),
            ).fetchone()
            new_balance = round(float(cur_ing["current_stock"]) + restore_qty, 4)
            conn.execute(
                "UPDATE ingredients SET current_stock = ?, updated_at = ? WHERE id = ?",
                (new_balance, ts, mov["ingredient_id"]),
            )
            conn.execute(
                """
                INSERT INTO stock_movements
                (ingredient_id, movement_type, quantity_change, unit, unit_cost, total_cost,
                 balance_after, reference_type, reference_id, reason, created_at)
                VALUES (?, 'SALE_REVERSAL', ?, ?, ?, ?, ?, 'ORDER', ?, ?, ?)
                """,
                (
                    mov["ingredient_id"],
                    restore_qty,
                    mov["unit"],
                    float(mov["unit_cost"]),
                    float(mov["total_cost"]),
                    new_balance,
                    int(order_id),
                    f"Reversal for {bill_number}: {reason}",
                    ts,
                ),
            )
        conn.execute(
            "UPDATE orders SET stock_reversed = 1, updated_at = ? WHERE id = ?",
            (ts, int(order_id)),
        )
