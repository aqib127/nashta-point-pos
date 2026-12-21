"""Safe SQLite database backup, integrity validation, and restore service."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from config.app_config import APP_TIMEZONE, now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from services.settings_service import SettingsService

REQUIRED_TABLES = {
    "admin_users",
    "categories",
    "products",
    "orders",
    "order_items",
    "payments",
    "restaurant_tables",
    "ingredients",
    "recipes",
    "recipe_items",
    "stock_movements",
    "suppliers",
    "purchases",
    "purchase_items",
    "expenses",
    "settings",
    "audit_logs",
}


@dataclass
class BackupInfo:
    path: Path
    filename: str
    size_bytes: int
    created_at: str
    is_valid: bool
    message: str


class BackupService:
    """Uses SQLite's online Backup API for safe, corruption-free backups."""

    def __init__(self, db: DatabaseManager, settings: SettingsService) -> None:
        self.db = db
        self.settings = settings

    def get_backup_dir(self) -> Path:
        return self.settings.get_backup_dir()

    def create_backup(
        self, label: str = "manual", target_dir: Optional[Path | str] = None
    ) -> BackupInfo:
        folder = Path(target_dir) if target_dir else self.get_backup_dir()
        folder.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(APP_TIMEZONE).strftime("%Y%m%d_%H%M%S")
        safe_label = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label) or "manual"
        filename = f"nashta_point_{safe_label}_{stamp}.db"
        dest = folder / filename

        # Ensure unique filename if two backups run in the same second
        counter = 1
        while dest.exists():
            dest = folder / f"nashta_point_{safe_label}_{stamp}_{counter}.db"
            counter += 1

        self.db.backup_to(dest)
        valid, msg = self.validate_backup(dest)
        if not valid:
            raise RuntimeError(f"Backup created but failed validation: {msg}")

        with self.db.transaction() as conn:
            log_audit_conn(conn, "BACKUP_CREATED", "backup", dest.name, f"size={dest.stat().st_size} bytes")

        return BackupInfo(
            path=dest,
            filename=dest.name,
            size_bytes=dest.stat().st_size,
            created_at=now_str(),
            is_valid=True,
            message=msg,
        )

    def create_auto_backup_if_enabled(self) -> Optional[BackupInfo]:
        if not self.settings.get_bool("auto_backup_enabled", True):
            return None
        info = self.create_backup(label="auto")
        # Prune older auto backups beyond retention count
        keep = max(3, self.settings.get_int("auto_backup_keep_count", 15))
        auto_files = sorted(
            self.get_backup_dir().glob("nashta_point_auto_*.db"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in auto_files[keep:]:
            try:
                old.unlink()
            except OSError:
                pass
        return info

    def validate_backup(self, backup_path: Path | str) -> Tuple[bool, str]:
        path = Path(backup_path)
        if not path.exists() or not path.is_file():
            return False, "Backup file does not exist."
        if path.stat().st_size < 1024:
            return False, "Backup file is too small or empty."
        try:
            conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
            try:
                integrity = conn.execute("PRAGMA integrity_check;").fetchone()
                if not integrity or str(integrity[0]).lower() != "ok":
                    return False, f"SQLite integrity check failed: {integrity}"
                tables = {
                    row[0]
                    for row in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table'"
                    ).fetchall()
                }
                missing = REQUIRED_TABLES - tables
                if missing:
                    return False, f"Backup is missing required tables: {', '.join(sorted(missing))}"
                return True, "Valid Nashta Point backup (integrity OK)."
            finally:
                conn.close()
        except Exception as exc:
            return False, f"Invalid SQLite backup: {exc}"

    def list_backups(self) -> List[BackupInfo]:
        folder = self.get_backup_dir()
        if not folder.exists():
            return []
        files = sorted(folder.glob("*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
        result = []
        for f in files:
            valid, msg = self.validate_backup(f)
            mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=APP_TIMEZONE).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            result.append(
                BackupInfo(
                    path=f,
                    filename=f.name,
                    size_bytes=f.stat().st_size,
                    created_at=mtime,
                    is_valid=valid,
                    message=msg,
                )
            )
        return result

    def restore_backup(self, backup_path: Path | str) -> Dict[str, str]:
        """Validate backup, preserve a pre-restore safety backup, and restore safely."""
        src = Path(backup_path)
        valid, msg = self.validate_backup(src)
        if not valid:
            raise ValueError(f"Cannot restore invalid backup: {msg}")

        # Always save a safety snapshot before replacing live data
        safety = self.create_backup(label="pre_restore_safety")
        self.db.restore_from(src)

        with self.db.transaction() as conn:
            log_audit_conn(
                conn,
                "BACKUP_RESTORED",
                "backup",
                src.name,
                f"Safety backup saved as {safety.filename}",
            )
        return {
            "restored_from": str(src),
            "safety_backup": str(safety.path),
        }
