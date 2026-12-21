"""Entry point for Nashta Point — Offline Desktop POS & Restaurant Management System.

Run with:
    python3 main.py
"""

from __future__ import annotations

import logging
import sys
import tkinter as tk
from tkinter import messagebox

from config.app_config import ensure_app_dirs
from ui.app import NashtaPointApp, build_app_context


def _setup_logging() -> None:
    dirs = ensure_app_dirs()
    log_file = dirs["logs"] / "nashta_point.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )


def main() -> int:
    _setup_logging()
    logger = logging.getLogger("nashta_point")
    logger.info("Starting Nashta Point POS")

    root = tk.Tk()
    try:
        ctx = build_app_context()
        NashtaPointApp(root, ctx)
        root.mainloop()
        return 0
    except Exception as exc:
        logger.exception("Fatal startup error")
        try:
            messagebox.showerror("Startup Error", f"Failed to start Nashta Point POS:\n{exc}")
        except Exception:
            print(f"FATAL: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
