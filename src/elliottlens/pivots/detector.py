"""Pure, deterministic N-bar extremum pivot detector (R-PIV-1, R-MEAS-1)."""

from __future__ import annotations

from collections.abc import Iterator

from elliottlens.data.schema import OHLCVSeries
from elliottlens.pivots.alternation import enforce_alternation
from elliottlens.pivots.ties import mark_tie_groups
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_PIV_1,
    RuleId.R_PIV_2,
    RuleId.R_PIV_3,
)
MIN_WINDOW_N: int = 1


def detect_extrema_pivots(series: OHLCVSeries, n: int) -> tuple[Pivot, ...]:
    """Detect N-bar high/low wick extrema from an OHLCV series.

    Implements:
        - ``R-MEAS-1``: Uses exact candle wicks (``high`` for swing highs, ``low`` for
          swing lows) with zero tolerance.
        - ``R-PIV-1``: A bar at ``i`` is a high pivot if its ``high`` is the maximum
          across ``[i - n, i + n]`` (and not a completely flat plateau), and a low
          pivot if its ``low`` is the minimum across ``[i - n, i + n]`` (and not a
          completely flat plateau).

    Equal extreme wicks within the window are both preserved as candidates so
    downstream tie grouping (``R-PIV-2``) and counting can decide between them.

    Args:
        series: Source immutable ``OHLCVSeries``.
        n: Number of bars required on each side of a candidate pivot (must be >= 1).

    Returns:
        Tuple of ``Pivot`` objects ordered deterministically by bar index.

    Raises:
        ValueError: If ``n < 1``.
    """
    return tuple(pivot for _, batch in iter_extrema_pivot_scan(series, n) for pivot in batch)


def iter_extrema_pivot_scan(series: OHLCVSeries, n: int) -> Iterator[tuple[int, tuple[Pivot, ...]]]:
    """Yield deterministic pivot batches with the candle index scanned so far."""
    if isinstance(n, bool) or not isinstance(n, int) or n < MIN_WINDOW_N:
        raise ValueError(f"Window size n must be an integer >= {MIN_WINDOW_N}, got {n!r}")

    candles = series.candles
    count = len(candles)
    if count < 2 * n + 1:
        return
    highs = [c.high for c in candles]
    lows = [c.low for c in candles]
    for idx in range(n, count - n):
        window_highs = highs[idx - n : idx + n + 1]
        max_high, min_high = max(window_highs), min(window_highs)
        batch: list[Pivot] = []
        if highs[idx] == max_high and max_high > min_high:
            batch.append(
                Pivot(
                    index=idx, timestamp=candles[idx].timestamp, price=highs[idx], kind="H", scale=n
                )
            )
        window_lows = lows[idx - n : idx + n + 1]
        min_low, max_low = min(window_lows), max(window_lows)
        if lows[idx] == min_low and min_low < max_low:
            batch.append(
                Pivot(
                    index=idx, timestamp=candles[idx].timestamp, price=lows[idx], kind="L", scale=n
                )
            )
        yield min(idx + n + 1, count), tuple(batch)


def extract_pivots(
    series: OHLCVSeries,
    n: int,
    *,
    keep_ties: bool = True,
) -> tuple[Pivot, ...]:
    """Detect N-bar wick extrema, enforce alternation, and mark equal-wick tie groups.

    Combines ``R-PIV-1`` (N-bar extrema), ``R-MEAS-1`` (exact wicks),
    ``R-PIV-3`` (alternation), and ``R-PIV-2`` (equal-wick ``tie_group`` marking
    when ``keep_ties=True``).

    Args:
        series: Source immutable ``OHLCVSeries``.
        n: Number of bars required on each side of each pivot (must be >= 1).
        keep_ties: Whether to retain exact equal-wick double top/bottom candidates
            and populate ``tie_group`` (default ``True``).

    Returns:
        Tuple of ``Pivot`` objects at scale ``n``.
    """
    raw = detect_extrema_pivots(series, n)
    alternating = enforce_alternation(raw, preserve_ties=keep_ties)
    if keep_ties:
        return mark_tie_groups(alternating)
    return alternating


__all__ = ["APPLIED_RULES", "detect_extrema_pivots", "extract_pivots", "iter_extrema_pivot_scan"]
