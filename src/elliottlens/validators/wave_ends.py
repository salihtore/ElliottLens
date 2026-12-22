"""R-UC-5: a five-wave leg starts and ends at its extremes, measured on the wicks.

In a range analysis (P54) a three-wave leg does too. No candle strictly between the two end
candles of the leg goes beyond its start or end price; equality is allowed (R-MEAS-1). The end
candles themselves are not read (their other wick may belong to the neighbouring wave), nor is
anything after the leg. Which legs are judged, and the exceptions for a flat's wave B and a
triangle's inner waves, is decided by the caller. Pure and deterministic.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime

from elliottlens.data.schema import Candle

_NOTHING = (float("inf"), float("-inf"))


@dataclass(frozen=True, slots=True)
class Wicks:
    """The lows and highs of a candle sequence, by bar, and the legs R-UC-5 judges on them.

    Attributes:
        lows: Low of every bar.
        highs: High of every bar.
        every_leg: Range analysis: the three-wave legs and every leg whose inner structure is
            not seen are judged too, not only the five-wave ones.
        seen_fives: ``False`` in the fallback search of a range analysis (R-DEC-8): a five whose
            inner structure is seen may break the rule, nothing else.
    """

    lows: tuple[float, ...]
    highs: tuple[float, ...]
    every_leg: bool = False
    seen_fives: bool = True
    _memo: dict[tuple[int, int], tuple[float, float]] = field(
        default_factory=dict, compare=False, repr=False
    )

    @classmethod
    def of(
        cls, candles: Sequence[Candle], *, every_leg: bool = False, seen_fives: bool = True
    ) -> Wicks:
        """The wicks of ``candles`` (bar ``i`` = ``candles[i]``)."""
        return cls(
            tuple(c.low for c in candles), tuple(c.high for c in candles), every_leg, seen_fives
        )

    def until(self, last_bar: int) -> Wicks:
        """The wicks of the bars up to and including ``last_bar``."""
        stop = max(last_bar + 1, 0)
        if stop >= len(self.lows):
            return self
        return Wicks(self.lows[:stop], self.highs[:stop], self.every_leg, self.seen_fives)

    def for_fallback(self) -> Wicks | None:
        """What the fallback search (R-DEC-8) judges; ``None``: nothing (live analysis)."""
        return replace(self, seen_fives=False) if self.every_leg else None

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
    exempt_start: tuple[int, int] | None = None,
) -> tuple[WaveEndBreach, ...]:
    """The ends of the leg ``start -> end`` (``(bar, price)`` each) that are not its extremes.

    ``exempt``: first and last bar of a stretch that may go beyond the end price (R-UC-5
    exceptions); ``exempt_start``: likewise beyond the start price.
    """
    (a, start_price), (b, end_price) = start, end
    up = end_price > start_price

    def beyond(stretch: tuple[int, int] | None, *, low: bool) -> bool:
        """Is a judged candle under the lower (``low``) or over the higher end?"""
        limit = min(start_price, end_price) if low else max(start_price, end_price)
        parts = [(a, b)] if stretch is None else [(a, stretch[0]), (stretch[1], b)]
        return any(
            lowest < limit if low else highest > limit
            for lowest, highest in (wicks.between(*part) for part in parts)
        )

    found = []
    for is_end, stretch in ((False, exempt_start), (True, exempt)):
        low = is_end != up
        # The whole leg first: it is remembered, and mostly holds.
        if not beyond(None, low=low) or (stretch is not None and not beyond(stretch, low=low)):
            continue
        judged = [
            i for i in range(a + 1, b) if stretch is None or not stretch[0] <= i <= stretch[1]
        ]
        bar = min(judged, key=lambda i: (wicks.lows[i] if low else -wicks.highs[i], i))
        found.append(WaveEndBreach(is_end, bar, wicks.lows[bar] if low else wicks.highs[bar]))
    return tuple(found)


__all__ = ["WaveEndBreach", "WaveEndWarning", "Wicks", "wave_end_breaches"]
