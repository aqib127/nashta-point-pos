"""Currency, date, number formatting, and CSV/Excel export helpers."""

from __future__ import annotations

import csv
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Iterable, List, Optional, Sequence, Tuple


def format_currency(amount: float, symbol: str = "Rs.", decimals: int = 0) -> str:
    """Format a PKR amount nicely (e.g. 'Rs. 1,250' or 'Rs. 1,250.50')."""
    try:
        val = float(amount or 0.0)
    except (TypeError, ValueError):
        val = 0.0
    if decimals == 0 and abs(val - round(val)) < 0.005:
        formatted = f"{round(val):,.0f}"
    elif decimals == 0:
        formatted = f"{val:,.2f}"
    else:
        formatted = f"{val:,.{decimals}f}"
    return f"{symbol} {formatted}"


def format_amount_plain(amount: float) -> str:
    """Format numeric value without currency symbol (e.g., for thermal columns)."""
    val = float(amount or 0.0)
    if abs(val - round(val)) < 0.005:
        return f"{round(val):.0f}"
    return f"{val:.2f}"


def format_display_date(date_or_ts: Optional[str]) -> str:
    """Convert YYYY-MM-DD[ HH:MM:SS] to DD-MM-YYYY format."""
    if not date_or_ts:
        return ""
    s = str(date_or_ts).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s[:19], fmt)
            return dt.strftime("%d-%m-%Y")
        except ValueError:
            continue
    return s


def format_display_datetime(ts: Optional[str]) -> str:
    """Convert YYYY-MM-DD HH:MM:SS to DD-MM-YYYY hh:mm AM/PM."""
    if not ts:
        return ""
    s = str(ts).strip()
    try:
        dt = datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S")
        return dt.strftime("%d-%m-%Y %I:%M %p")
    except ValueError:
        return s


def get_period_range(period: str, reference_date: Optional[str] = None) -> Tuple[str, str]:
    """Return (start_date, end_date) as YYYY-MM-DD strings for Daily/Weekly/Monthly."""
    if reference_date:
        ref = datetime.strptime(reference_date[:10], "%Y-%m-%d").date()
    else:
        from config.app_config import today_str

        ref = datetime.strptime(today_str(), "%Y-%m-%d").date()

    p = (period or "daily").strip().lower()
    if p in ("daily", "today"):
        return ref.isoformat(), ref.isoformat()
    if p in ("weekly", "week", "7days"):
        start = ref - timedelta(days=6)
        return start.isoformat(), ref.isoformat()
    if p in ("monthly", "month"):
        start = date(ref.year, ref.month, 1)
        return start.isoformat(), ref.isoformat()
    if p in ("30days",):
        start = ref - timedelta(days=29)
        return start.isoformat(), ref.isoformat()
    return ref.isoformat(), ref.isoformat()


def export_rows_to_csv(
    file_path: Path | str,
    headers: Sequence[str],
    rows: Iterable[Sequence[object]],
) -> Path:
    """Export tabular data to UTF-8 BOM CSV (opens cleanly in Microsoft Excel)."""
    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.writer(fh)
        writer.writerow(list(headers))
        for row in rows:
            writer.writerow(list(row))
    return path


def export_rows_to_excel(
    file_path: Path | str,
    sheet_name: str,
    headers: Sequence[str],
    rows: List[Sequence[object]],
) -> Tuple[Path, str]:
    """Export tabular data to .xlsx if openpyxl is installed, otherwise CSV fallback.

    Returns (saved_path, format_used) where format_used is 'xlsx' or 'csv'.
    """
    path = Path(file_path)
    try:
        import openpyxl  # type: ignore

        if path.suffix.lower() != ".xlsx":
            path = path.with_suffix(".xlsx")
        path.parent.mkdir(parents=True, exist_ok=True)
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = (sheet_name or "Report")[:31]
        ws.append(list(headers))
        for row in rows:
            ws.append(list(row))
        # Auto-size columns modestly
        for idx, col in enumerate(ws.columns, start=1):
            max_len = max((len(str(c.value or "")) for c in col), default=10)
            ws.column_dimensions[openpyxl.utils.get_column_letter(idx)].width = min(
                max(max_len + 2, 12), 45
            )
        wb.save(path)
        return path, "xlsx"
    except ImportError:
        csv_path = path.with_suffix(".csv")
        export_rows_to_csv(csv_path, headers, rows)
        return csv_path, "csv"
