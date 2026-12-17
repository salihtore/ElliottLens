"""Exact price lengths for ratio limits (R-MEAS-1: no tolerance, equality is no violation).

Prices are decimal numbers held as binary floats, so ``(95.72 - 80) / 20`` is slightly below
0.786 although the price ratio is exactly 0.786. Rules whose limit is a ratio compare the
decimal values instead; this is not a tolerance, it removes the rounding of the float.
"""

from __future__ import annotations

from decimal import Decimal


def exact_length(start: float, end: float) -> Decimal:
    """``|end - start|`` of two prices in decimal arithmetic (shortest decimal of each float)."""
    return abs(Decimal(repr(float(end))) - Decimal(repr(float(start))))


__all__ = ["exact_length"]
