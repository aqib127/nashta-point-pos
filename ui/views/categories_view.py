"""Categories management view."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Optional

from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, make_button


class CategoriesView(tk.Frame):
    """Add, edit, reorder, and activate/deactivate menu categories."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Categories",
            "Organize breakfast, beverages, and additional items into clean POS tabs",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "+ Add Category", lambda: self._open_form(None), variant="primary").pack(side="left", padx=(0, 6))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        tcard = Card(self, padx=8, pady=8)
        tcard.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        self.table = DataTable(
            tcard.body,
            [
                ("order", "Sort", 70, "center"),
                ("name", "Category Name", 220, "w"),
                ("count", "Active Products", 120, "center"),
                ("status", "Status", 95, "center"),
                ("desc", "Description", 320, "w"),
            ],
            height=15,
            on_double_click=lambda cid: self._edit_by_id(int(cid)),
        )
        self.table.pack(fill="both", expand=True)

        abar = tk.Frame(self, bg=COLORS["bg"])
        abar.pack(fill="x", padx=18, pady=(0, 14))
        make_button(abar, "Edit Selected", self._edit_selected, variant="accent").pack(side="left", padx=(0, 6))
        make_button(abar, "Activate / Deactivate", self._toggle_active, variant="danger").pack(side="right")

    def refresh(self) -> None:
        cats = self.ctx.products.list_categories(active_only=False)
        rows = [
            (
                str(c["id"]),
                (
                    c["sort_order"],
                    c["name"],
                    c["product_count"],
                    "Active" if c["is_active"] else "Inactive",
                    c["description"],
                ),
                None if c["is_active"] else "muted",
            )
            for c in cats
        ]
        self.table.set_rows(rows)

    def _selected_id(self) -> Optional[int]:
        iid = self.table.selected_iid()
        if not iid:
            messagebox.showinfo("Select Category", "Please select a category first.", parent=self)
            return None
        return int(iid)

    def _edit_by_id(self, cid: int) -> None:
        cat = self.ctx.products.get_category(cid)
        if cat:
            self._open_form(dict(cat))

    def _edit_selected(self) -> None:
        cid = self._selected_id()
        if cid:
            self._edit_by_id(cid)

    def _toggle_active(self) -> None:
        cid = self._selected_id()
        if not cid:
            return
        cat = self.ctx.products.get_category(cid)
        if cat:
            self.ctx.products.set_category_active(cid, not bool(cat["is_active"]))
            self.refresh()

    def _open_form(self, existing: Optional[dict]) -> None:
        dlg = tk.Toplevel(self)
        dlg.title("Edit Category" if existing else "Add Category")
        dlg.geometry("400x310")
        dlg.configure(bg=COLORS["bg"])
        dlg.transient(self)
        dlg.grab_set()

        name_v = tk.StringVar(value=existing["name"] if existing else "")
        desc_v = tk.StringVar(value=existing["description"] if existing else "")
        sort_v = tk.StringVar(value=str(existing["sort_order"]) if existing else "0")
        act_v = tk.BooleanVar(value=bool(existing["is_active"]) if existing else True)

        body = tk.Frame(dlg, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        for lbl, var in (
            ("Category Name *", name_v),
            ("Description (optional)", desc_v),
            ("Sort Order (lower appears first)", sort_v),
        ):
            tk.Label(body, text=lbl, bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
            ttk.Entry(body, textvariable=var).pack(fill="x", pady=(2, 8))
        if existing:
            ttk.Checkbutton(body, text="Active", variable=act_v).pack(anchor="w", pady=(2, 8))

        def save() -> None:
            try:
                so = int(sort_v.get().strip() or 0)
                if existing:
                    self.ctx.products.update_category(int(existing["id"]), name_v.get(), desc_v.get(), so, act_v.get())
                else:
                    self.ctx.products.create_category(name_v.get(), desc_v.get(), so)
                self.refresh()
                dlg.destroy()
            except Exception as exc:
                messagebox.showerror("Validation Error", str(exc), parent=dlg)

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x", pady=(10, 0))
        make_button(btns, "Cancel", dlg.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Save", save, variant="primary").pack(side="right")
