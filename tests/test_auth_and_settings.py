"""Tests for single Admin/Owner authentication and configurable settings."""

import unittest

from tests.test_helpers import cleanup_tmp, make_test_ctx


class TestAuthAndSettings(unittest.TestCase):
    def setUp(self) -> None:
        self.ctx, self.tmp = make_test_ctx(seed=False)

    def tearDown(self) -> None:
        cleanup_tmp(self.tmp)

    def test_first_run_setup_single_admin_and_hashing(self) -> None:
        self.assertFalse(self.ctx.auth.has_admin_account())
        session = self.ctx.auth.create_initial_admin(
            "owner", "Muhammad Ali", "Nashta123", "Nashta123"
        )
        self.assertEqual(session.username, "owner")
        self.assertTrue(self.ctx.auth.has_admin_account())

        # Verify password is NEVER stored in plain text
        row = self.ctx.db.fetch_one("SELECT password_hash FROM admin_users WHERE id = ?", (session.user_id,))
        self.assertNotIn("Nashta123", row["password_hash"])
        self.assertTrue(row["password_hash"].startswith("pbkdf2_sha256$"))

        # Must prevent creating a second Admin account
        with self.assertRaises(ValueError):
            self.ctx.auth.create_initial_admin("second", "Other", "Pass123", "Pass123")

    def test_weak_password_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.ctx.auth.create_initial_admin("admin", "Owner", "123", "123")
        with self.assertRaises(ValueError):
            self.ctx.auth.create_initial_admin("admin", "Owner", "abcdef", "abcdef")

    def test_login_logout_and_change_password(self) -> None:
        self.ctx.auth.create_initial_admin("admin", "Owner", "Start123", "Start123")
        self.ctx.auth.logout()
        self.assertFalse(self.ctx.auth.is_authenticated())

        with self.assertRaises(ValueError):
            self.ctx.auth.login("admin", "WrongPass1")

        self.ctx.auth.login("admin", "Start123")
        self.assertTrue(self.ctx.auth.is_authenticated())

        self.ctx.auth.change_password("Start123", "NewPass99", "NewPass99")
        self.ctx.auth.logout()
        with self.assertRaises(ValueError):
            self.ctx.auth.login("admin", "Start123")
        s = self.ctx.auth.login("admin", "NewPass99")
        self.assertEqual(s.username, "admin")

    def test_settings_persistence(self) -> None:
        self.assertEqual(self.ctx.settings.get("currency_symbol"), "Rs.")
        self.assertEqual(self.ctx.settings.get("timezone"), "Asia/Karachi")
        self.ctx.settings.update_many(
            {
                "restaurant_name": "Nashta Point Lahore",
                "restaurant_address": "Main Boulevard, Gulberg",
                "restaurant_phone": "0300-1234567",
                "tax_enabled": "1",
                "tax_percent": "5",
            }
        )
        self.assertEqual(self.ctx.settings.get("restaurant_name"), "Nashta Point Lahore")
        self.assertTrue(self.ctx.settings.get_bool("tax_enabled"))
        self.assertEqual(self.ctx.settings.get_float("tax_percent"), 5.0)


if __name__ == "__main__":
    unittest.main()
