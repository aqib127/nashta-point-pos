"""Tests for 80mm thermal printing, printer error handling, and SQLite backup/restore."""

import unittest

from tests.test_helpers import cleanup_tmp, make_test_ctx


class TestPrinterAndBackup(unittest.TestCase):
    def setUp(self) -> None:
        self.ctx, self.tmp = make_test_ctx(seed=True)

    def tearDown(self) -> None:
        cleanup_tmp(self.tmp)

    def test_receipt_formatting_and_preview_print(self) -> None:
        anda = self.ctx.db.fetch_one("SELECT * FROM products WHERE name = 'Anda Paratha'")
        order = self.ctx.orders.create_order(
            items=[{"product_id": anda["id"], "product_name": anda["name"], "quantity": 2, "unit_price": 180}],
            order_type="Takeaway",
            payments=[{"method": "Cash", "amount": 500}],
            initial_status="Completed",
        )
        res = self.ctx.printer.print_order(order)
        self.assertTrue(res.success)
        self.assertIn("NASHTA POINT", res.receipt_text)
        self.assertIn(order["bill_number"], res.receipt_text)
        self.assertIn("Anda Paratha", res.receipt_text)
        self.assertIn("Rs. 360", res.receipt_text)
        self.assertIn("Rs. 500", res.receipt_text)
        self.assertIn("Rs. 140", res.receipt_text)

    def test_printer_failure_returns_error_without_losing_order(self) -> None:
        self.ctx.settings.update_many(
            {"printer_mode": "device", "printer_device_path": "/nonexistent/printer/dev0"}
        )
        anda = self.ctx.db.fetch_one("SELECT * FROM products WHERE name = 'Anda Paratha'")
        order = self.ctx.orders.create_order(
            items=[{"product_id": anda["id"], "product_name": anda["name"], "quantity": 1, "unit_price": 180}],
            payments=[{"method": "Cash", "amount": 180}],
            initial_status="Completed",
        )
        res = self.ctx.printer.print_order(order)
        self.assertFalse(res.success)
        self.assertIn("safely saved", res.message)
        # Confirm order still exists in SQLite
        self.assertIsNotNone(self.ctx.orders.get_order_details(order["id"]))

    def test_backup_validate_and_safe_restore(self) -> None:
        self.ctx.auth.create_initial_admin("owner", "Owner", "Pass1234", "Pass1234")
        self.ctx.settings.set("restaurant_name", "Before Change")
        backup = self.ctx.backups.create_backup(label="unit")
        self.assertTrue(backup.is_valid)

        # Mutate live DB after backup
        self.ctx.settings.set("restaurant_name", "After Change")
        self.assertEqual(self.ctx.settings.get("restaurant_name"), "After Change")

        # Restore backup — must revert setting & create pre-restore safety backup
        res = self.ctx.backups.restore_backup(backup.path)
        self.assertEqual(self.ctx.settings.get("restaurant_name"), "Before Change")
        ok, _ = self.ctx.backups.validate_backup(res["safety_backup"])
        self.assertTrue(ok)

        # Reject invalid backup file
        bad_file = self.tmp / "corrupt.db"
        bad_file.write_text("not a database", encoding="utf-8")
        ok_bad, _ = self.ctx.backups.validate_backup(bad_file)
        self.assertFalse(ok_bad)
        with self.assertRaises(ValueError):
            self.ctx.backups.restore_backup(bad_file)


if __name__ == "__main__":
    unittest.main()
