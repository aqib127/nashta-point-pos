"""Restaurant Settings, Printer Configuration & Admin Password view."""

from __future__ import annotations

import shutil
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable, Dict

from config.app_config import PRINTER_MODES
from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, PageHeader, ReceiptPreviewDialog, ScrollableFrame, make_button
from utils.security import safe_filename


class SettingsView(tk.Frame):
    """Editable restaurant info, currency/tax, 80mm thermal printer, and Admin password."""

    def __init__(
        self,
        parent,
        ctx: AppContext,
        on_settings_changed: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.on_settings_changed = on_settings_changed
        self.vars: Dict[str, tk.Variable] = {}
        self.cur_pw = tk.StringVar()
        self.new_pw = tk.StringVar()
        self.confirm_pw = tk.StringVar()
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Restaurant Settings",
            "Edit business details, currency, tax, 80mm thermal printer, and Admin password",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "Save Settings", self._save_settings, variant="success").pack(side="left")

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=18, pady=(0, 14))

        # Tab 1: Restaurant & Billing
        rest_tab = ScrollableFrame(nb, bg=COLORS["bg"])
        nb.add(rest_tab, text="Business & Billing")
        rc = Card(rest_tab.inner, padx=16, pady=14)
        rc.pack(fill="x", padx=8, pady=8)

        def add_entry(parent, row: int, label: str, key: str, width: int = 44):
            tk.Label(parent, text=label, bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=row, column=0, sticky="w", pady=5, padx=(0, 12))
            v = tk.StringVar()
            self.vars[key] = v
            ttk.Entry(parent, textvariable=v, width=width).grid(row=row, column=1, sticky="ew", pady=5)
            return v

        def add_check(parent, row: int, label: str, key: str):
            v = tk.BooleanVar()
            self.vars[key] = v
            ttk.Checkbutton(parent, text=label, variable=v, style="Card.TCheckbutton").grid(row=row, column=0, columnspan=2, sticky="w", pady=4)

        rc.body.grid_columnconfigure(1, weight=1)
        add_entry(rc.body, 0, "Restaurant Name:", "restaurant_name")
        add_entry(rc.body, 1, "Tagline:", "restaurant_tagline")
        add_entry(rc.body, 2, "Address:", "restaurant_address")
        add_entry(rc.body, 3, "Contact Number:", "restaurant_phone")
        add_entry(rc.body, 4, "Opening Hours:", "opening_hours")
        add_entry(rc.body, 5, "Receipt Footer Message:", "receipt_footer")
        add_entry(rc.body, 6, "Currency Code:", "currency_code", width=16)
        add_entry(rc.body, 7, "Currency Symbol:", "currency_symbol", width=16)
        add_entry(rc.body, 8, "Bill Number Prefix:", "bill_prefix", width=16)

        logo_v = tk.StringVar()
        self.vars["restaurant_logo_path"] = logo_v
        tk.Label(rc.body, text="Restaurant Logo:", bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=9, column=0, sticky="w", pady=5)
        lrow = tk.Frame(rc.body, bg=COLORS["card"])
        lrow.grid(row=9, column=1, sticky="ew", pady=5)
        ttk.Entry(lrow, textvariable=logo_v).pack(side="left", fill="x", expand=True, padx=(0, 6))
        make_button(lrow, "Browse", self._pick_logo, variant="secondary", padx=8, pady=3).pack(side="right")

        tc = Card(rest_tab.inner, padx=16, pady=14)
        tc.pack(fill="x", padx=8, pady=(0, 8))
        tc.body.grid_columnconfigure(1, weight=1)
        add_check(tc.body, 0, "Enable Tax on Bills", "tax_enabled")
        add_entry(tc.body, 1, "Tax Rate (%):", "tax_percent", width=12)
        add_entry(tc.body, 2, "Additional Charge Label:", "additional_charge_label", width=26)
        add_entry(tc.body, 3, "Default Additional Charge:", "default_additional_charge", width=12)
        add_check(tc.body, 4, "Allow Partial Payments on Orders", "allow_partial_payments")
        add_check(tc.body, 5, "Enable Low-Stock Alerts", "low_stock_alerts_enabled")

        tk.Label(tc.body, text="Deduct Recipe Stock When:", bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=6, column=0, sticky="w", pady=5)
        se_v = tk.StringVar()
        self.vars["stock_deduction_event"] = se_v
        ttk.Combobox(tc.body, textvariable=se_v, values=("on_complete", "on_create"), state="readonly", width=18).grid(row=6, column=1, sticky="w", pady=5)

        # Tab 2: 80mm Thermal Printer
        pr_tab = ScrollableFrame(nb, bg=COLORS["bg"])
        nb.add(pr_tab, text="80mm Thermal Printer")
        pc = Card(pr_tab.inner, padx=16, pady=14)
        pc.pack(fill="x", padx=8, pady=8)
        pc.body.grid_columnconfigure(1, weight=1)

        tk.Label(pc.body, text="Printer Mode:", bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=0, column=0, sticky="w", pady=5)
        pm_v = tk.StringVar()
        self.vars["printer_mode"] = pm_v
        ttk.Combobox(pc.body, textvariable=pm_v, values=PRINTER_MODES, state="readonly", width=18).grid(row=0, column=1, sticky="w", pady=5)

        add_entry(pc.body, 1, "USB / Device Path (device mode):", "printer_device_path")
        add_entry(pc.body, 2, "Network IP (network mode):", "printer_network_host")
        add_entry(pc.body, 3, "Network Port:", "printer_network_port", width=12)
        add_entry(pc.body, 4, "Serial Port (serial mode):", "printer_serial_port")
        add_entry(pc.body, 5, "Serial Baud Rate:", "printer_serial_baud", width=12)
        add_entry(pc.body, 6, "CUPS Printer Name (optional):", "printer_cups_name")
        add_entry(pc.body, 7, "Paper Width (chars, 32-48):", "printer_paper_width", width=12)
        add_check(pc.body, 8, "Auto-cut paper after receipt", "printer_auto_cut")
        add_check(pc.body, 9, "Auto-print when saving pending orders", "printer_auto_print")

        test_row = tk.Frame(pc.body, bg=COLORS["card"])
        test_row.grid(row=10, column=0, columnspan=2, sticky="w", pady=(12, 0))
        make_button(test_row, "Save & Print Test Receipt", self._test_print, variant="accent").pack(side="left")

        # Tab 3: Admin Account / Change Password
        pw_tab = tk.Frame(nb, bg=COLORS["bg"])
        nb.add(pw_tab, text="Admin Password")
        pwc = Card(pw_tab, padx=18, pady=16)
        pwc.pack(fill="x", padx=10, pady=10)
        tk.Label(pwc.body, text="Change Single Admin / Owner Password", font=FONTS["heading"], bg=COLORS["card"]).pack(anchor="w", pady=(0, 10))
        for lbl, var in (
            ("Current Password", self.cur_pw),
            ("New Password (min 6 chars, letter + number)", self.new_pw),
            ("Confirm New Password", self.confirm_pw),
        ):
            tk.Label(pwc.body, text=lbl, bg=COLORS["card"], font=FONTS["small_bold"]).pack(anchor="w")
            ttk.Entry(pwc.body, textvariable=var, show="•", width=36).pack(anchor="w", pady=(2, 8))
        make_button(pwc.body, "Update Password", self._change_password, variant="primary").pack(anchor="w", pady=(6, 0))

    def refresh(self) -> None:
        settings = self.ctx.settings.get_all()
        for key, var in self.vars.items():
            raw = settings.get(key, "")
            if isinstance(var, tk.BooleanVar):
                var.set(str(raw) == "1")
            else:
                var.set(str(raw))

    def _pick_logo(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Select Restaurant Logo",
            filetypes=[("Image files", "*.png *.jpg *.jpeg *.bmp *.gif")],
        )
        if not path:
            return
        try:
            src = Path(path)
            dest = self.ctx.settings.dirs["logos"] / f"logo_{safe_filename(src.name)}"
            shutil.copy2(src, dest)
            self.vars["restaurant_logo_path"].set(str(dest))
        except Exception as exc:
            messagebox.showerror("Logo Error", str(exc), parent=self)

    def _save_settings(self) -> None:
        updates = {}
        for key, var in self.vars.items():
            if isinstance(var, tk.BooleanVar):
                updates[key] = "1" if var.get() else "0"
            else:
                updates[key] = str(var.get()).strip()
        try:
            self.ctx.settings.update_many(updates)
            self.on_settings_changed()
            messagebox.showinfo("Saved", "Restaurant & printer settings saved successfully!", parent=self)
        except Exception as exc:
            messagebox.showerror("Save Error", str(exc), parent=self)

    def _test_print(self) -> None:
        self._save_settings()
        res = self.ctx.printer.print_test_page()
        ReceiptPreviewDialog(
            self,
            title="80mm Printer Test Page",
            receipt_text=res.receipt_text,
            status_message=res.message,
            is_error=not res.success,
            on_retry_print=self._test_print,
        )

    def _change_password(self) -> None:
        try:
            self.ctx.auth.change_password(
                self.cur_pw.get(), self.new_pw.get(), self.confirm_pw.get()
            )
            self.cur_pw.set("")
            self.new_pw.set("")
            self.confirm_pw.set("")
            messagebox.showinfo("Password Updated", "Admin password changed successfully!", parent=self)
        except Exception as exc:
            messagebox.showerror("Password Error", str(exc), parent=self)
