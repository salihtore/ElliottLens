"""Immutable pivot data types for the pivot engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

PivotKind = Literal["H", "L"]


@dataclass(frozen=True, slots=True)
class Pivot:
    """Single detected price pivot at a specific bar index and scale.

    Attributes:
        index: Zero-based bar index inside the source ``OHLCVSeries``.
        timestamp: UTC timestamp of the candle at ``index``.
        price: Exact wick price (``candle.high`` for ``"H"``, ``candle.low`` for ``"L"``).
        kind: ``"H"`` for a swing high, ``"L"`` for a swing low.
        scale: Window size ``N`` (bars on each side) at which this pivot was detected.
        tie_group: Optional tie-group identifier for equal-wick double tops/bottoms (R-PIV-2).
    """

    index: int
    timestamp: datetime
    price: float
    kind: PivotKind
    scale: int
    tie_group: int | None = None


__all__ = ["Pivot", "PivotKind"]
