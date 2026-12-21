"""Visual design tokens, typography, and ttk styling for Nashta Point POS."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

COLORS = {
    "sidebar_bg": "#0B1B36",
    "sidebar_hover": "#18365F",
    "sidebar_active": "#1769E8",
    "sidebar_text": "#D9E4F5",
    "sidebar_muted": "#91A4C1",
    "bg": "#F2F5FB",
    "card": "#FFFFFF",
    "card_alt": "#F7F9FD",
    "border": "#E1E8F2",
    "border_strong": "#C7D3E3",
    "text": "#17243A",
    "text_muted": "#65748B",
    "primary": "#1769E8",
    "primary_hover": "#0E55C5",
    "primary_light": "#DCEBFF",
    "accent": "#18365F",
    "success": "#15966A",
    "success_bg": "#DDF7EC",
    "warning": "#B7791F",
    "warning_bg": "#FFF4D6",
    "danger": "#D14343",
    "danger_bg": "#FDE8E7",
    "info": "#2764C5",
    "info_bg": "#E2EDFF",
    "row_even": "#FFFFFF",
    "row_odd": "#F7F9FD",
    "row_select": "#DCEBFF",
}

FONT_FAMILY = "Inter"
MONO_FAMILY = "DejaVu Sans Mono"

FONTS = {
    "hero": (FONT_FAMILY, 22, "bold"),
    "title": (FONT_FAMILY, 17, "bold"),
    "heading": (FONT_FAMILY, 12, "bold"),
    "subheading": (FONT_FAMILY, 10, "bold"),
    "body": (FONT_FAMILY, 10),
    "body_bold": (FONT_FAMILY, 10, "bold"),
    "small": (FONT_FAMILY, 9),
    "small_bold": (FONT_FAMILY, 9, "bold"),
    "kpi": (FONT_FAMILY, 18, "bold"),
    "nav": (FONT_FAMILY, 10),
    "nav_bold": (FONT_FAMILY, 10, "bold"),
    "mono": (MONO_FAMILY, 10),
    "mono_small": (MONO_FAMILY, 9),
}


def pick_fonts(root: tk.Tk) -> None:
    """Select clean cross-platform fonts available on Linux/Windows/macOS."""
    global FONT_FAMILY, MONO_FAMILY, FONTS
    import tkinter.font as tkfont

    available = set(tkfont.families(root))
    for candidate in ("Inter", "Segoe UI", "Liberation Sans", "DejaVu Sans", "Arial", "Helvetica"):
        if candidate in available:
            FONT_FAMILY = candidate
            break
    for candidate in ("Consolas", "DejaVu Sans Mono", "Liberation Mono", "Courier New", "Courier"):
        if candidate in available:
            MONO_FAMILY = candidate
            break

    FONTS.update(
        {
            "hero": (FONT_FAMILY, 22, "bold"),
            "title": (FONT_FAMILY, 17, "bold"),
            "heading": (FONT_FAMILY, 12, "bold"),
            "subheading": (FONT_FAMILY, 10, "bold"),
            "body": (FONT_FAMILY, 10),
            "body_bold": (FONT_FAMILY, 10, "bold"),
            "small": (FONT_FAMILY, 9),
            "small_bold": (FONT_FAMILY, 9, "bold"),
            "kpi": (FONT_FAMILY, 18, "bold"),
            "nav": (FONT_FAMILY, 10),
            "nav_bold": (FONT_FAMILY, 10, "bold"),
            "mono": (MONO_FAMILY, 10),
            "mono_small": (MONO_FAMILY, 9),
        }
    )


def apply_theme(root: tk.Tk) -> ttk.Style:
    """Configure consistent ttk widget styles across the entire app."""
    pick_fonts(root)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    root.configure(bg=COLORS["bg"])
    root.option_add("*Font", FONTS["body"])

    style.configure("TFrame", background=COLORS["bg"])
    style.configure("Card.TFrame", background=COLORS["card"])
    style.configure("TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=FONTS["body"])
    style.configure("Card.TLabel", background=COLORS["card"], foreground=COLORS["text"], font=FONTS["body"])
    style.configure("Muted.TLabel", background=COLORS["bg"], foreground=COLORS["text_muted"], font=FONTS["small"])
    style.configure("CardMuted.TLabel", background=COLORS["card"], foreground=COLORS["text_muted"], font=FONTS["small"])
    style.configure("Title.TLabel", background=COLORS["bg"], foreground=COLORS["text"], font=FONTS["title"])
    style.configure("Heading.TLabel", background=COLORS["card"], foreground=COLORS["text"], font=FONTS["heading"])

    # Buttons
    style.configure(
        "Primary.TButton",
        background=COLORS["primary"],
        foreground="#FFFFFF",
        font=FONTS["body_bold"],
        padding=(12, 7),
        borderwidth=0,
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["primary_hover"]), ("disabled", COLORS["border_strong"])],
        foreground=[("disabled", "#FFFFFF")],
    )

    style.configure(
        "Success.TButton",
        background=COLORS["success"],
        foreground="#FFFFFF",
        font=FONTS["body_bold"],
        padding=(12, 7),
        borderwidth=0,
    )
    style.map("Success.TButton", background=[("active", "#166534")])

    style.configure(
        "Danger.TButton",
        background=COLORS["danger"],
        foreground="#FFFFFF",
        font=FONTS["body_bold"],
        padding=(10, 6),
        borderwidth=0,
    )
    style.map("Danger.TButton", background=[("active", "#991B1B")])

    style.configure(
        "Secondary.TButton",
        background=COLORS["card"],
        foreground=COLORS["text"],
        font=FONTS["body"],
        padding=(10, 6),
        borderwidth=1,
        relief="solid",
    )
    style.map("Secondary.TButton", background=[("active", COLORS["bg"])])

    # Inputs
    style.configure("TEntry", fieldbackground="#FFFFFF", foreground=COLORS["text"], padding=5)
    style.configure("TCombobox", fieldbackground="#FFFFFF", foreground=COLORS["text"], padding=4)
    style.configure("TSpinbox", fieldbackground="#FFFFFF", foreground=COLORS["text"], padding=4)

    # Checkbutton / Radiobutton
    style.configure("TCheckbutton", background=COLORS["bg"], foreground=COLORS["text"], font=FONTS["body"])
    style.configure("Card.TCheckbutton", background=COLORS["card"], foreground=COLORS["text"], font=FONTS["body"])
    style.configure("TRadiobutton", background=COLORS["bg"], foreground=COLORS["text"], font=FONTS["body"])
    style.configure("Card.TRadiobutton", background=COLORS["card"], foreground=COLORS["text"], font=FONTS["body"])

    # Notebook tabs
    style.configure("TNotebook", background=COLORS["bg"], borderwidth=0)
    style.configure(
        "TNotebook.Tab",
        background=COLORS["border"],
        foreground=COLORS["text"],
        padding=(14, 7),
        font=FONTS["body_bold"],
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", COLORS["card"])],
        foreground=[("selected", COLORS["primary_hover"])],
    )

    # Treeview tables
    style.configure(
        "Treeview",
        background="#FFFFFF",
        fieldbackground="#FFFFFF",
        foreground=COLORS["text"],
        rowheight=29,
        font=FONTS["body"],
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        background=COLORS["accent"],
        foreground="#FFFFFF",
        font=FONTS["small_bold"],
        padding=(6, 7),
        borderwidth=0,
    )
    style.map(
        "Treeview.Heading",
        background=[("active", "#3B5246")],
    )
    style.map(
        "Treeview",
        background=[("selected", COLORS["row_select"])],
        foreground=[("selected", COLORS["text"])],
    )
    return style
