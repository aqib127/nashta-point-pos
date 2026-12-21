"""Sales, payment, expense, inventory, and Profit & Loss reporting service.

Exact financial formulas:
  Net Sales    = Gross Sales - Discounts - Refunds
  COGS         = Cost of ingredients consumed by sold products (NOT all purchases!)
  Gross Profit = Net Sales - COGS
  Net Profit   = Gross Profit - Operating Expenses

When any sold order lacks complete recipe/cost data, `is_estimated` is True
so the dashboard and reports clearly mark profit figures as estimated.
"""

from __future__ import annotations

from typing import Dict, List

from config.app_config import DIGITAL_PAYMENT_METHODS, PAYMENT_METHODS, today_str
from database.db import DatabaseManager


class ReportService:
    """Computes real-time dashboard KPIs and detailed restaurant financial reports."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def get_dashboard_summary(self, date_from: str, date_to: str) -> Dict:
        pnl = self.get_profit_and_loss(date_from, date_to)
        payments = self.get_payment_breakdown(date_from, date_to)
        cash_sales = payments["by_method"].get("Cash", 0.0)
        digital_sales = sum(
            payments["by_method"].get(m, 0.0) for m in DIGITAL_PAYMENT_METHODS
        )

        pending_orders = int(
            self.db.fetch_scalar(
                "SELECT COUNT(*) FROM orders WHERE status IN ('Pending', 'Preparing')", default=0
            )
        )
        ready_orders = int(
            self.db.fetch_scalar(
                "SELECT COUNT(*) FROM orders WHERE status = 'Ready'", default=0
            )
        )
        low_stock_rows = self.db.fetch_all(
            """
            SELECT id, name, unit, current_stock, min_stock_level
            FROM ingredients
            WHERE is_active = 1 AND current_stock <= min_stock_level
            ORDER BY (current_stock - min_stock_level) ASC, name ASC
            """
        )
        top_products = self.get_product_sales(date_from, date_to)[:8]
        daily_sales = self.get_daily_sales_series(date_from, date_to)
        expense_by_cat = self.get_expenses_by_category(date_from, date_to)

        return {
            "date_from": date_from,
            "date_to": date_to,
            "total_sales": pnl["net_sales"],
            "gross_sales": pnl["gross_sales"],
            "discounts": pnl["discounts"],
            "refunds": pnl["refunds"],
            "total_orders": pnl["order_count"],
            "cash_sales": round(cash_sales, 2),
            "digital_sales": round(digital_sales, 2),
            "expenses": pnl["operating_expenses"],
            "cogs": pnl["cogs"],
            "gross_profit": pnl["gross_profit"],
            "net_profit": pnl["net_profit"],
            "profit_is_estimated": pnl["is_estimated"],
            "pending_orders": pending_orders,
            "ready_orders": ready_orders,
            "low_stock": [dict(r) for r in low_stock_rows],
            "top_products": top_products,
            "daily_sales": daily_sales,
            "expense_by_category": expense_by_cat,
        }

    def get_profit_and_loss(self, date_from: str, date_to: str) -> Dict:
        row = self.db.fetch_one(
            """
            SELECT
                COUNT(*) AS order_count,
                COALESCE(SUM(subtotal + tax_amount + additional_charges), 0) AS gross_sales,
                COALESCE(SUM(discount_amount), 0) AS discounts,
                COALESCE(SUM(refunded_amount), 0) AS refunds,
                COALESCE(SUM(cogs_amount), 0) AS cogs,
                COALESCE(MAX(cogs_is_estimated), 0) AS any_estimated,
                COALESCE(SUM(CASE WHEN stock_deducted = 0 THEN 1 ELSE 0 END), 0) AS uncounted_orders
            FROM orders
            WHERE status != 'Cancelled'
              AND substr(created_at, 1, 10) BETWEEN ? AND ?
            """,
            (date_from, date_to),
        )
        order_count = int(row["order_count"] or 0)
        gross_sales = round(float(row["gross_sales"] or 0.0), 2)
        discounts = round(float(row["discounts"] or 0.0), 2)
        refunds = round(float(row["refunds"] or 0.0), 2)
        cogs = round(float(row["cogs"] or 0.0), 2)
        is_estimated = bool(row["any_estimated"] or (row["uncounted_orders"] or 0) > 0)

        net_sales = round(gross_sales - discounts - refunds, 2)
        gross_profit = round(net_sales - cogs, 2)

        operating_expenses = round(
            float(
                self.db.fetch_scalar(
                    """
                    SELECT COALESCE(SUM(amount), 0) FROM expenses
                    WHERE expense_date BETWEEN ? AND ?
                    """,
                    (date_from, date_to),
                    default=0.0,
                )
            ),
            2,
        )
        net_profit = round(gross_profit - operating_expenses, 2)

        # Purchases are tracked separately (NOT deducted as immediate expense)
        purchases_total = round(
            float(
                self.db.fetch_scalar(
                    """
                    SELECT COALESCE(SUM(total_amount), 0) FROM purchases
                    WHERE purchase_date BETWEEN ? AND ?
                    """,
                    (date_from, date_to),
                    default=0.0,
                )
            ),
            2,
        )
        wastage_cost = round(
            float(
                self.db.fetch_scalar(
                    """
                    SELECT COALESCE(SUM(total_cost), 0) FROM stock_movements
                    WHERE movement_type = 'WASTAGE'
                      AND substr(created_at, 1, 10) BETWEEN ? AND ?
                    """,
                    (date_from, date_to),
                    default=0.0,
                )
            ),
            2,
        )

        return {
            "date_from": date_from,
            "date_to": date_to,
            "order_count": order_count,
            "gross_sales": gross_sales,
            "discounts": discounts,
            "refunds": refunds,
            "net_sales": net_sales,
            "cogs": cogs,
            "gross_profit": gross_profit,
            "operating_expenses": operating_expenses,
            "net_profit": net_profit,
            "purchases_total": purchases_total,
            "wastage_cost": wastage_cost,
            "is_estimated": is_estimated if order_count > 0 else False,
        }

    def get_daily_sales_series(self, date_from: str, date_to: str) -> List[Dict]:
        rows = self.db.fetch_all(
            """
            SELECT substr(created_at, 1, 10) AS sale_date,
                   COUNT(*) AS order_count,
                   COALESCE(SUM(total_amount - refunded_amount), 0) AS net_sales,
                   COALESCE(SUM(discount_amount), 0) AS discounts
            FROM orders
            WHERE status != 'Cancelled'
              AND substr(created_at, 1, 10) BETWEEN ? AND ?
            GROUP BY substr(created_at, 1, 10)
            ORDER BY sale_date ASC
            """,
            (date_from, date_to),
        )
        return [dict(r) for r in rows]

    def get_product_sales(self, date_from: str, date_to: str) -> List[Dict]:
        rows = self.db.fetch_all(
            """
            SELECT oi.product_name,
                   COALESCE(c.name, 'Uncategorized') AS category_name,
                   SUM(oi.quantity) AS qty_sold,
                   SUM(oi.line_total) AS revenue,
                   SUM(oi.unit_cost_snapshot * oi.quantity) AS est_cogs
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            LEFT JOIN products p ON p.id = oi.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE o.status != 'Cancelled'
              AND substr(o.created_at, 1, 10) BETWEEN ? AND ?
            GROUP BY oi.product_name, COALESCE(c.name, 'Uncategorized')
            ORDER BY revenue DESC, qty_sold DESC
            """,
            (date_from, date_to),
        )
        return [dict(r) for r in rows]

    def get_category_sales(self, date_from: str, date_to: str) -> List[Dict]:
        rows = self.db.fetch_all(
            """
            SELECT COALESCE(c.name, 'Uncategorized') AS category_name,
                   SUM(oi.quantity) AS qty_sold,
                   SUM(oi.line_total) AS revenue
            FROM order_items oi
            JOIN orders o ON o.id = oi.order_id
            LEFT JOIN products p ON p.id = oi.product_id
            LEFT JOIN categories c ON c.id = p.category_id
            WHERE o.status != 'Cancelled'
              AND substr(o.created_at, 1, 10) BETWEEN ? AND ?
            GROUP BY COALESCE(c.name, 'Uncategorized')
            ORDER BY revenue DESC
            """,
            (date_from, date_to),
        )
        return [dict(r) for r in rows]

    def get_payment_breakdown(self, date_from: str, date_to: str) -> Dict:
        rows = self.db.fetch_all(
            """
            SELECT p.payment_method,
                   SUM(p.amount_applied) AS net_amount,
                   SUM(CASE WHEN p.entry_type = 'PAYMENT' THEN p.amount_applied ELSE 0 END) AS collected,
                   SUM(CASE WHEN p.entry_type = 'REFUND' THEN ABS(p.amount_applied) ELSE 0 END) AS refunded,
                   COUNT(*) AS tx_count
            FROM payments p
            JOIN orders o ON o.id = p.order_id
            WHERE o.status != 'Cancelled'
              AND substr(p.paid_at, 1, 10) BETWEEN ? AND ?
            GROUP BY p.payment_method
            """,
            (date_from, date_to),
        )
        by_method = {m: 0.0 for m in PAYMENT_METHODS}
        details = []
        for r in rows:
            by_method[r["payment_method"]] = round(float(r["net_amount"] or 0.0), 2)
            details.append(dict(r))

        outstanding = round(
            float(
                self.db.fetch_scalar(
                    """
                    SELECT COALESCE(SUM(total_amount - paid_amount), 0)
                    FROM orders
                    WHERE status != 'Cancelled'
                      AND payment_status IN ('Unpaid', 'Partial')
                      AND substr(created_at, 1, 10) BETWEEN ? AND ?
                    """,
                    (date_from, date_to),
                    default=0.0,
                )
            ),
            2,
        )
        return {
            "by_method": by_method,
            "details": details,
            "outstanding": outstanding,
            "total_net": round(sum(by_method.values()), 2),
        }

    def get_outstanding_orders(self, date_from: str, date_to: str) -> List[Dict]:
        rows = self.db.fetch_all(
            """
            SELECT bill_number, order_type, customer_name, total_amount, paid_amount,
                   (total_amount - paid_amount) AS balance_due, payment_status, created_at
            FROM orders
            WHERE status != 'Cancelled'
              AND payment_status IN ('Unpaid', 'Partial')
              AND substr(created_at, 1, 10) BETWEEN ? AND ?
            ORDER BY created_at DESC
            """,
            (date_from, date_to),
        )
        return [dict(r) for r in rows]

    def get_expenses_by_category(self, date_from: str, date_to: str) -> List[Dict]:
        rows = self.db.fetch_all(
            """
            SELECT category, COUNT(*) AS count, SUM(amount) AS total
            FROM expenses
            WHERE expense_date BETWEEN ? AND ?
            GROUP BY category
            ORDER BY total DESC
            """,
            (date_from, date_to),
        )
        return [dict(r) for r in rows]

    def get_inventory_report(self, date_from: str, date_to: str) -> Dict:
        current = self.db.fetch_all(
            """
            SELECT name, unit, current_stock, min_stock_level, cost_per_unit,
                   ROUND(current_stock * cost_per_unit, 2) AS stock_value,
                   CASE WHEN current_stock <= min_stock_level THEN 1 ELSE 0 END AS is_low
            FROM ingredients
            WHERE is_active = 1
            ORDER BY is_low DESC, name ASC
            """
        )
        movements = self.db.fetch_all(
            """
            SELECT i.name AS ingredient_name, i.unit,
                   SUM(CASE WHEN sm.movement_type = 'PURCHASE' THEN sm.quantity_change ELSE 0 END) AS purchased,
                   SUM(CASE WHEN sm.movement_type = 'SALE_DEDUCTION' THEN ABS(sm.quantity_change) ELSE 0 END) AS consumed,
                   SUM(CASE WHEN sm.movement_type = 'SALE_REVERSAL' THEN sm.quantity_change ELSE 0 END) AS reversed,
                   SUM(CASE WHEN sm.movement_type = 'WASTAGE' THEN ABS(sm.quantity_change) ELSE 0 END) AS wasted,
                   SUM(CASE WHEN sm.movement_type = 'WASTAGE' THEN sm.total_cost ELSE 0 END) AS wastage_cost
            FROM stock_movements sm
            JOIN ingredients i ON i.id = sm.ingredient_id
            WHERE substr(sm.created_at, 1, 10) BETWEEN ? AND ?
            GROUP BY i.id, i.name, i.unit
            ORDER BY i.name ASC
            """,
            (date_from, date_to),
        )
        return {
            "current_stock": [dict(r) for r in current],
            "movement_summary": [dict(r) for r in movements],
            "total_inventory_value": round(
                sum(float(r["stock_value"] or 0.0) for r in current), 2
            ),
            "low_stock_count": sum(1 for r in current if r["is_low"]),
        }

    def get_today_quick_stats(self) -> Dict:
        t = today_str()
        return self.get_dashboard_summary(t, t)
