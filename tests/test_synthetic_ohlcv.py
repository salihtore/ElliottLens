"""Tests for deterministic synthetic OHLCV generator with known pivots (P1.3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from elliottlens.data import (
    KnownPivot,
    SyntheticDataset,
    generate_synthetic_ohlcv,
    validate_ohlcv,
)


def test_generate_synthetic_ohlcv_places_exact_wick_pivots() -> None:
    """Generated OHLCV series hits exact high/low wicks at every specified pivot."""
    waypoints = [(0, 100.0), (10, 120.0), (18, 108.0), (30, 145.0), (36, 130.0), (48, 160.0)]

    dataset = generate_synthetic_ohlcv(waypoints)

    assert isinstance(dataset, SyntheticDataset)
    assert len(dataset.series) == 49
    validate_ohlcv(dataset.series)

    expected_kinds = ("L", "H", "L", "H", "L", "H")
    assert len(dataset.pivots) == len(waypoints)
    for pivot, (idx, price), kind in zip(dataset.pivots, waypoints, expected_kinds, strict=True):
        assert pivot == KnownPivot(index=idx, price=price, kind=kind)
        candle = dataset.series[idx]
        if kind == "H":
            assert candle.high == price
        else:
            assert candle.low == price


def test_generated_pivots_are_strict_local_extrema_across_adjacent_legs() -> None:
    """No interior bar exceeds an adjacent High pivot or undercuts an adjacent Low pivot."""
    waypoints = [(0, 200.0), (12, 150.0), (20, 180.0), (35, 120.0)]
    dataset = generate_synthetic_ohlcv(waypoints, wick_ratio=0.15)
    candles = dataset.series.candles

    for p_idx, pivot in enumerate(dataset.pivots):
        left = dataset.pivots[p_idx - 1].index if p_idx > 0 else 0
        right = (
            dataset.pivots[p_idx + 1].index
            if p_idx + 1 < len(dataset.pivots)
            else len(candles) - 1
        )
        for bar_idx in range(left, right + 1):
            if bar_idx == pivot.index:
                continue
            if pivot.kind == "H":
                assert candles[bar_idx].high < pivot.price
            else:
                assert candles[bar_idx].low > pivot.price


def test_single_bar_segments_still_preserve_strict_pivots() -> None:
    """Adjacent pivots separated by 1 bar still preserve OHLC validity and strict extrema."""
    dataset = generate_synthetic_ohlcv([(0, 10.0), (1, 20.0), (2, 12.0), (3, 25.0)])
    validate_ohlcv(dataset.series)
    assert len(dataset.series) == 4
    assert dataset.series[0].low == 10.0
    assert dataset.series[1].high == 20.0
    assert dataset.series[2].low == 12.0
    assert dataset.series[3].high == 25.0
    assert dataset.series[0].high < dataset.series[1].high
    assert dataset.series[2].low > dataset.series[0].low


def test_generator_is_deterministic_and_supports_custom_metadata() -> None:
    """Repeated calls with identical arguments produce identical datasets."""
    start = datetime(2025, 6, 1, 12, 0, tzinfo=UTC)
    kwargs = {
        "start": start,
        "interval": timedelta(minutes=15),
        "symbol": "SOLUSDT",
        "timeframe": "15m",
    }
    first = generate_synthetic_ohlcv([(0, 50.0), (5, 70.0), (10, 60.0)], **kwargs)
    second = generate_synthetic_ohlcv([(0, 50.0), (5, 70.0), (10, 60.0)], **kwargs)

    assert first == second
    assert first.series.symbol == "SOLUSDT"
    assert first.series.timeframe == "15m"
    assert first.series[0].timestamp == start
    assert first.series[1].timestamp == start + timedelta(minutes=15)


def test_generator_rejects_invalid_pivot_specifications() -> None:
    """Invalid pivot inputs raise descriptive ValueError."""
    with pytest.raises(ValueError, match="at least 2"):
        generate_synthetic_ohlcv([(0, 100.0)])

    with pytest.raises(ValueError, match="index 0"):
        generate_synthetic_ohlcv([(2, 100.0), (10, 120.0)])

    with pytest.raises(ValueError, match="strictly increasing"):
        generate_synthetic_ohlcv([(0, 100.0), (5, 120.0), (5, 110.0)])

    with pytest.raises(ValueError, match="alternate"):
        generate_synthetic_ohlcv([(0, 100.0), (5, 110.0), (10, 120.0)])

    with pytest.raises(ValueError, match="equal"):
        generate_synthetic_ohlcv([(0, 100.0), (5, 100.0)])

    with pytest.raises(ValueError, match="positive"):
        generate_synthetic_ohlcv([(0, 0.0), (5, 10.0)])
