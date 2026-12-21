"""Dine-in Table Management view."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Optional

from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import PageHeader, ScrollableFrame, make_button
from utils.formatting import format_currency


class TablesView(tk.Frame):
    """Add, edit, activate/deactivate, inspect, and release dine-in tables."""

    def __init__(self, parent, ctx: AppContext, on_open_pos: Optional[Callable[[], None]] = None) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.on_open_pos = on_open_pos
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Table Management",
            "Monitor available vs occupied tables; prevents double-assigning active dine-in orders",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "+ Add Table", lambda: self._open_form(None), variant="primary").pack(side="left", padx=(0, 8))
        if self.on_open_pos:
            make_button(header.actions, "Open POS", self.on_open_pos, variant="accent").pack(side="left", padx=(0, 8))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        self.summary_var = tk.StringVar()
        tk.Label(self, textvariable=self.summary_var, bg=COLORS["bg"], fg=COLORS["text_muted"], font=FONTS["body_bold"]).pack(
            anchor="w", padx=18, pady=(0, 8)
        )

        self.scroll = ScrollableFrame(self, bg=COLORS["bg"])
        self.scroll.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    def refresh(self) -> None:
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        tables = self.ctx.tables.list_tables(active_only=False)
        avail = sum(1 for t in tables if t["is_active"] and t["status"] == "Available")
        occ = sum(1 for t in tables if t["is_active"] and t["status"] == "Occupied")
        inact = sum(1 for t in tables if not t["is_active"])
        self.summary_var.set(f"Available: {avail}   •   Occupied: {occ}   •   Inactive: {inact}")

        grid = self.scroll.inner
        cols = 4
        for c in range(cols):
            grid.grid_columnconfigure(c, weight=1, uniform="tbl")

        sym = self.ctx.currency()
        for idx, t in enumerate(tables):
            r, c = divmod(idx, cols)
            is_active = bool(t["is_active"])
            is_occ = t["status"] == "Occupied"
            color = COLORS["text_muted"] if not is_active else (COLORS["danger"] if is_occ else COLORS["success"])
            bg_tint = "#F3F4F6" if not is_active else (COLORS["danger_bg"] if is_occ else COLORS["success_bg"])

            card = tk.Frame(grid, bg=COLORS["card"], highlightbackground=color, highlightthickness=2)
            card.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)

            hdr = tk.Frame(card, bg=color, padx=10, pady=6)
            hdr.pack(fill="x")
            tk.Label(hdr, text=t["table_number"], font=FONTS["heading"], bg=color, fg="#FFFFFF").pack(side="left")
            st_lbl = "INACTIVE" if not is_active else t["status"].upper()
            tk.Label(hdr, text=st_lbl, font=FONTS["small_bold"], bg=color, fg="#FFFFFF").pack(side="right")

            body = tk.Frame(card, bg=bg_tint, padx=10, pady=10)
            body.pack(fill="both", expand=True)
            tk.Label(body, text=t["display_name"], font=FONTS["body_bold"], bg=bg_tint, fg=COLORS["text"]).pack(anchor="w")
            tk.Label(body, text=f"Capacity: {t['capacity']} seats", font=FONTS["small"], bg=bg_tint, fg=COLORS["text_muted"]).pack(anchor="w")
            if t["active_bill_number"]:
                tk.Label(
                    body,
                    text=f"Order: {t['active_bill_number']} ({t['active_order_status']})\n{format_currency(t['active_order_total'] or 0, sym)}",
                    font=FONTS["small_bold"],
                    bg=bg_tint,
                    fg=COLORS["danger"],
                    justify="left",
                ).pack(anchor="w", pady=(6, 0))
            elif t["notes"]:
                tk.Label(body, text=t["notes"], font=FONTS["small"], bg=bg_tint, fg=COLORS["text_muted"]).pack(anchor="w", pady=(4, 0))

            btns = tk.Frame(card, bg=COLORS["card"], padx=8, pady=7)
            btns.pack(fill="x")
            make_button(btns, "Edit", lambda row=dict(t): self._open_form(row), variant="secondary", padx=8, pady=3).pack(side="left")
            if t["active_order_id"]:
                make_button(
                    btns,
                    "Complete Order",
                    lambda oid=int(t["active_order_id"]): self._complete_order(oid),
                    variant="success",
                    padx=8,
                    pady=3,
                ).pack(side="right")
            elif is_occ:
                make_button(
                    btns,
                    "Release",
                    lambda tid=int(t["id"]): self._release_table(tid),
                    variant="primary",
                    padx=8,
                    pady=3,
                ).pack(side="right")

    def _complete_order(self, order_id: int) -> None:
        if messagebox.askyesno("Complete Order", "Mark this table's active order as Completed and release the table?", parent=self):
            try:
                self.ctx.orders.update_order_status(order_id, "Completed")
                self.refresh()
            except Exception as exc:
                messagebox.showerror("Error", str(exc), parent=self)

    def _release_table(self, table_id: int) -> None:
        try:
            self.ctx.tables.release_table(table_id)
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Release Error", str(exc), parent=self)

    def _open_form(self, existing: Optional[dict]) -> None:
        TableFormDialog(self, self.ctx, existing, on_saved=self.refresh)


class TableFormDialog(tk.Toplevel):
    def __init__(self, parent, ctx: AppContext, existing: Optional[dict], on_saved) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.existing = existing
        self.on_saved = on_saved
        self.title("Edit Table" if existing else "Add Table")
        self.geometry("380x320")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.grab_set()

        self.num_var = tk.StringVar(value=existing["table_number"] if existing else "")
        self.name_var = tk.StringVar(value=existing["display_name"] if existing else "")
        self.cap_var = tk.StringVar(value=str(existing["capacity"]) if existing else "4")
        self.notes_var = tk.StringVar(value=existing["notes"] if existing else "")
        self.active_var = tk.BooleanVar(value=bool(existing["is_active"]) if existing else True)

        body = tk.Frame(self, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        for lbl, var in (
            ("Table Number / Code (unique, e.g. T9)", self.num_var),
            ("Display Name (e.g. Table 9)", self.name_var),
            ("Seating Capacity", self.cap_var),
            ("Notes (optional)", self.notes_var),
        ):
            tk.Label(body, text=lbl, bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
            ttk.Entry(body, textvariable=var).pack(fill="x", pady=(2, 8))

        if existing:
            ttk.Checkbutton(body, text="Active (available for dine-in)", variable=self.active_var).pack(anchor="w", pady=(2, 8))

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x", pady=(6, 0))
        make_button(btns, "Cancel", self.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Save Table", self._save, variant="primary").pack(side="right")

    def _save(self) -> None:
        try:
            if self.existing:
                self.ctx.tables.update_table(
                    int(self.existing["id"]),
                    self.num_var.get(),
                    self.name_var.get(),
                    self.cap_var.get(),
                    is_active=self.active_var.get(),
                    notes=self.notes_var.get(),
                )
            else:
                self.ctx.tables.create_table(
                    self.num_var.get(),
                    self.name_var.get(),
                    self.cap_var.get(),
                    notes=self.notes_var.get(),
                )
            self.on_saved()
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
