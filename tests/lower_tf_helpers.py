"""Synthetic lower/upper timeframe candles for R-FRC-5 tests (P25.2).

A price path is a list of turning points; every point becomes one lower candle whose high
and low are the point plus/minus ``WICK`` (unique extremes, no equal-wick ties). Upper candles
aggregate ``ratio`` consecutive lower candles, so they are consistent with the lower data by
construction (upper high = max lower high, upper low = min lower low).
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise

from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.pivots.types import Pivot

WICK = 0.25
START = datetime(2026, 1, 1, tzinfo=UTC)


def path_points(turns: Sequence[float], per_segment: int) -> list[float]:
    """Linear path through ``turns`` with ``per_segment`` steps per segment (exact floats)."""
    points = [float(turns[0])]
    for a, b in pairwise(turns):
        step = (b - a) / per_segment
        points.extend(a + step * i for i in range(1, per_segment + 1))
    return points


def lower_candles(
    points: Sequence[float], minutes: int = 1, *, seconds: int | None = None
) -> tuple[Candle, ...]:
    """One candle per point: open = close = point, high/low = point -/+ ``WICK``.

    The step is ``minutes``, or ``seconds`` when given (P26.1: 1s lower candles).
    """
    step = timedelta(minutes=minutes) if seconds is None else timedelta(seconds=seconds)
    return tuple(
        Candle(
            timestamp=START + step * i,
            open=p,
            high=p + WICK,
            low=p - WICK,
            close=p,
            volume=1.0,
        )
        for i, p in enumerate(points)
    )


def aggregate(candles: Sequence[Candle], ratio: int) -> tuple[Candle, ...]:
    """Upper candles of ``ratio`` consecutive lower candles (a trailing remainder is dropped)."""
    out: list[Candle] = []
    for i in range(0, len(candles) - ratio + 1, ratio):
        chunk = candles[i : i + ratio]
        out.append(
            Candle(
                timestamp=chunk[0].timestamp,
                open=chunk[0].open,
                high=max(c.high for c in chunk),
                low=min(c.low for c in chunk),
                close=chunk[-1].close,
                volume=sum(c.volume for c in chunk),
            )
        )
    return tuple(out)


def series(candles: Sequence[Candle], timeframe: str) -> OHLCVSeries:
    return OHLCVSeries(candles=tuple(candles), symbol="SYN", timeframe=timeframe)


def bar_pivot(candles: Sequence[Candle], index: int, kind: str, scale: int) -> Pivot:
    """The upper pivot of ``kind`` at bar ``index`` (wick price, R-MEAS-1)."""
    c = candles[index]
    return Pivot(
        index=index,
        timestamp=c.timestamp,
        price=c.high if kind == "H" else c.low,
        kind=kind,  # type: ignore[arg-type]
        scale=scale,
    )
