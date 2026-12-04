"""Deterministic synthetic OHLCV generator with exact known pivot locations."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from elliottlens.data.schema import Candle, OHLCVSeries

PivotKind = Literal["H", "L"]

MIN_PIVOT_COUNT: int = 2
MAX_WICK_RATIO: float = 0.2
DEFAULT_WICK_RATIO: float = 0.1
BODY_HALF_FRACTION: float = 0.25
PIVOT_OPEN_FRACTION: float = 0.15
PIVOT_CLOSE_FRACTION: float = 0.25
PIVOT_WICK_FRACTION: float = 0.35
DEFAULT_VOLUME: float = 1000.0
DEFAULT_INTERVAL: timedelta = timedelta(minutes=5)
DEFAULT_START: datetime = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class KnownPivot:
    """Known ground-truth pivot embedded in a synthetic OHLCV series."""

    index: int
    price: float
    kind: PivotKind


@dataclass(frozen=True, slots=True)
class SyntheticDataset:
    """Pair of a deterministic OHLCV series and its ground-truth pivots."""

    series: OHLCVSeries
    pivots: tuple[KnownPivot, ...]


def _normalize_pivots(
    raw_pivots: Sequence[tuple[int, float] | KnownPivot],
) -> tuple[KnownPivot, ...]:
    if len(raw_pivots) < MIN_PIVOT_COUNT:
        raise ValueError(f"Expected at least {MIN_PIVOT_COUNT} pivots, got {len(raw_pivots)}")

    parsed: list[tuple[int, float, PivotKind | None]] = []
    for item in raw_pivots:
        if isinstance(item, KnownPivot):
            idx, price, explicit_kind = item.index, float(item.price), item.kind
        else:
            idx, price = int(item[0]), float(item[1])
            explicit_kind = None

        if not math.isfinite(price) or price <= 0.0:
            raise ValueError(f"Pivot price must be finite and positive, got {price!r}")
        parsed.append((idx, price, explicit_kind))

    if parsed[0][0] != 0:
        raise ValueError(f"First pivot must start at index 0, got {parsed[0][0]}")

    for i in range(1, len(parsed)):
        if parsed[i][0] <= parsed[i - 1][0]:
            raise ValueError(
                f"Pivot indices must be strictly increasing "
                f"(got {parsed[i - 1][0]} followed by {parsed[i][0]})"
            )
        if parsed[i][1] == parsed[i - 1][1]:
            raise ValueError(
                f"Consecutive pivots cannot have equal price ({parsed[i][1]}) "
                f"at indices {parsed[i - 1][0]} and {parsed[i][0]}"
            )

    prev_dir = 0
    for i in range(1, len(parsed)):
        direction = 1 if parsed[i][1] > parsed[i - 1][1] else -1
        if prev_dir != 0 and direction == prev_dir:
            raise ValueError(
                f"Consecutive pivot segments must alternate direction around index {parsed[i - 1][0]}"
            )
        prev_dir = direction

    first_kind: PivotKind = "L" if parsed[1][1] > parsed[0][1] else "H"
    normalized: list[KnownPivot] = []
    for i, (idx, price, explicit_kind) in enumerate(parsed):
        inferred_kind: PivotKind = first_kind if i % 2 == 0 else ("H" if first_kind == "L" else "L")
        if explicit_kind is not None and explicit_kind != inferred_kind:
            raise ValueError(
                f"Pivot at index {idx} has explicit kind {explicit_kind!r}, "
                f"expected {inferred_kind!r} from price geometry"
            )
        normalized.append(KnownPivot(index=idx, price=price, kind=inferred_kind))

    return tuple(normalized)


def generate_synthetic_ohlcv(
    pivots: Sequence[tuple[int, float] | KnownPivot],
    *,
    start: datetime = DEFAULT_START,
    interval: timedelta = DEFAULT_INTERVAL,
    wick_ratio: float = DEFAULT_WICK_RATIO,
    volume: float = DEFAULT_VOLUME,
    symbol: str = "SYNTH",
    timeframe: str | None = "5m",
) -> SyntheticDataset:
    """Generate a deterministic OHLCV series with exact wick extrema at the given pivots.

    Every High pivot lands on ``candle.high == pivot.price`` and every Low pivot
    lands on ``candle.low == pivot.price``. Bars strictly between consecutive
    pivots move monotonically in both high and low without overshooting either
    endpoint pivot.

    Args:
        pivots: Alternating ``(index, price)`` waypoints or ``KnownPivot`` items.
            The first pivot must be at index 0 and indices must be strictly increasing.
        start: Timestamp of bar 0 (converted to UTC if timezone-aware, else assumed UTC).
        interval: Fixed positive spacing between consecutive candles.
        wick_ratio: Extra wick fraction relative to per-bar step (in ``[0.0, 0.2]``).
        volume: Constant non-negative volume assigned to each bar.
        symbol: Symbol metadata attached to the returned ``OHLCVSeries``.
        timeframe: Optional timeframe label attached to the returned ``OHLCVSeries``.

    Returns:
        A ``SyntheticDataset`` containing the generated ``OHLCVSeries`` and
        normalized ``KnownPivot`` tuple.
    """
    if interval <= timedelta(0):
        raise ValueError("interval must be positive")
    if not math.isfinite(wick_ratio) or not (0.0 <= wick_ratio <= MAX_WICK_RATIO):
        raise ValueError(f"wick_ratio must be within [0.0, {MAX_WICK_RATIO}], got {wick_ratio!r}")
    if not math.isfinite(volume) or volume < 0.0:
        raise ValueError(f"volume must be finite and >= 0, got {volume!r}")

    start_utc = start.replace(tzinfo=UTC) if start.tzinfo is None else start.astimezone(UTC)
    known = _normalize_pivots(pivots)
    total_bars = known[-1].index + 1

    # Compute per-segment step sizes.
    segment_steps: list[float] = []
    for seg_idx in range(len(known) - 1):
        p0, p1 = known[seg_idx], known[seg_idx + 1]
        segment_steps.append(abs(p1.price - p0.price) / (p1.index - p0.index))

    candles: list[Candle | None] = [None] * total_bars

    # Place exact pivot candles first.
    for p_idx, pivot in enumerate(known):
        adjacent_steps: list[float] = []
        if p_idx > 0:
            adjacent_steps.append(segment_steps[p_idx - 1])
        if p_idx < len(segment_steps):
            adjacent_steps.append(segment_steps[p_idx])
        min_step = min(adjacent_steps)

        ts = start_utc + interval * pivot.index
        if pivot.kind == "L":
            low = pivot.price
            open_ = pivot.price + PIVOT_OPEN_FRACTION * min_step
            close = pivot.price + PIVOT_CLOSE_FRACTION * min_step
            high = pivot.price + PIVOT_WICK_FRACTION * min_step
        else:
            high = pivot.price
            open_ = pivot.price - PIVOT_OPEN_FRACTION * min_step
            close = pivot.price - PIVOT_CLOSE_FRACTION * min_step
            low = pivot.price - PIVOT_WICK_FRACTION * min_step

        candles[pivot.index] = Candle(
            timestamp=ts,
            open=open_,
            high=high,
            low=low,
            close=close,
            volume=volume,
        )

    # Fill monotonic interior candles along each segment.
    for seg_idx in range(len(known) - 1):
        p0, p1 = known[seg_idx], known[seg_idx + 1]
        span = p1.index - p0.index
        step = segment_steps[seg_idx]
        rising = p1.price > p0.price
        wick_margin = wick_ratio * step

        for bar_idx in range(p0.index + 1, p1.index):
            frac = (bar_idx - p0.index) / span
            anchor = p0.price + (p1.price - p0.price) * frac
            if rising:
                open_ = anchor - BODY_HALF_FRACTION * step
                close = anchor + BODY_HALF_FRACTION * step
                high = close + wick_margin
                low = open_ - wick_margin
            else:
                open_ = anchor + BODY_HALF_FRACTION * step
                close = anchor - BODY_HALF_FRACTION * step
                high = open_ + wick_margin
                low = close - wick_margin

            candles[bar_idx] = Candle(
                timestamp=start_utc + interval * bar_idx,
                open=open_,
                high=high,
                low=low,
                close=close,
                volume=volume,
            )

    built = tuple(c for c in candles if c is not None)
    assert len(built) == total_bars

    series = OHLCVSeries(candles=built, symbol=symbol, timeframe=timeframe)
    return SyntheticDataset(series=series, pivots=known)


__all__ = ["KnownPivot", "PivotKind", "SyntheticDataset", "generate_synthetic_ohlcv"]
