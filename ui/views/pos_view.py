"""Fast POS Billing screen for daily Nashta Point counter operations."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, Dict, List, Optional

from config.app_config import ORDER_TYPES, PAYMENT_METHODS
from services.payment_service import compute_payment_allocations
from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, ReceiptPreviewDialog, ScrollableFrame, make_button
from utils.formatting import format_currency
from utils.validators import parse_non_negative_float


def resolve_shortcut(
    shortcuts: Dict[str, Dict], sequence: str
) -> tuple[Optional[Dict], bool]:
    """Return an exact match and whether the sequence can continue to a longer key."""
    product = shortcuts.get(sequence)
    has_longer_match = any(key.startswith(sequence) and key != sequence for key in shortcuts)
    return product, has_longer_match


class POSView(tk.Frame):
    """High-speed billing interface with cart, split/partial payments, and 80mm receipt."""

    def __init__(
        self,
        parent,
        ctx: AppContext,
        on_order_saved: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.on_order_saved = on_order_saved

        self._selected_category_id: Optional[int] = None
        self._cart: List[Dict] = []  # {product_id, product_name, unit_price, quantity, notes}
        self._table_map: Dict[str, int] = {}
        self._shortcut_products: Dict[str, Dict] = {}
        self._shortcut_buffer = ""
        self._shortcut_after_id: Optional[str] = None
        self._shortcut_binding_id: Optional[str] = None

        self.search_var = tk.StringVar()
        self.order_type_var = tk.StringVar(value="Takeaway")
        self.table_var = tk.StringVar()
        self.cust_name_var = tk.StringVar()
        self.cust_phone_var = tk.StringVar()
        self.order_notes_var = tk.StringVar()
        self.discount_var = tk.StringVar(value="0")
        self.charges_var = tk.StringVar(value="0")

        self.subtotal_lbl_var = tk.StringVar(value="Rs. 0")
        self.tax_lbl_var = tk.StringVar(value="Rs. 0")
        self.total_lbl_var = tk.StringVar(value="Rs. 0")
        self.cart_count_var = tk.StringVar(value="0 items")

        self._build_ui()
        self._bind_shortcuts()

    def _build_ui(self) -> None:
        # Split layout: Left = menu catalog, Right = active cart & billing
        pane = tk.PanedWindow(self, orient="horizontal", bg=COLORS["bg"], sashwidth=3, bd=0)
        pane.pack(fill="both", expand=True)

        # ---- LEFT: Catalog ----
        left = tk.Frame(pane, bg=COLORS["bg"])
        pane.add(left, stretch="always", minsize=440)

        topbar = tk.Frame(left, bg=COLORS["bg"])
        topbar.pack(fill="x", padx=18, pady=(16, 8))
        heading = tk.Frame(topbar, bg=COLORS["bg"])
        heading.pack(side="left", fill="x", expand=True)
        tk.Label(
            heading,
            text="POS / New Order",
            font=FONTS["title"],
            bg=COLORS["bg"],
            fg=COLORS["text"],
        ).pack(anchor="w")
        tk.Label(
            heading,
            text="Select menu items to build a new order",
            font=FONTS["small"],
            bg=COLORS["bg"],
            fg=COLORS["text_muted"],
        ).pack(anchor="w", pady=(2, 0))

        search_box = tk.Frame(
            topbar,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=8,
            pady=4,
        )
        search_box.pack(side="right")
        tk.Label(search_box, text="⌕", bg=COLORS["card"], font=FONTS["heading"], fg=COLORS["primary"]).pack(side="left", padx=(0, 5))
        self.search_entry = ttk.Entry(search_box, textvariable=self.search_var, width=22)
        self.search_entry.pack(side="left")
        self.search_var.trace_add("write", lambda *_: self._render_products())

        # Category buttons bar
        self.cat_bar = tk.Frame(left, bg=COLORS["bg"])
        self.cat_bar.pack(fill="x", padx=18, pady=(2, 8))

        # Scrollable product grid
        self.prod_scroll = ScrollableFrame(left, bg=COLORS["bg"])
        self.prod_scroll.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.prod_grid = self.prod_scroll.inner

        # ---- RIGHT: Cart & Billing ----
        right = tk.Frame(pane, bg=COLORS["card"], width=370)
        pane.add(right, stretch="never", minsize=350)

        chdr = tk.Frame(right, bg=COLORS["primary"], padx=14, pady=11)
        chdr.pack(fill="x")
        tk.Label(
            chdr,
            text="▣  Current Order",
            fg="#FFFFFF",
            bg=COLORS["primary"],
            font=FONTS["heading"],
        ).pack(side="left")
        tk.Label(
            chdr,
            textvariable=self.cart_count_var,
            fg="#EAF2FF",
            bg=COLORS["primary"],
            font=FONTS["small_bold"],
        ).pack(side="right")

        # Order type & table selector
        meta = tk.Frame(right, bg=COLORS["card"], padx=14, pady=10)
        meta.pack(fill="x")

        type_row = tk.Frame(meta, bg=COLORS["card"])
        type_row.pack(fill="x", pady=(0, 6))
        tk.Label(type_row, text="Order Type:", font=FONTS["small_bold"], bg=COLORS["card"]).pack(side="left", padx=(0, 8))
        for ot in ORDER_TYPES:
            ttk.Radiobutton(
                type_row,
                text=ot,
                value=ot,
                variable=self.order_type_var,
                style="Card.TRadiobutton",
                command=self._toggle_order_type,
            ).pack(side="left", padx=(0, 10))

        self.table_row = tk.Frame(meta, bg=COLORS["card"])
        tk.Label(self.table_row, text="Table:", font=FONTS["small_bold"], bg=COLORS["card"], width=10, anchor="w").pack(side="left")
        self.table_combo = ttk.Combobox(self.table_row, textvariable=self.table_var, state="readonly", width=26)
        self.table_combo.pack(side="left", fill="x", expand=True)

        self.cust_row = tk.Frame(meta, bg=COLORS["card"])
        tk.Label(self.cust_row, text="Customer:", font=FONTS["small_bold"], bg=COLORS["card"], width=10, anchor="w").pack(side="left")
        ttk.Entry(self.cust_row, textvariable=self.cust_name_var, width=16).pack(side="left", fill="x", expand=True, padx=(0, 4))
        ttk.Entry(self.cust_row, textvariable=self.cust_phone_var, width=13).pack(side="left")

        notes_row = tk.Frame(meta, bg=COLORS["card"])
        notes_row.pack(fill="x", pady=(4, 0))
        tk.Label(notes_row, text="Order Note:", font=FONTS["small_bold"], bg=COLORS["card"], width=10, anchor="w").pack(side="left")
        ttk.Entry(notes_row, textvariable=self.order_notes_var).pack(side="left", fill="x", expand=True)

        self._toggle_order_type()

        tk.Frame(right, bg=COLORS["border"], height=1).pack(fill="x")
        cart_columns = tk.Frame(right, bg=COLORS["card_alt"], padx=12, pady=6)
        cart_columns.pack(fill="x")
        tk.Label(cart_columns, text="ITEM", fg=COLORS["text_muted"], bg=COLORS["card_alt"], font=FONTS["small_bold"]).pack(side="left")
        tk.Label(cart_columns, text="QTY / TOTAL", fg=COLORS["text_muted"], bg=COLORS["card_alt"], font=FONTS["small_bold"]).pack(side="right")

        # Scrollable cart items list
        self.cart_scroll = ScrollableFrame(right, bg=COLORS["card"])
        self.cart_scroll.pack(fill="both", expand=True, padx=4, pady=2)

        tk.Frame(right, bg=COLORS["border"], height=1).pack(fill="x")

        # Totals & adjustments
        totals_box = tk.Frame(right, bg=COLORS["card_alt"], padx=14, pady=10)
        totals_box.pack(fill="x")

        def add_row(r: int, label: str, var: tk.StringVar, bold: bool = False):
            tk.Label(
                totals_box,
                text=label,
                bg=COLORS["card_alt"],
                fg=COLORS["text"],
                font=FONTS["heading"] if bold else FONTS["body"],
            ).grid(row=r, column=0, sticky="w", pady=2)
            tk.Label(
                totals_box,
                textvariable=var,
                bg=COLORS["card_alt"],
                fg=COLORS["primary_hover"] if bold else COLORS["text"],
                font=FONTS["title"] if bold else FONTS["body_bold"],
            ).grid(row=r, column=1, sticky="e", pady=2)

        totals_box.grid_columnconfigure(0, weight=1)
        totals_box.grid_columnconfigure(1, weight=1)

        add_row(0, "Subtotal:", self.subtotal_lbl_var)

        tk.Label(totals_box, text="Discount (F4):", bg=COLORS["card_alt"], font=FONTS["body"]).grid(row=1, column=0, sticky="w", pady=2)
        self.discount_entry = ttk.Entry(totals_box, textvariable=self.discount_var, width=12, justify="right")
        self.discount_entry.grid(row=1, column=1, sticky="e", pady=2)

        tk.Label(totals_box, text="Extra Charges:", bg=COLORS["card_alt"], font=FONTS["body"]).grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(totals_box, textvariable=self.charges_var, width=12, justify="right").grid(row=2, column=1, sticky="e", pady=2)

        add_row(3, "Tax:", self.tax_lbl_var)
        add_row(4, "FINAL TOTAL:", self.total_lbl_var, bold=True)

        self.discount_var.trace_add("write", lambda *_: self._recalc_totals())
        self.charges_var.trace_add("write", lambda *_: self._recalc_totals())

        # Action buttons
        btns = tk.Frame(right, bg=COLORS["card"], padx=12, pady=8)
        btns.pack(fill="x")
        make_button(btns, "Clear Cart", self.clear_cart, variant="secondary", padx=10, pady=7).pack(side="left")
        make_button(
            btns,
            "Save Pending (F9)",
            lambda: self._open_checkout(mode="pending"),
            variant="accent",
            padx=10,
            pady=7,
        ).pack(side="left", padx=6)
        make_button(
            btns,
            "Checkout / Pay (F10)",
            lambda: self._open_checkout(mode="pay"),
            variant="success",
            padx=12,
            pady=9,
        ).pack(side="right", fill="x", expand=True)

        tk.Label(
            right,
            text="Item keys add products  •  F2 Search  •  F9 Save  •  F10 Pay",
            bg=COLORS["card"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
        ).pack(pady=(0, 6))

    def _bind_shortcuts(self) -> None:
        self.bind_all("<F2>", lambda _e: self._focus_if_visible(self.search_entry))
        self.bind_all("<F4>", lambda _e: self._focus_if_visible(self.discount_entry))
        self.bind_all("<F9>", lambda _e: self._shortcut_if_visible(lambda: self._open_checkout("pending")))
        self.bind_all("<F10>", lambda _e: self._shortcut_if_visible(lambda: self._open_checkout("pay")))
        root = self.winfo_toplevel()
        self._shortcut_binding_id = root.bind("<KeyPress>", self._handle_product_key, add="+")
        self.bind("<Destroy>", self._unbind_product_keys, add="+")

    def _unbind_product_keys(self, event: tk.Event) -> None:
        if event.widget is not self:
            return
        self._clear_shortcut_sequence()
        if self._shortcut_binding_id:
            self.winfo_toplevel().unbind("<KeyPress>", self._shortcut_binding_id)
            self._shortcut_binding_id = None

    def _handle_product_key(self, event: tk.Event) -> Optional[str]:
        if not self.winfo_ismapped():
            return None

        focus = self.focus_get()
        if isinstance(focus, (tk.Entry, ttk.Entry, tk.Text, tk.Spinbox, ttk.Spinbox, ttk.Combobox)):
            self._clear_shortcut_sequence()
            return None

        digit = event.char if event.char.isdigit() else ""
        if not digit and event.keysym.startswith("KP_") and event.keysym[-1:].isdigit():
            digit = event.keysym[-1]
        if not digit:
            return None

        sequence = self._shortcut_buffer + digit
        product, has_longer_match = resolve_shortcut(self._shortcut_products, sequence)
        if product is None and not has_longer_match:
            sequence = digit
            product, has_longer_match = resolve_shortcut(self._shortcut_products, sequence)

        if product is not None and not has_longer_match:
            self._clear_shortcut_sequence()
            self.add_to_cart(product)
            return "break"

        if product is not None or has_longer_match:
            self._shortcut_buffer = sequence
            self._schedule_shortcut_flush()
            return "break"

        self._clear_shortcut_sequence()
        return "break"

    def _schedule_shortcut_flush(self) -> None:
        if self._shortcut_after_id:
            self.after_cancel(self._shortcut_after_id)
        self._shortcut_after_id = self.after(650, self._flush_shortcut_sequence)

    def _flush_shortcut_sequence(self) -> None:
        self._shortcut_after_id = None
        product, _ = resolve_shortcut(self._shortcut_products, self._shortcut_buffer)
        self._shortcut_buffer = ""
        if product is not None and self.winfo_ismapped():
            self.add_to_cart(product)

    def _clear_shortcut_sequence(self) -> None:
        if self._shortcut_after_id and self.winfo_exists():
            self.after_cancel(self._shortcut_after_id)
        self._shortcut_after_id = None
        self._shortcut_buffer = ""

    def _focus_if_visible(self, widget: tk.Widget) -> None:
        if self.winfo_ismapped():
            widget.focus_set()

    def _shortcut_if_visible(self, fn: Callable[[], None]) -> None:
        if self.winfo_ismapped() and self._cart:
            fn()

    def _toggle_order_type(self) -> None:
        if self.order_type_var.get() == "Dine-in":
            self.cust_row.pack_forget()
            self.table_row.pack(fill="x", pady=(2, 0))
            self._load_available_tables()
        else:
            self.table_row.pack_forget()
            self.cust_row.pack(fill="x", pady=(2, 0))

    def _load_available_tables(self) -> None:
        tables = self.ctx.tables.list_tables(active_only=True, available_only=True)
        self._table_map = {}
        labels = []
        for t in tables:
            lbl = f"{t['table_number']} — {t['display_name']} ({t['capacity']} seats)"
            self._table_map[lbl] = int(t["id"])
            labels.append(lbl)
        self.table_combo["values"] = labels
        if labels and self.table_var.get() not in labels:
            self.table_var.set(labels[0])
        elif not labels:
            self.table_var.set("")

    def refresh(self) -> None:
        default_charge = self.ctx.settings.get_float("default_additional_charge", 0.0)
        if not self._cart:
            self.charges_var.set(f"{default_charge:g}")
        products = self.ctx.products.list_products(active_only=True, available_only=True)
        self._shortcut_products = {
            str(int(product["shortcut_key"])): dict(product)
            for product in products
            if product["shortcut_key"] is not None
        }
        self._render_categories()
        self._render_products()
        if self.order_type_var.get() == "Dine-in":
            self._load_available_tables()
        self._render_cart()
        self._recalc_totals()

    def _render_categories(self) -> None:
        for w in self.cat_bar.winfo_children():
            w.destroy()
        cats = self.ctx.products.list_categories(active_only=True)

        def select(cid: Optional[int]) -> None:
            self._selected_category_id = cid
            self._render_categories()
            self._render_products()

        all_variant = "primary" if self._selected_category_id is None else "secondary"
        make_button(self.cat_bar, "All", lambda: select(None), variant=all_variant, padx=10, pady=4).pack(
            side="left", padx=(0, 5), pady=2
        )
        for cat in cats:
            cid = int(cat["id"])
            variant = "primary" if self._selected_category_id == cid else "secondary"
            make_button(
                self.cat_bar,
                cat["name"],
                lambda c=cid: select(c),
                variant=variant,
                padx=10,
                pady=4,
            ).pack(side="left", padx=(0, 5), pady=2)

    def _render_products(self) -> None:
        for w in self.prod_grid.winfo_children():
            w.destroy()
        prods = self.ctx.products.list_products(
            category_id=self._selected_category_id,
            search=self.search_var.get(),
            active_only=True,
            available_only=True,
        )
        sym = self.ctx.currency()
        cols = 3
        for c in range(cols):
            self.prod_grid.grid_columnconfigure(c, weight=1, uniform="pgrid")

        if not prods:
            tk.Label(
                self.prod_grid,
                text="No matching available products found.",
                bg=COLORS["bg"],
                fg=COLORS["text_muted"],
                font=FONTS["body"],
            ).grid(row=0, column=0, columnspan=cols, pady=30)
            return

        for idx, p in enumerate(prods):
            r, c = divmod(idx, cols)
            card = tk.Frame(
                self.prod_grid,
                bg=COLORS["card"],
                highlightbackground=COLORS["border"],
                highlightthickness=1,
                padx=11,
                pady=10,
                cursor="hand2",
            )
            card.grid(row=r, column=c, sticky="nsew", padx=5, pady=5)

            card_head = tk.Frame(card, bg=COLORS["card"])
            card_head.pack(fill="x")
            lbl_name = tk.Label(
                card_head,
                text=p["name"],
                font=FONTS["body_bold"],
                bg=COLORS["card"],
                fg=COLORS["text"],
                wraplength=145,
                justify="left",
                anchor="w",
            )
            lbl_name.pack(side="left", fill="x", expand=True)
            shortcut_label = tk.Label(
                card_head,
                text=f"KEY {p['shortcut_key']}",
                font=FONTS["small_bold"],
                bg=COLORS["primary_light"],
                fg=COLORS["primary_hover"],
                padx=6,
                pady=2,
            )
            shortcut_label.pack(side="right", padx=(4, 0), anchor="n")

            lbl_cat = tk.Label(
                card,
                text=p["category_name"],
                font=FONTS["small"],
                bg=COLORS["card"],
                fg=COLORS["text_muted"],
                anchor="w",
            )
            lbl_cat.pack(fill="x", pady=(2, 6))

            bottom = tk.Frame(card, bg=COLORS["card"])
            bottom.pack(fill="x")
            lbl_price = tk.Label(
                bottom,
                text=format_currency(p["price"], sym),
                font=FONTS["heading"],
                bg=COLORS["card"],
                fg=COLORS["primary"],
            )
            lbl_price.pack(side="left")
            add_btn = make_button(
                bottom,
                "+ Add",
                lambda prod=dict(p): self.add_to_cart(prod),
                variant="primary",
                padx=8,
                pady=3,
            )
            add_btn.pack(side="right")

            for widget in (card, card_head, lbl_name, shortcut_label, lbl_cat, lbl_price):
                widget.bind("<Button-1>", lambda _e, prod=dict(p): self.add_to_cart(prod))

    def add_to_cart(self, product: Dict) -> None:
        pid = int(product["id"])
        for line in self._cart:
            if line["product_id"] == pid:
                line["quantity"] += 1
                self._render_cart()
                self._recalc_totals()
                return
        self._cart.append(
            {
                "product_id": pid,
                "product_name": product["name"],
                "unit_price": float(product["price"]),
                "quantity": 1,
                "notes": "",
            }
        )
        self._render_cart()
        self._recalc_totals()

    def _change_qty(self, index: int, delta: int) -> None:
        if 0 <= index < len(self._cart):
            new_q = self._cart[index]["quantity"] + delta
            if new_q <= 0:
                self._cart.pop(index)
            else:
                self._cart[index]["quantity"] = new_q
            self._render_cart()
            self._recalc_totals()

    def _remove_item(self, index: int) -> None:
        if 0 <= index < len(self._cart):
            self._cart.pop(index)
            self._render_cart()
            self._recalc_totals()

    def clear_cart(self) -> None:
        self._cart.clear()
        self.discount_var.set("0")
        self.order_notes_var.set("")
        self.cust_name_var.set("")
        self.cust_phone_var.set("")
        self._render_cart()
        self._recalc_totals()

    def _render_cart(self) -> None:
        for w in self.cart_scroll.inner.winfo_children():
            w.destroy()
        item_count = sum(line["quantity"] for line in self._cart)
        self.cart_count_var.set(f"{item_count} item{'s' if item_count != 1 else ''}")
        sym = self.ctx.currency()
        if not self._cart:
            tk.Label(
                self.cart_scroll.inner,
                text="▣\n\nYour order is empty\nTap a product or press its key",
                bg=COLORS["card"],
                fg=COLORS["text_muted"],
                font=FONTS["body"],
                justify="center",
            ).pack(pady=34)
            return

        for idx, line in enumerate(self._cart):
            bg = COLORS["row_even"] if idx % 2 == 0 else COLORS["row_odd"]
            row = tk.Frame(self.cart_scroll.inner, bg=bg, padx=8, pady=6)
            row.pack(fill="x", pady=1)

            top = tk.Frame(row, bg=bg)
            top.pack(fill="x")
            tk.Label(top, text=line["product_name"], bg=bg, fg=COLORS["text"], font=FONTS["body_bold"]).pack(side="left")
            tk.Button(
                top,
                text="✕",
                bg=bg,
                fg=COLORS["danger"],
                bd=0,
                cursor="hand2",
                font=FONTS["small_bold"],
                command=lambda i=idx: self._remove_item(i),
            ).pack(side="right")

            btm = tk.Frame(row, bg=bg)
            btm.pack(fill="x", pady=(3, 0))
            tk.Button(
                btm, text="−", width=2, bg=COLORS["border"], bd=0, cursor="hand2",
                command=lambda i=idx: self._change_qty(i, -1),
            ).pack(side="left")
            tk.Label(btm, text=f" {line['quantity']:g} ", bg=bg, font=FONTS["body_bold"], width=4).pack(side="left")
            tk.Button(
                btm, text="+", width=2, bg=COLORS["border"], bd=0, cursor="hand2",
                command=lambda i=idx: self._change_qty(i, 1),
            ).pack(side="left")

            tk.Label(
                btm,
                text=f"× {format_currency(line['unit_price'], sym)}",
                bg=bg,
                fg=COLORS["text_muted"],
                font=FONTS["small"],
            ).pack(side="left", padx=(6, 0))

            line_total = line["quantity"] * line["unit_price"]
            tk.Label(
                btm,
                text=format_currency(line_total, sym),
                bg=bg,
                fg=COLORS["text"],
                font=FONTS["body_bold"],
            ).pack(side="right")

    def _safe_totals(self) -> Optional[Dict[str, float]]:
        try:
            disc = parse_non_negative_float(self.discount_var.get() or "0", "Discount")
            chg = parse_non_negative_float(self.charges_var.get() or "0", "Additional charges")
            return self.ctx.orders.calculate_totals(self._cart, discount_amount=disc, additional_charges=chg)
        except Exception:
            return None

    def _recalc_totals(self) -> None:
        sym = self.ctx.currency()
        totals = self._safe_totals()
        if totals is None:
            return
        self.subtotal_lbl_var.set(format_currency(totals["subtotal"], sym))
        tax_txt = format_currency(totals["tax_amount"], sym)
        if totals["tax_percent"] > 0:
            tax_txt += f" ({totals['tax_percent']:g}%)"
        self.tax_lbl_var.set(tax_txt)
        self.total_lbl_var.set(format_currency(totals["total_amount"], sym))

    def _open_checkout(self, mode: str = "pay") -> None:
        if not self._cart:
            messagebox.showwarning("Empty Cart", "Please add at least one product before saving.", parent=self)
            return

        order_type = self.order_type_var.get()
        table_id: Optional[int] = None
        if order_type == "Dine-in":
            table_id = self._table_map.get(self.table_var.get())
            if not table_id:
                messagebox.showwarning(
                    "Table Required",
                    "Please select an available table for this Dine-in order (or add a table first).",
                    parent=self,
                )
                return

        try:
            disc = parse_non_negative_float(self.discount_var.get() or "0", "Discount")
            chg = parse_non_negative_float(self.charges_var.get() or "0", "Additional charges")
            totals = self.ctx.orders.calculate_totals(self._cart, discount_amount=disc, additional_charges=chg)
        except Exception as exc:
            messagebox.showerror("Invalid Billing Amount", str(exc), parent=self)
            return

        if mode == "pending":
            self._save_order_now(
                order_type=order_type,
                table_id=table_id,
                discount=disc,
                charges=chg,
                payments=[],
                initial_status="Pending",
                print_receipt=self.ctx.settings.get_bool("printer_auto_print", False),
            )
            return

        CheckoutDialog(
            self,
            self.ctx,
            total_amount=totals["total_amount"],
            order_type=order_type,
            on_confirm=lambda payments, status, should_print: self._save_order_now(
                order_type=order_type,
                table_id=table_id,
                discount=disc,
                charges=chg,
                payments=payments,
                initial_status=status,
                print_receipt=should_print,
            ),
        )

    def _save_order_now(
        self,
        order_type: str,
        table_id: Optional[int],
        discount: float,
        charges: float,
        payments: List[Dict],
        initial_status: str,
        print_receipt: bool,
    ) -> None:
        try:
            order = self.ctx.orders.create_order(
                items=self._cart,
                order_type=order_type,
                table_id=table_id,
                customer_name=self.cust_name_var.get(),
                customer_phone=self.cust_phone_var.get(),
                order_notes=self.order_notes_var.get(),
                discount_amount=discount,
                additional_charges=charges,
                payments=payments,
                initial_status=initial_status,
            )
        except Exception as exc:
            messagebox.showerror("Save Order Failed", str(exc), parent=self)
            return

        self.clear_cart()
        if order_type == "Dine-in":
            self._load_available_tables()
        if self.on_order_saved:
            self.on_order_saved()

        if print_receipt:
            self._print_with_preview(order)
        else:
            sym = self.ctx.currency()
            chg_msg = ""
            if float(order.get("change_amount", 0)) > 0:
                chg_msg = f"\nCash Change: {format_currency(order['change_amount'], sym)}"
            messagebox.showinfo(
                "Order Saved",
                f"Bill {order['bill_number']} saved successfully!\n"
                f"Total: {format_currency(order['total_amount'], sym)}\n"
                f"Paid: {format_currency(order['paid_amount'], sym)} ({order['payment_status']})"
                f"{chg_msg}",
                parent=self,
            )

    def _print_with_preview(self, order: Dict) -> None:
        res = self.ctx.printer.print_order(order)
        ReceiptPreviewDialog(
            self,
            title=f"Receipt — {order['bill_number']}",
            receipt_text=res.receipt_text,
            status_message=res.message,
            is_error=not res.success,
            on_retry_print=lambda: self._print_with_preview(order),
        )


class CheckoutDialog(tk.Toplevel):
    """Supports single payment, split multi-method payments, partial payment & cash change."""

    def __init__(
        self,
        parent,
        ctx: AppContext,
        total_amount: float,
        order_type: str,
        on_confirm: Callable[[List[Dict], str, bool], None],
    ) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.total_amount = round(float(total_amount), 2)
        self.on_confirm = on_confirm
        self.sym = ctx.currency()
        self.allow_partial = ctx.settings.get_bool("allow_partial_payments", True)

        self.title("Checkout & Payment")
        self.geometry("500x520")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.grab_set()

        self.primary_method = tk.StringVar(value="Cash")
        self.primary_amount = tk.StringVar(value=f"{self.total_amount:g}")
        self.primary_ref = tk.StringVar()

        self.split_enabled = tk.BooleanVar(value=False)
        self.second_method = tk.StringVar(value="JazzCash")
        self.second_amount = tk.StringVar(value="0")
        self.second_ref = tk.StringVar()

        self.status_var = tk.StringVar(value="Completed" if order_type == "Takeaway" else "Pending")
        self.print_var = tk.BooleanVar(value=True)

        self.summary_var = tk.StringVar()

        tk.Label(
            self,
            text=f"Amount Due: {format_currency(self.total_amount, self.sym)}",
            font=FONTS["hero"],
            bg=COLORS["accent"],
            fg="#FFFFFF",
            pady=14,
        ).pack(fill="x")

        body = tk.Frame(self, bg=COLORS["bg"], padx=18, pady=12)
        body.pack(fill="both", expand=True)

        # Primary payment
        p1 = Card(body, padx=12, pady=10)
        p1.pack(fill="x", pady=(0, 8))
        tk.Label(p1.body, text="Payment 1", font=FONTS["subheading"], bg=COLORS["card"]).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 4))
        tk.Label(p1.body, text="Method:", bg=COLORS["card"]).grid(row=1, column=0, sticky="w", pady=3)
        ttk.Combobox(p1.body, textvariable=self.primary_method, values=PAYMENT_METHODS, state="readonly", width=18).grid(row=1, column=1, sticky="ew", pady=3)
        tk.Label(p1.body, text="Amount Received:", bg=COLORS["card"]).grid(row=2, column=0, sticky="w", pady=3)
        amt_entry = ttk.Entry(p1.body, textvariable=self.primary_amount, width=20, justify="right")
        amt_entry.grid(row=2, column=1, sticky="ew", pady=3)
        tk.Label(p1.body, text="Ref No. (optional):", bg=COLORS["card"]).grid(row=3, column=0, sticky="w", pady=3)
        ttk.Entry(p1.body, textvariable=self.primary_ref, width=20).grid(row=3, column=1, sticky="ew", pady=3)
        p1.body.grid_columnconfigure(1, weight=1)

        # Quick cash buttons
        qrow = tk.Frame(body, bg=COLORS["bg"])
        qrow.pack(fill="x", pady=(0, 8))
        for val in (self.total_amount, 500, 1000, 2000, 5000):
            lbl = "Exact" if val == self.total_amount else f"{int(val)}"
            make_button(
                qrow,
                lbl,
                lambda v=val: self.primary_amount.set(f"{v:g}"),
                variant="secondary",
                padx=8,
                pady=3,
            ).pack(side="left", padx=(0, 5))

        # Split payment option
        ttk.Checkbutton(
            body,
            text="Split payment (use a second payment method)",
            variable=self.split_enabled,
            command=self._toggle_split,
        ).pack(anchor="w", pady=(2, 4))

        self.p2 = Card(body, padx=12, pady=8)
        tk.Label(self.p2.body, text="Method 2:", bg=COLORS["card"]).grid(row=0, column=0, sticky="w", pady=2)
        ttk.Combobox(self.p2.body, textvariable=self.second_method, values=PAYMENT_METHODS, state="readonly", width=18).grid(row=0, column=1, sticky="ew", pady=2)
        tk.Label(self.p2.body, text="Amount:", bg=COLORS["card"]).grid(row=1, column=0, sticky="w", pady=2)
        ttk.Entry(self.p2.body, textvariable=self.second_amount, width=20, justify="right").grid(row=1, column=1, sticky="ew", pady=2)
        tk.Label(self.p2.body, text="Ref No. (optional):", bg=COLORS["card"]).grid(row=2, column=0, sticky="w", pady=2)
        ttk.Entry(self.p2.body, textvariable=self.second_ref, width=20).grid(row=2, column=1, sticky="ew", pady=2)
        self.p2.body.grid_columnconfigure(1, weight=1)

        # Summary & options
        self.summary_label = tk.Label(
            body, textvariable=self.summary_var, bg=COLORS["card"], fg=COLORS["text"],
            font=FONTS["body_bold"], pady=8, padx=10,
            highlightbackground=COLORS["border"], highlightthickness=1, justify="left",
        )
        self.summary_label.pack(fill="x", pady=(8, 8))

        opt_row = tk.Frame(body, bg=COLORS["bg"])
        opt_row.pack(fill="x")
        tk.Label(opt_row, text="Order Status:", bg=COLORS["bg"], font=FONTS["small_bold"]).pack(side="left", padx=(0, 6))
        ttk.Combobox(
            opt_row,
            textvariable=self.status_var,
            values=("Pending", "Preparing", "Ready", "Served", "Completed"),
            state="readonly",
            width=14,
        ).pack(side="left")
        ttk.Checkbutton(opt_row, text="Print 80mm Receipt", variable=self.print_var).pack(side="right")

        btns = tk.Frame(self, bg=COLORS["bg"], padx=18, pady=12)
        btns.pack(fill="x")
        make_button(btns, "Cancel", self.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Confirm & Save Order", self._confirm, variant="success").pack(side="right")

        for v in (self.primary_method, self.primary_amount, self.second_method, self.second_amount, self.split_enabled):
            v.trace_add("write", lambda *_: self._recalc())

        self._recalc()
        amt_entry.focus_set()
        amt_entry.select_range(0, "end")

    def _toggle_split(self) -> None:
        if self.split_enabled.get():
            self.p2.pack(fill="x", pady=(0, 6), before=self.summary_label)
        else:
            self.p2.pack_forget()
            self.second_amount.set("0")
        self._recalc()

    def _gather_payments(self) -> List[Dict]:
        payments = []
        a1 = float((self.primary_amount.get() or "0").replace(",", "").strip() or 0)
        if a1 > 0:
            payments.append(
                {
                    "method": self.primary_method.get(),
                    "amount": a1,
                    "reference_no": self.primary_ref.get().strip(),
                }
            )
        if self.split_enabled.get():
            a2 = float((self.second_amount.get() or "0").replace(",", "").strip() or 0)
            if a2 > 0:
                payments.append(
                    {
                        "method": self.second_method.get(),
                        "amount": a2,
                        "reference_no": self.second_ref.get().strip(),
                    }
                )
        return payments

    def _recalc(self) -> None:
        try:
            payments = self._gather_payments()
            _, applied, change, status = compute_payment_allocations(
                self.total_amount, payments, allow_partial=self.allow_partial
            )
            rem = max(0.0, self.total_amount - applied)
            msg = (
                f"Paid Applied: {format_currency(applied, self.sym)}   |   "
                f"Status: {status}\n"
                f"Cash Change: {format_currency(change, self.sym)}   |   "
                f"Balance Due: {format_currency(rem, self.sym)}"
            )
            self.summary_var.set(msg)
            self.summary_label.configure(fg=COLORS["success"] if status == "Paid" else COLORS["warning"])
        except Exception as exc:
            self.summary_var.set(f"⚠ {exc}")
            self.summary_label.configure(fg=COLORS["danger"])

    def _confirm(self) -> None:
        try:
            payments = self._gather_payments()
            compute_payment_allocations(
                self.total_amount, payments, allow_partial=self.allow_partial
            )
        except Exception as exc:
            messagebox.showerror("Payment Error", str(exc), parent=self)
            return
        self.destroy()
        self.on_confirm(payments, self.status_var.get(), self.print_var.get())
