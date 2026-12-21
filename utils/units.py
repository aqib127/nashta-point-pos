"""Unit validation and conversion helpers for ingredient inventory & recipes.

Supported units:
- Mass:   kg <-> g
- Volume: litre <-> ml
- Count:  pcs
"""

from __future__ import annotations

from typing import List, Tuple

VALID_UNITS = ("kg", "g", "litre", "ml", "pcs")

# Base unit conversion factors within each physical family.
_UNIT_GROUPS = {
    "kg": ("mass", 1000.0),
    "g": ("mass", 1.0),
    "litre": ("volume", 1000.0),
    "ml": ("volume", 1.0),
    "pcs": ("count", 1.0),
}


def normalize_unit(unit: str) -> str:
    """Normalize common aliases (e.g., 'l', 'L', 'grams', 'piece') into canonical units."""
    u = (unit or "").strip().lower()
    aliases = {
        "kg": "kg",
        "kgs": "kg",
        "kilogram": "kg",
        "kilograms": "kg",
        "g": "g",
        "gm": "g",
        "gms": "g",
        "gram": "g",
        "grams": "g",
        "l": "litre",
        "ltr": "litre",
        "liter": "litre",
        "liters": "litre",
        "litre": "litre",
        "litres": "litre",
        "ml": "ml",
        "millilitre": "ml",
        "milliliter": "ml",
        "pc": "pcs",
        "pcs": "pcs",
        "piece": "pcs",
        "pieces": "pcs",
    }
    if u not in aliases:
        raise ValueError(
            f"Unsupported unit '{unit}'. Allowed units: kg, g, litre, ml, pcs."
        )
    return aliases[u]


def compatible_units(unit: str) -> List[str]:
    """Return all units compatible with the given unit."""
    canon = normalize_unit(unit)
    group, _ = _UNIT_GROUPS[canon]
    return [u for u, (g, _) in _UNIT_GROUPS.items() if g == group]


def convert_unit(quantity: float, from_unit: str, to_unit: str) -> float:
    """Convert a quantity between compatible units.

    Example: convert_unit(150, 'g', 'kg') -> 0.15
    Raises ValueError if units are from different families (e.g., g -> ml).
    """
    src = normalize_unit(from_unit)
    dst = normalize_unit(to_unit)
    src_group, src_factor = _UNIT_GROUPS[src]
    dst_group, dst_factor = _UNIT_GROUPS[dst]
    if src_group != dst_group:
        raise ValueError(
            f"Cannot convert between incompatible units '{src}' and '{dst}'."
        )
    if src == dst:
        return float(quantity)
    base_value = float(quantity) * src_factor
    return base_value / dst_factor


def format_quantity(quantity: float, unit: str) -> str:
    """Format a stock quantity cleanly (e.g. '25 kg', '1.500 kg', '120 pcs')."""
    qty = float(quantity)
    if unit == "pcs" or abs(qty - round(qty)) < 1e-6:
        return f"{int(round(qty))} {unit}"
    return f"{qty:.3f}".rstrip("0").rstrip(".") + f" {unit}"


def are_units_compatible(unit_a: str, unit_b: str) -> Tuple[bool, str]:
    try:
        convert_unit(1.0, unit_a, unit_b)
        return True, ""
    except ValueError as exc:
        return False, str(exc)
