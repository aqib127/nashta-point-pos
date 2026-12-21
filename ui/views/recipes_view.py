"""Product Recipe builder view for automatic ingredient deduction & COGS calculation."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, List, Optional

from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, make_button
from utils.formatting import format_currency
from utils.units import compatible_units, convert_unit
from utils.validators import parse_positive_float


class RecipesView(tk.Frame):
    """Link products to raw ingredients (e.g., 1 Anda Paratha = 1 egg, 150 g flour, 20 ml oil)."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self._selected_product_id: Optional[int] = None
        self._items: List[Dict] = []  # {ingredient_id, ingredient_name, quantity, unit, ingredient_unit, cost_per_unit}
        self._ing_map: Dict[str, Dict] = {}

        self.prod_title_var = tk.StringVar(value="Select a product from the left")
        self.yield_var = tk.StringVar(value="1")
        self.notes_var = tk.StringVar()
        self.cost_var = tk.StringVar(value="Estimated Cost / Serving: —")
        self.ing_var = tk.StringVar()
        self.qty_var = tk.StringVar()
        self.unit_var = tk.StringVar()
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Recipes",
            "Configure ingredient quantities per dish for automatic stock deduction and COGS profit calculation",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        pane = tk.PanedWindow(self, orient="horizontal", bg=COLORS["border"], sashwidth=4, bd=0)
        pane.pack(fill="both", expand=True, padx=18, pady=(0, 14))

        # Left: Products list
        left = Card(pane, padx=8, pady=8)
        pane.add(left, minsize=330)
        tk.Label(left.body, text="Menu Products", font=FONTS["subheading"], bg=COLORS["card"]).pack(anchor="w", pady=(0, 6))
        self.prod_table = DataTable(
            left.body,
            [
                ("name", "Product", 150, "w"),
                ("price", "Price", 75, "e"),
                ("cost", "Recipe Cost", 85, "e"),
                ("items", "Ings", 50, "center"),
            ],
            height=18,
            on_select=self._on_select_product,
        )
        self.prod_table.pack(fill="both", expand=True)

        # Right: Recipe editor
        right = Card(pane, padx=14, pady=12)
        pane.add(right, stretch="always", minsize=460)

        tk.Label(right.body, textvariable=self.prod_title_var, font=FONTS["heading"], bg=COLORS["card"], fg=COLORS["accent"]).pack(anchor="w")

        meta = tk.Frame(right.body, bg=COLORS["card"])
        meta.pack(fill="x", pady=(8, 8))
        tk.Label(meta, text="Yield Qty:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(meta, textvariable=self.yield_var, width=8).pack(side="left", padx=(6, 14))
        tk.Label(meta, text="Notes:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(meta, textvariable=self.notes_var).pack(side="left", fill="x", expand=True, padx=(6, 0))

        # Add ingredient bar
        add_bar = tk.Frame(right.body, bg=COLORS["card_alt"], padx=8, pady=8, highlightbackground=COLORS["border"], highlightthickness=1)
        add_bar.pack(fill="x", pady=(0, 8))
        tk.Label(add_bar, text="Ingredient:", bg=COLORS["card_alt"], font=FONTS["small_bold"]).pack(side="left")
        self.ing_combo = ttk.Combobox(add_bar, textvariable=self.ing_var, state="readonly", width=18)
        self.ing_combo.pack(side="left", padx=(4, 8))
        self.ing_combo.bind("<<ComboboxSelected>>", self._on_pick_ingredient)

        tk.Label(add_bar, text="Qty:", bg=COLORS["card_alt"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(add_bar, textvariable=self.qty_var, width=8).pack(side="left", padx=(4, 8))
        self.unit_combo = ttk.Combobox(add_bar, textvariable=self.unit_var, state="readonly", width=8)
        self.unit_combo.pack(side="left", padx=(0, 8))
        make_button(add_bar, "+ Add", self._add_item, variant="accent", padx=10, pady=4).pack(side="left")

        self.item_table = DataTable(
            right.body,
            [
                ("ing", "Ingredient", 180, "w"),
                ("qty", "Qty", 80, "e"),
                ("unit", "Unit", 70, "center"),
                ("cost", "Est. Cost", 100, "e"),
            ],
            height=10,
        )
        self.item_table.pack(fill="both", expand=True, pady=(0, 8))

        tk.Label(right.body, textvariable=self.cost_var, font=FONTS["subheading"], bg=COLORS["card"], fg=COLORS["primary_hover"]).pack(anchor="w", pady=(0, 8))

        btns = tk.Frame(right.body, bg=COLORS["card"])
        btns.pack(fill="x")
        make_button(btns, "Remove Selected Line", self._remove_item, variant="secondary").pack(side="left")
        make_button(btns, "Save Recipe", self._save_recipe, variant="success").pack(side="right")

    def refresh(self) -> None:
        sym = self.ctx.currency()
        summaries = self.ctx.recipes.list_recipe_summaries()
        rows = []
        for s in summaries:
            cost_str = format_currency(s["cost_per_serving"], sym) if s["has_recipe"] else "—"
            tag = None if s["has_recipe"] else "warn"
            rows.append(
                (
                    str(s["product_id"]),
                    (s["product_name"], format_currency(s["price"], sym), cost_str, s["ingredient_count"]),
                    tag,
                )
            )
        self.prod_table.set_rows(rows)

        ings = self.ctx.inventory.list_ingredients(active_only=True)
        self._ing_map = {f"{i['name']} ({i['unit']})": dict(i) for i in ings}
        labels = list(self._ing_map.keys())
        self.ing_combo["values"] = labels
        if labels and self.ing_var.get() not in labels:
            self.ing_var.set(labels[0])
            self._on_pick_ingredient()

    def _on_pick_ingredient(self, _event=None) -> None:
        ing = self._ing_map.get(self.ing_var.get())
        if ing:
            units = compatible_units(ing["unit"])
            self.unit_combo["values"] = units
            self.unit_var.set(ing["unit"])

    def _on_select_product(self, iid: Optional[str]) -> None:
        if not iid:
            return
        pid = int(iid)
        self._selected_product_id = pid
        prod = self.ctx.products.get_product(pid)
        if not prod:
            return
        self.prod_title_var.set(f"Recipe for: {prod['name']}  (Sell: {format_currency(prod['price'], self.ctx.currency())})")
        rec = self.ctx.recipes.get_recipe_for_product(pid)
        self._items = []
        if rec:
            self.yield_var.set(f"{float(rec['yield_qty']):g}")
            self.notes_var.set(rec.get("notes", ""))
            for it in rec["items"]:
                self._items.append(
                    {
                        "ingredient_id": int(it["ingredient_id"]),
                        "ingredient_name": it["ingredient_name"],
                        "quantity": float(it["quantity"]),
                        "unit": it["unit"],
                        "ingredient_unit": it["ingredient_unit"],
                        "cost_per_unit": float(it["cost_per_unit"]),
                    }
                )
        else:
            self.yield_var.set("1")
            self.notes_var.set("")
        self._render_items()

    def _add_item(self) -> None:
        if not self._selected_product_id:
            messagebox.showinfo("Select Product", "Select a product on the left first.", parent=self)
            return
        ing = self._ing_map.get(self.ing_var.get())
        if not ing:
            return
        try:
            qty = parse_positive_float(self.qty_var.get(), "Quantity")
            unit = self.unit_var.get()
            convert_unit(qty, unit, ing["unit"])
        except Exception as exc:
            messagebox.showerror("Invalid Entry", str(exc), parent=self)
            return

        # Replace if ingredient already present
        self._items = [it for it in self._items if it["ingredient_id"] != int(ing["id"])]
        self._items.append(
            {
                "ingredient_id": int(ing["id"]),
                "ingredient_name": ing["name"],
                "quantity": qty,
                "unit": unit,
                "ingredient_unit": ing["unit"],
                "cost_per_unit": float(ing["cost_per_unit"]),
            }
        )
        self.qty_var.set("")
        self._render_items()

    def _remove_item(self) -> None:
        iid = self.item_table.selected_iid()
        if not iid:
            return
        target_ing = int(iid)
        self._items = [it for it in self._items if it["ingredient_id"] != target_ing]
        self._render_items()

    def _render_items(self) -> None:
        sym = self.ctx.currency()
        rows = []
        total = 0.0
        complete = len(self._items) > 0
        for it in self._items:
            base = convert_unit(it["quantity"], it["unit"], it["ingredient_unit"])
            cost = round(base * it["cost_per_unit"], 2)
            if it["cost_per_unit"] <= 0:
                complete = False
            total += cost
            rows.append(
                (
                    str(it["ingredient_id"]),
                    (it["ingredient_name"], f"{it['quantity']:g}", it["unit"], format_currency(cost, sym, 2)),
                    None,
                )
            )
        self.item_table.set_rows(rows)
        try:
            yq = max(0.001, float(self.yield_var.get() or 1))
        except ValueError:
            yq = 1.0
        per_serving = total / yq
        suffix = "" if complete else " (incomplete cost data)"
        self.cost_var.set(f"Estimated Cost / Serving: {format_currency(per_serving, sym, 2)}{suffix}")

    def _save_recipe(self) -> None:
        if not self._selected_product_id:
            messagebox.showinfo("Select Product", "Please select a product first.", parent=self)
            return
        try:
            if not self._items:
                if messagebox.askyesno("Empty Recipe", "Remove the recipe for this product?", parent=self):
                    self.ctx.recipes.delete_recipe(self._selected_product_id)
                    self.refresh()
                return
            self.ctx.recipes.save_recipe(
                self._selected_product_id,
                self._items,
                yield_qty=self.yield_var.get(),
                notes=self.notes_var.get(),
            )
            messagebox.showinfo("Saved", "Recipe saved successfully!", parent=self)
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Save Failed", str(exc), parent=self)
