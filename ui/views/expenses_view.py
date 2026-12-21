"""Operating Expense Management view."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from config.app_config import EXPENSE_CATEGORIES, PAYMENT_METHODS, today_str
from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, make_button
from utils.formatting import format_currency, format_display_date


class ExpensesView(tk.Frame):
    """Track daily restaurant operating expenses separate from sales and purchases."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.cat_var = tk.StringVar(value="All")
        self.date_from_var = tk.StringVar()
        self.date_to_var = tk.StringVar()
        self.search_var = tk.StringVar()
        self.total_lbl_var = tk.StringVar()
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Expenses",
            "Track electricity, gas, rent, packaging, and other operating expenses (separate from sales & purchases)",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "+ Add Expense", lambda: self._open_form(None), variant="primary").pack(side="left", padx=(0, 6))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        fbar = Card(self, padx=12, pady=8)
        fbar.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(fbar.body, text="Category:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Combobox(fbar.body, textvariable=self.cat_var, values=("All",) + EXPENSE_CATEGORIES, state="readonly", width=18).pack(side="left", padx=(4, 10))
        tk.Label(fbar.body, text="From:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(fbar.body, textvariable=self.date_from_var, width=11).pack(side="left", padx=(4, 6))
        tk.Label(fbar.body, text="To:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(fbar.body, textvariable=self.date_to_var, width=11).pack(side="left", padx=(4, 8))
        tk.Label(fbar.body, text="Search:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(fbar.body, textvariable=self.search_var, width=16).pack(side="left", padx=(4, 8))
        make_button(fbar.body, "Filter", self.refresh, variant="primary", padx=10, pady=4).pack(side="left")
        tk.Label(fbar.body, textvariable=self.total_lbl_var, bg=COLORS["card"], fg=COLORS["danger"], font=FONTS["subheading"]).pack(side="right")

        tcard = Card(self, padx=8, pady=8)
        tcard.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        self.table = DataTable(
            tcard.body,
            [
                ("date", "Date", 105, "center"),
                ("cat", "Category", 180, "w"),
                ("amount", "Amount", 115, "e"),
                ("method", "Payment Method", 130, "center"),
                ("desc", "Description", 340, "w"),
            ],
            height=15,
            on_double_click=lambda eid: self._edit_by_id(int(eid)),
        )
        self.table.pack(fill="both", expand=True)

        abar = tk.Frame(self, bg=COLORS["bg"])
        abar.pack(fill="x", padx=18, pady=(0, 14))
        make_button(abar, "Edit Selected Expense", self._edit_selected, variant="accent").pack(side="left")

    def refresh(self) -> None:
        cat = None if self.cat_var.get() == "All" else self.cat_var.get()
        exps = self.ctx.expenses.list_expenses(
            date_from=self.date_from_var.get().strip() or None,
            date_to=self.date_to_var.get().strip() or None,
            category=cat,
            search=self.search_var.get(),
        )
        sym = self.ctx.currency()
        total = sum(float(e["amount"]) for e in exps)
        self.total_lbl_var.set(f"Total: {format_currency(total, sym)}")
        self.table.set_rows(
            [
                (
                    str(e["id"]),
                    (
                        format_display_date(e["expense_date"]),
                        e["category"],
                        format_currency(e["amount"], sym),
                        e["payment_method"],
                        e["description"],
                    ),
                    None,
                )
                for e in exps
            ]
        )

    def _edit_by_id(self, eid: int) -> None:
        exp = self.ctx.expenses.get_expense(eid)
        if exp:
            self._open_form(dict(exp))

    def _edit_selected(self) -> None:
        iid = self.table.selected_iid()
        if not iid:
            messagebox.showinfo("Select Expense", "Please select an expense first.", parent=self)
            return
        self._edit_by_id(int(iid))

    def _open_form(self, existing: Optional[dict]) -> None:
        dlg = tk.Toplevel(self)
        dlg.title("Edit Expense" if existing else "Add Expense")
        dlg.geometry("420x390")
        dlg.configure(bg=COLORS["bg"])
        dlg.transient(self)
        dlg.grab_set()

        cat_v = tk.StringVar(value=existing["category"] if existing else EXPENSE_CATEGORIES[0])
        amt_v = tk.StringVar(value=f"{float(existing['amount']):g}" if existing else "")
        date_v = tk.StringVar(value=existing["expense_date"] if existing else today_str())
        method_v = tk.StringVar(value=existing["payment_method"] if existing else "Cash")
        desc_v = tk.StringVar(value=existing["description"] if existing else "")

        body = tk.Frame(dlg, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Category *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Combobox(body, textvariable=cat_v, values=EXPENSE_CATEGORIES, state="readonly").pack(fill="x", pady=(2, 8))

        tk.Label(body, text=f"Amount ({self.ctx.currency()}) *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=amt_v).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Date (YYYY-MM-DD) *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=date_v).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Payment Method", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Combobox(body, textvariable=method_v, values=PAYMENT_METHODS, state="readonly").pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Description / Notes", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=desc_v).pack(fill="x", pady=(2, 12))

        def save() -> None:
            try:
                if existing:
                    self.ctx.expenses.update_expense(
                        int(existing["id"]), cat_v.get(), amt_v.get(), date_v.get(), method_v.get(), desc_v.get()
                    )
                else:
                    self.ctx.expenses.create_expense(
                        cat_v.get(), amt_v.get(), date_v.get(), method_v.get(), desc_v.get()
                    )
                self.refresh()
                dlg.destroy()
            except Exception as exc:
                messagebox.showerror("Validation Error", str(exc), parent=dlg)

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x")
        make_button(btns, "Cancel", dlg.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Save Expense", save, variant="primary").pack(side="right")
