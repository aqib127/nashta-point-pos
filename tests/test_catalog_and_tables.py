"""Tests for categories, products, and restaurant table management."""

import unittest

from ui.views.pos_view import resolve_shortcut
from tests.test_helpers import cleanup_tmp, make_test_ctx


class TestCatalogAndTables(unittest.TestCase):
    def setUp(self) -> None:
        self.ctx, self.tmp = make_test_ctx(seed=True)

    def tearDown(self) -> None:
        cleanup_tmp(self.tmp)

    def test_category_and_product_crud(self) -> None:
        cid = self.ctx.products.create_category("Specials", "Weekend items", 10)
        pid = self.ctx.products.create_product(cid, "Desi Halwa", 250, "Hot halwa")
        prod = self.ctx.products.get_product(pid)
        self.assertEqual(prod["name"], "Desi Halwa")
        self.assertEqual(float(prod["price"]), 250.0)

        # Duplicate product name prevented
        with self.assertRaises(ValueError):
            self.ctx.products.create_product(cid, "desi halwa", 300)

        # Invalid price prevented
        with self.assertRaises(ValueError):
            self.ctx.products.create_product(cid, "Bad Item", -10)

        # Deactivation and availability toggles
        self.ctx.products.set_product_availability(pid, False)
        self.assertEqual(len(self.ctx.products.list_products(search="Desi Halwa", available_only=True)), 0)
        self.ctx.products.set_product_active(pid, False)
        self.assertEqual(len(self.ctx.products.list_products(search="Desi Halwa", active_only=True)), 0)

    def test_product_shortcut_keys_are_unique_and_searchable(self) -> None:
        products = self.ctx.products.list_products(active_only=True)
        keys = [int(product["shortcut_key"]) for product in products]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertTrue(all(key > 0 for key in keys))

        product = products[0]
        key = int(product["shortcut_key"])
        found = self.ctx.products.get_product_by_shortcut(key)
        self.assertEqual(found["id"], product["id"])
        with self.assertRaises(ValueError):
            self.ctx.products.create_product(
                int(product["category_id"]), "Duplicate Shortcut", 125, shortcut_key=key
            )

    def test_shortcut_resolver_supports_multi_digit_keys(self) -> None:
        product_one = {"id": 1}
        product_ten = {"id": 10}
        shortcuts = {"1": product_one, "10": product_ten}

        exact, has_longer_match = resolve_shortcut(shortcuts, "1")
        self.assertIs(exact, product_one)
        self.assertTrue(has_longer_match)

        exact, has_longer_match = resolve_shortcut(shortcuts, "10")
        self.assertIs(exact, product_ten)
        self.assertFalse(has_longer_match)

    def test_table_uniqueness_and_active_order_protection(self) -> None:
        tid = self.ctx.tables.create_table("T99", "Patio 1", 4)
        with self.assertRaises(ValueError):
            self.ctx.tables.create_table("t99", "Duplicate", 4)

        prod = self.ctx.products.list_products(search="Anda Paratha")[0]
        order = self.ctx.orders.create_order(
            items=[{"product_id": prod["id"], "product_name": prod["name"], "quantity": 1, "unit_price": prod["price"]}],
            order_type="Dine-in",
            table_id=tid,
            payments=[],
            initial_status="Pending",
        )
        tbl = self.ctx.tables.get_table(tid)
        self.assertEqual(tbl["status"], "Occupied")

        # Cannot assign second active order to occupied table
        with self.assertRaises(ValueError):
            self.ctx.orders.create_order(
                items=[{"product_id": prod["id"], "product_name": prod["name"], "quantity": 1, "unit_price": prod["price"]}],
                order_type="Dine-in",
                table_id=tid,
            )

        # Cannot deactivate occupied table
        with self.assertRaises(ValueError):
            self.ctx.tables.update_table(tid, "T99", "Patio 1", 4, is_active=False)

        # Completing order releases the table
        self.ctx.orders.update_order_status(order["id"], "Completed")
        self.assertEqual(self.ctx.tables.get_table(tid)["status"], "Available")


if __name__ == "__main__":
    unittest.main()
