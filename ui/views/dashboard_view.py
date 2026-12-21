"""Main business performance dashboard view."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Dict

from config.app_config import today_str
from ui.app import AppContext
from ui.charts import BarChart, HorizontalBarChart
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, ScrollableFrame, StatCard, make_button
from utils.formatting import format_currency, get_period_range
from utils.units import format_quantity


class DashboardView(tk.Frame):
    """Shows real-time sales, orders, payments, expenses, COGS, profits, charts & alerts."""

    def __init__(self, parent, ctx: AppContext, on_navigate: Callable[[str], None]) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.on_navigate = on_navigate
        self.period_var = tk.StringVar(value="daily")
        self.date_from_var = tk.StringVar(value=today_str())
        self.date_to_var = tk.StringVar(value=today_str())
        self._cards: Dict[str, StatCard] = {}
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Dashboard",
            "Live business overview from your local offline database",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(
            header.actions,
            "+ New POS Bill (Ctrl+N)",
            lambda: self.on_navigate("pos"),
            variant="primary",
        ).pack(side="left", padx=(0, 8))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        # Filter bar
        fbar = Card(self, padx=12, pady=8)
        fbar.pack(fill="x", padx=18, pady=(0, 10))
        for code, label in (("daily", "Today"), ("weekly", "Last 7 Days"), ("monthly", "This Month")):
            make_button(
                fbar.body,
                label,
                lambda c=code: self._set_period(c),
                variant="accent" if code == "daily" else "secondary",
                padx=10,
                pady=4,
            ).pack(side="left", padx=(0, 6))

        tk.Label(fbar.body, text="From:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left", padx=(14, 4))
        ttk.Entry(fbar.body, textvariable=self.date_from_var, width=12).pack(side="left")
        tk.Label(fbar.body, text="To:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left", padx=(8, 4))
        ttk.Entry(fbar.body, textvariable=self.date_to_var, width=12).pack(side="left")
        make_button(fbar.body, "Apply", self.refresh, variant="secondary", padx=10, pady=4).pack(side="left", padx=(8, 0))

        self.profit_note = tk.Label(
            fbar.body, text="", bg=COLORS["card"], fg=COLORS["warning"], font=FONTS["small_bold"]
        )
        self.profit_note.pack(side="right")

        scroll = ScrollableFrame(self)
        scroll.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        body = scroll.inner

        # KPI Grid (3 rows x 4 cols)
        kpi_grid = tk.Frame(body, bg=COLORS["bg"])
        kpi_grid.pack(fill="x", pady=(0, 12))
        for c in range(4):
            kpi_grid.grid_columnconfigure(c, weight=1, uniform="kpi")

        specs = [
            ("sales", "Total Net Sales", COLORS["primary"]),
            ("orders", "Total Orders", COLORS["accent"]),
            ("cash", "Cash Sales", COLORS["success"]),
            ("digital", "Digital Payments", COLORS["info"]),
            ("expenses", "Operating Expenses", COLORS["danger"]),
            ("cogs", "COGS (Ingredients)", "#7C3AED"),
            ("gross", "Gross Profit", COLORS["success"]),
            ("net", "Net Profit", COLORS["primary_hover"]),
            ("pending", "Pending / Preparing", COLORS["warning"]),
            ("ready", "Ready Orders", COLORS["success"]),
            ("low_stock", "Low-Stock Alerts", COLORS["danger"]),
            ("discounts", "Discounts / Refunds", COLORS["text_muted"]),
        ]
        for idx, (key, label, accent) in enumerate(specs):
            r, c = divmod(idx, 4)
            card = StatCard(kpi_grid, label, "—", "", accent=accent)
            card.grid(row=r, column=c, sticky="nsew", padx=4, pady=4)
            self._cards[key] = card

        # Charts row
        charts_row = tk.Frame(body, bg=COLORS["bg"])
        charts_row.pack(fill="x", pady=(0, 12))
        charts_row.grid_columnconfigure(0, weight=1, uniform="ch")
        charts_row.grid_columnconfigure(1, weight=1, uniform="ch")

        sales_card = Card(charts_row, padx=8, pady=8)
        sales_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.sales_chart = BarChart(sales_card.body, title="Sales Overview", bar_color=COLORS["primary"])
        self.sales_chart.pack(fill="both", expand=True)

        exp_card = Card(charts_row, padx=8, pady=8)
        exp_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        self.expense_chart = HorizontalBarChart(exp_card.body, title="Expenses by Category", bar_color=COLORS["danger"])
        self.expense_chart.pack(fill="both", expand=True)

        # Bottom row: Best Sellers chart + Low Stock table
        bottom_row = tk.Frame(body, bg=COLORS["bg"])
        bottom_row.pack(fill="x")
        bottom_row.grid_columnconfigure(0, weight=1, uniform="bt")
        bottom_row.grid_columnconfigure(1, weight=1, uniform="bt")

        top_card = Card(bottom_row, padx=8, pady=8)
        top_card.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.top_chart = HorizontalBarChart(top_card.body, title="Best-Selling Products", bar_color=COLORS["accent"])
        self.top_chart.pack(fill="both", expand=True)

        low_card = Card(bottom_row, padx=10, pady=10)
        low_card.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        tk.Label(
            low_card.body,
            text="Low-Stock Ingredients",
            font=FONTS["subheading"],
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(anchor="w", pady=(0, 6))
        self.low_table = DataTable(
            low_card.body,
            [
                ("name", "Ingredient", 150, "w"),
                ("current", "Current", 90, "e"),
                ("min", "Minimum", 90, "e"),
            ],
            height=6,
        )
        self.low_table.pack(fill="both", expand=True)

    def _set_period(self, period: str) -> None:
        self.period_var.set(period)
        start, end = get_period_range(period)
        self.date_from_var.set(start)
        self.date_to_var.set(end)
        self.refresh()

    def refresh(self) -> None:
        sym = self.ctx.currency()
        try:
            d_from = self.date_from_var.get().strip() or today_str()
            d_to = self.date_to_var.get().strip() or d_from
            data = self.ctx.reports.get_dashboard_summary(d_from, d_to)
        except Exception as exc:
            messagebox.showerror("Dashboard Error", str(exc), parent=self)
            return

        est_tag = " (Est.)" if data["profit_is_estimated"] else ""
        self.profit_note.configure(
            text="Note: Profit is estimated — add recipes & ingredient costs for exact COGS."
            if data["profit_is_estimated"]
            else ""
        )

        self._cards["sales"].update_data(
            format_currency(data["total_sales"], sym),
            f"Gross: {format_currency(data['gross_sales'], sym)}",
        )
        self._cards["orders"].update_data(
            str(data["total_orders"]),
            f"{d_from} to {d_to}" if d_from != d_to else d_from,
        )
        self._cards["cash"].update_data(format_currency(data["cash_sales"], sym), "Cash collected")
        self._cards["digital"].update_data(format_currency(data["digital_sales"], sym), "JazzCash / Easypaisa / Bank")
        self._cards["expenses"].update_data(format_currency(data["expenses"], sym), "Operating expenses")
        self._cards["cogs"].update_data(
            format_currency(data["cogs"], sym),
            "Estimated ingredient cost" if data["profit_is_estimated"] else "Recipe-based COGS",
        )
        self._cards["gross"].update_data(
            format_currency(data["gross_profit"], sym),
            f"Net Sales - COGS{est_tag}",
        )
        self._cards["net"].update_data(
            format_currency(data["net_profit"], sym),
            f"Gross Profit - Expenses{est_tag}",
        )
        self._cards["pending"].update_data(str(data["pending_orders"]), "Pending / Preparing now")
        self._cards["ready"].update_data(str(data["ready_orders"]), "Ready to serve / collect")
        self._cards["low_stock"].update_data(str(len(data["low_stock"])), "Items at or below minimum")
        self._cards["discounts"].update_data(
            format_currency(data["discounts"] + data["refunds"], sym),
            f"Disc: {format_currency(data['discounts'], sym)} | Ref: {format_currency(data['refunds'], sym)}",
        )

        self.sales_chart.set_data(
            [(r["sale_date"], float(r["net_sales"] or 0)) for r in data["daily_sales"]],
            title=f"Daily Net Sales ({sym})",
        )
        self.expense_chart.set_data(
            [(r["category"], float(r["total"] or 0)) for r in data["expense_by_category"]],
            title="Expenses by Category",
        )
        self.expense_chart.value_prefix = f"{sym} "

        self.top_chart.set_data(
            [(r["product_name"], float(r["revenue"] or 0)) for r in data["top_products"]],
            title="Best-Selling Products (Revenue)",
        )
        self.top_chart.value_prefix = f"{sym} "

        low_rows = [
            (
                str(item["id"]),
                (
                    item["name"],
                    format_quantity(item["current_stock"], item["unit"]),
                    format_quantity(item["min_stock_level"], item["unit"]),
                ),
                "low",
            )
            for item in data["low_stock"]
        ]
        self.low_table.set_rows(low_rows)
