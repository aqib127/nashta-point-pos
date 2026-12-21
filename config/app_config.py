"""Global application configuration, paths, and domain constants.

All restaurant-specific values (name, address, phone, tax, printer, etc.)
are stored in the SQLite `settings` table so the owner can edit them
from the Restaurant Settings screen. Values in `DEFAULT_SETTINGS` are
only initial defaults used on a brand-new database.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict

APP_NAME = "Nashta Point"
APP_TITLE = "Nashta Point — Offline Restaurant POS & Management"
APP_VERSION = "1.0.0"
DEFAULT_TIMEZONE_NAME = "Asia/Karachi"


def get_timezone():
    """Return the Asia/Karachi timezone object with a safe offline fallback."""
    try:
        from zoneinfo import ZoneInfo

        return ZoneInfo(DEFAULT_TIMEZONE_NAME)
    except Exception:
        # Pakistan Standard Time (PKT) is permanently UTC+05:00 (no DST).
        return timezone(timedelta(hours=5), name="PKT")


APP_TIMEZONE = get_timezone()


def now_local() -> datetime:
    """Return current timezone-aware datetime in Asia/Karachi."""
    return datetime.now(APP_TIMEZONE)


def now_str() -> str:
    """Return current local timestamp string suitable for SQLite storage."""
    return now_local().strftime("%Y-%m-%d %H:%M:%S")


def today_str() -> str:
    """Return current local date as YYYY-MM-DD."""
    return now_local().strftime("%Y-%m-%d")


def get_resource_dir() -> Path:
    """Return the directory containing bundled source/assets (PyInstaller-safe)."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def get_data_dir() -> Path:
    """Return a persistent, writable app-data directory separate from executables.

    Keeping the database outside the install/executable folder ensures that
    updating the app never deletes restaurant records.
    """
    override = os.environ.get("NASHTA_POINT_DATA_DIR")
    if override:
        base = Path(override).expanduser().resolve()
    elif sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        base = Path(appdata) / "NashtaPoint"
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support" / "NashtaPoint"
    else:
        xdg = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
        base = Path(xdg) / "NashtaPoint"
    return base


def ensure_app_dirs(data_dir: Path | None = None) -> Dict[str, Path]:
    """Ensure all persistent data subdirectories exist and return their paths."""
    root = Path(data_dir) if data_dir else get_data_dir()
    dirs = {
        "root": root,
        "db": root / "db",
        "backups": root / "backups",
        "receipts": root / "receipts",
        "logs": root / "logs",
        "product_images": root / "assets" / "products",
        "logos": root / "assets" / "logos",
        "exports": root / "exports",
    }
    for path in dirs.values():
        path.mkdir(parents=True, exist_ok=True)
    return dirs


def get_default_db_path(data_dir: Path | None = None) -> Path:
    """Return the default SQLite database file path."""
    dirs = ensure_app_dirs(data_dir)
    return dirs["db"] / "nashta_point.db"


# ---------------------------------------------------------------------------
# Domain Constants
# ---------------------------------------------------------------------------

ORDER_TYPES = ("Dine-in", "Takeaway")

ORDER_STATUSES = (
    "Pending",
    "Preparing",
    "Ready",
    "Served",
    "Completed",
    "Cancelled",
)

# Statuses where an order is still active and occupies its table.
ACTIVE_ORDER_STATUSES = ("Pending", "Preparing", "Ready", "Served")

PAYMENT_METHODS = (
    "Cash",
    "JazzCash",
    "Easypaisa",
    "Bank Transfer",
)

DIGITAL_PAYMENT_METHODS = (
    "JazzCash",
    "Easypaisa",
    "Bank Transfer",
)

PAYMENT_STATUSES = ("Unpaid", "Partial", "Paid", "Refunded")

PURCHASE_PAYMENT_STATUSES = ("Paid", "Unpaid", "Partial")

EXPENSE_CATEGORIES = (
    "Electricity",
    "Gas",
    "Water",
    "Staff-related costs",
    "Shop Rent",
    "Cleaning",
    "Maintenance",
    "Transportation",
    "Packaging",
    "Other Expenses",
)

STOCK_UNITS = ("kg", "g", "litre", "ml", "pcs")

STOCK_MOVEMENT_TYPES = (
    "OPENING",
    "PURCHASE",
    "SALE_DEDUCTION",
    "SALE_REVERSAL",
    "WASTAGE",
    "ADJUSTMENT_IN",
    "ADJUSTMENT_OUT",
)

PRINTER_MODES = (
    "preview",   # Save receipt .txt & show on-screen 80mm preview
    "device",    # Direct raw ESC/POS to USB/device path (e.g. /dev/usb/lp0)
    "network",   # Raw ESC/POS over TCP socket (e.g. 192.168.1.100:9100)
    "serial",    # Raw ESC/POS over serial port (e.g. COM3 or /dev/ttyUSB0)
    "cups",      # OS print command (lp / lpr)
)

DEFAULT_SETTINGS: Dict[str, str] = {
    "restaurant_name": "Nashta Point",
    "restaurant_tagline": "Pakistani Breakfast",
    "restaurant_address": "",
    "restaurant_phone": "",
    "restaurant_logo_path": "",
    "opening_hours": "06:00 AM - 02:00 PM",
    "receipt_footer": "Thank You! Visit Again",
    "currency_code": "PKR",
    "currency_symbol": "Rs.",
    "timezone": DEFAULT_TIMEZONE_NAME,
    "bill_prefix": "NP",
    "tax_enabled": "0",
    "tax_percent": "0",
    "additional_charge_label": "Service / Packaging",
    "default_additional_charge": "0",
    "allow_partial_payments": "1",
    "stock_deduction_event": "on_complete",  # 'on_complete' or 'on_create'
    "low_stock_alerts_enabled": "1",
    "printer_mode": "preview",
    "printer_device_path": "/dev/usb/lp0",
    "printer_network_host": "192.168.1.100",
    "printer_network_port": "9100",
    "printer_serial_port": "/dev/ttyUSB0",
    "printer_serial_baud": "9600",
    "printer_cups_name": "",
    "printer_paper_width": "42",  # 42 chars fits 80mm Font A cleanly
    "printer_auto_cut": "1",
    "printer_auto_print": "0",
    "backup_dir": "",  # Empty means default app-data/backups
    "auto_backup_enabled": "1",
    "auto_backup_keep_count": "15",
}
