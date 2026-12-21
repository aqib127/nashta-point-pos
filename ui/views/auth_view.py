"""Single Owner/Admin first-run setup and login screen."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable

from database.seed import seed_sample_data
from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import make_button


class AuthView(tk.Frame):
    """Displays either first-run Admin setup (if no account exists) or Login."""

    def __init__(self, parent, ctx: AppContext, on_success: Callable[[], None]) -> None:
        super().__init__(parent, bg=COLORS["sidebar_bg"])
        self.ctx = ctx
        self.on_success = on_success
        self._is_setup = not self.ctx.auth.has_admin_account()
        self._build_ui()

    def _build_ui(self) -> None:
        container = tk.Frame(self, bg=COLORS["sidebar_bg"])
        container.place(relx=0.5, rely=0.5, anchor="center")

        card = tk.Frame(
            container,
            bg=COLORS["card"],
            highlightbackground=COLORS["primary"],
            highlightthickness=2,
            padx=36,
            pady=30,
        )
        card.pack()

        tk.Label(
            card,
            text=self.ctx.restaurant_name().upper(),
            font=FONTS["hero"],
            fg=COLORS["accent"],
            bg=COLORS["card"],
        ).pack()
        tk.Label(
            card,
            text="Pakistani Breakfast POS & Management System (Offline)",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["card"],
        ).pack(pady=(2, 16))

        if self._is_setup:
            self._build_setup_form(card)
        else:
            self._build_login_form(card)

    def _build_setup_form(self, parent: tk.Frame) -> None:
        tk.Label(
            parent,
            text="First-Run Setup — Create Owner / Admin Account",
            font=FONTS["heading"],
            fg=COLORS["primary_hover"],
            bg=COLORS["card"],
        ).pack(pady=(0, 6))
        tk.Label(
            parent,
            text="This system uses ONE single Owner/Admin account with full access.",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["card"],
        ).pack(pady=(0, 14))

        form = tk.Frame(parent, bg=COLORS["card"])
        form.pack(fill="x")

        self.full_name_var = tk.StringVar(value="Restaurant Owner")
        self.username_var = tk.StringVar(value="admin")
        self.password_var = tk.StringVar()
        self.confirm_var = tk.StringVar()
        self.seed_var = tk.BooleanVar(value=True)

        fields = [
            ("Owner Full Name", self.full_name_var, False),
            ("Admin Username", self.username_var, False),
            ("Password (min 6 chars, letter + number)", self.password_var, True),
            ("Confirm Password", self.confirm_var, True),
        ]
        entries = []
        for idx, (label, var, secret) in enumerate(fields):
            tk.Label(form, text=label, bg=COLORS["card"], fg=COLORS["text"], font=FONTS["small_bold"]).grid(
                row=idx * 2, column=0, sticky="w", pady=(6, 2)
            )
            e = ttk.Entry(form, textvariable=var, width=36, show="•" if secret else "")
            e.grid(row=idx * 2 + 1, column=0, sticky="ew")
            entries.append(e)

        ttk.Checkbutton(
            parent,
            text="Load editable sample Nashta menu, tables & ingredients",
            variable=self.seed_var,
            style="Card.TCheckbutton",
        ).pack(anchor="w", pady=(12, 6))

        tk.Label(
            parent,
            text="Tip: All sample items & prices are examples and can be edited later.",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["card"],
        ).pack(anchor="w", pady=(0, 14))

        self.status_lbl = tk.Label(parent, text="", fg=COLORS["danger"], bg=COLORS["card"], font=FONTS["small_bold"], wraplength=320)
        self.status_lbl.pack(pady=(0, 6))

        btn = make_button(parent, "Create Admin Account & Start POS", self._handle_setup, variant="primary")
        btn.pack(fill="x")

        entries[2].focus_set()
        for e in entries:
            e.bind("<Return>", lambda _e: self._handle_setup())

    def _handle_setup(self) -> None:
        self.status_lbl.configure(text="")
        try:
            self.ctx.auth.create_initial_admin(
                self.username_var.get(),
                self.full_name_var.get(),
                self.password_var.get(),
                self.confirm_var.get(),
            )
            if self.seed_var.get():
                seed_sample_data(self.ctx.db)
            messagebox.showinfo(
                "Setup Complete",
                "Owner/Admin account created successfully!\nWelcome to Nashta Point POS.",
                parent=self,
            )
            self.on_success()
        except Exception as exc:
            self.status_lbl.configure(text=str(exc))

    def _build_login_form(self, parent: tk.Frame) -> None:
        tk.Label(
            parent,
            text="Admin Sign In",
            font=FONTS["heading"],
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(pady=(0, 12))

        form = tk.Frame(parent, bg=COLORS["card"])
        form.pack(fill="x")

        profile = self.ctx.auth.get_admin_profile()
        default_user = profile["username"] if profile else ""
        self.username_var = tk.StringVar(value=default_user)
        self.password_var = tk.StringVar()

        tk.Label(form, text="Username", bg=COLORS["card"], fg=COLORS["text"], font=FONTS["small_bold"]).grid(
            row=0, column=0, sticky="w", pady=(4, 2)
        )
        u_entry = ttk.Entry(form, textvariable=self.username_var, width=34)
        u_entry.grid(row=1, column=0, sticky="ew")

        tk.Label(form, text="Password", bg=COLORS["card"], fg=COLORS["text"], font=FONTS["small_bold"]).grid(
            row=2, column=0, sticky="w", pady=(10, 2)
        )
        p_entry = ttk.Entry(form, textvariable=self.password_var, width=34, show="•")
        p_entry.grid(row=3, column=0, sticky="ew")

        self.status_lbl = tk.Label(parent, text="", fg=COLORS["danger"], bg=COLORS["card"], font=FONTS["small_bold"], wraplength=320)
        self.status_lbl.pack(pady=(10, 6))

        make_button(parent, "Sign In", self._handle_login, variant="primary").pack(fill="x", pady=(4, 4))

        tk.Label(
            parent,
            text="100% Offline • Single Owner/Admin Access",
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["card"],
        ).pack(pady=(12, 0))

        (p_entry if default_user else u_entry).focus_set()
        u_entry.bind("<Return>", lambda _e: p_entry.focus_set())
        p_entry.bind("<Return>", lambda _e: self._handle_login())

    def _handle_login(self) -> None:
        self.status_lbl.configure(text="")
        try:
            self.ctx.auth.login(self.username_var.get(), self.password_var.get())
            self.on_success()
        except Exception as exc:
            self.status_lbl.configure(text=str(exc))
            self.password_var.set("")
