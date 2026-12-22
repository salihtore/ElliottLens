"""Range analysis (P36, P53): the real ends of the selection, and the candles between them.

``POST /analyze`` with ``selection`` analyzes the candles from the range's real start to its real
end, which are looked for around the selected ones (``find_range_ends``, R-PIV-5). The candles
before and after them confirm pivots at the edges (R-PIV-1) and are read nowhere else.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.pivots.multiscale import PivotMargin
from elliottlens.pivots.types import PivotKind

SELECTION_INVALID = "SELECTION_INVALID"
SELECTION_TOO_SHORT = "SELECTION_TOO_SHORT"
# Shortest selection of a range analysis (human decision P36, with the R-PIV-5 exception). The
# geometric floor is lower: 6 pivots on N=2 (R-PIV-1) already fit in 8 candles.
MIN_SELECTION_CANDLES: int = 20
# R-PIV-5 (P53): a real end is at most a tenth of the selection's candles away from the selected
# one, and outside the selection at most this many.
RANGE_END_DIVISOR: int = 10
MAX_OUTSIDE_CANDLES: int = 36


class SelectionError(ValueError):
    """A selection that cannot be analyzed; ``code`` is machine readable."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class SelectedRange:
    """The analyzed candles as their own series (bar 0 = the first one)."""

    series: OHLCVSeries
    margin: PivotMargin


@dataclass(frozen=True, slots=True)
class RangeEnds:
    """The real ends of a selection; bars of the request's candles.

    Attributes:
        rising: The range runs from a low up to a high, else from a high down to a low.
        starts: Bars of the start, ascending: several only when their wicks are equal.
        ends: Likewise of the end.
    """

    rising: bool
    starts: tuple[int, ...]
    ends: tuple[int, ...]

    @property
    def start_kind(self) -> PivotKind:
        """Pivot kind of the start."""
        return "L" if self.rising else "H"

    @property
    def end_kind(self) -> PivotKind:
        """Pivot kind of the end."""
        return "H" if self.rising else "L"


def selected_bars(series: OHLCVSeries, start: datetime, end: datetime) -> tuple[int, int]:
    """Bars of the candles whose open times are ``start`` and ``end`` (both selected).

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
    return first, last


def end_price(candle: Candle, kind: PivotKind) -> float:
    """The wick an end of this kind is read from (R-MEAS-1)."""
    return candle.high if kind == "H" else candle.low


def find_range_ends(candles: Sequence[Candle], first: int, last: int) -> RangeEnds:
    """The real ends of the selection ``first..last`` (R-PIV-5, human decision P53).

    Both ends are looked for in a window around the selected candle: a tenth of the selection
    on each side, outside it at most ``MAX_OUTSIDE_CANDLES``. A rising range starts at the
    lowest low of the first window and ends at the highest high of the second one, a falling
    range the other way round. Only real turns are candidates (no candle of a window's reach on
    either side goes beyond them); a window without one gives its lowest low or highest high. The
    direction is the one whose two ends are both real turns; when that holds for both or for
    neither, the one with the larger price difference between its ends (rising when equal).

    A turn needs the candles around it: with too few of them given, an end that none of the seen
    ones refutes counts as a turn, but one they confirm on the whole reach goes before it.
    """
    count = len(candles)
    reach = (last - first + 1) // RANGE_END_DIVISOR
    outside = min(reach, MAX_OUTSIDE_CANDLES)
    windows = ((first - outside, first + reach), (last - reach, last + outside))

    def extreme(window: tuple[int, int], sign: int) -> tuple[float, tuple[int, ...], int]:
        """Highest signed wick of the turns of ``window``, its bars, and whether it is a turn.

        The last: 0 = no turn, 1 = not refuted by the given candles, 2 = confirmed.
        """

        def price(bar: int) -> float:
            return sign * end_price(candles[bar], "H" if sign > 0 else "L")

        def turn(bar: int) -> int:
            low, high = bar - outside, bar + outside
            if any(price(i) > price(bar) for i in range(max(0, low), min(count - 1, high) + 1)):
                return 0
            return 2 if low >= 0 and high < count else 1

        bars = range(max(0, window[0]), min(count - 1, window[1]) + 1)
        candidates = [bar for bar in bars if turn(bar)] or list(bars)
        best = max(map(price, candidates))
        found = tuple(bar for bar in candidates if price(bar) == best)
        return best, found, max(map(turn, found))

    def ends(rising: bool) -> tuple[tuple[int, float], RangeEnds]:
        sign = 1 if rising else -1
        start, starts, start_turn = extreme(windows[0], -sign)
        end, stops, end_turn = extreme(windows[1], sign)
        turns = start_turn + end_turn if start_turn and end_turn else 0
        return (turns, start + end), RangeEnds(rising, starts, stops)

    up, down = ends(True), ends(False)
    return up[1] if up[0] >= down[0] else down[1]


def split_range(series: OHLCVSeries, first: int, last: int) -> SelectedRange:
    """The candles ``first..last`` of ``series`` and those around them."""
    candles = series.candles
    return SelectedRange(
        OHLCVSeries(
            candles=candles[first : last + 1], symbol=series.symbol, timeframe=series.timeframe
        ),
        PivotMargin(before=candles[:first], after=candles[last + 1 :]),
    )


__all__ = [
    "MAX_OUTSIDE_CANDLES",
    "MIN_SELECTION_CANDLES",
    "RANGE_END_DIVISOR",
    "SELECTION_INVALID",
    "SELECTION_TOO_SHORT",
    "RangeEnds",
    "SelectedRange",
    "SelectionError",
    "end_price",
    "find_range_ends",
    "selected_bars",
    "split_range",
]
