"""Range analysis (P36): split the request's candles into the selection and its margins.

``POST /analyze`` with ``selection`` analyzes the selected candles only. The margin candles
before and after them confirm pivots at the selection's edges (R-PIV-1) and are read nowhere
else, so every count starts and ends inside the selection.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from elliottlens.data.schema import OHLCVSeries
from elliottlens.pivots.multiscale import PivotMargin

SELECTION_INVALID = "SELECTION_INVALID"
SELECTION_TOO_SHORT = "SELECTION_TOO_SHORT"
# Shortest selection of a range analysis (human decision P36, with the R-PIV-5 exception). The
# geometric floor is lower: 6 pivots on N=2 (R-PIV-1) already fit in 8 candles.
MIN_SELECTION_CANDLES: int = 20


class SelectionError(ValueError):
    """A selection that cannot be analyzed; ``code`` is machine readable."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class SelectedRange:
    """The selected candles as their own series (bar 0 = first selected candle)."""

    series: OHLCVSeries
    margin: PivotMargin


def select_range(series: OHLCVSeries, start: datetime, end: datetime) -> SelectedRange:
    """Split ``series`` at the candles whose open times are ``start`` and ``end`` (inclusive).

    Raises:
        SelectionError: ``SELECTION_INVALID`` (no candle opens at a bound, or ``end`` is before
            ``start``) or ``SELECTION_TOO_SHORT`` (fewer than ``MIN_SELECTION_CANDLES``).
    """
    bars = {candle.timestamp: bar for bar, candle in enumerate(series.candles)}
    for name, stamp in (("start", start), ("end", end)):
        if stamp not in bars:
            raise SelectionError(
                SELECTION_INVALID,
                f"selection.{name} {stamp.isoformat()} is not the open time of a given candle",
            )
    first, last = bars[start], bars[end]
    if last < first:
        raise SelectionError(SELECTION_INVALID, "selection.end is before selection.start")
    count = last - first + 1
    if count < MIN_SELECTION_CANDLES:
        raise SelectionError(
            SELECTION_TOO_SHORT,
            f"the selection has {count} candles, a range analysis needs at least "
            f"{MIN_SELECTION_CANDLES} (R-PIV-5)",
        )
    candles = series.candles
    return SelectedRange(
        OHLCVSeries(
            candles=candles[first : last + 1], symbol=series.symbol, timeframe=series.timeframe
        ),
        PivotMargin(before=candles[:first], after=candles[last + 1 :]),
    )


__all__ = [
    "MIN_SELECTION_CANDLES",
    "SELECTION_INVALID",
    "SELECTION_TOO_SHORT",
    "SelectedRange",
    "SelectionError",
    "select_range",
]
