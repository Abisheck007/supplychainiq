"""Money helpers shared by SupplyChainIQ cost calculations.

Intermediate arithmetic uses Decimal. Public API results retain numeric JSON values
for compatibility with the current frontend/API contracts.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

USD_QUANTUM = Decimal("0.00000001")


def nonnegative_decimal(value: Any, *, name: str = "amount") -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"{name} must be a finite non-negative number")
    try:
        number = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be a finite non-negative number") from exc
    if not number.is_finite() or number < 0:
        raise ValueError(f"{name} must be a finite non-negative number")
    return number


def whole_tokens(value: Any, *, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a non-negative integer")
    return value


def usd(value: Decimal) -> float:
    """Quantize USD to 8 decimals for the existing JSON/MongoDB numeric contract."""
    try:
        return float(value.quantize(USD_QUANTUM, rounding=ROUND_HALF_UP))
    except InvalidOperation as exc:
        raise ValueError("Amount is too large to represent") from exc
