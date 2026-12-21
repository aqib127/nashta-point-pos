"""Configurable restaurant, currency, tax, printer, and backup settings service."""

from __future__ import annotations

from pathlib import Path
from typing import Dict

from config.app_config import DEFAULT_SETTINGS, ensure_app_dirs, now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn


class SettingsService:
    """Manages persistent restaurant settings stored in SQLite."""

    def __init__(self, db: DatabaseManager, data_dir: Path | None = None) -> None:
        self.db = db
        self.dirs = ensure_app_dirs(data_dir)

    def get_all(self) -> Dict[str, str]:
        result = dict(DEFAULT_SETTINGS)
        rows = self.db.fetch_all("SELECT key, value FROM settings")
        for row in rows:
            result[row["key"]] = row["value"]
        return result

    def get(self, key: str, default: str = "") -> str:
        row = self.db.fetch_one("SELECT value FROM settings WHERE key = ?", (key,))
        if row is not None:
            return row["value"]
        return DEFAULT_SETTINGS.get(key, default)

    def get_bool(self, key: str, default: bool = False) -> bool:
        val = self.get(key, "1" if default else "0").strip().lower()
        return val in ("1", "true", "yes", "on")

    def get_float(self, key: str, default: float = 0.0) -> float:
        try:
            return float(self.get(key, str(default)))
        except (TypeError, ValueError):
            return default

    def get_int(self, key: str, default: int = 0) -> int:
        try:
            return int(float(self.get(key, str(default))))
        except (TypeError, ValueError):
            return default

    def get_currency_symbol(self) -> str:
        return self.get("currency_symbol", "Rs.").strip() or "Rs."

    def get_backup_dir(self) -> Path:
        custom = self.get("backup_dir", "").strip()
        path = Path(custom).expanduser() if custom else self.dirs["backups"]
        path.mkdir(parents=True, exist_ok=True)
        return path

    def set(self, key: str, value: str) -> None:
        self.update_many({key: value})

    def update_many(self, values: Dict[str, object]) -> None:
        ts = now_str()
        with self.db.transaction() as conn:
            for key, value in values.items():
                conn.execute(
                    """
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (str(key), "" if value is None else str(value), ts),
                )
            log_audit_conn(
                conn,
                "SETTINGS_UPDATED",
                "settings",
                "",
                f"Updated keys: {', '.join(sorted(values.keys()))}",
            )
