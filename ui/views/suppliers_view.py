"""Suppliers directory and purchase history view."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, make_button
from utils.formatting import format_currency, format_display_date


class SuppliersView(tk.Frame):
    """Manage ingredient suppliers and review their purchase & balance history."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.search_var = tk.StringVar()
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Suppliers",
            "Maintain supplier contacts, total purchase volume, and unpaid balances",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "+ Add Supplier", lambda: self._open_form(None), variant="primary").pack(side="left", padx=(0, 6))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        fbar = Card(self, padx=12, pady=8)
        fbar.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(fbar.body, text="Search:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(fbar.body, textvariable=self.search_var, width=28).pack(side="left", padx=(6, 0))
        self.search_var.trace_add("write", lambda *_: self.refresh())

        tcard = Card(self, padx=8, pady=8)
        tcard.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        self.table = DataTable(
            tcard.body,
            [
                ("name", "Supplier Name", 190, "w"),
                ("phone", "Phone", 130, "w"),
                ("address", "Address", 200, "w"),
                ("count", "Orders", 70, "center"),
                ("total", "Total Purchased", 120, "e"),
                ("due", "Balance Due", 110, "e"),
                ("status", "Status", 80, "center"),
            ],
            height=15,
            on_double_click=lambda sid: self._edit_by_id(int(sid)),
        )
        self.table.pack(fill="both", expand=True)

        abar = tk.Frame(self, bg=COLORS["bg"])
        abar.pack(fill="x", padx=18, pady=(0, 14))
        make_button(abar, "Edit Supplier", self._edit_selected, variant="accent").pack(side="left", padx=(0, 6))
        make_button(abar, "View Purchase History", self._view_history, variant="secondary").pack(side="left")

    def refresh(self) -> None:
        sym = self.ctx.currency()
        rows = []
        for s in self.ctx.suppliers.list_suppliers(search=self.search_var.get()):
            tag = "muted" if not s["is_active"] else ("warn" if float(s["balance_due"]) > 0.01 else None)
            rows.append(
                (
                    str(s["id"]),
                    (
                        s["name"],
                        s["phone"] or "—",
                        s["address"] or "—",
                        s["purchase_count"],
                        format_currency(s["total_purchased"], sym),
                        format_currency(s["balance_due"], sym),
                        "Active" if s["is_active"] else "Inactive",
                    ),
                    tag,
                )
            )
        self.table.set_rows(rows)

    def _selected_id(self) -> Optional[int]:
        iid = self.table.selected_iid()
        if not iid:
            messagebox.showinfo("Select Supplier", "Please select a supplier first.", parent=self)
            return None
        return int(iid)

    def _edit_by_id(self, sid: int) -> None:
        s = self.ctx.suppliers.get_supplier(sid)
        if s:
            self._open_form(dict(s))

    def _edit_selected(self) -> None:
        sid = self._selected_id()
        if sid:
            self._edit_by_id(sid)

    def _view_history(self) -> None:
        sid = self._selected_id()
        if not sid:
            return
        sup = self.ctx.suppliers.get_supplier(sid)
        hist = self.ctx.suppliers.get_supplier_history(sid)
        sym = self.ctx.currency()
        if not hist:
            messagebox.showinfo("Purchase History", f"No purchases recorded for {sup['name']} yet.", parent=self)
            return
        lines = [
            f"{h['purchase_number']} | {format_display_date(h['purchase_date'])} | Total: {format_currency(h['total_amount'], sym)} | Paid: {format_currency(h['paid_amount'], sym)} ({h['payment_status']})"
            for h in hist
        ]
        messagebox.showinfo(f"History — {sup['name']}", "\n".join(lines[:30]), parent=self)

    def _open_form(self, existing: Optional[dict]) -> None:
        dlg = tk.Toplevel(self)
        dlg.title("Edit Supplier" if existing else "Add Supplier")
        dlg.geometry("420x360")
        dlg.configure(bg=COLORS["bg"])
        dlg.transient(self)
        dlg.grab_set()

        name_v = tk.StringVar(value=existing["name"] if existing else "")
        phone_v = tk.StringVar(value=existing["phone"] if existing else "")
        addr_v = tk.StringVar(value=existing["address"] if existing else "")
        notes_v = tk.StringVar(value=existing["notes"] if existing else "")
        act_v = tk.BooleanVar(value=bool(existing["is_active"]) if existing else True)

        body = tk.Frame(dlg, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        for lbl, var in (
            ("Supplier Name *", name_v),
            ("Phone Number", phone_v),
            ("Address", addr_v),
            ("Notes (optional)", notes_v),
        ):
            tk.Label(body, text=lbl, bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
            ttk.Entry(body, textvariable=var).pack(fill="x", pady=(2, 8))
        if existing:
            ttk.Checkbutton(body, text="Active", variable=act_v).pack(anchor="w", pady=(2, 8))

        def save() -> None:
            try:
                if existing:
                    self.ctx.suppliers.update_supplier(
                        int(existing["id"]), name_v.get(), phone_v.get(), addr_v.get(), notes_v.get(), act_v.get()
                    )
                else:
                    self.ctx.suppliers.create_supplier(name_v.get(), phone_v.get(), addr_v.get(), notes_v.get())
                self.refresh()
                dlg.destroy()
            except Exception as exc:
                messagebox.showerror("Validation Error", str(exc), parent=dlg)

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x", pady=(10, 0))
        make_button(btns, "Cancel", dlg.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Save", save, variant="primary").pack(side="right")
