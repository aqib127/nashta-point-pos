"""Comprehensive Sales, Payments, Expenses, Inventory & Profit/Loss Reports view."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import List, Sequence

from config.app_config import today_str
from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, StatCard, make_button
from utils.formatting import (
    export_rows_to_csv,
    export_rows_to_excel,
    format_currency,
    format_display_date,
    get_period_range,
)
from utils.units import format_quantity


class ReportsView(tk.Frame):
    """Multi-tab reporting center with date filters and CSV/Excel exports."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        start, end = get_period_range("monthly")
        self.date_from_var = tk.StringVar(value=start)
        self.date_to_var = tk.StringVar(value=end)
        self._current_export = ("Report", [], [])
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Reports & Analytics",
            "Sales, payment-wise, expense, inventory, and Profit & Loss reports with CSV / Excel export",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "Export CSV", self._export_csv, variant="secondary").pack(side="left", padx=(0, 6))
        make_button(header.actions, "Export Excel", self._export_excel, variant="accent").pack(side="left")

        fbar = Card(self, padx=12, pady=8)
        fbar.pack(fill="x", padx=18, pady=(0, 10))
        for code, lbl in (("daily", "Today"), ("weekly", "Last 7 Days"), ("monthly", "This Month")):
            make_button(fbar.body, lbl, lambda c=code: self._set_period(c), variant="secondary", padx=10, pady=4).pack(
                side="left", padx=(0, 6)
            )
        tk.Label(fbar.body, text="From:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left", padx=(12, 4))
        ttk.Entry(fbar.body, textvariable=self.date_from_var, width=12).pack(side="left")
        tk.Label(fbar.body, text="To:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left", padx=(8, 4))
        ttk.Entry(fbar.body, textvariable=self.date_to_var, width=12).pack(side="left")
        make_button(fbar.body, "Generate Report", self.refresh, variant="primary", padx=10, pady=4).pack(side="left", padx=(8, 0))

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=18, pady=(0, 14))
        self.nb.bind("<<NotebookTabChanged>>", lambda _e: self._sync_export_target())

        # Tab 1: Profit & Loss
        pnl_tab = tk.Frame(self.nb, bg=COLORS["bg"])
        self.nb.add(pnl_tab, text="Profit & Loss")
        self.pnl_cards_frame = tk.Frame(pnl_tab, bg=COLORS["bg"])
        self.pnl_cards_frame.pack(fill="x", padx=6, pady=8)
        for c in range(4):
            self.pnl_cards_frame.grid_columnconfigure(c, weight=1, uniform="pnl")
        self.pnl_net_sales_card = StatCard(self.pnl_cards_frame, "Net Sales", "—", "Gross - Discounts - Refunds", COLORS["primary"])
        self.pnl_net_sales_card.grid(row=0, column=0, sticky="nsew", padx=4)
        self.pnl_cogs_card = StatCard(self.pnl_cards_frame, "COGS (Ingredients)", "—", "Consumed by sold items", "#7C3AED")
        self.pnl_cogs_card.grid(row=0, column=1, sticky="nsew", padx=4)
        self.pnl_gross_card = StatCard(self.pnl_cards_frame, "Gross Profit", "—", "Net Sales - COGS", COLORS["success"])
        self.pnl_gross_card.grid(row=0, column=2, sticky="nsew", padx=4)
        self.pnl_net_card = StatCard(self.pnl_cards_frame, "Net Profit", "—", "Gross Profit - Expenses", COLORS["accent"])
        self.pnl_net_card.grid(row=0, column=3, sticky="nsew", padx=4)

        self.pnl_note_var = tk.StringVar()
        tk.Label(pnl_tab, textvariable=self.pnl_note_var, bg=COLORS["bg"], fg=COLORS["warning"], font=FONTS["small_bold"], wraplength=900, justify="left").pack(anchor="w", padx=10, pady=(0, 6))

        pnl_card = Card(pnl_tab, padx=8, pady=8)
        pnl_card.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.pnl_table = DataTable(
            pnl_card.body,
            [("metric", "Line Item", 300, "w"), ("amount", "Amount", 160, "e"), ("note", "Calculation Note", 380, "w")],
            height=11,
        )
        self.pnl_table.pack(fill="both", expand=True)

        # Tab 2: Sales (Product & Category)
        sales_tab = tk.Frame(self.nb, bg=COLORS["bg"])
        self.nb.add(sales_tab, text="Sales Reports")
        scard = Card(sales_tab, padx=8, pady=8)
        scard.pack(fill="both", expand=True, padx=6, pady=8)
        self.sales_table = DataTable(
            scard.body,
            [
                ("product", "Product", 220, "w"),
                ("cat", "Category", 180, "w"),
                ("qty", "Qty Sold", 90, "e"),
                ("rev", "Revenue", 130, "e"),
                ("cogs", "Est. COGS", 120, "e"),
            ],
            height=15,
        )
        self.sales_table.pack(fill="both", expand=True)

        # Tab 3: Payments
        pay_tab = tk.Frame(self.nb, bg=COLORS["bg"])
        self.nb.add(pay_tab, text="Payment Reports")
        self.pay_summary_var = tk.StringVar()
        tk.Label(pay_tab, textvariable=self.pay_summary_var, bg=COLORS["bg"], fg=COLORS["accent"], font=FONTS["subheading"]).pack(anchor="w", padx=10, pady=(8, 4))
        pcard = Card(pay_tab, padx=8, pady=8)
        pcard.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.pay_table = DataTable(
            pcard.body,
            [
                ("method", "Payment Method", 180, "w"),
                ("tx", "Transactions", 100, "center"),
                ("collected", "Collected", 130, "e"),
                ("refunded", "Refunded", 120, "e"),
                ("net", "Net Received", 130, "e"),
            ],
            height=7,
        )
        self.pay_table.pack(fill="x", pady=(0, 8))
        tk.Label(pcard.body, text="Outstanding (Unpaid / Partial) Orders", font=FONTS["small_bold"], bg=COLORS["card"]).pack(anchor="w", pady=(4, 4))
        self.out_table = DataTable(
            pcard.body,
            [
                ("bill", "Bill No.", 110, "w"),
                ("type", "Type", 95, "center"),
                ("cust", "Customer", 140, "w"),
                ("total", "Total", 100, "e"),
                ("paid", "Paid", 100, "e"),
                ("due", "Balance Due", 110, "e"),
                ("date", "Date", 110, "center"),
            ],
            height=6,
        )
        self.out_table.pack(fill="both", expand=True)

        # Tab 4: Expenses
        exp_tab = tk.Frame(self.nb, bg=COLORS["bg"])
        self.nb.add(exp_tab, text="Expense Reports")
        ecard = Card(exp_tab, padx=8, pady=8)
        ecard.pack(fill="both", expand=True, padx=6, pady=8)
        self.exp_table = DataTable(
            ecard.body,
            [("cat", "Expense Category", 260, "w"), ("count", "Entries", 100, "center"), ("total", "Total Amount", 160, "e")],
            height=15,
        )
        self.exp_table.pack(fill="both", expand=True)

        # Tab 5: Inventory
        inv_tab = tk.Frame(self.nb, bg=COLORS["bg"])
        self.nb.add(inv_tab, text="Inventory Reports")
        self.inv_summary_var = tk.StringVar()
        tk.Label(inv_tab, textvariable=self.inv_summary_var, bg=COLORS["bg"], fg=COLORS["accent"], font=FONTS["subheading"]).pack(anchor="w", padx=10, pady=(8, 4))
        icard = Card(inv_tab, padx=8, pady=8)
        icard.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.inv_table = DataTable(
            icard.body,
            [
                ("ing", "Ingredient", 180, "w"),
                ("cur", "Current Stock", 110, "e"),
                ("min", "Min Level", 100, "e"),
                ("val", "Stock Value", 115, "e"),
                ("low", "Alert", 80, "center"),
            ],
            height=13,
        )
        self.inv_table.pack(fill="both", expand=True)

        self._export_datasets = {}

    def _set_period(self, period: str) -> None:
        s, e = get_period_range(period)
        self.date_from_var.set(s)
        self.date_to_var.set(e)
        self.refresh()

    def refresh(self) -> None:
        d_from = self.date_from_var.get().strip() or today_str()
        d_to = self.date_to_var.get().strip() or d_from
        sym = self.ctx.currency()

        # 1. P&L
        pnl = self.ctx.reports.get_profit_and_loss(d_from, d_to)
        est_suffix = " (Estimated)" if pnl["is_estimated"] else ""
        self.pnl_net_sales_card.update_data(format_currency(pnl["net_sales"], sym), f"{pnl['order_count']} non-cancelled orders")
        self.pnl_cogs_card.update_data(format_currency(pnl["cogs"], sym), f"Ingredient cost{est_suffix}")
        self.pnl_gross_card.update_data(format_currency(pnl["gross_profit"], sym), f"Net Sales − COGS{est_suffix}")
        self.pnl_net_card.update_data(format_currency(pnl["net_profit"], sym), f"Gross Profit − Expenses{est_suffix}")
        self.pnl_note_var.set(
            "⚠ Note: One or more sold items lacked a complete recipe or ingredient cost. Profit figures are ESTIMATED. "
            "Ingredient purchases are tracked separately and NOT deducted immediately as expenses."
            if pnl["is_estimated"]
            else "Ingredient purchases are tracked separately from operating expenses to avoid double-counting."
        )
        pnl_rows = [
            ("Gross Sales (incl. tax & charges)", pnl["gross_sales"], "Before discounts and refunds"),
            ("Less: Discounts", -pnl["discounts"], "Bill discounts given"),
            ("Less: Refunds", -pnl["refunds"], "Authorized customer refunds"),
            ("Net Sales", pnl["net_sales"], "Gross Sales − Discounts − Refunds"),
            ("Less: Cost of Goods Sold (COGS)", -pnl["cogs"], f"Cost of ingredients consumed by sold products{est_suffix}"),
            ("Gross Profit", pnl["gross_profit"], f"Net Sales − COGS{est_suffix}"),
            ("Less: Operating Expenses", -pnl["operating_expenses"], "Electricity, gas, rent, etc."),
            ("Net Profit", pnl["net_profit"], f"Gross Profit − Operating Expenses{est_suffix}"),
            ("Reference: Ingredient Purchases (Not Expense)", pnl["purchases_total"], "Capitalized into inventory stock"),
            ("Reference: Recorded Wastage Cost", pnl["wastage_cost"], "Tracked via inventory wastage logs"),
        ]
        self.pnl_table.set_rows(
            [
                (str(i), (m, format_currency(a, sym), n), "ok" if m in ("Net Sales", "Gross Profit", "Net Profit") else None)
                for i, (m, a, n) in enumerate(pnl_rows)
            ]
        )
        self._export_datasets[0] = ("profit_and_loss", ["Line Item", "Amount", "Note"], [[m, a, n] for m, a, n in pnl_rows])

        # 2. Product Sales
        psales = self.ctx.reports.get_product_sales(d_from, d_to)
        self.sales_table.set_rows(
            [
                (
                    str(i),
                    (
                        r["product_name"],
                        r["category_name"],
                        f"{float(r['qty_sold']):g}",
                        format_currency(r["revenue"], sym),
                        format_currency(r["est_cogs"], sym),
                    ),
                    None,
                )
                for i, r in enumerate(psales)
            ]
        )
        self._export_datasets[1] = (
            "product_sales",
            ["Product", "Category", "Qty Sold", "Revenue", "Estimated COGS"],
            [[r["product_name"], r["category_name"], r["qty_sold"], r["revenue"], r["est_cogs"]] for r in psales],
        )

        # 3. Payments
        pbreak = self.ctx.reports.get_payment_breakdown(d_from, d_to)
        self.pay_summary_var.set(
            f"Net Collected: {format_currency(pbreak['total_net'], sym)}   •   Outstanding Balances: {format_currency(pbreak['outstanding'], sym)}"
        )
        self.pay_table.set_rows(
            [
                (
                    str(i),
                    (
                        d["payment_method"],
                        d["tx_count"],
                        format_currency(d["collected"], sym),
                        format_currency(d["refunded"], sym),
                        format_currency(d["net_amount"], sym),
                    ),
                    None,
                )
                for i, d in enumerate(pbreak["details"])
            ]
        )
        out_orders = self.ctx.reports.get_outstanding_orders(d_from, d_to)
        self.out_table.set_rows(
            [
                (
                    str(i),
                    (
                        o["bill_number"],
                        o["order_type"],
                        o["customer_name"] or "—",
                        format_currency(o["total_amount"], sym),
                        format_currency(o["paid_amount"], sym),
                        format_currency(o["balance_due"], sym),
                        format_display_date(o["created_at"]),
                    ),
                    "warn",
                )
                for i, o in enumerate(out_orders)
            ]
        )
        self._export_datasets[2] = (
            "payment_report",
            ["Payment Method", "Transactions", "Collected", "Refunded", "Net Received"],
            [[d["payment_method"], d["tx_count"], d["collected"], d["refunded"], d["net_amount"]] for d in pbreak["details"]],
        )

        # 4. Expenses
        exps = self.ctx.reports.get_expenses_by_category(d_from, d_to)
        self.exp_table.set_rows(
            [
                (str(i), (e["category"], e["count"], format_currency(e["total"], sym)), None)
                for i, e in enumerate(exps)
            ]
        )
        self._export_datasets[3] = (
            "expense_report",
            ["Category", "Entries", "Total"],
            [[e["category"], e["count"], e["total"]] for e in exps],
        )

        # 5. Inventory
        inv = self.ctx.reports.get_inventory_report(d_from, d_to)
        self.inv_summary_var.set(
            f"Total Inventory Value: {format_currency(inv['total_inventory_value'], sym)}   •   Low-Stock Items: {inv['low_stock_count']}"
        )
        self.inv_table.set_rows(
            [
                (
                    str(i),
                    (
                        r["name"],
                        format_quantity(r["current_stock"], r["unit"]),
                        format_quantity(r["min_stock_level"], r["unit"]),
                        format_currency(r["stock_value"], sym),
                        "LOW" if r["is_low"] else "OK",
                    ),
                    "low" if r["is_low"] else None,
                )
                for i, r in enumerate(inv["current_stock"])
            ]
        )
        self._export_datasets[4] = (
            "inventory_report",
            ["Ingredient", "Unit", "Current Stock", "Min Level", "Cost/Unit", "Stock Value"],
            [[r["name"], r["unit"], r["current_stock"], r["min_stock_level"], r["cost_per_unit"], r["stock_value"]] for r in inv["current_stock"]],
        )
        self._sync_export_target()

    def _sync_export_target(self) -> None:
        idx = self.nb.index(self.nb.select())
        self._current_export = self._export_datasets.get(idx, ("report", [], []))

    def _export_csv(self) -> None:
        name, headers, rows = self._current_export
        if not headers:
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Export Report as CSV",
            defaultextension=".csv",
            initialfile=f"{name}_{self.date_from_var.get()}_{self.date_to_var.get()}.csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if not path:
            return
        try:
            saved = export_rows_to_csv(path, headers, rows)
            messagebox.showinfo("Export Complete", f"Saved CSV report to:\n{saved}", parent=self)
        except Exception as exc:
            messagebox.showerror("Export Failed", str(exc), parent=self)

    def _export_excel(self) -> None:
        name, headers, rows = self._current_export
        if not headers:
            return
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Export Report as Excel",
            defaultextension=".xlsx",
            initialfile=f"{name}_{self.date_from_var.get()}_{self.date_to_var.get()}.xlsx",
            filetypes=[("Excel Workbook", "*.xlsx"), ("CSV fallback", "*.csv")],
        )
        if not path:
            return
        try:
            saved, fmt = export_rows_to_excel(path, name, headers, rows)
            extra = (
                "\n(Note: openpyxl is not installed, so an Excel-friendly CSV file was saved instead.)"
                if fmt == "csv"
                else ""
            )
            messagebox.showinfo("Export Complete", f"Saved report to:\n{saved}{extra}", parent=self)
        except Exception as exc:
            messagebox.showerror("Export Failed", str(exc), parent=self)
