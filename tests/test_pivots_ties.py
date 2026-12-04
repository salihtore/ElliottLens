"""Tests for exact equal-wick double top/bottom tie grouping (P2.4, R-PIV-2, R-MEAS-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.data import Candle, OHLCVSeries, generate_synthetic_ohlcv
from elliottlens.pivots import (
    extract_multiscale_pivots,
    extract_pivots,
    mark_tie_groups,
    tie_groups_map,
)


def _candle(idx: int, open_: float, high: float, low: float, close: float) -> Candle:
    return Candle(
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * idx),
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=100.0,
    )


def test_consecutive_equal_high_wicks_are_both_kept_and_tagged_with_tie_group() -> None:
    """Two consecutive equal extreme highs share a non-null tie_group (R-PIV-2)."""
    candles = (
        _candle(0, 90.0, 95.0, 89.0, 92.0),
        _candle(1, 92.0, 98.0, 91.0, 96.0),
        _candle(2, 96.0, 105.0, 95.0, 100.0),  # H=105.0
        _candle(3, 99.0, 102.0, 96.0, 98.0),
        _candle(4, 98.0, 105.0, 97.0, 101.0),  # H=105.0 (exact tie)
        _candle(5, 97.0, 99.0, 93.0, 95.0),
        _candle(6, 94.0, 96.0, 90.0, 92.0),
    )
    series = OHLCVSeries(candles=candles)

    pivots = extract_pivots(series, n=2)

    highs = [p for p in pivots if p.kind == "H"]
    assert [(p.index, p.price) for p in highs] == [(2, 105.0), (4, 105.0)]
    assert highs[0].tie_group is not None
    assert highs[0].tie_group == highs[1].tie_group

    groups = tie_groups_map(pivots)
    assert groups[highs[0].tie_group] == tuple(highs)


def test_double_top_separated_by_low_is_tagged_with_same_tie_group() -> None:
    """Classic M-shaped double top H(120)-L(105)-H(120) assigns shared tie_group to both highs."""
    waypoints = [
        (0, 100.0),
        (8, 120.0),   # H=120.0
        (16, 105.0),  # L=105.0
        (24, 120.0),  # H=120.0 (exact double top)
        (32, 95.0),
    ]
    dataset = generate_synthetic_ohlcv(waypoints)

    pivots = extract_pivots(dataset.series, n=4)

    highs = [p for p in pivots if p.kind == "H"]
    lows = [p for p in pivots if p.kind == "L"]
    assert [(p.index, p.price) for p in highs] == [(8, 120.0), (24, 120.0)]
    assert highs[0].tie_group is not None
    assert highs[0].tie_group == highs[1].tie_group
    assert all(p.tie_group is None for p in lows)


def test_double_bottom_separated_by_high_is_tagged_with_same_tie_group() -> None:
    """Classic W-shaped double bottom L(80)-H(95)-L(80) assigns shared tie_group to both lows."""
    waypoints = [
        (0, 110.0),
        (8, 80.0),   # L=80.0
        (16, 95.0),  # H=95.0
        (24, 80.0),  # L=80.0 (exact double bottom)
        (32, 115.0),
    ]
    dataset = generate_synthetic_ohlcv(waypoints)

    pivots = extract_pivots(dataset.series, n=4)

    lows = [p for p in pivots if p.kind == "L"]
    highs = [p for p in pivots if p.kind == "H"]
    assert [(p.index, p.price) for p in lows] == [(8, 80.0), (24, 80.0)]
    assert lows[0].tie_group is not None
    assert lows[0].tie_group == lows[1].tie_group
    assert all(p.tie_group is None for p in highs)


def test_zero_tolerance_near_equal_wicks_are_not_tied() -> None:
    """Near-equal wicks (120.0 vs 120.0001) are NOT grouped (R-MEAS-1 zero tolerance)."""
    waypoints = [
        (0, 100.0),
        (8, 120.0),
        (16, 105.0),
        (24, 120.0001),
        (32, 95.0),
    ]
    dataset = generate_synthetic_ohlcv(waypoints)

    pivots = extract_pivots(dataset.series, n=4)

    assert all(p.tie_group is None for p in pivots)
    assert tie_groups_map(pivots) == {}


def test_non_adjacent_equal_highs_separated_by_different_high_are_not_grouped() -> None:
    """Equal highs separated by an intervening different high do not form a double top."""
    waypoints = [
        (0, 100.0),
        (8, 120.0),
        (16, 105.0),
        (24, 135.0),  # intervening different high
        (32, 102.0),
        (40, 120.0),
        (48, 95.0),
    ]
    dataset = generate_synthetic_ohlcv(waypoints)

    pivots = extract_pivots(dataset.series, n=4)

    assert all(p.tie_group is None for p in pivots)


def test_multiscale_preserves_tie_groups_and_subset_invariant() -> None:
    """Multi-scale extraction preserves tie_group markings and keeps N_large ⊆ N_small."""
    waypoints = [
        (0, 100.0),
        (10, 120.0),
        (20, 105.0),
        (30, 120.0),
        (40, 95.0),
    ]
    dataset = generate_synthetic_ohlcv(waypoints)

    hierarchy = extract_multiscale_pivots(dataset.series, scales=[3, 6])

    for scale in (3, 6):
        highs = [p for p in hierarchy.at_scale(scale) if p.kind == "H"]
        assert len(highs) == 2
        assert highs[0].tie_group is not None
        assert highs[0].tie_group == highs[1].tie_group

    small_keys = {(p.index, p.kind) for p in hierarchy.at_scale(3)}
    large_keys = {(p.index, p.kind) for p in hierarchy.at_scale(6)}
    assert large_keys <= small_keys


def test_mark_tie_groups_is_deterministic_on_multiple_groups() -> None:
    """Multiple distinct tie groups receive deterministic ascending IDs (1, 2, ...)."""
    waypoints = [
        (0, 100.0),
        (8, 120.0),   # group 1 (H=120)
        (16, 105.0),
        (24, 120.0),  # group 1 (H=120)
        (32, 90.0),   # group 2 (L=90)
        (40, 110.0),
        (48, 90.0),   # group 2 (L=90)
        (56, 125.0),
    ]
    dataset = generate_synthetic_ohlcv(waypoints)

    pivots = extract_pivots(dataset.series, n=4)
    retagged = mark_tie_groups(pivots)

    assert pivots == retagged
    groups = tie_groups_map(pivots)
    assert list(groups.keys()) == [1, 2]
    assert [p.index for p in groups[1]] == [8, 24]
    assert [p.index for p in groups[2]] == [32, 48]
