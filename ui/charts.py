"""Offline native Tkinter Canvas charts for Dashboard & Reports.

Works 100% offline with zero mandatory external dependencies (no Matplotlib required).
"""

from __future__ import annotations

import tkinter as tk
from typing import List, Tuple

from ui.theme import COLORS, FONTS


class BarChart(tk.Canvas):
    """Responsive vertical bar chart rendered cleanly on a Tkinter Canvas."""

    def __init__(
        self,
        parent,
        title: str = "",
        bar_color: str | None = None,
        height: int = 210,
        currency_prefix: str = "Rs.",
    ) -> None:
        super().__init__(parent, bg=COLORS["card"], height=height, highlightthickness=0, bd=0)
        self.title = title
        self.bar_color = bar_color or COLORS["primary"]
        self.currency_prefix = currency_prefix
        self._data: List[Tuple[str, float]] = []
        self.bind("<Configure>", lambda _e: self.redraw())

    def set_data(self, items: List[Tuple[str, float]], title: str | None = None) -> None:
        if title is not None:
            self.title = title
        self._data = items
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 280)
        h = max(self.winfo_height(), 180)
        if self.title:
            self.create_text(12, 16, text=self.title, anchor="w", font=FONTS["subheading"], fill=COLORS["text"])

        if not self._data:
            self.create_text(w / 2, h / 2 + 6, text="No data for selected period", font=FONTS["small"], fill=COLORS["text_muted"])
            return

        pad_left, pad_right, pad_top, pad_bottom = 58, 16, 40, 38
        plot_w = max(10, w - pad_left - pad_right)
        plot_h = max(10, h - pad_top - pad_bottom)
        max_val = max((v for _, v in self._data), default=0.0) or 1.0

        # Gridlines
        for i in range(4):
            y = pad_top + plot_h * (1 - i / 3)
            self.create_line(pad_left, y, w - pad_right, y, fill=COLORS["border"], dash=(2, 2))
            tick = max_val * (i / 3)
            lbl = f"{tick:,.0f}" if tick >= 100 else f"{tick:.0f}"
            self.create_text(pad_left - 6, y, text=lbl, anchor="e", font=FONTS["small"], fill=COLORS["text_muted"])

        n = len(self._data)
        slot = plot_w / n
        bar_w = max(10, min(46, slot * 0.62))

        for idx, (label, val) in enumerate(self._data):
            cx = pad_left + slot * idx + slot / 2
            bh = (max(0.0, val) / max_val) * plot_h
            x0, x1 = cx - bar_w / 2, cx + bar_w / 2
            y1 = pad_top + plot_h
            y0 = y1 - bh
            self.create_rectangle(x0, y0, x1, y1, fill=self.bar_color, outline="")
            if val > 0 and n <= 10:
                self.create_text(cx, y0 - 7, text=f"{val:,.0f}", font=FONTS["small"], fill=COLORS["text"])
            short_lbl = label[-5:] if len(label) == 10 and label[4] == "-" else label[:9]
            self.create_text(cx, y1 + 14, text=short_lbl, font=FONTS["small"], fill=COLORS["text_muted"])


class HorizontalBarChart(tk.Canvas):
    """Clean horizontal ranking bar chart (best sellers & expense categories)."""

    def __init__(
        self,
        parent,
        title: str = "",
        bar_color: str | None = None,
        height: int = 210,
        value_prefix: str = "Rs. ",
    ) -> None:
        super().__init__(parent, bg=COLORS["card"], height=height, highlightthickness=0, bd=0)
        self.title = title
        self.bar_color = bar_color or COLORS["accent"]
        self.value_prefix = value_prefix
        self._data: List[Tuple[str, float]] = []
        self.bind("<Configure>", lambda _e: self.redraw())

    def set_data(self, items: List[Tuple[str, float]], title: str | None = None) -> None:
        if title is not None:
            self.title = title
        self._data = items[:7]
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        w = max(self.winfo_width(), 280)
        h = max(self.winfo_height(), 180)
        if self.title:
            self.create_text(12, 16, text=self.title, anchor="w", font=FONTS["subheading"], fill=COLORS["text"])

        if not self._data:
            self.create_text(w / 2, h / 2 + 6, text="No data for selected period", font=FONTS["small"], fill=COLORS["text_muted"])
            return

        label_w = 128
        val_w = 80
        pad_top = 36
        bar_area = max(40, w - label_w - val_w - 20)
        row_h = max(20, min(30, (h - pad_top - 10) / max(1, len(self._data))))
        max_val = max((v for _, v in self._data), default=0.0) or 1.0

        for idx, (label, val) in enumerate(self._data):
            y = pad_top + idx * row_h + row_h / 2
            short = label if len(label) <= 18 else label[:16] + ".."
            self.create_text(12, y, text=short, anchor="w", font=FONTS["small"], fill=COLORS["text"])
            bw = max(2, (max(0.0, val) / max_val) * bar_area)
            x0 = label_w
            self.create_rectangle(x0, y - 7, x0 + bar_area, y + 7, fill=COLORS["bg"], outline="")
            self.create_rectangle(x0, y - 7, x0 + bw, y + 7, fill=self.bar_color, outline="")
            self.create_text(
                w - 10,
                y,
                text=f"{self.value_prefix}{val:,.0f}",
                anchor="e",
                font=FONTS["small_bold"],
                fill=COLORS["text"],
            )
