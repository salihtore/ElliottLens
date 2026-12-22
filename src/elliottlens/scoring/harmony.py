"""G-HRM-1: how evenly the corrections of a count are sized (information only).

A correction (every second leg) is visible on a higher timeframe when at least one whole candle
of it lies between the candles of its two ends, or when its depth is at least the median height
of the candles that cover the count. The ratio is the timeframe on which the first correction
is lost divided by the one on which the last is lost: 1 = lost together. A correction visible on
every timeframe counts as lost on twice the largest one.

The ratio never enters the order, the score or the validity of a count. Pure and deterministic.
"""

from __future__ import annotations

import statistics
from collections.abc import Sequence
from datetime import timedelta

from elliottlens.data.schema import Candle
from elliottlens.rules import GuidelineId

APPLIED_GUIDELINES: tuple[GuidelineId, ...] = (GuidelineId.G_HRM_1,)

_MINUTE = 60
# Timeframes a chart shows (seconds): 1m, 3m, 5m, 15m, 30m, 1h, 2h, 4h, 8h, 1d.
TIMEFRAME_LADDER: tuple[int, ...] = tuple(
    minutes * _MINUTE for minutes in (1, 3, 5, 15, 30, 60, 120, 240, 480, 1440)
)
NEVER_LOST: int = 2 * TIMEFRAME_LADDER[-1]
# Bars this many higher candles apart have a whole candle between them.
_WHOLE_CANDLE_APART = 2
RATIO_DIGITS = 3


class HarmonyChart:
    """Candles of one interval seen on the higher timeframes (aligned to UTC)."""

    def __init__(
        self, candles: Sequence[Candle], interval: timedelta | None, offset: int = 0
    ) -> None:
        """``offset``: index in ``candles`` of the counts' bar 0 (range analysis: the margin)."""
        self._candles = candles
        self._offset = offset
        base = 0 if interval is None else int(interval.total_seconds())
        self._steps = (
            tuple(step for step in TIMEFRAME_LADDER if step > base and step % base == 0)
            if base
            else ()
        )
        self._at = [int(c.timestamp.timestamp()) for c in candles] if self._steps else []

    def ratio(self, bars: Sequence[int]) -> float | None:
        """The ratio of the count with these boundary bars.

        ``None`` when there is nothing to compare: fewer than two corrections (a three-leg
        structure has one), or no known higher timeframe.
        """
        own = [bar + self._offset for bar in bars]
        corrections = list(zip(own[1:-1:2], own[2::2], strict=False))
        if len(corrections) <= 1 or not self._steps:
            return None
        # An upward first leg makes every correction fall from its start's high to its end's low.
        up = self._drop(own[1], own[0]) > self._drop(own[0], own[1])
        depths = [self._drop(a, b) if up else self._drop(b, a) for a, b in corrections]
        lost: dict[int, int] = {}
        for step in self._steps:
            usual = self._median_height(own[0], own[-1], step)
            for index, (a, b) in enumerate(corrections):
                apart = self._at[b] // step - self._at[a] // step >= _WHOLE_CANDLE_APART
                if index not in lost and not (apart or depths[index] >= usual):
                    lost[index] = step
            if len(lost) == len(corrections):
                break
        ends = [lost.get(index, NEVER_LOST) for index in range(len(corrections))]
        return round(min(ends) / max(ends), RATIO_DIGITS)

    def _drop(self, top: int, bottom: int) -> float:
        return self._candles[top].high - self._candles[bottom].low

    def _median_height(self, start: int, end: int, step: int) -> float:
        """Median height of the ``step`` candles that hold the bars ``start..end``."""
        first, last = self._at[start] // step, self._at[end] // step
        while start > 0 and self._at[start - 1] // step == first:
            start -= 1
        while end + 1 < len(self._at) and self._at[end + 1] // step == last:
            end += 1
        high: dict[int, float] = {}
        low: dict[int, float] = {}
        for bar in range(start, end + 1):
            bucket, candle = self._at[bar] // step, self._candles[bar]
            high[bucket] = max(high.get(bucket, candle.high), candle.high)
            low[bucket] = min(low.get(bucket, candle.low), candle.low)
        return statistics.median(high[bucket] - low[bucket] for bucket in high)


__all__ = ["APPLIED_GUIDELINES", "NEVER_LOST", "TIMEFRAME_LADDER", "HarmonyChart"]
