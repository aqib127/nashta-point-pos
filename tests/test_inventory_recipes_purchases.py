"""Tests for inventory, unit conversion, recipe deductions, reversals, purchases & wastage."""

import unittest

from tests.test_helpers import cleanup_tmp, make_test_ctx
from utils.units import convert_unit


class TestInventoryRecipesPurchases(unittest.TestCase):
    def setUp(self) -> None:
        self.ctx, self.tmp = make_test_ctx(seed=True)

    def tearDown(self) -> None:
        cleanup_tmp(self.tmp)

    def _ing(self, name: str):
        return self.ctx.db.fetch_one("SELECT * FROM ingredients WHERE name = ?", (name,))

    def _prod(self, name: str):
        return self.ctx.db.fetch_one("SELECT * FROM products WHERE name = ?", (name,))

    def test_unit_conversions(self) -> None:
        self.assertAlmostEqual(convert_unit(150, "g", "kg"), 0.15)
        self.assertAlmostEqual(convert_unit(20, "ml", "litre"), 0.02)
        self.assertAlmostEqual(convert_unit(2, "kg", "g"), 2000.0)
        with self.assertRaises(ValueError):
            convert_unit(100, "g", "ml")

    def test_recipe_deduction_no_double_deduction_and_reversal(self) -> None:
        eggs_before = float(self._ing("Eggs")["current_stock"])
        flour_before = float(self._ing("Flour")["current_stock"])
        oil_before = float(self._ing("Cooking Oil")["current_stock"])

        anda = self._prod("Anda Paratha")
        # 2 Anda Parathas => 2 eggs, 300 g (0.3 kg) flour, 40 ml (0.04 litre) oil
        order = self.ctx.orders.create_order(
            items=[{"product_id": anda["id"], "product_name": anda["name"], "quantity": 2, "unit_price": 180}],
            payments=[{"method": "Cash", "amount": 360}],
            initial_status="Completed",
        )
        self.assertAlmostEqual(float(self._ing("Eggs")["current_stock"]), eggs_before - 2.0, places=3)
        self.assertAlmostEqual(float(self._ing("Flour")["current_stock"]), flour_before - 0.3, places=3)
        self.assertAlmostEqual(float(self._ing("Cooking Oil")["current_stock"]), oil_before - 0.04, places=3)

        # Calling Completed again MUST NOT deduct stock twice!
        self.ctx.orders.update_order_status(order["id"], "Completed")
        self.assertAlmostEqual(float(self._ing("Eggs")["current_stock"]), eggs_before - 2.0, places=3)
        self.assertAlmostEqual(float(self._ing("Flour")["current_stock"]), flour_before - 0.3, places=3)

        # Cancelling restores stock once
        self.ctx.orders.cancel_order(order["id"], "Wrong order")
        self.assertAlmostEqual(float(self._ing("Eggs")["current_stock"]), eggs_before, places=3)
        self.assertAlmostEqual(float(self._ing("Flour")["current_stock"]), flour_before, places=3)
        self.assertAlmostEqual(float(self._ing("Cooking Oil")["current_stock"]), oil_before, places=3)

    def test_purchase_updates_stock_and_wastage_and_low_stock(self) -> None:
        sid = self.ctx.suppliers.create_supplier("Fresh Farms", "0301-5555555", "Sabzi Mandi")
        eggs = self._ing("Eggs")
        before = float(eggs["current_stock"])
        pid = self.ctx.purchases.create_purchase(
            items=[{"ingredient_id": eggs["id"], "quantity": 30, "unit": "pcs", "unit_cost": 32}],
            supplier_id=sid,
            payment_status="Unpaid",
            confirm_stock_update=True,
        )
        self.assertAlmostEqual(float(self._ing("Eggs")["current_stock"]), before + 30.0)
        # Pay off the unpaid purchase
        self.ctx.purchases.record_purchase_payment(pid, 960, "Cash")
        pu = self.ctx.purchases.get_purchase_details(pid)
        self.assertEqual(pu["payment_status"], "Paid")

        # Record wastage
        self.ctx.inventory.record_wastage(eggs["id"], 5, "pcs", "Broken eggs")
        self.assertAlmostEqual(float(self._ing("Eggs")["current_stock"]), before + 25.0)

        # Low-stock alert detection
        self.ctx.inventory.adjust_stock(eggs["id"], before + 10, "pcs", "out", "Used in kitchen")
        low_names = [r["name"] for r in self.ctx.inventory.list_low_stock()]
        self.assertIn("Eggs", low_names)


if __name__ == "__main__":
    unittest.main()
