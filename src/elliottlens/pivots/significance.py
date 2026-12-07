"""Pivot significance filter for higher degrees (R-PIV-4, R-PIV-3, R-MEAS-1)."""

from __future__ import annotations

from collections.abc import Sequence

from elliottlens.data.schema import OHLCVSeries
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_PIV_4, RuleId.R_PIV_3, RuleId.R_MEAS_1)

# R-PIV-4: ATR(14) period and the "2 x ATR" swing threshold.
ATR_PERIOD: int = 14
SWING_ATR_MULTIPLIER: float = 2.0


def wilder_atr(series: OHLCVSeries, period: int = ATR_PERIOD) -> tuple[float | None, ...]:
    """Return Wilder's ATR for every bar of ``series`` (``None`` before ``period`` bars).

    True range of bar 0 is ``high - low``; later bars use
    ``max(high - low, |high - prev_close|, |low - prev_close|)``. The first defined value
    (bar ``period - 1``) is the mean of the first ``period`` true ranges; after that
    ``ATR_i = (ATR_{i-1} * (period - 1) + TR_i) / period``.

    Args:
        series: Source OHLCV series.
        period: Smoothing period (R-PIV-4 uses 14).

    Returns:
        Tuple aligned with the candles of ``series``.

    Raises:
        ValueError: If ``period < 1``.
    """
    if period < 1:
        raise ValueError(f"ATR period must be >= 1, got {period!r}")
    candles = series.candles
    result: list[float | None] = []
    true_ranges: list[float] = []
    atr: float | None = None
    for i, candle in enumerate(candles):
        if i == 0:
            tr = candle.high - candle.low
        else:
            prev_close = candles[i - 1].close
            tr = max(
                candle.high - candle.low,
                abs(candle.high - prev_close),
                abs(candle.low - prev_close),
            )
        if atr is None:
            true_ranges.append(tr)
            if len(true_ranges) == period:
                atr = sum(true_ranges) / period
        else:
            atr = (atr * (period - 1) + tr) / period
        result.append(atr)
    return tuple(result)


def filter_significant_swings(
    pivots: Sequence[Pivot],
    atr: Sequence[float | None],
    *,
    multiplier: float = SWING_ATR_MULTIPLIER,
) -> tuple[Pivot, ...]:
    """Drop both end pivots of every swing smaller than ``multiplier`` x ATR (R-PIV-4).

    Single deterministic left-to-right pass. Each new pivot is compared with the last
    kept pivot of the opposite kind; the swing's ATR is read at the new (end) pivot's bar.
    If the swing is strictly smaller than ``multiplier * ATR`` (equality is not smaller,
    R-MEAS-1), the trailing kept block (including equal-wick ``tie_group`` members) and the
    new pivot are both removed, so High/Low alternation is preserved (R-PIV-3). Swings whose
    end bar has no defined ATR yet are kept (nothing to measure against).

    Args:
        pivots: Alternating pivots of one scale (ties may repeat a kind, R-PIV-2).
        atr: Per-bar ATR values aligned with the source series (see ``wilder_atr``).
        multiplier: Swing threshold multiplier (R-PIV-4: 2.0).

    Returns:
        The significant pivots, in their original order.
    """
    kept: list[Pivot] = []
    for pivot in pivots:
        if not kept or kept[-1].kind == pivot.kind:
            kept.append(pivot)
            continue
        end_atr = atr[pivot.index] if pivot.index < len(atr) else None
        swing = abs(pivot.price - kept[-1].price)
        if end_atr is not None and swing < multiplier * end_atr:
            trailing_kind = kept[-1].kind
            while kept and kept[-1].kind == trailing_kind:
                kept.pop()
            continue
        kept.append(pivot)
    return tuple(kept)


__all__ = [
    "APPLIED_RULES",
    "ATR_PERIOD",
    "SWING_ATR_MULTIPLIER",
    "filter_significant_swings",
    "wilder_atr",
]
