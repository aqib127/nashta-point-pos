"""80mm Thermal Receipt formatting and offline ESC/POS printing service.

Supports multiple local print modes without requiring internet access:
- `preview`: Saves a formatted receipt .txt file and returns preview text.
- `device`:  Writes raw ESC/POS bytes directly to a USB/device path (e.g. /dev/usb/lp0).
- `network`: Sends raw ESC/POS bytes to a LAN thermal printer (TCP host:9100).
- `serial`:  Sends raw ESC/POS bytes via pyserial (COM3 / /dev/ttyUSB0).
- `cups`:    Sends receipt text via OS `lp` print command.

Printer failures never lose an order — `print_order()` catches errors and
returns a structured `PrintResult` so the UI can show a clear error & Retry button.
"""

from __future__ import annotations

import shutil
import socket
import subprocess
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Optional

from config.app_config import ensure_app_dirs, now_str
from services.settings_service import SettingsService
from utils.formatting import format_amount_plain, format_currency, format_display_datetime


# Standard ESC/POS control byte sequences
ESC_INIT = b"\x1b\x40"
ESC_ALIGN_LEFT = b"\x1b\x61\x00"
ESC_ALIGN_CENTER = b"\x1b\x61\x01"
ESC_BOLD_ON = b"\x1b\x45\x01"
ESC_BOLD_OFF = b"\x1b\x45\x00"
ESC_DOUBLE_ON = b"\x1d\x21\x11"
ESC_NORMAL = b"\x1d\x21\x00"
GS_CUT_PARTIAL = b"\x1d\x56\x42\x00"


@dataclass
class PrintResult:
    success: bool
    mode: str
    message: str
    receipt_text: str
    saved_path: str = ""


class PrinterService:
    """Formats and prints 80mm thermal receipts with graceful error handling."""

    def __init__(self, settings: SettingsService, data_dir: Path | None = None) -> None:
        self.settings = settings
        self.dirs = ensure_app_dirs(data_dir)

    def _paper_width(self) -> int:
        width = self.settings.get_int("printer_paper_width", 42)
        return max(32, min(48, width))

    def format_order_receipt(self, order: Dict, is_reprint: bool = False) -> str:
        """Build a cleanly aligned plain-text 80mm thermal receipt."""
        w = self._paper_width()
        s = self.settings.get_all()
        sym = s.get("currency_symbol", "Rs.") or "Rs."
        sep_eq = "=" * w
        sep_dash = "-" * w

        lines = [sep_eq]
        name = (s.get("restaurant_name") or "Nashta Point").upper()
        lines.append(name.center(w))
        tagline = (s.get("restaurant_tagline") or "").strip()
        if tagline:
            lines.append(tagline.center(w))
        address = (s.get("restaurant_address") or "").strip()
        if address:
            for part in textwrap.wrap(address, width=w):
                lines.append(part.center(w))
        phone = (s.get("restaurant_phone") or "").strip()
        if phone:
            lines.append(f"Tel: {phone}".center(w))
        lines.append(sep_eq)

        if is_reprint:
            lines.append("*** DUPLICATE / REPRINT ***".center(w))
        if order.get("status") == "Cancelled":
            lines.append("*** CANCELLED ***".center(w))

        lines.append(f"Bill No: {order.get('bill_number', '')}")
        lines.append(f"Date: {format_display_datetime(order.get('created_at', now_str()))}")
        order_type = order.get("order_type", "Takeaway")
        if order_type == "Dine-in" and order.get("table_number"):
            lines.append(f"Order Type: Dine-in (Table {order['table_number']})")
        else:
            lines.append(f"Order Type: {order_type}")
        if order.get("customer_name"):
            lines.append(f"Customer: {order['customer_name']}")
        if order.get("customer_phone"):
            lines.append(f"Phone: {order['customer_phone']}")
        if order.get("order_notes"):
            for part in textwrap.wrap(f"Note: {order['order_notes']}", width=w):
                lines.append(part)

        lines.append(sep_dash)

        # Column widths that always sum exactly to paper width `w`
        qty_w = 5
        price_w = 7
        total_w = 8
        item_w = w - qty_w - price_w - total_w - 3

        header = f"{'Item':<{item_w}} {'Qty':>{qty_w}} {'Price':>{price_w}} {'Total':>{total_w}}"
        lines.append(header)
        lines.append(sep_dash)

        for item in order.get("items", []):
            iname = str(item.get("product_name", ""))
            qty_val = float(item.get("quantity", 0))
            qty_str = f"{int(qty_val)}" if abs(qty_val - round(qty_val)) < 1e-6 else f"{qty_val:g}"
            price_str = format_amount_plain(item.get("unit_price", 0))
            total_str = format_amount_plain(item.get("line_total", 0))

            wrapped = textwrap.wrap(iname, width=item_w) or [iname[:item_w]]
            lines.append(
                f"{wrapped[0]:<{item_w}} {qty_str:>{qty_w}} {price_str:>{price_w}} {total_str:>{total_w}}"
            )
            for extra in wrapped[1:]:
                lines.append(f"{extra:<{w}}")
            if item.get("notes"):
                lines.append(f"  ({item['notes']})"[:w])

        lines.append(sep_dash)

        def kv(label: str, value: str) -> str:
            gap = max(1, w - len(label) - len(value))
            return f"{label}{' ' * gap}{value}"

        lines.append(kv("Subtotal:", format_currency(order.get("subtotal", 0), sym)))
        disc = float(order.get("discount_amount", 0) or 0)
        lines.append(kv("Discount:", format_currency(disc, sym)))
        tax = float(order.get("tax_amount", 0) or 0)
        if tax > 0:
            lines.append(kv("Tax:", format_currency(tax, sym)))
        charges = float(order.get("additional_charges", 0) or 0)
        if charges > 0:
            lbl = (s.get("additional_charge_label") or "Charges") + ":"
            lines.append(kv(lbl, format_currency(charges, sym)))

        lines.append(kv("TOTAL:", format_currency(order.get("total_amount", 0), sym)))
        lines.append(sep_dash)

        payments = [p for p in order.get("payments", []) if p.get("entry_type", "PAYMENT") == "PAYMENT"]
        if len(payments) == 1:
            p = payments[0]
            lines.append(f"Payment: {p.get('payment_method', 'Cash')}")
            if p.get("reference_no"):
                lines.append(f"Ref: {p['reference_no']}")
            lines.append(kv("Received:", format_currency(p.get("amount_received", 0), sym)))
            if p.get("payment_method") == "Cash":
                lines.append(kv("Change:", format_currency(p.get("change_given", 0), sym)))
        elif len(payments) > 1:
            lines.append("Payments:")
            for p in payments:
                ref = f" [{p['reference_no']}]" if p.get("reference_no") else ""
                lines.append(
                    kv(f"  {p['payment_method']}{ref}:", format_currency(p.get("amount_received", 0), sym))
                )
            lines.append(kv("Total Paid:", format_currency(order.get("paid_amount", 0), sym)))
            chg = float(order.get("change_amount", 0) or 0)
            if chg > 0:
                lines.append(kv("Change:", format_currency(chg, sym)))
        else:
            lines.append(f"Payment Status: {order.get('payment_status', 'Unpaid')}")

        balance = max(0.0, float(order.get("total_amount", 0)) - float(order.get("paid_amount", 0)))
        if balance > 0.01 and order.get("status") != "Cancelled":
            lines.append(kv("Balance Due:", format_currency(balance, sym)))

        refunded = float(order.get("refunded_amount", 0) or 0)
        if refunded > 0:
            lines.append(kv("Refunded:", format_currency(refunded, sym)))

        lines.append(sep_dash)
        footer = (s.get("receipt_footer") or "Thank You! Visit Again").strip()
        for part in textwrap.wrap(footer, width=w):
            lines.append(part.center(w))
        lines.append(sep_eq)
        return "\n".join(lines) + "\n"

    def build_escpos_bytes(self, receipt_text: str, title: str = "", auto_cut: bool = True) -> bytes:
        """Convert plain-text receipt into raw ESC/POS bytes suitable for 80mm printers."""
        chunks = [ESC_INIT, ESC_ALIGN_LEFT]
        if title:
            chunks.extend([ESC_ALIGN_CENTER, ESC_BOLD_ON, ESC_DOUBLE_ON])
            chunks.append(title.encode("cp437", errors="replace") + b"\n")
            chunks.extend([ESC_NORMAL, ESC_BOLD_OFF, ESC_ALIGN_LEFT])
        chunks.append(receipt_text.encode("cp437", errors="replace"))
        chunks.append(b"\n\n\n")
        if auto_cut:
            chunks.append(GS_CUT_PARTIAL)
        return b"".join(chunks)

    def _save_receipt_file(self, bill_number: str, receipt_text: str) -> Path:
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in bill_number)
        path = self.dirs["receipts"] / f"receipt_{safe}.txt"
        path.write_text(receipt_text, encoding="utf-8")
        return path

    def print_order(self, order: Dict, is_reprint: bool = False) -> PrintResult:
        """Format and send an order receipt to the configured printer."""
        receipt_text = self.format_order_receipt(order, is_reprint=is_reprint)
        saved_path = str(self._save_receipt_file(order.get("bill_number", "test"), receipt_text))
        return self._dispatch_print(receipt_text, saved_path=saved_path)

    def print_test_page(self) -> PrintResult:
        """Send a test receipt to verify 80mm printer setup and column alignment."""
        w = self._paper_width()
        s = self.settings.get_all()
        lines = [
            "=" * w,
            (s.get("restaurant_name") or "Nashta Point").upper().center(w),
            "80mm THERMAL PRINTER TEST".center(w),
            "=" * w,
            f"Time: {now_str()}",
            f"Mode: {s.get('printer_mode', 'preview')}",
            f"Paper Width: {w} chars",
            "-" * w,
            "1234567890" * (w // 10) + "1234567890"[: w % 10],
            "-" * w,
            "If text aligns cleanly,".center(w),
            "your printer is ready!".center(w),
            "=" * w,
        ]
        text = "\n".join(lines) + "\n"
        saved_path = str(self._save_receipt_file("TEST_PAGE", text))
        return self._dispatch_print(text, saved_path=saved_path)

    def _dispatch_print(self, receipt_text: str, saved_path: str = "") -> PrintResult:
        s = self.settings.get_all()
        mode = (s.get("printer_mode") or "preview").strip().lower()
        auto_cut = s.get("printer_auto_cut", "1") == "1"

        if mode == "preview":
            return PrintResult(
                success=True,
                mode="preview",
                message=f"Receipt saved for preview: {saved_path}",
                receipt_text=receipt_text,
                saved_path=saved_path,
            )

        payload = self.build_escpos_bytes(receipt_text, auto_cut=auto_cut)

        try:
            if mode == "device":
                dev_path = (s.get("printer_device_path") or "/dev/usb/lp0").strip()
                with open(dev_path, "wb") as printer_dev:
                    printer_dev.write(payload)
                    printer_dev.flush()
                return PrintResult(True, mode, f"Printed to device {dev_path}", receipt_text, saved_path)

            if mode == "network":
                host = (s.get("printer_network_host") or "").strip()
                port = int(s.get("printer_network_port") or 9100)
                if not host:
                    raise ValueError("Printer network IP address is not configured.")
                with socket.create_connection((host, port), timeout=5) as sock:
                    sock.sendall(payload)
                return PrintResult(True, mode, f"Printed to network printer {host}:{port}", receipt_text, saved_path)

            if mode == "serial":
                try:
                    import serial  # type: ignore
                except ImportError:
                    raise RuntimeError("pyserial is not installed. Install it or switch printer mode.")
                port = (s.get("printer_serial_port") or "/dev/ttyUSB0").strip()
                baud = int(s.get("printer_serial_baud") or 9600)
                with serial.Serial(port, baudrate=baud, timeout=3) as ser:
                    ser.write(payload)
                    ser.flush()
                return PrintResult(True, mode, f"Printed to serial port {port}", receipt_text, saved_path)

            if mode == "cups":
                lp_bin = shutil.which("lp")
                if not lp_bin:
                    raise RuntimeError("System `lp` command not found.")
                cmd = [lp_bin]
                printer_name = (s.get("printer_cups_name") or "").strip()
                if printer_name:
                    cmd.extend(["-d", printer_name])
                cmd.append(saved_path)
                proc = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
                if proc.returncode != 0:
                    raise RuntimeError(proc.stderr.strip() or "lp print command failed.")
                return PrintResult(True, mode, "Sent to system printer queue.", receipt_text, saved_path)

            raise ValueError(f"Unsupported printer mode: {mode}")
        except Exception as exc:
            return PrintResult(
                success=False,
                mode=mode,
                message=f"Printing failed ({mode}): {exc}. The order is safely saved — you can retry printing.",
                receipt_text=receipt_text,
                saved_path=saved_path,
            )
