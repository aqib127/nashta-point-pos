"""Reusable UI widgets: cards, data tables, scrollable frames, receipt preview, dialogs."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import Callable, List, Optional, Sequence, Tuple

from ui.theme import COLORS, FONTS


class PageHeader(tk.Frame):
    """Consistent page title bar with optional subtitle and right-aligned action buttons."""

    def __init__(
        self,
        parent,
        title: str,
        subtitle: str = "",
        bg: str | None = None,
    ) -> None:
        super().__init__(parent, bg=bg or COLORS["bg"])
        left = tk.Frame(self, bg=bg or COLORS["bg"])
        left.pack(side="left", fill="x", expand=True)
        tk.Label(
            left, text=title, font=FONTS["title"], fg=COLORS["text"], bg=bg or COLORS["bg"]
        ).pack(anchor="w")
        if subtitle:
            tk.Label(
                left,
                text=subtitle,
                font=FONTS["small"],
                fg=COLORS["text_muted"],
                bg=bg or COLORS["bg"],
            ).pack(anchor="w", pady=(2, 0))
        self.actions = tk.Frame(self, bg=bg or COLORS["bg"])
        self.actions.pack(side="right", anchor="e")


class Card(tk.Frame):
    """Clean white card container with a subtle warm border."""

    def __init__(self, parent, padx: int = 14, pady: int = 12, **kwargs) -> None:
        super().__init__(
            parent,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            bd=0,
            **kwargs,
        )
        self.body = tk.Frame(self, bg=COLORS["card"])
        self.body.pack(fill="both", expand=True, padx=padx, pady=pady)


class StatCard(tk.Frame):
    """Dashboard KPI summary card with accent bar, title, big value, and footnote."""

    def __init__(
        self,
        parent,
        label: str,
        value: str = "0",
        subtext: str = "",
        accent: str | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            bd=0,
        )
        bar = tk.Frame(self, bg=accent or COLORS["primary"], width=5)
        bar.pack(side="left", fill="y")

        inner = tk.Frame(self, bg=COLORS["card"])
        inner.pack(side="left", fill="both", expand=True, padx=12, pady=10)

        self.label_var = tk.StringVar(value=label)
        self.value_var = tk.StringVar(value=value)
        self.sub_var = tk.StringVar(value=subtext)

        tk.Label(
            inner,
            textvariable=self.label_var,
            font=FONTS["small_bold"],
            fg=COLORS["text_muted"],
            bg=COLORS["card"],
        ).pack(anchor="w")
        tk.Label(
            inner,
            textvariable=self.value_var,
            font=FONTS["kpi"],
            fg=COLORS["text"],
            bg=COLORS["card"],
        ).pack(anchor="w", pady=(3, 1))
        self.sub_label = tk.Label(
            inner,
            textvariable=self.sub_var,
            font=FONTS["small"],
            fg=COLORS["text_muted"],
            bg=COLORS["card"],
        )
        self.sub_label.pack(anchor="w")

    def update_data(self, value: str, subtext: str = "") -> None:
        self.value_var.set(value)
        self.sub_var.set(subtext)


class DataTable(tk.Frame):
    """Reusable ttk.Treeview wrapper with scrollbars, striping, and selection helpers."""

    def __init__(
        self,
        parent,
        columns: Sequence[Tuple[str, str, int, str]],
        height: int = 12,
        on_double_click: Optional[Callable[[str], None]] = None,
        on_select: Optional[Callable[[Optional[str]], None]] = None,
    ) -> None:
        """`columns`: list of `(col_id, heading, width, anchor)` tuples."""
        super().__init__(parent, bg=COLORS["card"])
        col_ids = [c[0] for c in columns]

        self.tree = ttk.Treeview(
            self,
            columns=col_ids,
            show="headings",
            height=height,
            selectmode="browse",
        )
        for col_id, heading, width, anchor in columns:
            self.tree.heading(col_id, text=heading)
            self.tree.column(col_id, width=width, anchor=anchor, minwidth=40)

        vsb = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        hsb = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree.tag_configure("odd", background=COLORS["row_odd"])
        self.tree.tag_configure("even", background=COLORS["row_even"])
        self.tree.tag_configure("low", background=COLORS["danger_bg"], foreground=COLORS["danger"])
        self.tree.tag_configure("warn", background=COLORS["warning_bg"], foreground=COLORS["warning"])
        self.tree.tag_configure("ok", background=COLORS["success_bg"], foreground=COLORS["success"])
        self.tree.tag_configure("muted", foreground=COLORS["text_muted"])

        if on_double_click:
            self.tree.bind("<Double-1>", lambda _e: self._handle_dbl(on_double_click))
        if on_select:
            self.tree.bind("<<TreeviewSelect>>", lambda _e: on_select(self.selected_iid()))

    def _handle_dbl(self, cb: Callable[[str], None]) -> None:
        iid = self.selected_iid()
        if iid is not None:
            cb(iid)

    def clear(self) -> None:
        for item in self.tree.get_children():
            self.tree.delete(item)

    def set_rows(self, rows: List[Tuple[str, Sequence[object], Optional[str]]]) -> None:
        """Populate table rows from `[(iid, values, optional_tag), ...]`."""
        self.clear()
        for idx, (iid, values, custom_tag) in enumerate(rows):
            tag = custom_tag or ("even" if idx % 2 == 0 else "odd")
            self.tree.insert("", "end", iid=str(iid), values=tuple(values), tags=(tag,))

    def selected_iid(self) -> Optional[str]:
        sel = self.tree.selection()
        return str(sel[0]) if sel else None


class ScrollableFrame(tk.Frame):
    """Vertically scrollable container frame (useful for dashboards, POS grids, forms)."""

    def __init__(self, parent, bg: str | None = None) -> None:
        background = bg or COLORS["bg"]
        super().__init__(parent, bg=background)
        self.canvas = tk.Canvas(self, bg=background, highlightthickness=0, bd=0)
        self.vsb = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=background)

        self._window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.vsb.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.vsb.pack(side="right", fill="y")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self.canvas.bind("<Configure>", self._on_canvas_configure)
        self.canvas.bind("<Enter>", self._bind_wheel)
        self.canvas.bind("<Leave>", self._unbind_wheel)

    def _on_inner_configure(self, _event) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _on_canvas_configure(self, event) -> None:
        self.canvas.itemconfigure(self._window_id, width=event.width)

    def _on_wheel(self, event) -> None:
        if getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0:
            self.canvas.yview_scroll(-2, "units")
        elif getattr(event, "num", None) == 5 or getattr(event, "delta", 0) < 0:
            self.canvas.yview_scroll(2, "units")

    def _bind_wheel(self, _event) -> None:
        self.canvas.bind_all("<MouseWheel>", self._on_wheel)
        self.canvas.bind_all("<Button-4>", self._on_wheel)
        self.canvas.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self, _event) -> None:
        self.canvas.unbind_all("<MouseWheel>")
        self.canvas.unbind_all("<Button-4>")
        self.canvas.unbind_all("<Button-5>")


def make_button(
    parent,
    text: str,
    command: Callable[[], None],
    variant: str = "primary",
    width: int | None = None,
    padx: int = 12,
    pady: int = 6,
) -> tk.Button:
    """Create a crisp flat button styled with the Nashta Point palette."""
    styles = {
        "primary": (COLORS["primary"], "#FFFFFF", COLORS["primary_hover"]),
        "success": (COLORS["success"], "#FFFFFF", "#166534"),
        "danger": (COLORS["danger"], "#FFFFFF", "#991B1B"),
        "accent": (COLORS["accent"], "#FFFFFF", "#3B5246"),
        "secondary": (COLORS["card"], COLORS["text"], COLORS["bg"]),
        "ghost": (COLORS["bg"], COLORS["text"], COLORS["border"]),
    }
    bg, fg, active_bg = styles.get(variant, styles["primary"])
    border = 1 if variant == "secondary" else 0
    btn = tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=active_bg,
        activeforeground=fg,
        font=FONTS["body_bold"] if variant != "secondary" else FONTS["body"],
        relief="solid" if border else "flat",
        bd=border,
        highlightbackground=COLORS["border_strong"],
        padx=padx,
        pady=pady,
        cursor="hand2",
    )
    if width is not None:
        btn.configure(width=width)
    return btn


class ReceiptPreviewDialog(tk.Toplevel):
    """Shows an 80mm thermal receipt preview with print/retry feedback."""

    def __init__(
        self,
        parent,
        title: str,
        receipt_text: str,
        status_message: str = "",
        is_error: bool = False,
        on_retry_print: Optional[Callable[[], None]] = None,
    ) -> None:
        super().__init__(parent)
        self.title(title)
        self.configure(bg=COLORS["bg"])
        self.geometry("460x620")
        self.transient(parent)
        self.grab_set()

        if status_message:
            banner_bg = COLORS["danger_bg"] if is_error else COLORS["success_bg"]
            banner_fg = COLORS["danger"] if is_error else COLORS["success"]
            tk.Label(
                self,
                text=status_message,
                bg=banner_bg,
                fg=banner_fg,
                font=FONTS["small_bold"],
                wraplength=420,
                justify="left",
                padx=10,
                pady=8,
            ).pack(fill="x", padx=12, pady=(12, 6))

        frame = tk.Frame(self, bg="#FFFFFF", highlightbackground=COLORS["border"], highlightthickness=1)
        frame.pack(fill="both", expand=True, padx=12, pady=6)

        txt = tk.Text(
            frame,
            font=FONTS["mono_small"],
            bg="#FFFFFF",
            fg="#111111",
            wrap="none",
            padx=12,
            pady=10,
            bd=0,
        )
        vsb = ttk.Scrollbar(frame, orient="vertical", command=txt.yview)
        txt.configure(yscrollcommand=vsb.set)
        txt.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        txt.insert("1.0", receipt_text)
        txt.configure(state="disabled")

        btns = tk.Frame(self, bg=COLORS["bg"])
        btns.pack(fill="x", padx=12, pady=12)
        if on_retry_print:
            make_button(
                btns,
                "Print / Retry",
                lambda: (self.destroy(), on_retry_print()),
                variant="primary",
            ).pack(side="left", padx=(0, 8))
        make_button(btns, "Close", self.destroy, variant="secondary").pack(side="right")


def prompt_text_dialog(
    parent, title: str, label: str, initial: str = "", required: bool = True
) -> Optional[str]:
    """Simple modal text input dialog (returns None if cancelled)."""
    result: List[Optional[str]] = [None]
    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.configure(bg=COLORS["bg"])
    dlg.geometry("400x170")
    dlg.transient(parent)
    dlg.grab_set()
    dlg.resizable(False, False)

    tk.Label(dlg, text=label, bg=COLORS["bg"], fg=COLORS["text"], font=FONTS["body_bold"]).pack(
        anchor="w", padx=16, pady=(16, 6)
    )
    var = tk.StringVar(value=initial)
    entry = ttk.Entry(dlg, textvariable=var, width=42)
    entry.pack(fill="x", padx=16)
    entry.focus_set()

    def submit(_e=None) -> None:
        val = var.get().strip()
        if required and not val:
            messagebox.showwarning(title, "Please enter a value.", parent=dlg)
            return
        result[0] = val
        dlg.destroy()

    entry.bind("<Return>", submit)
    dlg.bind("<Escape>", lambda _e: dlg.destroy())

    btns = tk.Frame(dlg, bg=COLORS["bg"])
    btns.pack(fill="x", padx=16, pady=16)
    make_button(btns, "Cancel", dlg.destroy, variant="secondary").pack(side="right")
    make_button(btns, "Confirm", submit, variant="primary").pack(side="right", padx=(0, 8))

    parent.wait_window(dlg)
    return result[0]
