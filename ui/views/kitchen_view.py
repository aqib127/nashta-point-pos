"""Dedicated offline Kitchen Order Management screen (KDS)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import PageHeader, ScrollableFrame, make_button
from utils.formatting import format_display_datetime


class KitchenView(tk.Frame):
    """Owner-operated kitchen prep board. Strictly never modifies payment records."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.show_completed_var = tk.BooleanVar(value=False)
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Kitchen Orders",
            "Track preparation status locally — updates never alter payments or financial totals",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        ttk.Checkbutton(
            header.actions,
            text="Show Served / Completed",
            variable=self.show_completed_var,
            command=self.refresh,
        ).pack(side="left", padx=(0, 10))
        make_button(header.actions, "Refresh", self.refresh, variant="primary").pack(side="left")

        self.scroll = ScrollableFrame(self, bg=COLORS["bg"])
        self.scroll.pack(fill="both", expand=True, padx=14, pady=(0, 14))

    def refresh(self) -> None:
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        orders = self.ctx.orders.list_kitchen_orders(include_completed=self.show_completed_var.get())
        if not orders:
            tk.Label(
                self.scroll.inner,
                text="All caught up! No active kitchen orders right now.",
                bg=COLORS["bg"],
                fg=COLORS["text_muted"],
                font=FONTS["heading"],
            ).pack(pady=60)
            return

        grid = self.scroll.inner
        cols = 3
        for c in range(cols):
            grid.grid_columnconfigure(c, weight=1, uniform="kds")

        accent_map = {
            "Pending": COLORS["warning"],
            "Preparing": COLORS["info"],
            "Ready": COLORS["success"],
            "Served": COLORS["accent"],
            "Completed": COLORS["text_muted"],
        }

        for idx, order in enumerate(orders):
            r, c = divmod(idx, cols)
            status = order["status"]
            accent = accent_map.get(status, COLORS["accent"])
            card = tk.Frame(
                grid,
                bg=COLORS["card"],
                highlightbackground=accent,
                highlightthickness=2,
            )
            card.grid(row=r, column=c, sticky="nsew", padx=6, pady=6)

            hdr = tk.Frame(card, bg=accent, padx=10, pady=7)
            hdr.pack(fill="x")
            tk.Label(hdr, text=order["bill_number"], font=FONTS["heading"], bg=accent, fg="#FFFFFF").pack(side="left")
            tk.Label(hdr, text=status.upper(), font=FONTS["small_bold"], bg=accent, fg="#FFFFFF").pack(side="right")

            meta = tk.Frame(card, bg=COLORS["card_alt"], padx=10, pady=5)
            meta.pack(fill="x")
            badge = (
                f"DINE-IN • Table {order['table_number']}"
                if order["order_type"] == "Dine-in" and order.get("table_number")
                else "TAKEAWAY"
            )
            tk.Label(meta, text=badge, font=FONTS["small_bold"], bg=COLORS["card_alt"], fg=COLORS["accent"]).pack(side="left")
            tk.Label(
                meta,
                text=format_display_datetime(order["created_at"])[-8:],
                font=FONTS["small"],
                bg=COLORS["card_alt"],
                fg=COLORS["text_muted"],
            ).pack(side="right")

            items_box = tk.Frame(card, bg=COLORS["card"], padx=12, pady=8)
            items_box.pack(fill="both", expand=True)
            for item in order["items"]:
                q = float(item["quantity"])
                q_str = f"{int(q)}" if abs(q - round(q)) < 1e-6 else f"{q:g}"
                tk.Label(
                    items_box,
                    text=f"{q_str}×  {item['product_name']}",
                    font=FONTS["body_bold"],
                    bg=COLORS["card"],
                    fg=COLORS["text"],
                    anchor="w",
                ).pack(fill="x", pady=1)
                if item.get("notes"):
                    tk.Label(
                        items_box,
                        text=f"    Note: {item['notes']}",
                        font=FONTS["small"],
                        bg=COLORS["card"],
                        fg=COLORS["warning"],
                        anchor="w",
                    ).pack(fill="x")

            if order.get("order_notes"):
                tk.Label(
                    items_box,
                    text=f"Order Note: {order['order_notes']}",
                    font=FONTS["small_bold"],
                    bg=COLORS["warning_bg"],
                    fg=COLORS["warning"],
                    wraplength=260,
                    justify="left",
                    padx=6,
                    pady=4,
                ).pack(fill="x", pady=(6, 0))

            actions = tk.Frame(card, bg=COLORS["card"], padx=10, pady=8)
            actions.pack(fill="x")
            oid = int(order["id"])
            if status == "Pending":
                make_button(actions, "Start Preparing", lambda i=oid: self._set_status(i, "Preparing"), variant="primary", pady=5).pack(fill="x")
            elif status == "Preparing":
                make_button(actions, "Mark Ready", lambda i=oid: self._set_status(i, "Ready"), variant="success", pady=5).pack(fill="x")
            elif status == "Ready":
                next_st = "Served" if order["order_type"] == "Dine-in" else "Completed"
                lbl = "Mark Served" if order["order_type"] == "Dine-in" else "Mark Collected / Complete"
                make_button(actions, lbl, lambda i=oid, s=next_st: self._set_status(i, s), variant="accent", pady=5).pack(fill="x")
            elif status == "Served":
                make_button(actions, "Complete Order", lambda i=oid: self._set_status(i, "Completed"), variant="success", pady=5).pack(fill="x")

    def _set_status(self, order_id: int, new_status: str) -> None:
        try:
            self.ctx.orders.update_order_status(order_id, new_status, kitchen_mode=True)
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Kitchen Update Error", str(exc), parent=self)
