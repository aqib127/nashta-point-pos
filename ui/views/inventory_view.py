"""Ingredient Inventory, Wastage, Low-Stock Alerts & Movement History view."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from config.app_config import STOCK_MOVEMENT_TYPES, STOCK_UNITS
from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, make_button
from utils.formatting import format_currency, format_display_datetime
from utils.units import compatible_units, format_quantity


class InventoryView(tk.Frame):
    """Manage raw ingredients, low-stock alerts, wastage, adjustments, and movement ledger."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.search_var = tk.StringVar()
        self.low_only_var = tk.BooleanVar(value=False)
        self.mov_type_var = tk.StringVar(value="All")
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Ingredient Inventory",
            "Track stock levels, unit costs, low-stock alerts, wastage, and full movement history",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "+ Add Ingredient", lambda: self._open_ing_form(None), variant="primary").pack(side="left", padx=(0, 6))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=18, pady=(0, 14))

        # Tab 1: Current Stock
        stock_tab = tk.Frame(nb, bg=COLORS["bg"])
        nb.add(stock_tab, text="Current Stock")

        fbar = Card(stock_tab, padx=12, pady=8)
        fbar.pack(fill="x", padx=6, pady=(8, 8))
        tk.Label(fbar.body, text="Search:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(fbar.body, textvariable=self.search_var, width=22).pack(side="left", padx=(6, 12))
        self.search_var.trace_add("write", lambda *_: self._load_stock())
        ttk.Checkbutton(
            fbar.body,
            text="Low-Stock Alerts Only",
            variable=self.low_only_var,
            style="Card.TCheckbutton",
            command=self._load_stock,
        ).pack(side="left")
        self.alert_lbl = tk.Label(fbar.body, text="", bg=COLORS["card"], fg=COLORS["danger"], font=FONTS["small_bold"])
        self.alert_lbl.pack(side="right")

        scard = Card(stock_tab, padx=8, pady=8)
        scard.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        self.stock_table = DataTable(
            scard.body,
            [
                ("name", "Ingredient", 180, "w"),
                ("current", "Current Stock", 120, "e"),
                ("min", "Min Level", 110, "e"),
                ("cost", "Cost / Unit", 110, "e"),
                ("value", "Stock Value", 120, "e"),
                ("status", "Status", 95, "center"),
            ],
            height=13,
            on_double_click=lambda iid: self._edit_ing(int(iid)),
        )
        self.stock_table.pack(fill="both", expand=True)

        abar = tk.Frame(stock_tab, bg=COLORS["bg"])
        abar.pack(fill="x", padx=6, pady=(0, 8))
        make_button(abar, "Edit Ingredient", self._edit_selected, variant="accent").pack(side="left", padx=(0, 6))
        make_button(abar, "Adjust Stock (+/-)", self._adjust_selected, variant="primary").pack(side="left", padx=(0, 6))
        make_button(abar, "Record Wastage", self._wastage_selected, variant="danger").pack(side="left")

        # Tab 2: Movement History
        mov_tab = tk.Frame(nb, bg=COLORS["bg"])
        nb.add(mov_tab, text="Stock Movement History")

        mfbar = Card(mov_tab, padx=12, pady=8)
        mfbar.pack(fill="x", padx=6, pady=(8, 8))
        tk.Label(mfbar.body, text="Movement Type:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Combobox(
            mfbar.body,
            textvariable=self.mov_type_var,
            values=("All",) + STOCK_MOVEMENT_TYPES,
            state="readonly",
            width=18,
        ).pack(side="left", padx=(6, 8))
        make_button(mfbar.body, "Filter", self._load_movements, variant="primary", padx=10, pady=4).pack(side="left")

        mcard = Card(mov_tab, padx=8, pady=8)
        mcard.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        self.mov_table = DataTable(
            mcard.body,
            [
                ("date", "Date / Time", 145, "w"),
                ("ing", "Ingredient", 130, "w"),
                ("type", "Type", 130, "center"),
                ("change", "Change", 100, "e"),
                ("balance", "Balance After", 105, "e"),
                ("cost", "Cost", 90, "e"),
                ("reason", "Reason / Ref", 220, "w"),
            ],
            height=15,
        )
        self.mov_table.pack(fill="both", expand=True)

    def refresh(self) -> None:
        self._load_stock()
        self._load_movements()

    def _load_stock(self) -> None:
        ings = self.ctx.inventory.list_ingredients(
            search=self.search_var.get(),
            low_stock_only=self.low_only_var.get(),
        )
        low_count = len(self.ctx.inventory.list_low_stock())
        self.alert_lbl.configure(
            text=f"⚠ {low_count} ingredient(s) at or below minimum stock" if low_count else "All stock levels healthy"
        )
        sym = self.ctx.currency()
        rows = []
        for i in ings:
            is_low = i["is_active"] and float(i["current_stock"]) <= float(i["min_stock_level"])
            val = float(i["current_stock"]) * float(i["cost_per_unit"])
            tag = "muted" if not i["is_active"] else ("low" if is_low else None)
            rows.append(
                (
                    str(i["id"]),
                    (
                        i["name"],
                        format_quantity(i["current_stock"], i["unit"]),
                        format_quantity(i["min_stock_level"], i["unit"]),
                        f"{format_currency(i['cost_per_unit'], sym, 2)}/{i['unit']}",
                        format_currency(val, sym),
                        "Inactive" if not i["is_active"] else ("LOW" if is_low else "OK"),
                    ),
                    tag,
                )
            )
        self.stock_table.set_rows(rows)

    def _load_movements(self) -> None:
        mtype = None if self.mov_type_var.get() == "All" else self.mov_type_var.get()
        movs = self.ctx.inventory.list_movements(movement_type=mtype)
        sym = self.ctx.currency()
        rows = []
        for m in movs:
            chg = float(m["quantity_change"])
            tag = "low" if m["movement_type"] == "WASTAGE" else ("ok" if chg > 0 else None)
            rows.append(
                (
                    str(m["id"]),
                    (
                        format_display_datetime(m["created_at"]),
                        m["ingredient_name"],
                        m["movement_type"],
                        f"{chg:+g} {m['unit']}",
                        format_quantity(m["balance_after"], m["unit"]),
                        format_currency(m["total_cost"], sym),
                        m["reason"],
                    ),
                    tag,
                )
            )
        self.mov_table.set_rows(rows)

    def _selected_id(self) -> Optional[int]:
        iid = self.stock_table.selected_iid()
        if not iid:
            messagebox.showinfo("Select Ingredient", "Please select an ingredient first.", parent=self)
            return None
        return int(iid)

    def _edit_ing(self, ing_id: int) -> None:
        ing = self.ctx.inventory.get_ingredient(ing_id)
        if ing:
            self._open_ing_form(dict(ing))

    def _edit_selected(self) -> None:
        iid = self._selected_id()
        if iid:
            self._edit_ing(iid)

    def _open_ing_form(self, existing: Optional[dict]) -> None:
        dlg = tk.Toplevel(self)
        dlg.title("Edit Ingredient" if existing else "Add Ingredient")
        dlg.geometry("420x420")
        dlg.configure(bg=COLORS["bg"])
        dlg.transient(self)
        dlg.grab_set()

        name_v = tk.StringVar(value=existing["name"] if existing else "")
        unit_v = tk.StringVar(value=existing["unit"] if existing else "kg")
        open_v = tk.StringVar(value="0")
        min_v = tk.StringVar(value=f"{float(existing['min_stock_level']):g}" if existing else "0")
        cost_v = tk.StringVar(value=f"{float(existing['cost_per_unit']):g}" if existing else "0")
        notes_v = tk.StringVar(value=existing["notes"] if existing else "")
        act_v = tk.BooleanVar(value=bool(existing["is_active"]) if existing else True)

        body = tk.Frame(dlg, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Ingredient Name *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=name_v).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Stock Unit *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Combobox(body, textvariable=unit_v, values=STOCK_UNITS, state="readonly").pack(fill="x", pady=(2, 8))

        if not existing:
            tk.Label(body, text="Opening Stock", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
            ttk.Entry(body, textvariable=open_v).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Minimum Stock Level (low-stock alert)", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=min_v).pack(fill="x", pady=(2, 8))

        tk.Label(body, text=f"Cost per Unit ({self.ctx.currency()})", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=cost_v).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Notes (optional)", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=notes_v).pack(fill="x", pady=(2, 8))

        if existing:
            ttk.Checkbutton(body, text="Active", variable=act_v).pack(anchor="w", pady=(2, 8))

        def save() -> None:
            try:
                if existing:
                    self.ctx.inventory.update_ingredient(
                        int(existing["id"]),
                        name_v.get(),
                        unit_v.get(),
                        min_v.get(),
                        cost_v.get(),
                        notes_v.get(),
                        act_v.get(),
                    )
                else:
                    self.ctx.inventory.create_ingredient(
                        name_v.get(), unit_v.get(), open_v.get(), min_v.get(), cost_v.get(), notes_v.get()
                    )
                self.refresh()
                dlg.destroy()
            except Exception as exc:
                messagebox.showerror("Validation Error", str(exc), parent=dlg)

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x", pady=(8, 0))
        make_button(btns, "Cancel", dlg.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Save", save, variant="primary").pack(side="right")

    def _adjust_selected(self) -> None:
        iid = self._selected_id()
        if not iid:
            return
        ing = self.ctx.inventory.get_ingredient(iid)
        if ing:
            self._open_move_dialog(dict(ing), is_wastage=False)

    def _wastage_selected(self) -> None:
        iid = self._selected_id()
        if not iid:
            return
        ing = self.ctx.inventory.get_ingredient(iid)
        if ing:
            self._open_move_dialog(dict(ing), is_wastage=True)

    def _open_move_dialog(self, ing: dict, is_wastage: bool) -> None:
        dlg = tk.Toplevel(self)
        dlg.title(f"Record Wastage — {ing['name']}" if is_wastage else f"Adjust Stock — {ing['name']}")
        dlg.geometry("390x300")
        dlg.configure(bg=COLORS["bg"])
        dlg.transient(self)
        dlg.grab_set()

        dir_v = tk.StringVar(value="out" if is_wastage else "in")
        qty_v = tk.StringVar()
        unit_v = tk.StringVar(value=ing["unit"])
        reason_v = tk.StringVar(value="Kitchen wastage" if is_wastage else "")

        body = tk.Frame(dlg, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(
            body,
            text=f"Current: {format_quantity(ing['current_stock'], ing['unit'])}",
            font=FONTS["subheading"],
            bg=COLORS["bg"],
            fg=COLORS["accent"],
        ).pack(anchor="w", pady=(0, 8))

        if not is_wastage:
            rrow = tk.Frame(body, bg=COLORS["bg"])
            rrow.pack(fill="x", pady=(0, 8))
            ttk.Radiobutton(rrow, text="Stock In (+)", value="in", variable=dir_v).pack(side="left", padx=(0, 12))
            ttk.Radiobutton(rrow, text="Stock Out (−)", value="out", variable=dir_v).pack(side="left")

        tk.Label(body, text="Quantity *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=qty_v).pack(fill="x", pady=(2, 8))
        tk.Label(body, text="Unit", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Combobox(body, textvariable=unit_v, values=compatible_units(ing["unit"]), state="readonly").pack(fill="x", pady=(2, 8))
        tk.Label(body, text="Reason *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=reason_v).pack(fill="x", pady=(2, 12))

        def submit() -> None:
            try:
                if is_wastage:
                    self.ctx.inventory.record_wastage(int(ing["id"]), qty_v.get(), unit_v.get(), reason_v.get())
                else:
                    self.ctx.inventory.adjust_stock(int(ing["id"]), qty_v.get(), unit_v.get(), dir_v.get(), reason_v.get())
                self.refresh()
                dlg.destroy()
            except Exception as exc:
                messagebox.showerror("Error", str(exc), parent=dlg)

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x")
        make_button(btns, "Cancel", dlg.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Save", submit, variant="danger" if is_wastage else "primary").pack(side="right")
