"""Tests for operating expenses, Profit & Loss math, and CSV reporting exports."""

import unittest

from config.app_config import today_str
from tests.test_helpers import cleanup_tmp, make_test_ctx
from utils.formatting import export_rows_to_csv


class TestExpensesAndReports(unittest.TestCase):
    def setUp(self) -> None:
        self.ctx, self.tmp = make_test_ctx(seed=True)

    def tearDown(self) -> None:
        cleanup_tmp(self.tmp)

    def test_pnl_separates_purchases_from_expenses(self) -> None:
        t = today_str()
        anda = self.ctx.db.fetch_one("SELECT * FROM products WHERE name = 'Anda Paratha'")
        eggs = self.ctx.db.fetch_one("SELECT * FROM ingredients WHERE name = 'Eggs'")

        # Sell 2 Anda Parathas at Rs. 180 = Rs. 360, discount Rs. 60 => Net Sales = Rs. 300
        # Recipe cost: 2 eggs (60) + 0.3 kg flour (48) + 0.04 L oil (20.8) = 128.80
        self.ctx.orders.create_order(
            items=[{"product_id": anda["id"], "product_name": anda["name"], "quantity": 2, "unit_price": 180}],
            discount_amount=60,
            payments=[{"method": "Cash", "amount": 300}],
            initial_status="Completed",
        )
        # Purchase Rs. 3,000 of eggs — MUST NOT reduce Net Profit as an immediate expense!
        self.ctx.purchases.create_purchase(
            items=[{"ingredient_id": eggs["id"], "quantity": 100, "unit": "pcs", "unit_cost": 30}],
            purchase_date=t,
            payment_status="Paid",
        )
        # Operating expense: Gas Rs. 50
        self.ctx.expenses.create_expense("Gas", 50, expense_date=t, description="Morning cylinder")

        pnl = self.ctx.reports.get_profit_and_loss(t, t)
        self.assertAlmostEqual(pnl["gross_sales"], 360.0, places=2)
        self.assertAlmostEqual(pnl["discounts"], 60.0, places=2)
        self.assertAlmostEqual(pnl["net_sales"], 300.0, places=2)
        self.assertAlmostEqual(pnl["cogs"], 128.80, places=2)
        self.assertAlmostEqual(pnl["gross_profit"], 171.20, places=2)
        self.assertAlmostEqual(pnl["operating_expenses"], 50.0, places=2)
        self.assertAlmostEqual(pnl["net_profit"], 121.20, places=2)
        self.assertAlmostEqual(pnl["purchases_total"], 3000.0, places=2)
        self.assertFalse(pnl["is_estimated"])

        # CSV export sanity check
        out = self.tmp / "exports" / "pnl.csv"
        export_rows_to_csv(out, ["Metric", "Value"], [["Net Sales", pnl["net_sales"]]])
        self.assertTrue(out.exists())
        self.assertIn("Net Sales", out.read_text(encoding="utf-8-sig"))

    def test_missing_recipe_marks_profit_as_estimated(self) -> None:
        t = today_str()
        nihari = self.ctx.db.fetch_one("SELECT * FROM products WHERE name = 'Nihari'")
        self.ctx.orders.create_order(
            items=[{"product_id": nihari["id"], "product_name": nihari["name"], "quantity": 1, "unit_price": 450}],
            payments=[{"method": "JazzCash", "amount": 450}],
            initial_status="Completed",
        )
        pnl = self.ctx.reports.get_profit_and_loss(t, t)
        self.assertTrue(pnl["is_estimated"])


if __name__ == "__main__":
    unittest.main()
