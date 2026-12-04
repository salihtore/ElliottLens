"""Tests for N-bar extremum pivot detection (P2.1, R-PIV-1, R-MEAS-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from elliottlens.data import Candle, OHLCVSeries, generate_synthetic_ohlcv
from elliottlens.pivots import Pivot, detect_extrema_pivots


def _candle(
    idx: int,
    open_: float,
    high: float,
    low: float,
    close: float,
) -> Candle:
    return Candle(
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * idx),
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=100.0,
    )


def test_detect_extrema_pivots_finds_expected_synthetic_pivots() -> None:
    """Interior known pivots in synthetic OHLCV are detected at exact indices and wick prices."""
    waypoints = [
        (0, 100.0),
        (10, 125.0),
        (20, 108.0),
        (32, 150.0),
        (42, 130.0),
        (54, 165.0),
    ]
    dataset = generate_synthetic_ohlcv(waypoints)

    pivots = detect_extrema_pivots(dataset.series, n=5)

    expected = [
        (10, 125.0, "H"),
        (20, 108.0, "L"),
        (32, 150.0, "H"),
        (42, 130.0, "L"),
    ]
    assert [(p.index, p.price, p.kind) for p in pivots] == expected
    assert all(isinstance(p, Pivot) for p in pivots)
    assert all(p.scale == 5 for p in pivots)
    assert all(p.timestamp == dataset.series[p.index].timestamp for p in pivots)


def test_detect_extrema_uses_wicks_not_body_and_zero_tolerance() -> None:
    """Detection compares exact high/low wicks (R-MEAS-1), ignoring open/close bodies."""
    # Bar 2 has a lower close than bar 1, but a strictly higher upper wick (100.0001 vs 100.0).
    candles = (
        _candle(0, 95.0, 98.0, 94.0, 96.0),
        _candle(1, 99.0, 100.0, 95.0, 99.5),
        _candle(2, 96.0, 100.0001, 95.0, 95.5),
        _candle(3, 98.0, 100.0, 95.0, 99.0),
        _candle(4, 95.0, 97.0, 94.0, 96.0),
    )
    series = OHLCVSeries(candles=candles)

    pivots = detect_extrema_pivots(series, n=2)

    highs = [p for p in pivots if p.kind == "H"]
    assert len(highs) == 1
    assert highs[0].index == 2
    assert highs[0].price == 100.0001


def test_detect_extrema_keeps_exact_equal_wick_candidates() -> None:
    """Equal extreme wicks within window are both retained as candidates (prepares R-PIV-2)."""
    candles = (
        _candle(0, 90.0, 95.0, 89.0, 92.0),
        _candle(1, 92.0, 98.0, 91.0, 96.0),
        _candle(2, 96.0, 105.0, 95.0, 100.0),
        _candle(3, 99.0, 102.0, 96.0, 98.0),
        _candle(4, 98.0, 105.0, 97.0, 101.0),
        _candle(5, 97.0, 99.0, 93.0, 95.0),
        _candle(6, 94.0, 96.0, 90.0, 92.0),
    )
    series = OHLCVSeries(candles=candles)

    pivots = detect_extrema_pivots(series, n=2)

    highs = [p for p in pivots if p.kind == "H"]
    assert [(p.index, p.price) for p in highs] == [(2, 105.0), (4, 105.0)]


def test_detect_extrema_flat_series_emits_no_pivots() -> None:
    """Completely flat high/low bars emit no spurious pivots."""
    candles = tuple(_candle(i, 100.0, 100.0, 100.0, 100.0) for i in range(9))
    series = OHLCVSeries(candles=candles)
    assert detect_extrema_pivots(series, n=2) == ()


def test_detect_extrema_short_series_and_invalid_n() -> None:
    """Series shorter than 2*n+1 returns empty tuple; n < 1 raises ValueError."""
    dataset = generate_synthetic_ohlcv([(0, 10.0), (4, 20.0)])
    assert detect_extrema_pivots(dataset.series, n=3) == ()

    with pytest.raises(ValueError, match="n"):
        detect_extrema_pivots(dataset.series, n=0)

    with pytest.raises(ValueError, match="n"):
        detect_extrema_pivots(dataset.series, n=-2)


def test_detect_extrema_is_deterministic_and_pure() -> None:
    """Repeated calls return identical pivot tuples without mutating input."""
    dataset = generate_synthetic_ohlcv([(0, 50.0), (8, 80.0), (16, 60.0), (24, 95.0)])
    first = detect_extrema_pivots(dataset.series, n=3)
    second = detect_extrema_pivots(dataset.series, n=3)
    assert first == second
