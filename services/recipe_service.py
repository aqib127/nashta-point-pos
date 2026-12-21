"""Recipe management service linking menu products to raw ingredients."""

from __future__ import annotations

import sqlite3
from typing import Dict, List, Optional

from config.app_config import now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.units import convert_unit, normalize_unit
from utils.validators import parse_positive_float


class RecipeService:
    """Manages configurable product recipes and unit cost estimation."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_recipe_for_product(self, product_id: int) -> Optional[Dict]:
        recipe = self.db.fetch_one(
            """
            SELECT r.*, p.name AS product_name, p.price AS product_price
            FROM recipes r
            JOIN products p ON p.id = r.product_id
            WHERE r.product_id = ?
            """,
            (int(product_id),),
        )
        if recipe is None:
            return None
        items = self.db.fetch_all(
            """
            SELECT ri.*, i.name AS ingredient_name, i.unit AS ingredient_unit,
                   i.current_stock, i.cost_per_unit
            FROM recipe_items ri
            JOIN ingredients i ON i.id = ri.ingredient_id
            WHERE ri.recipe_id = ?
            ORDER BY i.name ASC
            """,
            (recipe["id"],),
        )
        yield_qty = float(recipe["yield_qty"] or 1.0)
        total_cost = 0.0
        cost_complete = len(items) > 0
        enriched = []
        for item in items:
            ing_unit = item["ingredient_unit"]
            try:
                base_qty = convert_unit(item["quantity"], item["unit"], ing_unit)
            except ValueError:
                base_qty = 0.0
                cost_complete = False
            unit_cost = float(item["cost_per_unit"] or 0.0)
            if unit_cost <= 0:
                cost_complete = False
            line_cost = round(base_qty * unit_cost, 2)
            total_cost += line_cost
            enriched.append(
                {
                    **dict(item),
                    "base_qty": round(base_qty, 4),
                    "line_cost": line_cost,
                }
            )
        unit_cost_per_serving = round(total_cost / yield_qty, 2) if yield_qty > 0 else 0.0
        return {
            **dict(recipe),
            "items": enriched,
            "total_cost": round(total_cost, 2),
            "cost_per_serving": unit_cost_per_serving,
            "cost_complete": cost_complete,
        }

    def save_recipe(
        self,
        product_id: int,
        items: List[Dict],
        yield_qty: object = 1,
        notes: str = "",
    ) -> int:
        """Create or replace a product's recipe atomically.

        Each item dict must contain: `ingredient_id`, `quantity`, `unit`.
        """
        y_qty = parse_positive_float(yield_qty, "Recipe yield quantity")
        ts = now_str()
        with self.db.transaction() as conn:
            product = conn.execute(
                "SELECT id, name FROM products WHERE id = ?", (int(product_id),)
            ).fetchone()
            if product is None:
                raise ValueError("Selected product does not exist.")

            existing = conn.execute(
                "SELECT id FROM recipes WHERE product_id = ?", (int(product_id),)
            ).fetchone()
            if existing is None:
                cur = conn.execute(
                    """
                    INSERT INTO recipes (product_id, yield_qty, notes, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (int(product_id), y_qty, (notes or "").strip(), ts, ts),
                )
                recipe_id = int(cur.lastrowid)
            else:
                recipe_id = int(existing["id"])
                conn.execute(
                    "UPDATE recipes SET yield_qty = ?, notes = ?, updated_at = ? WHERE id = ?",
                    (y_qty, (notes or "").strip(), ts, recipe_id),
                )
                conn.execute("DELETE FROM recipe_items WHERE recipe_id = ?", (recipe_id,))

            seen_ingredients = set()
            for item in items:
                ing_id = int(item["ingredient_id"])
                if ing_id in seen_ingredients:
                    raise ValueError("Each ingredient can only appear once in a recipe.")
                seen_ingredients.add(ing_id)
                qty = parse_positive_float(item["quantity"], "Ingredient quantity")
                r_unit = normalize_unit(item["unit"])

                ing = conn.execute(
                    "SELECT name, unit FROM ingredients WHERE id = ?", (ing_id,)
                ).fetchone()
                if ing is None:
                    raise ValueError("Selected ingredient does not exist.")
                # Validate unit compatibility immediately
                convert_unit(qty, r_unit, ing["unit"])

                conn.execute(
                    """
                    INSERT INTO recipe_items (recipe_id, ingredient_id, quantity, unit)
                    VALUES (?, ?, ?, ?)
                    """,
                    (recipe_id, ing_id, qty, r_unit),
                )

            log_audit_conn(
                conn,
                "RECIPE_SAVED",
                "recipes",
                recipe_id,
                f"Product '{product['name']}' with {len(items)} ingredient(s)",
            )
            return recipe_id

    def delete_recipe(self, product_id: int) -> None:
        with self.db.transaction() as conn:
            row = conn.execute(
                "SELECT id FROM recipes WHERE product_id = ?", (int(product_id),)
            ).fetchone()
            if row:
                conn.execute("DELETE FROM recipes WHERE id = ?", (row["id"],))
                log_audit_conn(conn, "RECIPE_DELETED", "recipes", row["id"], f"product_id={product_id}")

    def list_recipe_summaries(self) -> List[Dict]:
        products = self.db.fetch_all(
            """
            SELECT p.id, p.name, p.price, c.name AS category_name, p.is_active
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.is_active = 1
            ORDER BY c.sort_order ASC, p.name ASC
            """
        )
        summaries = []
        for p in products:
            rec = self.get_recipe_for_product(p["id"])
            summaries.append(
                {
                    "product_id": p["id"],
                    "product_name": p["name"],
                    "category_name": p["category_name"],
                    "price": float(p["price"]),
                    "has_recipe": rec is not None and len(rec["items"]) > 0,
                    "ingredient_count": len(rec["items"]) if rec else 0,
                    "cost_per_serving": rec["cost_per_serving"] if rec else 0.0,
                    "cost_complete": rec["cost_complete"] if rec else False,
                }
            )
        return summaries
