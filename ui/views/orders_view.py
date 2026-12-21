"""Order management view: inspect, update status, settle balance, cancel, refund, reprint."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict

from config.app_config import ORDER_STATUSES, ORDER_TYPES, PAYMENT_METHODS
from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, ReceiptPreviewDialog, make_button, prompt_text_dialog
from utils.formatting import format_currency, format_display_datetime


class OrdersView(tk.Frame):
    """Full order history and lifecycle management (never silently deletes bills)."""

    def __init__(self, parent, ctx: AppContext) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.search_var = tk.StringVar()
        self.status_var = tk.StringVar(value="All")
        self.type_var = tk.StringVar(value="All")
        self.date_from_var = tk.StringVar()
        self.date_to_var = tk.StringVar()
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Orders",
            "View dine-in & takeaway orders, settle balances, cancel/refund with audit trail, and reprint receipts",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        fbar = Card(self, padx=12, pady=8)
        fbar.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(fbar.body, text="Search:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(fbar.body, textvariable=self.search_var, width=20).pack(side="left", padx=(4, 10))

        tk.Label(fbar.body, text="Status:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Combobox(fbar.body, textvariable=self.status_var, values=("All",) + ORDER_STATUSES, state="readonly", width=12).pack(side="left", padx=(4, 10))

        tk.Label(fbar.body, text="Type:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Combobox(fbar.body, textvariable=self.type_var, values=("All",) + ORDER_TYPES, state="readonly", width=11).pack(side="left", padx=(4, 10))

        tk.Label(fbar.body, text="From:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(fbar.body, textvariable=self.date_from_var, width=11).pack(side="left", padx=(4, 6))
        tk.Label(fbar.body, text="To:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left")
        ttk.Entry(fbar.body, textvariable=self.date_to_var, width=11).pack(side="left", padx=(4, 8))
        make_button(fbar.body, "Filter", self.refresh, variant="primary", padx=10, pady=4).pack(side="left")

        # Table card
        tcard = Card(self, padx=8, pady=8)
        tcard.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        self.table = DataTable(
            tcard.body,
            [
                ("bill", "Bill No.", 110, "w"),
                ("date", "Date / Time", 145, "w"),
                ("type", "Type / Table", 120, "w"),
                ("customer", "Customer", 130, "w"),
                ("total", "Total", 95, "e"),
                ("paid", "Paid", 95, "e"),
                ("pay_status", "Payment", 90, "center"),
                ("status", "Status", 95, "center"),
            ],
            height=15,
            on_double_click=lambda oid: self._show_details(int(oid)),
        )
        self.table.pack(fill="both", expand=True)

        # Action toolbar
        abar = tk.Frame(self, bg=COLORS["bg"])
        abar.pack(fill="x", padx=18, pady=(0, 14))
        make_button(abar, "View Details", self._selected_details, variant="accent").pack(side="left", padx=(0, 6))
        make_button(abar, "Reprint Receipt", self._reprint_selected, variant="secondary").pack(side="left", padx=(0, 6))
        make_button(abar, "Add Payment", self._add_payment_selected, variant="success").pack(side="left", padx=(0, 6))
        make_button(abar, "Mark Completed", lambda: self._set_status_selected("Completed"), variant="primary").pack(side="left", padx=(0, 6))
        make_button(abar, "Refund", self._refund_selected, variant="secondary").pack(side="right")
        make_button(abar, "Cancel Order", self._cancel_selected, variant="danger").pack(side="right", padx=(0, 6))

    def refresh(self) -> None:
        status = None if self.status_var.get() == "All" else self.status_var.get()
        otype = None if self.type_var.get() == "All" else self.type_var.get()
        orders = self.ctx.orders.list_orders(
            status=status,
            order_type=otype,
            date_from=self.date_from_var.get().strip() or None,
            date_to=self.date_to_var.get().strip() or None,
            search=self.search_var.get(),
        )
        sym = self.ctx.currency()
        rows = []
        for o in orders:
            t_info = f"Dine-in ({o['table_number']})" if o["order_type"] == "Dine-in" and o["table_number"] else o["order_type"]
            tag = None
            if o["status"] == "Cancelled":
                tag = "low"
            elif o["status"] == "Ready":
                tag = "ok"
            elif o["payment_status"] in ("Unpaid", "Partial"):
                tag = "warn"
            rows.append(
                (
                    str(o["id"]),
                    (
                        o["bill_number"],
                        format_display_datetime(o["created_at"]),
                        t_info,
                        o["customer_name"] or "—",
                        format_currency(o["total_amount"], sym),
                        format_currency(o["paid_amount"], sym),
                        o["payment_status"],
                        o["status"],
                    ),
                    tag,
                )
            )
        self.table.set_rows(rows)

    def _get_selected_id(self) -> int | None:
        iid = self.table.selected_iid()
        if not iid:
            messagebox.showinfo("Select Order", "Please select an order first.", parent=self)
            return None
        return int(iid)

    def _selected_details(self) -> None:
        oid = self._get_selected_id()
        if oid:
            self._show_details(oid)

    def _show_details(self, order_id: int) -> None:
        order = self.ctx.orders.get_order_details(order_id)
        if not order:
            return
        OrderDetailDialog(self, self.ctx, order, on_changed=self.refresh)

    def _reprint_selected(self) -> None:
        oid = self._get_selected_id()
        if not oid:
            return
        order = self.ctx.orders.get_order_details(oid)
        if not order:
            return
        res = self.ctx.printer.print_order(order, is_reprint=True)
        ReceiptPreviewDialog(
            self,
            title=f"Reprint — {order['bill_number']}",
            receipt_text=res.receipt_text,
            status_message=res.message,
            is_error=not res.success,
            on_retry_print=self._reprint_selected,
        )

    def _set_status_selected(self, new_status: str) -> None:
        oid = self._get_selected_id()
        if not oid:
            return
        try:
            self.ctx.orders.update_order_status(oid, new_status)
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Status Error", str(exc), parent=self)

    def _cancel_selected(self) -> None:
        oid = self._get_selected_id()
        if not oid:
            return
        reason = prompt_text_dialog(
            self,
            "Cancel Order",
            "Enter cancellation reason (preserved in audit log):",
            required=True,
        )
        if not reason:
            return
        if not messagebox.askyesno(
            "Confirm Cancellation",
            "Cancel this order? Its record stays in history, stock will be reversed, and any table will be released.",
            parent=self,
        ):
            return
        try:
            self.ctx.orders.cancel_order(oid, reason)
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Cancel Failed", str(exc), parent=self)

    def _add_payment_selected(self) -> None:
        oid = self._get_selected_id()
        if not oid:
            return
        order = self.ctx.orders.get_order_details(oid)
        if not order:
            return
        remaining = round(float(order["total_amount"]) - float(order["paid_amount"]), 2)
        if order["status"] == "Cancelled":
            messagebox.showwarning("Cancelled Order", "Cannot add payment to a cancelled order.", parent=self)
            return
        if remaining <= 0.01:
            messagebox.showinfo("Already Paid", "This order is already fully paid.", parent=self)
            return
        AddPaymentDialog(self, self.ctx, order, remaining, on_saved=self.refresh)

    def _refund_selected(self) -> None:
        oid = self._get_selected_id()
        if not oid:
            return
        order = self.ctx.orders.get_order_details(oid)
        if not order:
            return
        refundable = round(float(order["paid_amount"]) - float(order["refunded_amount"]), 2)
        if refundable <= 0.01:
            messagebox.showinfo("Nothing to Refund", "No net paid balance is available for refund.", parent=self)
            return
        RefundDialog(self, self.ctx, order, refundable, on_saved=self.refresh)


class OrderDetailDialog(tk.Toplevel):
    def __init__(self, parent, ctx: AppContext, order: Dict, on_changed) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.order = order
        self.on_changed = on_changed
        self.sym = ctx.currency()
        self.title(f"Order Details — {order['bill_number']}")
        self.geometry("620x580")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.grab_set()

        top = Card(self, padx=14, pady=10)
        top.pack(fill="x", padx=14, pady=(12, 8))
        info_txt = (
            f"Bill: {order['bill_number']}   |   Type: {order['order_type']}"
            + (f" (Table {order['table_number']})" if order.get("table_number") else "")
            + f"\nDate: {format_display_datetime(order['created_at'])}   |   Status: {order['status']}   |   Payment: {order['payment_status']}"
        )
        if order.get("customer_name") or order.get("customer_phone"):
            info_txt += f"\nCustomer: {order.get('customer_name') or '-'}  ({order.get('customer_phone') or '-'})"
        if order.get("order_notes"):
            info_txt += f"\nNotes: {order['order_notes']}"
        if order.get("cancel_reason"):
            info_txt += f"\nCancel Reason: {order['cancel_reason']}"
        if order.get("refund_reason"):
            info_txt += f"\nRefund Reason: {order['refund_reason']}"
        tk.Label(top.body, text=info_txt, bg=COLORS["card"], fg=COLORS["text"], justify="left", anchor="w").pack(fill="x")

        items_card = Card(self, padx=8, pady=8)
        items_card.pack(fill="both", expand=True, padx=14, pady=(0, 8))
        tbl = DataTable(
            items_card.body,
            [
                ("name", "Product", 240, "w"),
                ("qty", "Qty", 70, "center"),
                ("price", "Unit Price", 95, "e"),
                ("total", "Line Total", 100, "e"),
            ],
            height=7,
        )
        tbl.pack(fill="both", expand=True)
        tbl.set_rows(
            [
                (
                    str(i["id"]),
                    (
                        i["product_name"],
                        f"{float(i['quantity']):g}",
                        format_currency(i["unit_price"], self.sym),
                        format_currency(i["line_total"], self.sym),
                    ),
                    None,
                )
                for i in order["items"]
            ]
        )

        # Totals + status changer
        bottom = Card(self, padx=14, pady=10)
        bottom.pack(fill="x", padx=14, pady=(0, 8))
        tk.Label(
            bottom.body,
            text=(
                f"Subtotal: {format_currency(order['subtotal'], self.sym)}   "
                f"Discount: {format_currency(order['discount_amount'], self.sym)}   "
                f"Tax: {format_currency(order['tax_amount'], self.sym)}   "
                f"Charges: {format_currency(order['additional_charges'], self.sym)}\n"
                f"TOTAL: {format_currency(order['total_amount'], self.sym)}   |   "
                f"Paid: {format_currency(order['paid_amount'], self.sym)}   |   "
                f"Refunded: {format_currency(order['refunded_amount'], self.sym)}   |   "
                f"Change: {format_currency(order['change_amount'], self.sym)}"
            ),
            bg=COLORS["card"],
            font=FONTS["body_bold"],
            justify="left",
        ).pack(anchor="w")

        srow = tk.Frame(bottom.body, bg=COLORS["card"])
        srow.pack(fill="x", pady=(8, 0))
        if order["status"] != "Cancelled":
            tk.Label(srow, text="Update Status:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left", padx=(0, 6))
            sv = tk.StringVar(value=order["status"])
            ttk.Combobox(srow, textvariable=sv, values=("Pending", "Preparing", "Ready", "Served", "Completed"), state="readonly", width=13).pack(side="left")
            make_button(
                srow,
                "Save Status",
                lambda: self._update_status(sv.get()),
                variant="primary",
                padx=10,
                pady=4,
            ).pack(side="left", padx=(6, 0))

        make_button(srow, "Close", self.destroy, variant="secondary", padx=12, pady=4).pack(side="right")

    def _update_status(self, new_status: str) -> None:
        try:
            self.ctx.orders.update_order_status(int(self.order["id"]), new_status)
            self.on_changed()
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Error", str(exc), parent=self)


class AddPaymentDialog(tk.Toplevel):
    def __init__(self, parent, ctx: AppContext, order: Dict, remaining: float, on_saved) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.order = order
        self.on_saved = on_saved
        self.title(f"Add Payment — {order['bill_number']}")
        self.geometry("380x260")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.grab_set()

        self.method_var = tk.StringVar(value="Cash")
        self.amount_var = tk.StringVar(value=f"{remaining:g}")
        self.ref_var = tk.StringVar()

        body = tk.Frame(self, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=f"Balance Due: {format_currency(remaining, ctx.currency())}", font=FONTS["heading"], bg=COLORS["bg"], fg=COLORS["primary_hover"]).pack(anchor="w", pady=(0, 10))
        tk.Label(body, text="Payment Method", bg=COLORS["bg"]).pack(anchor="w")
        ttk.Combobox(body, textvariable=self.method_var, values=PAYMENT_METHODS, state="readonly").pack(fill="x", pady=(2, 8))
        tk.Label(body, text="Amount Received", bg=COLORS["bg"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.amount_var).pack(fill="x", pady=(2, 8))
        tk.Label(body, text="Transaction Ref (optional)", bg=COLORS["bg"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.ref_var).pack(fill="x", pady=(2, 12))

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x")
        make_button(btns, "Cancel", self.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Record Payment", self._save, variant="success").pack(side="right")

    def _save(self) -> None:
        try:
            self.ctx.payments.add_payment_to_order(
                int(self.order["id"]),
                [
                    {
                        "method": self.method_var.get(),
                        "amount": self.amount_var.get(),
                        "reference_no": self.ref_var.get().strip(),
                    }
                ],
                allow_partial=self.ctx.settings.get_bool("allow_partial_payments", True),
            )
            self.on_saved()
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Payment Failed", str(exc), parent=self)


class RefundDialog(tk.Toplevel):
    def __init__(self, parent, ctx: AppContext, order: Dict, refundable: float, on_saved) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.order = order
        self.on_saved = on_saved
        self.title(f"Refund Order — {order['bill_number']}")
        self.geometry("400x310")
        self.configure(bg=COLORS["bg"])
        self.transient(parent)
        self.grab_set()

        self.method_var = tk.StringVar(value="Cash")
        self.amount_var = tk.StringVar(value=f"{refundable:g}")
        self.reason_var = tk.StringVar()
        self.rev_stock_var = tk.BooleanVar(value=True)

        body = tk.Frame(self, bg=COLORS["bg"], padx=18, pady=14)
        body.pack(fill="both", expand=True)
        tk.Label(body, text=f"Max Refundable: {format_currency(refundable, ctx.currency())}", font=FONTS["heading"], bg=COLORS["bg"], fg=COLORS["danger"]).pack(anchor="w", pady=(0, 10))
        tk.Label(body, text="Refund Method", bg=COLORS["bg"]).pack(anchor="w")
        ttk.Combobox(body, textvariable=self.method_var, values=PAYMENT_METHODS, state="readonly").pack(fill="x", pady=(2, 8))
        tk.Label(body, text="Refund Amount", bg=COLORS["bg"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.amount_var).pack(fill="x", pady=(2, 8))
        tk.Label(body, text="Reason (required)", bg=COLORS["bg"]).pack(anchor="w")
        ttk.Entry(body, textvariable=self.reason_var).pack(fill="x", pady=(2, 8))
        ttk.Checkbutton(body, text="Reverse ingredient stock on full refund", variable=self.rev_stock_var).pack(anchor="w", pady=(2, 12))

        btns = tk.Frame(body, bg=COLORS["bg"])
        btns.pack(fill="x")
        make_button(btns, "Cancel", self.destroy, variant="secondary").pack(side="left")
        make_button(btns, "Confirm Refund", self._save, variant="danger").pack(side="right")

    def _save(self) -> None:
        try:
            self.ctx.orders.refund_order(
                int(self.order["id"]),
                self.amount_var.get(),
                self.method_var.get(),
                self.reason_var.get(),
                reverse_stock=self.rev_stock_var.get(),
            )
            self.on_saved()
            self.destroy()
        except Exception as exc:
            messagebox.showerror("Refund Failed", str(exc), parent=self)
