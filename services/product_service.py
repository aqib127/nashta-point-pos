"""Category and Product (menu) management service."""

from __future__ import annotations

import shutil
import sqlite3
import uuid
from pathlib import Path
from typing import List, Optional

from config.app_config import ensure_app_dirs, now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.security import safe_filename
from utils.validators import parse_non_negative_float, require_text


class ProductService:
    """Handles menu categories, products, availability, pricing, and image storage."""

    def __init__(self, db: DatabaseManager, data_dir: Path | None = None) -> None:
        self.db = db
        self.dirs = ensure_app_dirs(data_dir)

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------

    def list_categories(self, active_only: bool = False) -> List[sqlite3.Row]:
        where = "WHERE c.is_active = 1" if active_only else ""
        return self.db.fetch_all(
            f"""
            SELECT c.*,
                   (SELECT COUNT(*) FROM products p WHERE p.category_id = c.id AND p.is_active = 1) AS product_count
            FROM categories c
            {where}
            ORDER BY c.sort_order ASC, c.name ASC
            """
        )

    def get_category(self, category_id: int) -> Optional[sqlite3.Row]:
        return self.db.fetch_one("SELECT * FROM categories WHERE id = ?", (int(category_id),))

    def create_category(
        self, name: str, description: str = "", sort_order: int = 0
    ) -> int:
        cname = require_text(name, "Category name", max_len=80)
        desc = (description or "").strip()
        ts = now_str()
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    INSERT INTO categories (name, description, sort_order, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, 1, ?, ?)
                    """,
                    (cname, desc, int(sort_order), ts, ts),
                )
                cat_id = int(cur.lastrowid)
                log_audit_conn(conn, "CATEGORY_CREATED", "categories", cat_id, cname)
                return cat_id
        except sqlite3.IntegrityError:
            raise ValueError(f"Category '{cname}' already exists.")

    def update_category(
        self,
        category_id: int,
        name: str,
        description: str = "",
        sort_order: int = 0,
        is_active: bool = True,
    ) -> None:
        cname = require_text(name, "Category name", max_len=80)
        desc = (description or "").strip()
        ts = now_str()
        try:
            with self.db.transaction() as conn:
                cur = conn.execute(
                    """
                    UPDATE categories
                    SET name = ?, description = ?, sort_order = ?, is_active = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (cname, desc, int(sort_order), 1 if is_active else 0, ts, int(category_id)),
                )
                if cur.rowcount == 0:
                    raise ValueError("Category not found.")
                log_audit_conn(conn, "CATEGORY_UPDATED", "categories", category_id, f"{cname} (active={is_active})")
        except sqlite3.IntegrityError:
            raise ValueError(f"Another category named '{cname}' already exists.")

    def set_category_active(self, category_id: int, is_active: bool) -> None:
        ts = now_str()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE categories SET is_active = ?, updated_at = ? WHERE id = ?",
                (1 if is_active else 0, ts, int(category_id)),
            )
            log_audit_conn(
                conn,
                "CATEGORY_ACTIVATED" if is_active else "CATEGORY_DEACTIVATED",
                "categories",
                category_id,
                "",
            )

    # ------------------------------------------------------------------
    # Shortcut Keys (Unique Positive Integers)
    # ------------------------------------------------------------------

    def get_next_shortcut_key(self, conn: Optional[sqlite3.Connection] = None) -> int:
        """Return the smallest unused positive integer shortcut key (>= 1)."""
        if conn is not None:
            rows = conn.execute(
                "SELECT shortcut_key FROM products WHERE shortcut_key IS NOT NULL ORDER BY shortcut_key ASC"
            ).fetchall()
        else:
            rows = self.db.fetch_all(
                "SELECT shortcut_key FROM products WHERE shortcut_key IS NOT NULL ORDER BY shortcut_key ASC"
            )
        used = {int(r["shortcut_key"]) for r in rows}
        candidate = 1
        while candidate in used:
            candidate += 1
        return candidate

    def _validate_shortcut_key(
        self,
        raw_key: object,
        conn: sqlite3.Connection,
        exclude_product_id: Optional[int] = None,
    ) -> int:
        """Validate that shortcut_key is a positive integer unique across all products."""
        if raw_key is None or str(raw_key).strip() == "":
            return self.get_next_shortcut_key(conn=conn)

        raw_str = str(raw_key).strip()
        if raw_str.startswith("#"):
            raw_str = raw_str[1:].strip()
        if not raw_str.isdigit():
            raise ValueError("Shortcut key must be a whole positive integer (e.g., 1, 2, 12).")
        key = int(raw_str)
        if key <= 0:
            raise ValueError("Shortcut key must be a positive integer greater than 0.")
        if key > 99999:
            raise ValueError("Shortcut key must be 99999 or smaller.")

        if exclude_product_id is not None:
            conflict = conn.execute(
                "SELECT id, name FROM products WHERE shortcut_key = ? AND id != ?",
                (key, int(exclude_product_id)),
            ).fetchone()
        else:
            conflict = conn.execute(
                "SELECT id, name FROM products WHERE shortcut_key = ?",
                (key,),
            ).fetchone()

        if conflict is not None:
            raise ValueError(
                f"Shortcut key #{key} is already assigned to '{conflict['name']}'. Please choose a unique integer."
            )
        return key

    def get_product_by_shortcut(
        self,
        shortcut_key: int,
        active_only: bool = True,
        available_only: bool = True,
    ) -> Optional[sqlite3.Row]:
        """Look up a product by its unique integer shortcut key."""
        clauses = ["p.shortcut_key = ?"]
        params: list = [int(shortcut_key)]
        if active_only:
            clauses.append("p.is_active = 1 AND c.is_active = 1")
        if available_only:
            clauses.append("p.is_available = 1")
        where = " AND ".join(clauses)
        return self.db.fetch_one(
            f"""
            SELECT p.*, c.name AS category_name
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE {where}
            """,
            params,
        )

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------

    def list_products(
        self,
        category_id: Optional[int] = None,
        search: str = "",
        active_only: bool = False,
        available_only: bool = False,
    ) -> List[sqlite3.Row]:
        clauses = []
        params: list = []
        if category_id is not None:
            clauses.append("p.category_id = ?")
            params.append(int(category_id))
        if search and search.strip():
            s = search.strip()
            like = f"%{s}%"
            key_str = s[1:].strip() if s.startswith("#") else s
            if key_str.isdigit():
                clauses.append(
                    "(p.name LIKE ? OR p.description LIKE ? OR c.name LIKE ? OR p.shortcut_key = ?)"
                )
                params.extend([like, like, like, int(key_str)])
            else:
                clauses.append("(p.name LIKE ? OR p.description LIKE ? OR c.name LIKE ?)")
                params.extend([like, like, like])
        if active_only:
            clauses.append("p.is_active = 1 AND c.is_active = 1")
        if available_only:
            clauses.append("p.is_available = 1")
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        return self.db.fetch_all(
            f"""
            SELECT p.*, c.name AS category_name,
                   (SELECT COUNT(*) FROM recipes r
                    JOIN recipe_items ri ON ri.recipe_id = r.id
                    WHERE r.product_id = p.id) AS recipe_item_count
            FROM products p
            JOIN categories c ON c.id = p.category_id
            {where}
            ORDER BY c.sort_order ASC, COALESCE(p.shortcut_key, 999999) ASC, p.name ASC
            """,
            params,
        )

    def get_product(self, product_id: int) -> Optional[sqlite3.Row]:
        return self.db.fetch_one(
            """
            SELECT p.*, c.name AS category_name
            FROM products p
            JOIN categories c ON c.id = p.category_id
            WHERE p.id = ?
            """,
            (int(product_id),),
        )

    def _copy_image_locally(self, source_path: str) -> str:
        """Copy an uploaded product image into persistent app-data storage."""
        src = Path(source_path).expanduser()
        if not src.exists() or not src.is_file():
            return ""
        # Already stored inside app data images dir
        try:
            src.resolve().relative_to(self.dirs["product_images"].resolve())
            return str(src.resolve())
        except ValueError:
            pass
        ext = src.suffix.lower() or ".png"
        if ext not in (".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp"):
            raise ValueError("Unsupported image format. Use PNG, JPG, GIF, WEBP, or BMP.")
        dest_name = f"{uuid.uuid4().hex[:10]}_{safe_filename(src.stem)}{ext}"
        dest = self.dirs["product_images"] / dest_name
        shutil.copy2(src, dest)
        return str(dest)

    def create_product(
        self,
        category_id: int,
        name: str,
        price: object,
        description: str = "",
        image_path: str = "",
        is_available: bool = True,
        shortcut_key: Optional[object] = None,
    ) -> int:
        pname = require_text(name, "Product name", max_len=120)
        price_val = parse_non_negative_float(price, "Product price")
        if price_val <= 0:
            raise ValueError("Product price must be greater than zero.")
        stored_img = self._copy_image_locally(image_path) if image_path else ""
        ts = now_str()
        try:
            with self.db.transaction() as conn:
                assigned_key = self._validate_shortcut_key(shortcut_key, conn=conn)
                cur = conn.execute(
                    """
                    INSERT INTO products
                    (category_id, name, shortcut_key, description, price, image_path, is_available, is_active, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
                    """,
                    (
                        int(category_id),
                        pname,
                        assigned_key,
                        (description or "").strip(),
                        price_val,
                        stored_img,
                        1 if is_available else 0,
                        ts,
                        ts,
                    ),
                )
                prod_id = int(cur.lastrowid)
                log_audit_conn(
                    conn,
                    "PRODUCT_CREATED",
                    "products",
                    prod_id,
                    f"{pname} (#{assigned_key}) @ Rs. {price_val}",
                )
                return prod_id
        except sqlite3.IntegrityError as exc:
            msg = str(exc).upper()
            if "FOREIGN KEY" in msg:
                raise ValueError("Selected category does not exist.")
            if "SHORTCUT_KEY" in msg:
                raise ValueError(f"Shortcut key #{shortcut_key} is already assigned to another product.")
            raise ValueError(f"Product '{pname}' already exists.")

    def update_product(
        self,
        product_id: int,
        category_id: int,
        name: str,
        price: object,
        description: str = "",
        image_path: Optional[str] = None,
        is_available: bool = True,
        is_active: bool = True,
        shortcut_key: Optional[object] = None,
    ) -> None:
        pname = require_text(name, "Product name", max_len=120)
        price_val = parse_non_negative_float(price, "Product price")
        if price_val <= 0:
            raise ValueError("Product price must be greater than zero.")
        existing = self.get_product(product_id)
        if existing is None:
            raise ValueError("Product not found.")
        if image_path is None:
            stored_img = existing["image_path"]
        elif image_path == "":
            stored_img = ""
        else:
            stored_img = self._copy_image_locally(image_path)

        ts = now_str()
        try:
            with self.db.transaction() as conn:
                if shortcut_key is None:
                    assigned_key = (
                        int(existing["shortcut_key"])
                        if existing["shortcut_key"] is not None
                        else self.get_next_shortcut_key(conn=conn)
                    )
                else:
                    assigned_key = self._validate_shortcut_key(
                        shortcut_key, conn=conn, exclude_product_id=product_id
                    )

                conn.execute(
                    """
                    UPDATE products
                    SET category_id = ?, name = ?, shortcut_key = ?, description = ?, price = ?, image_path = ?,
                        is_available = ?, is_active = ?, updated_at = ?
                    WHERE id = ?
                    """,
                    (
                        int(category_id),
                        pname,
                        assigned_key,
                        (description or "").strip(),
                        price_val,
                        stored_img,
                        1 if is_available else 0,
                        1 if is_active else 0,
                        ts,
                        int(product_id),
                    ),
                )
                log_audit_conn(
                    conn,
                    "PRODUCT_UPDATED",
                    "products",
                    product_id,
                    f"{pname} (#{assigned_key}) @ Rs. {price_val}, avail={is_available}, active={is_active}",
                )
        except sqlite3.IntegrityError as exc:
            msg = str(exc).upper()
            if "FOREIGN KEY" in msg:
                raise ValueError("Selected category does not exist.")
            if "SHORTCUT_KEY" in msg:
                raise ValueError(f"Shortcut key #{shortcut_key} is already assigned to another product.")
            raise ValueError(f"Another product named '{pname}' already exists.")

    def set_product_active(self, product_id: int, is_active: bool) -> None:
        ts = now_str()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE products SET is_active = ?, updated_at = ? WHERE id = ?",
                (1 if is_active else 0, ts, int(product_id)),
            )
            log_audit_conn(
                conn,
                "PRODUCT_ACTIVATED" if is_active else "PRODUCT_DEACTIVATED",
                "products",
                product_id,
                "",
            )

    def set_product_availability(self, product_id: int, is_available: bool) -> None:
        ts = now_str()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE products SET is_available = ?, updated_at = ? WHERE id = ?",
                (1 if is_available else 0, ts, int(product_id)),
            )
            log_audit_conn(
                conn,
                "PRODUCT_AVAILABILITY",
                "products",
                product_id,
                f"available={is_available}",
            )
