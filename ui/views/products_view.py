"""Products / Menu Management view."""

from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from typing import Dict, Optional

from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, make_button
from utils.formatting import format_currency


class ProductsView(tk.Frame):
    """Add, edit, search, filter, deactivate, and toggle availability of menu products."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.search_var = tk.StringVar()
        self.cat_filter_var = tk.StringVar(value="All Categories")
        self._cat_filter_map: Dict[str, Optional[int]] = {"All Categories": None}
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Products / Menu",
            "Configure menu items, categories, prices, availability, descriptions, and optional images",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "+ Add Product", lambda: self._open_form(None), variant="primary").pack(side="left", padx=(0, 6))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        fbar = Card(self, padx=12, pady=8)
        fbar.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(fbar.body, text="Search:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        se = ttk.Entry(fbar.body, textvariable=self.search_var, width=26)
        se.pack(side="left", padx=(6, 14))
        self.search_var.trace_add("write", lambda *_: self._load_table())

        tk.Label(fbar.body, text="Category:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        self.cat_combo = ttk.Combobox(fbar.body, textvariable=self.cat_filter_var, state="readonly", width=24)
        self.cat_combo.pack(side="left", padx=(6, 8))
        self.cat_combo.bind("<<ComboboxSelected>>", lambda _e: self._load_table())

        tcard = Card(self, padx=8, pady=8)
        tcard.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        self.table = DataTable(
            tcard.body,
            [
                ("name", "Product Name", 190, "w"),
                ("shortcut", "POS Key", 75, "center"),
                ("category", "Category", 160, "w"),
                ("price", "Price", 100, "e"),
                ("recipe", "Recipe", 85, "center"),
                ("avail", "Available", 85, "center"),
                ("active", "Status", 85, "center"),
                ("desc", "Description", 230, "w"),
            ],
            height=15,
            on_double_click=lambda pid: self._edit_by_id(int(pid)),
        )
        self.table.pack(fill="both", expand=True)

        abar = tk.Frame(self, bg=COLORS["bg"])
        abar.pack(fill="x", padx=18, pady=(0, 14))
        make_button(abar, "Edit Selected", self._edit_selected, variant="accent").pack(side="left", padx=(0, 6))
        make_button(abar, "Toggle Availability", self._toggle_avail, variant="secondary").pack(side="left", padx=(0, 6))
        make_button(abar, "Activate / Deactivate", self._toggle_active, variant="danger").pack(side="right")

    def refresh(self) -> None:
        cats = self.ctx.products.list_categories(active_only=False)
        self._cat_filter_map = {"All Categories": None}
        labels = ["All Categories"]
        for c in cats:
            self._cat_filter_map[c["name"]] = int(c["id"])
            labels.append(c["name"])
        self.cat_combo["values"] = labels
        if self.cat_filter_var.get() not in labels:
            self.cat_filter_var.set("All Categories")
        self._load_table()

    def _load_table(self) -> None:
        cid = self._cat_filter_map.get(self.cat_filter_var.get())
        prods = self.ctx.products.list_products(category_id=cid, search=self.search_var.get())
        sym = self.ctx.currency()
        rows = []
        for p in prods:
            tag = None
            if not p["is_active"]:
                tag = "muted"
            elif not p["is_available"]:
                tag = "warn"
            rows.append(
                (
                    str(p["id"]),
                    (
                        p["name"],
                        f"#{p['shortcut_key']}" if p["shortcut_key"] is not None else "—",
                        p["category_name"],
                        format_currency(p["price"], sym),
                        f"{p['recipe_item_count']} items" if p["recipe_item_count"] else "None",
                        "Yes" if p["is_available"] else "Out",
                        "Active" if p["is_active"] else "Inactive",
                        p["description"],
                    ),
                    tag,
                )
            )
        self.table.set_rows(rows)

    def _selected_id(self) -> Optional[int]:
        iid = self.table.selected_iid()
        if not iid:
            messagebox.showinfo("Select Product", "Please select a product first.", parent=self)
            return None
        return int(iid)

    def _edit_by_id(self, product_id: int) -> None:
        prod = self.ctx.products.get_product(product_id)
        if prod:
            self._open_form(dict(prod))

    def _edit_selected(self) -> None:
        pid = self._selected_id()
        if pid:
            self._edit_by_id(pid)

    def _toggle_avail(self) -> None:
        pid = self._selected_id()
        if not pid:
            return
        p = self.ctx.products.get_product(pid)
        if p:
            self.ctx.products.set_product_availability(pid, not bool(p["is_available"]))
            self._load_table()

    def _toggle_active(self) -> None:
        pid = self._selected_id()
        if not pid:
            return
        p = self.ctx.products.get_product(pid)
        if p:
            self.ctx.products.set_product_active(pid, not bool(p["is_active"]))
            self._load_table()

    def _open_form(self, existing: Optional[dict]) -> None:
        cats = self.ctx.products.list_categories(active_only=False)
        if not cats:
            messagebox.showwarning("No Categories", "Please create at least one category first.", parent=self)
            return
        ProductFormDialog(self, self.ctx, cats, existing, on_saved=self._load_table)


class ProductFormDialog(tk.Toplevel):
    def __init__(self, parent, ctx: AppContext, categories, existing: Optional[dict], on_saved) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.existing = existing
        self.on_saved = on_saved
        self.cat_map = {c["name"]: int(c["id"]) for c in categories}
        self.title("Edit Product" if existing else "Add Product")
        self.geometry("460x520")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.grab_set()

        self.name_var = tk.StringVar(value=existing["name"] if existing else "")
        self.cat_var = tk.StringVar(value=existing["category_name"] if existing else categories[0]["name"])
        self.price_var = tk.StringVar(value=f"{float(existing['price']):g}" if existing else "")
        self.shortcut_var = tk.StringVar(
            value=str(existing["shortcut_key"])
            if existing and existing["shortcut_key"] is not None
            else str(ctx.products.get_next_shortcut_key())
        )
        self.desc_var = tk.StringVar(value=existing["description"] if existing else "")
        self.img_var = tk.StringVar(value=existing["image_path"] if existing else "")
        self.avail_var = tk.BooleanVar(value=bool(existing["is_available"]) if existing else True)
        self.active_var = tk.BooleanVar(value=bool(existing["is_active"]) if existing else True)

        body = tk.Frame(self, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Product Name *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.name_var).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Category *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Combobox(body, textvariable=self.cat_var, values=list(self.cat_map.keys()), state="readonly").pack(fill="x", pady=(2, 8))

        tk.Label(body, text=f"Selling Price ({ctx.currency()}) *", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.price_var).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="POS Shortcut Key * (unique integer)", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.shortcut_var).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Description (optional)", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.desc_var).pack(fill="x", pady=(2, 8))

        tk.Label(body, text="Product Image (optional, copied locally)", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(anchor="w")
        irow = tk.Frame(body, bg=COLORS["bg"])
        irow.pack(fill="x", pady=(2, 10))
        ttk.Entry(irow, textvariable=self.img_var).pack(side="left", fill="x", expand=True, padx=(0, 6))
        make_button(irow, "Browse", self._pick_image, variant="secondary", padx=8, pady=4).pack(side="right")

        ttk.Checkbutton(body, text="Available for sale on POS", variable=self.avail_var).pack(anchor="w", pady=2)
        if existing:
            ttk.Checkbutton(body, text="Active (keep in menu)", variable=self.active_var).pack(anchor="w", pady=2)

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x", pady=(14, 0))
        make_button(btns, "Cancel", self.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Save Product", self._save, variant="primary").pack(side="right")

    def _pick_image(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Select Product Image",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.webp *.gif *.bmp")],
        )
        if path:
            self.img_var.set(path)

    def _save(self) -> None:
        try:
            cid = self.cat_map[self.cat_var.get()]
            if self.existing:
                self.ctx.products.update_product(
                    int(self.existing["id"]),
                    cid,
                    self.name_var.get(),
                    self.price_var.get(),
                    description=self.desc_var.get(),
                    image_path=self.img_var.get().strip(),
                    is_available=self.avail_var.get(),
                    is_active=self.active_var.get(),
                    shortcut_key=self.shortcut_var.get(),
                )
            else:
                self.ctx.products.create_product(
                    cid,
                    self.name_var.get(),
                    self.price_var.get(),
                    description=self.desc_var.get(),
                    image_path=self.img_var.get().strip(),
                    is_available=self.avail_var.get(),
                    shortcut_key=self.shortcut_var.get(),
                )
            self.on_saved()
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Validation Error", str(exc), parent=self)
