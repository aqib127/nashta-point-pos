"""SQLite database manager with safe transactions, WAL mode, and FK enforcement."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, List, Optional, Sequence

from config.app_config import get_default_db_path


class DatabaseManager:
    """Thread-safe SQLite connection manager for Nashta Point POS."""

    def __init__(self, db_path: Optional[Path | str] = None) -> None:
        self.db_path = Path(db_path) if db_path else get_default_db_path()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def connect(self) -> sqlite3.Connection:
        """Open a configured SQLite connection with foreign keys enabled."""
        conn = sqlite3.connect(
            str(self.db_path),
            timeout=15.0,
            detect_types=sqlite3.PARSE_DECLTYPES,
            isolation_level=None,  # Explicit transaction control
        )
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        try:
            conn.execute("PRAGMA journal_mode = WAL;")
        except sqlite3.DatabaseError:
            pass
        return conn

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Execute a block inside an atomic IMMEDIATE SQLite transaction."""
        with self._lock:
            conn = self.connect()
            try:
                conn.execute("BEGIN IMMEDIATE;")
                yield conn
                conn.execute("COMMIT;")
            except Exception:
                try:
                    conn.execute("ROLLBACK;")
                except sqlite3.Error:
                    pass
                raise
            finally:
                conn.close()

    @contextmanager
    def readonly(self) -> Iterator[sqlite3.Connection]:
        """Provide a connection for read queries."""
        with self._lock:
            conn = self.connect()
            try:
                yield conn
            finally:
                conn.close()

    def fetch_all(self, sql: str, params: Sequence[Any] = ()) -> List[sqlite3.Row]:
        with self.readonly() as conn:
            return conn.execute(sql, params).fetchall()

    def fetch_one(self, sql: str, params: Sequence[Any] = ()) -> Optional[sqlite3.Row]:
        with self.readonly() as conn:
            return conn.execute(sql, params).fetchone()

    def fetch_scalar(self, sql: str, params: Sequence[Any] = (), default: Any = None) -> Any:
        row = self.fetch_one(sql, params)
        if row is None or row[0] is None:
            return default
        return row[0]

    def execute(self, sql: str, params: Sequence[Any] = ()) -> int:
        with self.transaction() as conn:
            cur = conn.execute(sql, params)
            return int(cur.lastrowid or 0)

    def backup_to(self, destination_path: Path | str) -> Path:
        """Safely back up the live SQLite DB using SQLite's online Backup API."""
        dest = Path(destination_path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            src_conn = self.connect()
            dst_conn = sqlite3.connect(str(dest))
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()
        return dest

    def restore_from(self, source_path: Path | str) -> None:
        """Safely replace the live DB content using SQLite's online Backup API."""
        src = Path(source_path)
        if not src.exists():
            raise FileNotFoundError(f"Backup file not found: {src}")
        with self._lock:
            src_conn = sqlite3.connect(str(src))
            dst_conn = self.connect()
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()
            # Ensure WAL checkpoint after restore
            chk = self.connect()
            try:
                chk.execute("PRAGMA wal_checkpoint(TRUNCATE);")
            except sqlite3.Error:
                pass
            finally:
                chk.close()
