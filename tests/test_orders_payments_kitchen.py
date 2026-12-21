"""Tests for POS billing, split/partial payments, kitchen isolation, cancel & refund."""

import sqlite3
import unittest

from tests.test_helpers import cleanup_tmp, make_test_ctx


class TestOrdersPaymentsKitchen(unittest.TestCase):
    def setUp(self) -> None:
        self.ctx, self.tmp = make_test_ctx(seed=True)

    def tearDown(self) -> None:
        cleanup_tmp(self.tmp)

    def _prod(self, name: str):
        return self.ctx.db.fetch_one("SELECT * FROM products WHERE name = ?", (name,))

    def test_sample_bill_cash_change(self) -> None:
        anda = self._prod("Anda Paratha")
        chai = self._prod("Special Chai")
        chana = self._prod("Chana")
        order = self.ctx.orders.create_order(
            items=[
                {"product_id": anda["id"], "product_name": anda["name"], "quantity": 2, "unit_price": 180},
                {"product_id": chai["id"], "product_name": "Chai", "quantity": 2, "unit_price": 60},
                {"product_id": chana["id"], "product_name": chana["name"], "quantity": 1, "unit_price": 120},
            ],
            order_type="Takeaway",
            customer_name="Bilal",
            discount_amount=0,
            payments=[{"method": "Cash", "amount": 1000}],
            initial_status="Completed",
        )
        self.assertEqual(order["subtotal"], 600.0)
        self.assertEqual(order["total_amount"], 600.0)
        self.assertEqual(order["paid_amount"], 600.0)
        self.assertEqual(order["change_amount"], 400.0)
        self.assertEqual(order["payment_status"], "Paid")
        self.assertTrue(order["bill_number"].startswith("NP-"))

    def test_split_payment_and_digital_overpayment_rejected(self) -> None:
        p = self._prod("Nihari")
        order = self.ctx.orders.create_order(
            items=[{"product_id": p["id"], "product_name": p["name"], "quantity": 2, "unit_price": 500}],
            order_type="Takeaway",
            payments=[
                {"method": "Cash", "amount": 600},
                {"method": "JazzCash", "amount": 400, "reference_no": "JC-9988"},
            ],
            initial_status="Completed",
        )
        self.assertEqual(order["total_amount"], 1000.0)
        self.assertEqual(order["paid_amount"], 1000.0)
        self.assertEqual(order["change_amount"], 0.0)
        self.assertEqual(order["payment_status"], "Paid")
        self.assertEqual(len(order["payments"]), 2)

        # Digital payment overpayment MUST raise ValueError (no cash change on digital)
        with self.assertRaises(ValueError):
            self.ctx.orders.create_order(
                items=[{"product_id": p["id"], "product_name": p["name"], "quantity": 1, "unit_price": 450}],
                payments=[{"method": "Easypaisa", "amount": 500}],
            )

    def test_partial_payment_and_later_settlement(self) -> None:
        p = self._prod("Halwa Puri")
        order = self.ctx.orders.create_order(
            items=[{"product_id": p["id"], "product_name": p["name"], "quantity": 2, "unit_price": 250}],
            payments=[{"method": "Cash", "amount": 200}],
            initial_status="Pending",
        )
        self.assertEqual(order["payment_status"], "Partial")
        res = self.ctx.payments.add_payment_to_order(
            order["id"], [{"method": "Bank Transfer", "amount": 300, "reference_no": "BT-123"}]
        )
        self.assertEqual(res["payment_status"], "Paid")
        updated = self.ctx.orders.get_order_details(order["id"])
        self.assertEqual(updated["paid_amount"], 500.0)

    def test_duplicate_bill_number_constraint(self) -> None:
        p = self._prod("Omelette")
        o1 = self.ctx.orders.create_order(
            items=[{"product_id": p["id"], "product_name": p["name"], "quantity": 1, "unit_price": 100}],
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.ctx.db.execute(
                """
                INSERT INTO orders (bill_number, order_type, status, created_at, updated_at)
                VALUES (?, 'Takeaway', 'Pending', '2026-12-21 10:00:00', '2026-12-21 10:00:00')
                """,
                (o1["bill_number"],),
            )

    def test_invalid_quantities_rejected(self) -> None:
        p = self._prod("Omelette")
        with self.assertRaises(ValueError):
            self.ctx.orders.create_order(
                items=[{"product_id": p["id"], "product_name": p["name"], "quantity": -2, "unit_price": 100}],
            )
        with self.assertRaises(ValueError):
            self.ctx.orders.create_order(
                items=[{"product_id": p["id"], "product_name": p["name"], "quantity": 1, "unit_price": -50}],
            )

    def test_kitchen_updates_never_alter_payments(self) -> None:
        p = self._prod("Anda Paratha")
        order = self.ctx.orders.create_order(
            items=[{"product_id": p["id"], "product_name": p["name"], "quantity": 1, "unit_price": 180}],
            payments=[{"method": "Cash", "amount": 180}],
            initial_status="Pending",
        )
        self.ctx.orders.update_order_status(order["id"], "Preparing", kitchen_mode=True)
        self.ctx.orders.update_order_status(order["id"], "Ready", kitchen_mode=True)
        after = self.ctx.orders.get_order_details(order["id"])
        self.assertEqual(after["status"], "Ready")
        self.assertEqual(after["total_amount"], 180.0)
        self.assertEqual(after["paid_amount"], 180.0)
        self.assertEqual(after["payment_status"], "Paid")
        self.assertEqual(len(after["payments"]), 1)

    def test_cancel_and_refund_preserve_records(self) -> None:
        p = self._prod("Anda Paratha")
        order = self.ctx.orders.create_order(
            items=[{"product_id": p["id"], "product_name": p["name"], "quantity": 2, "unit_price": 180}],
            payments=[{"method": "Cash", "amount": 360}],
            initial_status="Completed",
        )
        self.ctx.orders.refund_order(order["id"], 360, "Cash", "Customer returned order")
        self.ctx.orders.cancel_order(order["id"], "Returned & refunded")
        after = self.ctx.orders.get_order_details(order["id"])
        self.assertIsNotNone(after)
        self.assertEqual(after["status"], "Cancelled")
        self.assertEqual(after["cancel_reason"], "Returned & refunded")
        self.assertEqual(after["payment_status"], "Refunded")
        self.assertEqual(after["refunded_amount"], 360.0)


if __name__ == "__main__":
    unittest.main()
