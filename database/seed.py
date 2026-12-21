"""Optional editable sample data for a brand-new Nashta Point installation.

IMPORTANT:
All sample prices, menu items, ingredients, and recipes are starter examples
only. The owner can edit, deactivate, or replace every single record from
inside the application.
"""

from __future__ import annotations

from config.app_config import now_str
from database.db import DatabaseManager

SAMPLE_CATEGORIES = [
    ("Breakfast / Nashta", "Traditional Pakistani breakfast items", 1),
    ("Tea and Beverages", "Fresh chai, lassi, juices, and water", 2),
    ("Additional Items", "Extras, sides, and add-ons", 3),
]

# (category_name, product_name, price, description)
SAMPLE_PRODUCTS = [
    ("Breakfast / Nashta", "Anda Paratha", 180, "Crispy paratha with egg (sample price)"),
    ("Breakfast / Nashta", "Aloo Paratha", 150, "Stuffed potato paratha (sample price)"),
    ("Breakfast / Nashta", "Sada Paratha", 90, "Plain crispy paratha (sample price)"),
    ("Breakfast / Nashta", "Chicken Paratha", 280, "Spiced chicken stuffed paratha (sample price)"),
    ("Breakfast / Nashta", "Keema Paratha", 320, "Minced meat stuffed paratha (sample price)"),
    ("Breakfast / Nashta", "Chana", 120, "Traditional Lahori nashta chana (sample price)"),
    ("Breakfast / Nashta", "Halwa Puri", 220, "Halwa, chana, and 2 puris (sample price)"),
    ("Breakfast / Nashta", "Nihari", 450, "Slow-cooked breakfast nihari (sample price)"),
    ("Breakfast / Nashta", "Paya", 480, "Traditional breakfast paya (sample price)"),
    ("Breakfast / Nashta", "Omelette", 100, "Desi spiced egg omelette (sample price)"),
    ("Breakfast / Nashta", "Boiled Egg", 50, "Single boiled egg (sample price)"),
    ("Breakfast / Nashta", "Fried Egg", 70, "Single fried egg (sample price)"),
    ("Tea and Beverages", "Doodh Patti", 80, "Rich milk tea (sample price)"),
    ("Tea and Beverages", "Special Chai", 100, "Cardamom special chai (sample price)"),
    ("Tea and Beverages", "Green Tea", 60, "Fresh green tea / kahwa (sample price)"),
    ("Tea and Beverages", "Lassi", 150, "Chilled sweet/salted yogurt lassi (sample price)"),
    ("Tea and Beverages", "Fresh Juice", 180, "Seasonal fresh juice (sample price)"),
    ("Tea and Beverages", "Mineral Water", 60, "Bottled drinking water (sample price)"),
    ("Additional Items", "Raita", 60, "Mint yogurt raita (sample price)"),
    ("Additional Items", "Pickle", 40, "Mixed achaar serving (sample price)"),
    ("Additional Items", "Yogurt", 80, "Fresh dahi bowl (sample price)"),
    ("Additional Items", "Extra Egg", 50, "Add one egg (sample price)"),
    ("Additional Items", "Extra Paratha", 80, "One additional paratha (sample price)"),
]

SAMPLE_TABLES = [
    ("T1", "Table 1", 4),
    ("T2", "Table 2", 4),
    ("T3", "Table 3", 4),
    ("T4", "Table 4", 6),
    ("T5", "Table 5", 6),
    ("T6", "Family 1", 8),
    ("T7", "Table 7", 2),
    ("T8", "Table 8", 2),
]

# (name, unit, opening_stock, min_stock_level, cost_per_unit)
SAMPLE_INGREDIENTS = [
    ("Eggs", "pcs", 120, 30, 30.0),
    ("Flour", "kg", 25, 5, 160.0),
    ("Cooking Oil", "litre", 15, 3, 520.0),
    ("Ghee", "kg", 5, 1, 600.0),
    ("Milk", "litre", 20, 5, 220.0),
    ("Tea", "kg", 2, 0.5, 1600.0),
    ("Sugar", "kg", 10, 2, 150.0),
    ("Potatoes", "kg", 15, 3, 100.0),
    ("Onions", "kg", 10, 2, 140.0),
    ("Tomatoes", "kg", 8, 2, 160.0),
    ("Chickpeas", "kg", 10, 2, 340.0),
    ("Chicken", "kg", 8, 2, 650.0),
    ("Meat", "kg", 6, 2, 1800.0),
    ("Spices", "kg", 3, 0.5, 1200.0),
    ("Yogurt", "kg", 8, 2, 260.0),
]

# Starter example recipes matching the master prompt
SAMPLE_RECIPES = {
    "Anda Paratha": [
        ("Eggs", 1, "pcs"),
        ("Flour", 150, "g"),
        ("Cooking Oil", 20, "ml"),
    ],
    "Aloo Paratha": [
        ("Flour", 150, "g"),
        ("Potatoes", 120, "g"),
        ("Cooking Oil", 20, "ml"),
    ],
    "Sada Paratha": [
        ("Flour", 150, "g"),
        ("Cooking Oil", 20, "ml"),
    ],
    "Omelette": [
        ("Eggs", 2, "pcs"),
        ("Onions", 25, "g"),
        ("Cooking Oil", 15, "ml"),
    ],
    "Boiled Egg": [("Eggs", 1, "pcs")],
    "Fried Egg": [("Eggs", 1, "pcs"), ("Cooking Oil", 10, "ml")],
    "Doodh Patti": [("Milk", 200, "ml"), ("Tea", 5, "g"), ("Sugar", 15, "g")],
    "Special Chai": [("Milk", 220, "ml"), ("Tea", 6, "g"), ("Sugar", 15, "g")],
    "Lassi": [("Yogurt", 200, "g"), ("Milk", 100, "ml"), ("Sugar", 25, "g")],
    "Chana": [("Chickpeas", 120, "g"), ("Onions", 30, "g"), ("Cooking Oil", 15, "ml")],
    "Raita": [("Yogurt", 100, "g")],
    "Yogurt": [("Yogurt", 150, "g")],
    "Extra Egg": [("Eggs", 1, "pcs")],
    "Extra Paratha": [("Flour", 150, "g"), ("Cooking Oil", 20, "ml")],
}


def seed_sample_data(db: DatabaseManager) -> None:
    """Populate starter sample categories, products, tables, ingredients, and recipes.

    Safe to call once during first-run setup. Uses INSERT OR IGNORE so it will
    never overwrite existing owner data.
    """
    ts = now_str()
    with db.transaction() as conn:
        # Categories
        cat_ids = {}
        for name, desc, sort_order in SAMPLE_CATEGORIES:
            conn.execute(
                """
                INSERT OR IGNORE INTO categories (name, description, sort_order, is_active, created_at, updated_at)
                VALUES (?, ?, ?, 1, ?, ?)
                """,
                (name, desc, sort_order, ts, ts),
            )
            row = conn.execute("SELECT id FROM categories WHERE name = ?", (name,)).fetchone()
            cat_ids[name] = row["id"]

        # Products (each gets a unique positive integer shortcut key)
        used_keys = {
            int(r["shortcut_key"])
            for r in conn.execute(
                "SELECT shortcut_key FROM products WHERE shortcut_key IS NOT NULL"
            ).fetchall()
        }
        next_key = 1
        prod_ids = {}
        for cat_name, name, price, desc in SAMPLE_PRODUCTS:
            existing_prod = conn.execute(
                "SELECT id, shortcut_key FROM products WHERE name = ?", (name,)
            ).fetchone()
            if existing_prod is None:
                while next_key in used_keys:
                    next_key += 1
                conn.execute(
                    """
                    INSERT OR IGNORE INTO products
                    (category_id, name, shortcut_key, description, price, image_path, is_available, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, '', 1, 1, ?, ?)
                    """,
                    (cat_ids[cat_name], name, next_key, desc, float(price), ts, ts),
                )
                used_keys.add(next_key)
                next_key += 1
                row = conn.execute("SELECT id FROM products WHERE name = ?", (name,)).fetchone()
                prod_ids[name] = row["id"]
            else:
                prod_ids[name] = existing_prod["id"]
                if existing_prod["shortcut_key"] is None:
                    while next_key in used_keys:
                        next_key += 1
                    conn.execute(
                        "UPDATE products SET shortcut_key = ? WHERE id = ?",
                        (next_key, int(existing_prod["id"])),
                    )
                    used_keys.add(next_key)
                    next_key += 1

        # Tables
        for table_no, display_name, capacity in SAMPLE_TABLES:
            conn.execute(
                """
                INSERT OR IGNORE INTO restaurant_tables
                (table_number, display_name, capacity, status, is_active, notes, created_at, updated_at)
                VALUES (?, ?, ?, 'Available', 1, '', ?, ?)
                """,
                (table_no, display_name, capacity, ts, ts),
            )

        # Ingredients + opening stock movement ledger entry
        ing_ids = {}
        for name, unit, opening_stock, min_stock, cost in SAMPLE_INGREDIENTS:
            existing = conn.execute("SELECT id FROM ingredients WHERE name = ?", (name,)).fetchone()
            if existing is None:
                cur = conn.execute(
                    """
                    INSERT INTO ingredients
                    (name, unit, current_stock, min_stock_level, cost_per_unit, notes, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, 'Sample starter item', 1, ?, ?)
                    """,
                    (name, unit, float(opening_stock), float(min_stock), float(cost), ts, ts),
                )
                ing_id = int(cur.lastrowid)
                if opening_stock > 0:
                    conn.execute(
                        """
                        INSERT INTO stock_movements
                        (ingredient_id, movement_type, quantity_change, unit, unit_cost, total_cost,
                         balance_after, reference_type, reference_id, reason, created_at)
                        VALUES (?, 'OPENING', ?, ?, ?, ?, ?, 'SEED', NULL, 'Sample opening stock', ?)
                        """,
                        (
                            ing_id,
                            float(opening_stock),
                            unit,
                            float(cost),
                            round(float(opening_stock) * float(cost), 2),
                            float(opening_stock),
                            ts,
                        ),
                    )
                ing_ids[name] = ing_id
            else:
                ing_ids[name] = existing["id"]

        # Starter recipes
        for prod_name, items in SAMPLE_RECIPES.items():
            product_id = prod_ids.get(prod_name)
            if not product_id:
                continue
            existing_recipe = conn.execute(
                "SELECT id FROM recipes WHERE product_id = ?", (product_id,)
            ).fetchone()
            if existing_recipe is None:
                cur = conn.execute(
                    """
                    INSERT INTO recipes (product_id, yield_qty, notes, created_at, updated_at)
                    VALUES (?, 1, 'Editable sample recipe', ?, ?)
                    """,
                    (product_id, ts, ts),
                )
                recipe_id = int(cur.lastrowid)
                for ing_name, qty, unit in items:
                    ing_id = ing_ids.get(ing_name)
                    if ing_id:
                        conn.execute(
                            """
                            INSERT OR IGNORE INTO recipe_items (recipe_id, ingredient_id, quantity, unit)
                            VALUES (?, ?, ?, ?)
                            """,
                            (recipe_id, ing_id, float(qty), unit),
                        )

        conn.execute(
            """
            INSERT INTO audit_logs (action, entity_type, entity_id, details, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            ("SEED_SAMPLE_DATA", "database", "", "Loaded editable sample Nashta menu, tables, and ingredients", ts),
        )
