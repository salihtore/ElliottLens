"""R-UC-5: a five-wave leg starts and ends at its extremes, measured on the wicks.

No candle strictly between the two end candles of the leg goes beyond its start or end price;
equality is allowed (R-MEAS-1). The end candles themselves are not read (their other wick may
belong to the neighbouring wave), nor is anything after the leg. Which legs are five-wave legs,
and the exception for a flat wave 4, is decided by the caller. Pure and deterministic.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime

from elliottlens.data.schema import Candle

_NOTHING = (float("inf"), float("-inf"))


@dataclass(frozen=True, slots=True)
class Wicks:
    """The lows and highs of a candle sequence, by bar."""

    lows: tuple[float, ...]
    highs: tuple[float, ...]
    _memo: dict[tuple[int, int], tuple[float, float]] = field(
        default_factory=dict, compare=False, repr=False
    )

    @classmethod
    def of(cls, candles: Sequence[Candle]) -> Wicks:
        """The wicks of ``candles`` (bar ``i`` = ``candles[i]``)."""
        return cls(tuple(c.low for c in candles), tuple(c.high for c in candles))

    def until(self, last_bar: int) -> Wicks:
        """The wicks of the bars up to and including ``last_bar``."""
        stop = max(last_bar + 1, 0)
        if stop >= len(self.lows):
            return self
        return Wicks(self.lows[:stop], self.highs[:stop])

    def between(self, a: int, b: int) -> tuple[float, float]:
        """Lowest low and highest high strictly between bars ``a`` and ``b``."""
        found = self._memo.get((a, b))
        if found is None:
            inside = slice(a + 1, b)
            found = (
                (min(self.lows[inside]), max(self.highs[inside])) if b - a > 1 else _NOTHING
            )
            self._memo[(a, b)] = found
        return found


@dataclass(frozen=True, slots=True)
class WaveEndBreach:
    """One end of a leg that is not its extreme.

    Attributes:
        end: ``True`` for the leg's end, ``False`` for its start.
        bar: Bar of the real extreme (the earliest on equal wicks).
        price: Its wick.
    """

    end: bool
    bar: int
    price: float


@dataclass(frozen=True, slots=True)
class WaveEndWarning:
    """One R-UC-5 breach of a count tree, as the fallback count reports it (R-DEC-8).

    Attributes:
        path: Labels from the root down to the five-wave leg (empty: the whole count).
        end: ``True`` when the leg's end is not its extreme, ``False`` for its start.
        point: Label of that point (``"0"`` for the start of a structure's first leg).
        bar: Analyzed bar of the point.
        time: Open time of its candle.
        price: Its wick.
        extreme_bar: Analyzed bar of the leg's real extreme.
        extreme_time: Open time of the candle of the real extreme.
        extreme_price: Its wick.
        interval: The leg was judged on these lower timeframe candles (R-FRC-5) and both times
            are theirs; ``None``: on the analyzed candles.
    """

    path: tuple[str, ...]
    end: bool
    point: str
    bar: int
    time: datetime
    price: float
    extreme_bar: int
    extreme_time: datetime
    extreme_price: float
    interval: str | None = None


def wave_end_breaches(
    wicks: Wicks,
    start: tuple[int, float],
    end: tuple[int, float],
    *,
    exempt: tuple[int, int] | None = None,
) -> tuple[WaveEndBreach, ...]:
    """The ends of the leg ``start -> end`` (``(bar, price)`` each) that are not its extremes.

    ``exempt``: first and last bar of a stretch that may go beyond the end price (R-UC-5
    exception); beyond the start price it may not.
    """
    (a, start_price), (b, end_price) = start, end
    low, high = wicks.between(a, b)
    up = end_price > start_price
    past_start = low < start_price if up else high > start_price
    past_end = high > end_price if up else low < end_price
    if past_end and exempt is not None:
        parts = (wicks.between(a, exempt[0]), wicks.between(exempt[1], b))
        past_end = any(h > end_price if up else lo < end_price for lo, h in parts)
    if not (past_start or past_end):
        return ()
    bars = range(a + 1, b)
    free = range(0) if exempt is None else range(exempt[0], exempt[1] + 1)

    def lowest(among: Sequence[int]) -> tuple[int, float]:
        bar = min(among, key=lambda i: (wicks.lows[i], i))
        return bar, wicks.lows[bar]

    def highest(among: Sequence[int]) -> tuple[int, float]:
        bar = min(among, key=lambda i: (-wicks.highs[i], i))
        return bar, wicks.highs[bar]

    found = []
    if past_start:
        found.append(WaveEndBreach(False, *(lowest if up else highest)(bars)))
    if past_end:
        judged = [i for i in bars if i not in free]
        found.append(WaveEndBreach(True, *(highest if up else lowest)(judged)))
    return tuple(found)


__all__ = ["WaveEndBreach", "WaveEndWarning", "Wicks", "wave_end_breaches"]
