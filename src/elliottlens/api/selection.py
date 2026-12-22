"""Range analysis (P36, P53, P54): the real ends of the selection, and the candles between them.

``POST /analyze`` with ``selection`` analyzes the candles from the range's real start to its real
end, which are looked for inside the selection (``find_range_ends``, R-PIV-5). The candles before
and after them confirm pivots at the edges (R-PIV-1), tell whether an end is a real turn, and are
read nowhere else.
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
# R-PIV-5: a real turn is the lowest low or highest high of a tenth of the selection's candles on
# each side of it, at most this many (P53; the candles outside the selection count here only).
TURN_REACH_DIVISOR: int = 10
MAX_TURN_REACH: int = 36
# R-PIV-5 (P54): the end is looked for in the last tenth of the selection, then in the last quarter.
END_WINDOW_DIVISORS: tuple[int, ...] = (10, 4)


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


def find_range_ends(candles: Sequence[Candle], first: int, last: int) -> RangeEnds | None:
    """The real ends of the selection ``first..last`` (R-PIV-5, human decisions P53, P54).

    The start is the real turn nearest to ``first``, and never outside the selection; a low
    counts up, a high counts down. The end is the farthest turn of the other kind in the last
    tenth of the selection, without one there in its last quarter, on its side of the start
    (higher when counting up). A start without such an end is passed over for the next turn;
    ``None`` when no turn has one.

    A turn is a candle no other within reach (``TURN_REACH_DIVISOR``, ``MAX_TURN_REACH``) goes
    beyond; only here candles outside the selection are read. With too few of them given it is
    judged on those that are. Of two turns on one candle the one with the larger move to its end
    is taken (the low when equal). Equal wicks within reach are given together (R-PIV-2).
    """
    count = last - first + 1
    reach = min(count // TURN_REACH_DIVISOR, MAX_TURN_REACH)

    def signed(bar: int, kind: PivotKind) -> float:
        """The wick, larger = farther out for this kind."""
        price = end_price(candles[bar], kind)
        return price if kind == "H" else -price

    def is_turn(bar: int, kind: PivotKind) -> bool:
        around = range(max(0, bar - reach), min(len(candles) - 1, bar + reach) + 1)
        return all(signed(i, kind) <= signed(bar, kind) for i in around)

    def ends_of(start: int, kind: PivotKind) -> tuple[int, ...]:
        """The equal-wick bars of the end that belongs to ``start``."""
        other: PivotKind = "H" if kind == "L" else "L"
        origin = -signed(start, kind)  # the start's price, signed as an end's
        for divisor in END_WINDOW_DIVISORS:
            window = range(max(start, last - count // divisor) + 1, last + 1)
            found = [i for i in window if signed(i, other) > origin and is_turn(i, other)]
            if found:
                best = max(signed(i, other) for i in found)
                return tuple(i for i in found if signed(i, other) == best)
        return ()

    kinds: tuple[PivotKind, PivotKind] = ("L", "H")
    for bar in range(first, last + 1):
        turns = [
            (kind, ends)
            for kind in kinds
            if is_turn(bar, kind) and (ends := ends_of(bar, kind))
        ]
        if not turns:
            continue
        kind, ends = max(
            turns,
            key=lambda t: abs(
                end_price(candles[t[1][0]], "H" if t[0] == "L" else "L")
                - end_price(candles[bar], t[0])
            ),
        )
        starts = tuple(
            i
            for i in range(bar, min(bar + reach, ends[0] - 1) + 1)
            if signed(i, kind) == signed(bar, kind) and is_turn(i, kind)
        )
        return RangeEnds(kind == "L", starts, ends)
    return None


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
    "END_WINDOW_DIVISORS",
    "MAX_TURN_REACH",
    "MIN_SELECTION_CANDLES",
    "SELECTION_INVALID",
    "SELECTION_TOO_SHORT",
    "TURN_REACH_DIVISOR",
    "RangeEnds",
    "SelectedRange",
    "SelectionError",
    "end_price",
    "find_range_ends",
    "selected_bars",
    "split_range",
]
