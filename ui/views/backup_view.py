"""Safe SQLite Database Backup & Restore view."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import Callable

from ui.app import AppContext
from ui.theme import COLORS, FONTS
from ui.widgets import Card, DataTable, PageHeader, make_button
from utils.formatting import format_display_datetime


class BackupView(tk.Frame):
    """Manual & automatic backups using SQLite's online backup API + validated restore."""

    def __init__(self, parent, ctx: AppContext, on_restored: Callable[[], None]) -> None:
        super().__init__(parent, bg=COLORS["bg"])
        self.ctx = ctx
        self.on_restored = on_restored
        self.backup_dir_var = tk.StringVar()
        self.auto_var = tk.BooleanVar(value=True)
        self.keep_var = tk.StringVar(value="15")
        self._build_ui()

    def _build_ui(self) -> None:
        header = PageHeader(
            self,
            "Database Backup & Restore",
            "Create safe verified backups using SQLite's online Backup API and restore safely",
        )
        header.pack(fill="x", padx=18, pady=(14, 10))
        make_button(header.actions, "Create Backup Now", self._create_backup, variant="success").pack(side="left", padx=(0, 6))
        make_button(header.actions, "Refresh", self.refresh, variant="secondary").pack(side="left")

        cfg = Card(self, padx=14, pady=10)
        cfg.pack(fill="x", padx=18, pady=(0, 10))
        tk.Label(cfg.body, text="Backup Folder:", bg=COLORS["card"], font=FONTS["small_bold"]).grid(row=0, column=0, sticky="w", padx=(0, 8))
        ttk.Entry(cfg.body, textvariable=self.backup_dir_var, width=52).grid(row=0, column=1, sticky="ew")
        make_button(cfg.body, "Browse", self._pick_dir, variant="secondary", padx=8, pady=3).grid(row=0, column=2, padx=(6, 0))
        make_button(cfg.body, "Save Config", self._save_config, variant="primary", padx=10, pady=3).grid(row=0, column=3, padx=(6, 0))
        cfg.body.grid_columnconfigure(1, weight=1)

        opt = tk.Frame(cfg.body, bg=COLORS["card"])
        opt.grid(row=1, column=0, columnspan=4, sticky="w", pady=(8, 0))
        ttk.Checkbutton(opt, text="Automatic backup when closing app", variable=self.auto_var, style="Card.TCheckbutton").pack(side="left")
        tk.Label(opt, text="Keep latest auto backups:", bg=COLORS["card"], font=FONTS["small_bold"]).pack(side="left", padx=(18, 4))
        ttk.Entry(opt, textvariable=self.keep_var, width=5).pack(side="left")

        tk.Label(
            self,
            text=f"Live Database Path: {self.ctx.db.db_path}",
            bg=COLORS["bg"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
        ).pack(anchor="w", padx=18, pady=(0, 6))

        tcard = Card(self, padx=8, pady=8)
        tcard.pack(fill="both", expand=True, padx=18, pady=(0, 10))
        self.table = DataTable(
            tcard.body,
            [
                ("file", "Backup File", 290, "w"),
                ("date", "Date / Time", 155, "w"),
                ("size", "Size", 90, "e"),
                ("valid", "Integrity", 90, "center"),
                ("msg", "Details", 260, "w"),
            ],
            height=13,
        )
        self.table.pack(fill="both", expand=True)

        abar = tk.Frame(self, bg=COLORS["bg"])
        abar.pack(fill="x", padx=18, pady=(0, 14))
        make_button(abar, "Restore Selected Backup", self._restore_selected, variant="danger").pack(side="left", padx=(0, 8))
        make_button(abar, "Restore from External File...", self._restore_external, variant="secondary").pack(side="left")
        make_button(abar, "Validate Selected", self._validate_selected, variant="accent").pack(side="right")

    def refresh(self) -> None:
        self.backup_dir_var.set(str(self.ctx.backups.get_backup_dir()))
        self.auto_var.set(self.ctx.settings.get_bool("auto_backup_enabled", True))
        self.keep_var.set(str(self.ctx.settings.get_int("auto_backup_keep_count", 15)))
        backups = self.ctx.backups.list_backups()
        rows = []
        for b in backups:
            size_kb = b.size_bytes / 1024.0
            rows.append(
                (
                    str(b.path),
                    (
                        b.filename,
                        format_display_datetime(b.created_at),
                        f"{size_kb:,.1f} KB",
                        "VALID" if b.is_valid else "INVALID",
                        b.message,
                    ),
                    "ok" if b.is_valid else "low",
                )
            )
        self.table.set_rows(rows)

    def _pick_dir(self) -> None:
        d = filedialog.askdirectory(parent=self, title="Choose Backup Folder")
        if d:
            self.backup_dir_var.set(d)

    def _save_config(self) -> None:
        try:
            keep = max(3, int(self.keep_var.get().strip() or 15))
            self.ctx.settings.update_many(
                {
                    "backup_dir": self.backup_dir_var.get().strip(),
                    "auto_backup_enabled": "1" if self.auto_var.get() else "0",
                    "auto_backup_keep_count": str(keep),
                }
            )
            messagebox.showinfo("Saved", "Backup settings updated.", parent=self)
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Error", str(exc), parent=self)

    def _create_backup(self) -> None:
        try:
            info = self.ctx.backups.create_backup(label="manual")
            messagebox.showinfo(
                "Backup Created",
                f"Backup saved & verified successfully!\n\nFile: {info.filename}\nPath: {info.path}\nSize: {info.size_bytes / 1024:,.1f} KB",
                parent=self,
            )
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Backup Failed", str(exc), parent=self)

    def _validate_selected(self) -> None:
        path = self.table.selected_iid()
        if not path:
            messagebox.showinfo("Select Backup", "Please select a backup file first.", parent=self)
            return
        ok, msg = self.ctx.backups.validate_backup(path)
        if ok:
            messagebox.showinfo("Backup Valid", msg, parent=self)
        else:
            messagebox.showerror("Backup Invalid", msg, parent=self)

    def _restore_selected(self) -> None:
        path = self.table.selected_iid()
        if not path:
            messagebox.showinfo("Select Backup", "Please select a backup file first.", parent=self)
            return
        self._do_restore(Path(path))

    def _restore_external(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Select SQLite Backup File",
            filetypes=[("SQLite DB Backup", "*.db *.sqlite *.bak"), ("All files", "*.*")],
        )
        if path:
            self._do_restore(Path(path))

    def _do_restore(self, src_path: Path) -> None:
        ok, msg = self.ctx.backups.validate_backup(src_path)
        if not ok:
            messagebox.showerror("Invalid Backup", msg, parent=self)
            return
        warn = (
            f"WARNING: This will replace ALL current restaurant data with:\n{src_path.name}\n\n"
            "A safety backup of your current database will be created automatically first.\n\n"
            "Continue with restore?"
        )
        if not messagebox.askyesno("Confirm Database Restore", warn, parent=self):
            return
        try:
            res = self.ctx.backups.restore_backup(src_path)
            self.on_restored()
            messagebox.showinfo(
                "Restore Complete",
                f"Database restored successfully from:\n{src_path.name}\n\nSafety backup kept at:\n{res['safety_backup']}",
                parent=self,
            )
            self.refresh()
        except Exception as exc:
            messagebox.showerror("Restore Failed", str(exc), parent=self)
