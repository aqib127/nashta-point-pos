"""Input validation utilities for forms, billing, inventory, and dates."""

from __future__ import annotations

from datetime import datetime


def require_text(value: str, field_name: str, max_len: int = 200) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        raise ValueError(f"{field_name} is required.")
    if len(cleaned) > max_len:
        raise ValueError(f"{field_name} must be {max_len} characters or fewer.")
    return cleaned


def parse_non_negative_float(value: object, field_name: str) -> float:
    try:
        num = float(str(value).replace(",", "").strip())
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be a valid number.")
    if num != num or num in (float("inf"), float("-inf")):
        raise ValueError(f"{field_name} must be a finite number.")
    if num < 0:
        raise ValueError(f"{field_name} cannot be negative.")
    return round(num, 4)


def parse_positive_float(value: object, field_name: str) -> float:
    num = parse_non_negative_float(value, field_name)
    if num <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return num


def parse_positive_int(value: object, field_name: str) -> int:
    try:
        num = int(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} must be a whole number.")
    if num <= 0:
        raise ValueError(f"{field_name} must be greater than zero.")
    return num


def validate_date_str(value: str, field_name: str = "Date") -> str:
    cleaned = (value or "").strip()
    try:
        dt = datetime.strptime(cleaned, "%Y-%m-%d")
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        raise ValueError(f"{field_name} must be in YYYY-MM-DD format.")


def validate_optional_phone(value: str) -> str:
    cleaned = (value or "").strip()
    if not cleaned:
        return ""
    if len(cleaned) > 30:
        raise ValueError("Phone number is too long.")
    allowed = set("0123456789+- ()")
    if any(ch not in allowed for ch in cleaned):
        raise ValueError("Phone number contains invalid characters.")
    return cleaned
