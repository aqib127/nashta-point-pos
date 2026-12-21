"""Headless smoke tests verifying all Python & UI modules import cleanly without errors."""

import importlib
import unittest

from ui.app import NAV_ITEMS

MODULES = [
    "main",
    "config.app_config",
    "database.db",
    "database.schema",
    "database.migrations",
    "database.seed",
    "utils.security",
    "utils.units",
    "utils.formatting",
    "utils.validators",
    "services.audit_service",
    "services.auth_service",
    "services.settings_service",
    "services.product_service",
    "services.table_service",
    "services.inventory_service",
    "services.recipe_service",
    "services.supplier_service",
    "services.purchase_service",
    "services.payment_service",
    "services.order_service",
    "services.expense_service",
    "services.report_service",
    "services.printer_service",
    "services.backup_service",
    "ui.theme",
    "ui.widgets",
    "ui.charts",
    "ui.app",
    "ui.views.auth_view",
    "ui.views.dashboard_view",
    "ui.views.pos_view",
    "ui.views.orders_view",
    "ui.views.kitchen_view",
    "ui.views.tables_view",
    "ui.views.products_view",
    "ui.views.categories_view",
    "ui.views.inventory_view",
    "ui.views.recipes_view",
    "ui.views.purchases_view",
    "ui.views.suppliers_view",
    "ui.views.expenses_view",
    "ui.views.reports_view",
    "ui.views.settings_view",
    "ui.views.backup_view",
]


class TestModuleImports(unittest.TestCase):
    def test_all_modules_import_cleanly(self) -> None:
        for mod in MODULES:
            with self.subTest(module=mod):
                imported = importlib.import_module(mod)
                self.assertIsNotNone(imported)

    def test_temporarily_hidden_sections_are_not_in_navigation(self) -> None:
        visible_keys = {key for key, _label in NAV_ITEMS}
        for key in ("inventory", "recipes", "purchases", "suppliers", "expenses"):
            self.assertNotIn(key, visible_keys)
        self.assertIn("pos", visible_keys)
        self.assertIn("products", visible_keys)


if __name__ == "__main__":
    unittest.main()
