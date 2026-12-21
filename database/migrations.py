"""Safe, versioned SQLite schema migration runner."""

from __future__ import annotations

from config.app_config import DEFAULT_SETTINGS, now_str
from database.db import DatabaseManager
from database.schema import SCHEMA_SQL, SCHEMA_VERSION


def initialize_database(db: DatabaseManager) -> None:
    """Create schema tables if missing, run pending migrations, and ensure default settings."""
    with db.transaction() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS schema_migrations (
                version INTEGER PRIMARY KEY,
                description TEXT NOT NULL,
                applied_at TEXT NOT NULL
            )
            """
        )
        applied_versions = {
            row["version"]
            for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
        }

        if 1 not in applied_versions:
            # Execute each statement individually inside the active transaction
            # so BEGIN IMMEDIATE / ROLLBACK remains atomic (executescript commits).
            for stmt in _split_sql_statements(SCHEMA_SQL):
                conn.execute(stmt)
            conn.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
                (1, "Initial Nashta Point POS schema (17 core tables)", now_str()),
            )

        if 2 not in applied_versions:
            _migrate_v2_product_shortcut_keys(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, description, applied_at) VALUES (?, ?, ?)",
                (2, "Add unique integer shortcut_key to products", now_str()),
            )

        # Future migrations go here as `if 3 not in applied_versions: ...`
        _ensure_default_settings(conn)

    # Confirm version matches SCHEMA_VERSION
    assert SCHEMA_VERSION >= 2


def _migrate_v2_product_shortcut_keys(conn) -> None:
    """Safely add and backfill unique positive integer shortcut_key values on products."""
    cols = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(products)").fetchall()
    }
    if "shortcut_key" not in cols:
        conn.execute("ALTER TABLE products ADD COLUMN shortcut_key INTEGER")

    conn.execute(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_products_shortcut_key
        ON products(shortcut_key)
        WHERE shortcut_key IS NOT NULL
        """
    )

    used_rows = conn.execute(
        "SELECT shortcut_key FROM products WHERE shortcut_key IS NOT NULL"
    ).fetchall()
    used_keys = {int(r["shortcut_key"]) for r in used_rows}

    missing_rows = conn.execute(
        """
        SELECT p.id
        FROM products p
        LEFT JOIN categories c ON c.id = p.category_id
        WHERE p.shortcut_key IS NULL OR p.shortcut_key <= 0
        ORDER BY COALESCE(c.sort_order, 9999) ASC, p.name ASC, p.id ASC
        """
    ).fetchall()

    next_key = 1
    for row in missing_rows:
        while next_key in used_keys:
            next_key += 1
        conn.execute(
            "UPDATE products SET shortcut_key = ? WHERE id = ?",
            (next_key, int(row["id"])),
        )
        used_keys.add(next_key)
        next_key += 1


def _split_sql_statements(script: str):
    """Split a SQL script into individual non-empty executable statements."""
    statements = []
    buffer = []
    for line in script.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        buffer.append(line)
        if stripped.endswith(";"):
            statement = "\n".join(buffer).strip()
            if statement:
                statements.append(statement)
            buffer.clear()
    tail = "\n".join(buffer).strip()
    if tail:
        statements.append(tail)
    return statements


def _ensure_default_settings(conn) -> None:
    """Insert missing default settings without overwriting owner-customized values."""
    ts = now_str()
    for key, value in DEFAULT_SETTINGS.items():
        conn.execute(
            """
            INSERT OR IGNORE INTO settings (key, value, updated_at)
            VALUES (?, ?, ?)
            """,
            (key, value, ts),
        )
