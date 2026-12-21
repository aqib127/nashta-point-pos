"""Ingredient Purchases view (with supplier link, stock confirmation, and payment tracking)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, List, Optional

from config.app_config import PAYMENT_METHODS, PURCHASE_PAYMENT_STATUSES, today_str
from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, make_button
from utils.formatting import format_currency, format_display_date
from utils.units import compatible_units
from utils.validators import parse_non_negative_float, parse_positive_float


class PurchasesView(tk.Frame):
    """Record ingredient purchases, confirm stock-in, and settle supplier dues."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.status_filter_var = tk.StringVar(value="All")
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Purchases",
            "Record ingredient purchases from suppliers; confirmed purchases automatically update inventory & average cost",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "+ New Purchase", self._open_new_purchase, variant="primary").pack(side="left", padx=(0, 6))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        fbar = Card(self, padx=12, pady=8)
        fbar.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(fbar.body, text="Payment Status:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Combobox(
            fbar.body,
            textvariable=self.status_filter_var,
            values=("All",) + PURCHASE_PAYMENT_STATUSES,
            state="readonly",
            width=14,
        ).pack(side="left", padx=(6, 8))
        make_button(fbar.body, "Filter", self.refresh, variant="primary", padx=10, pady=4).pack(side="left")

        tcard = Card(self, padx=8, pady=8)
        tcard.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        self.table = DataTable(
            tcard.body,
            [
                ("po", "PO No.", 105, "w"),
                ("date", "Date", 100, "center"),
                ("supplier", "Supplier", 170, "w"),
                ("items", "Items", 60, "center"),
                ("total", "Total", 105, "e"),
                ("paid", "Paid", 105, "e"),
                ("status", "Payment", 90, "center"),
                ("stock", "Stock Added", 100, "center"),
            ],
            height=15,
            on_double_click=lambda pid: self._show_details(int(pid)),
        )
        self.table.pack(fill="both", expand=True)

        abar = tk.Frame(self, bg=COLORS["bg"])
        abar.pack(fill="x", padx=18, pady=(0, 14))
        make_button(abar, "View Items", self._view_selected, variant="accent").pack(side="left", padx=(0, 6))
        make_button(abar, "Confirm Stock Update", self._confirm_stock_selected, variant="primary").pack(side="left", padx=(0, 6))
        make_button(abar, "Record Payment", self._pay_selected, variant="success").pack(side="left")

    def refresh(self) -> None:
        st = None if self.status_filter_var.get() == "All" else self.status_filter_var.get()
        purchases = self.ctx.purchases.list_purchases(payment_status=st)
        sym = self.ctx.currency()
        rows = []
        for p in purchases:
            tag = "warn" if p["payment_status"] in ("Unpaid", "Partial") else None
            rows.append(
                (
                    str(p["id"]),
                    (
                        p["purchase_number"],
                        format_display_date(p["purchase_date"]),
                        p["supplier_name"],
                        p["item_count"],
                        format_currency(p["total_amount"], sym),
                        format_currency(p["paid_amount"], sym),
                        p["payment_status"],
                        "Yes" if p["stock_updated"] else "Pending",
                    ),
                    tag,
                )
            )
        self.table.set_rows(rows)

    def _selected_id(self) -> Optional[int]:
        iid = self.table.selected_iid()
        if not iid:
            messagebox.showinfo("Select Purchase", "Please select a purchase first.", parent=self)
            return None
        return int(iid)

    def _show_details(self, pid: int) -> None:
        pu = self.ctx.purchases.get_purchase_details(pid)
        if not pu:
            return
        sym = self.ctx.currency()
        lines = [
            f"PO: {pu['purchase_number']} | Date: {format_display_date(pu['purchase_date'])}",
            f"Supplier: {pu['supplier_name']} | Status: {pu['payment_status']} | Stock Updated: {'Yes' if pu['stock_updated'] else 'No'}",
            f"Total: {format_currency(pu['total_amount'], sym)} | Paid: {format_currency(pu['paid_amount'], sym)}",
            "-" * 42,
        ]
        for it in pu["items"]:
            lines.append(
                f"- {it['ingredient_name']}: {float(it['quantity']):g} {it['unit']} × {format_currency(it['unit_cost'], sym, 2)} = {format_currency(it['line_total'], sym)}"
            )
        if pu.get("notes"):
            lines.append("-" * 42)
            lines.append(f"Notes: {pu['notes']}")
        messagebox.showinfo("Purchase Details", "\n".join(lines), parent=self)

    def _view_selected(self) -> None:
        pid = self._selected_id()
        if pid:
            self._show_details(pid)

    def _confirm_stock_selected(self) -> None:
        pid = self._selected_id()
        if not pid:
            return
        try:
            self.ctx.purchases.confirm_stock_update(pid)
            messagebox.showinfo("Stock Updated", "Ingredient inventory has been updated.", parent=self)
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _pay_selected(self) -> None:
        pid = self._selected_id()
        if not pid:
            return
        pu = self.ctx.purchases.get_purchase_details(pid)
        if not pu:
            return
        rem = round(float(pu["total_amount"]) - float(pu["paid_amount"]), 2)
        if rem <= 0.01:
            messagebox.showinfo("Already Paid", "This purchase is already fully paid.", parent=self)
            return

        dlg = tk.Toplevel(self)
        dlg.title(f"Pay Purchase — {pu['purchase_number']}")
        dlg.geometry("360x220")
        dlg.configure(bg=COLORS["bg"])
        dlg.transient(self)
        dlg.grab_set()
        amt_v = tk.StringVar(value=f"{rem:g}")
        m_v = tk.StringVar(value="Cash")
        body = tk.Frame(dlg, bg=COLORS["bg"], padx=16, pady=12)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=f"Balance Due: {format_currency(rem, self.ctx.currency())}", font=FONTS["subheading"], bg=COLORS["bg"]).pack(anchor="w", pady=(0, 8))
        tk.Label(body, text="Method:", bg=COLORS["bg"]).pack(anchor="w")
        ttk.Combobox(body, textvariable=m_v, values=PAYMENT_METHODS, state="readonly").pack(fill="x", pady=(2, 6))
        tk.Label(body, text="Amount:", bg=COLORS["bg"]).pack(anchor="w")
        ttk.Entry(body, textvariable=amt_v).pack(fill="x", pady=(2, 10))

        def save() -> None:
            try:
                self.ctx.purchases.record_purchase_payment(pid, amt_v.get(), m_v.get())
                self.refresh()
                dlg.destroy()
            except Exception as exc:
                messagebox.showerror("Error", str(exc), parent=dlg)

        make_button(body, "Record Payment", save, variant="success").pack(fill="x")

    def _open_new_purchase(self) -> None:
        ings = self.ctx.inventory.list_ingredients(active_only=True)
        if not ings:
            messagebox.showwarning("No Ingredients", "Add ingredients in Inventory before recording purchases.", parent=self)
            return
        NewPurchaseDialog(self, self.ctx, ings, on_saved=self.refresh)


class NewPurchaseDialog(tk.Toplevel):
    def __init__(self, parent, ctx: AppContext, ingredients, on_saved) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.on_saved = on_saved
        self.title("Record New Ingredient Purchase")
        self.geometry("700x560")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.grab_set()

        self._lines: List[Dict] = []
        suppliers = ctx.suppliers.list_suppliers(active_only=True)
        self.sup_map: Dict[str, Optional[int]] = {"Walk-in / General": None}
        for s in suppliers:
            self.sup_map[s["name"]] = int(s["id"])
        self.ing_map: Dict[str, Dict] = {f"{i['name']} ({i['unit']})": dict(i) for i in ingredients}

        self.sup_var = tk.StringVar(value="Walk-in / General")
        self.date_var = tk.StringVar(value=today_str())
        self.method_var = tk.StringVar(value="Cash")
        self.status_var = tk.StringVar(value="Paid")
        self.paid_var = tk.StringVar(value="0")
        self.confirm_stock_var = tk.BooleanVar(value=True)
        self.notes_var = tk.StringVar()

        self.ing_var = tk.StringVar(value=next(iter(self.ing_map.keys())))
        self.qty_var = tk.StringVar()
        self.unit_var = tk.StringVar()
        self.cost_var = tk.StringVar()
        self.total_lbl_var = tk.StringVar(value=f"Total: {format_currency(0, ctx.currency())}")

        body = tk.Frame(self, bg=COLORS["bg"], padx=14, pady=12)
        body.pack(fill="both", expand=True)

        top = Card(body, padx=10, pady=8)
        top.pack(fill="x", pady=(0, 8))
        tk.Label(top.body, text="Supplier:", bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=0, column=0, sticky="w", padx=4, pady=3)
        ttk.Combobox(top.body, textvariable=self.sup_var, values=list(self.sup_map.keys()), state="readonly", width=22).grid(row=0, column=1, sticky="ew", padx=4, pady=3)
        tk.Label(top.body, text="Date (YYYY-MM-DD):", bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=0, column=2, sticky="w", padx=8, pady=3)
        ttk.Entry(top.body, textvariable=self.date_var, width=14).grid(row=0, column=3, sticky="w", padx=4, pady=3)

        tk.Label(top.body, text="Payment Method:", bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=1, column=0, sticky="w", padx=4, pady=3)
        ttk.Combobox(top.body, textvariable=self.method_var, values=PAYMENT_METHODS, state="readonly", width=22).grid(row=1, column=1, sticky="ew", padx=4, pady=3)
        tk.Label(top.body, text="Payment Status:", bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=1, column=2, sticky="w", padx=8, pady=3)
        ttk.Combobox(top.body, textvariable=self.status_var, values=PURCHASE_PAYMENT_STATUSES, state="readonly", width=12).grid(row=1, column=3, sticky="w", padx=4, pady=3)

        # Add line item bar
        add_bar = tk.Frame(body, bg=COLORS["card_alt"], padx=8, pady=8, highlightbackground=COLORS["border"], highlightthickness=1)
        add_bar.pack(fill="x", pady=(0, 8))
        self.ing_combo = ttk.Combobox(add_bar, textvariable=self.ing_var, values=list(self.ing_map.keys()), state="readonly", width=20)
        self.ing_combo.pack(side="left", padx=(0, 6))
        self.ing_combo.bind("<<ComboboxSelected>>", self._on_pick_ing)
        tk.Label(add_bar, text="Qty:", bg=COLORS["card_alt"]).pack(side="left")
        ttk.Entry(add_bar, textvariable=self.qty_var, width=7).pack(side="left", padx=(2, 6))
        self.unit_combo = ttk.Combobox(add_bar, textvariable=self.unit_var, state="readonly", width=7)
        self.unit_combo.pack(side="left", padx=(0, 6))
        tk.Label(add_bar, text="Unit Cost:", bg=COLORS["card_alt"]).pack(side="left")
        ttk.Entry(add_bar, textvariable=self.cost_var, width=9).pack(side="left", padx=(2, 6))
        make_button(add_bar, "+ Add", self._add_line, variant="accent", padx=10, pady=3).pack(side="left")

        self.table = DataTable(
            body,
            [
                ("ing", "Ingredient", 190, "w"),
                ("qty", "Qty", 80, "e"),
                ("unit", "Unit", 70, "center"),
                ("cost", "Unit Cost", 100, "e"),
                ("total", "Line Total", 110, "e"),
            ],
            height=9,
        )
        self.table.pack(fill="both", expand=True, pady=(0, 8))

        bot = tk.Frame(body, bg=COLORS["bg"])
        bot.pack(fill="x", pady=(0, 6))
        tk.Label(bot, textvariable=self.total_lbl_var, font=FONTS["heading"], bg=COLORS["bg"], fg=COLORS["primary_hover"]).pack(side="left")
        tk.Label(bot, text="Partial Paid Amt:", bg=COLORS["bg"]).pack(side="right", padx=(0, 4))
        ttk.Entry(bot, textvariable=self.paid_var, width=10).pack(side="right", padx=(0, 12))

        tk.Label(body, text="Notes:", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.notes_var).pack(fill="x", pady=(2, 6))
        ttk.Checkbutton(body, text="Confirm and add quantities to ingredient inventory now", variable=self.confirm_stock_var).pack(anchor="w", pady=(0, 10))

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x")
        make_button(btns, "Remove Line", self._remove_line, variant="secondary").pack(side="left")
        make_button(btns, "Cancel", self.destroy, variant="secondary").pack(side="right")
        make_button(btns, "Save Purchase", self._save, variant="success").pack(side="right", padx=(0, 8))

        self._on_pick_ing()

    def _on_pick_ing(self, _e=None) -> None:
        ing = self.ing_map.get(self.ing_var.get())
        if ing:
            self.unit_combo["values"] = compatible_units(ing["unit"])
            self.unit_var.set(ing["unit"])
            self.cost_var.set(f"{float(ing['cost_per_unit']):g}")

    def _add_line(self) -> None:
        ing = self.ing_map.get(self.ing_var.get())
        if not ing:
            return
        try:
            qty = parse_positive_float(self.qty_var.get(), "Quantity")
            cost = parse_non_negative_float(self.cost_var.get(), "Unit cost")
        except Exception as exc:
            messagebox.showerror("Invalid Line", str(exc), parent=self)
            return
        self._lines.append(
            {
                "ingredient_id": int(ing["id"]),
                "ingredient_name": ing["name"],
                "quantity": qty,
                "unit": self.unit_var.get(),
                "unit_cost": cost,
                "line_total": round(qty * cost, 2),
            }
        )
        self.qty_var.set("")
        self._render()

    def _remove_line(self) -> None:
        iid = self.table.selected_iid()
        if iid:
            idx = int(iid)
            if 0 <= idx < len(self._lines):
                self._lines.pop(idx)
                self._render()

    def _render(self) -> None:
        sym = self.ctx.currency()
        rows = [
            (
                str(idx),
                (
                    ln["ingredient_name"],
                    f"{ln['quantity']:g}",
                    ln["unit"],
                    format_currency(ln["unit_cost"], sym, 2),
                    format_currency(ln["line_total"], sym),
                ),
                None,
            )
            for idx, ln in enumerate(self._lines)
        ]
        self.table.set_rows(rows)
        total = sum(ln["line_total"] for ln in self._lines)
        self.total_lbl_var.set(f"Total: {format_currency(total, sym)}")

    def _save(self) -> None:
        try:
            self.ctx.purchases.create_purchase(
                items=self._lines,
                supplier_id=self.sup_map.get(self.sup_var.get()),
                purchase_date=self.date_var.get(),
                payment_method=self.method_var.get(),
                payment_status=self.status_var.get(),
                paid_amount=self.paid_var.get(),
                confirm_stock_update=self.confirm_stock_var.get(),
                notes=self.notes_var.get(),
            )
            self.on_saved()
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Save Purchase Failed", str(exc), parent=self)
