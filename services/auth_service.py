"""Single Admin/Owner authentication service.

Design rule: This POS is strictly single-user (only one Restaurant Owner /
Admin account). There are no staff, cashier, kitchen user, or role modules.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from config.app_config import now_str
from database.db import DatabaseManager
from services.audit_service import log_audit_conn
from utils.security import hash_password, validate_password_strength, verify_password
from utils.validators import require_text


@dataclass
class AdminSession:
    user_id: int
    username: str
    full_name: str
    logged_in_at: str


class AuthService:
    """Manages first-run Admin setup, login, logout, and password changes."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db
        self.current_session: Optional[AdminSession] = None

    def has_admin_account(self) -> bool:
        count = self.db.fetch_scalar("SELECT COUNT(*) FROM admin_users", default=0)
        return int(count) > 0

    def is_authenticated(self) -> bool:
        return self.current_session is not None

    def get_admin_profile(self):
        return self.db.fetch_one(
            """
            SELECT id, username, full_name, is_active, last_login_at, created_at, updated_at
            FROM admin_users
            ORDER BY id ASC LIMIT 1
            """
        )

    def create_initial_admin(
        self, username: str, full_name: str, password: str, confirm_password: str
    ) -> AdminSession:
        """Create the single Owner/Admin account during first-run setup."""
        if self.has_admin_account():
            raise ValueError(
                "An Admin account already exists. Only one Owner/Admin account is allowed."
            )
        uname = require_text(username, "Username", max_len=50)
        if " " in uname:
            raise ValueError("Username cannot contain spaces.")
        fname = require_text(full_name, "Owner full name", max_len=100)
        if password != confirm_password:
            raise ValueError("Password and confirm password do not match.")
        ok, msg = validate_password_strength(password)
        if not ok:
            raise ValueError(msg)

        pw_hash = hash_password(password)
        ts = now_str()
        with self.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO admin_users
                (username, full_name, password_hash, is_active, last_login_at, created_at, updated_at)
                VALUES (?, ?, ?, 1, ?, ?, ?)
                """,
                (uname, fname, pw_hash, ts, ts, ts),
            )
            user_id = int(cur.lastrowid)
            log_audit_conn(conn, "ADMIN_SETUP", "admin_users", user_id, f"Created Owner/Admin '{uname}'")

        self.current_session = AdminSession(
            user_id=user_id, username=uname, full_name=fname, logged_in_at=ts
        )
        return self.current_session

    def login(self, username: str, password: str) -> AdminSession:
        uname = (username or "").strip()
        if not uname or not password:
            raise ValueError("Please enter both username and password.")
        row = self.db.fetch_one(
            """
            SELECT id, username, full_name, password_hash, is_active
            FROM admin_users WHERE username = ?
            """,
            (uname,),
        )
        if row is None or not row["is_active"] or not verify_password(password, row["password_hash"]):
            raise ValueError("Invalid username or password.")

        ts = now_str()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE admin_users SET last_login_at = ?, updated_at = ? WHERE id = ?",
                (ts, ts, row["id"]),
            )
            log_audit_conn(conn, "ADMIN_LOGIN", "admin_users", row["id"], f"Login by '{row['username']}'")

        self.current_session = AdminSession(
            user_id=int(row["id"]),
            username=str(row["username"]),
            full_name=str(row["full_name"]),
            logged_in_at=ts,
        )
        return self.current_session

    def logout(self) -> None:
        if self.current_session is not None:
            uid = self.current_session.user_id
            uname = self.current_session.username
            self.current_session = None
            with self.db.transaction() as conn:
                log_audit_conn(conn, "ADMIN_LOGOUT", "admin_users", uid, f"Logout by '{uname}'")

    def change_password(
        self, current_password: str, new_password: str, confirm_password: str
    ) -> None:
        if not self.current_session:
            raise PermissionError("You must be logged in to change the password.")
        if new_password != confirm_password:
            raise ValueError("New password and confirmation do not match.")
        if current_password == new_password:
            raise ValueError("New password must be different from the current password.")
        ok, msg = validate_password_strength(new_password)
        if not ok:
            raise ValueError(msg)

        row = self.db.fetch_one(
            "SELECT id, password_hash FROM admin_users WHERE id = ?",
            (self.current_session.user_id,),
        )
        if row is None or not verify_password(current_password, row["password_hash"]):
            raise ValueError("Current password is incorrect.")

        new_hash = hash_password(new_password)
        ts = now_str()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE admin_users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (new_hash, ts, self.current_session.user_id),
            )
            log_audit_conn(
                conn,
                "PASSWORD_CHANGED",
                "admin_users",
                self.current_session.user_id,
                "Admin password updated",
            )

    def update_profile(self, full_name: str) -> None:
        if not self.current_session:
            raise PermissionError("You must be logged in to update profile.")
        fname = require_text(full_name, "Full name", max_len=100)
        ts = now_str()
        with self.db.transaction() as conn:
            conn.execute(
                "UPDATE admin_users SET full_name = ?, updated_at = ? WHERE id = ?",
                (fname, ts, self.current_session.user_id),
            )
            log_audit_conn(conn, "ADMIN_PROFILE_UPDATED", "admin_users", self.current_session.user_id, fname)
        self.current_session.full_name = fname
