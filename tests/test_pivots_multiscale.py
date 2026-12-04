"""Tests for multi-scale pivot extraction and hierarchy invariant (P2.3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest

from elliottlens.data import Candle, OHLCVSeries, generate_synthetic_ohlcv
from elliottlens.pivots import PivotHierarchy, extract_multiscale_pivots


def _nested_wave_series() -> OHLCVSeries:
    """Build a synthetic series with both minor (short) and major (wide) swings."""
    # Major swings at ~0, 30, 60, 90 with minor 5-bar pullbacks inside each major leg.
    waypoints = [
        (0, 100.0),
        (8, 115.0),
        (13, 108.0),
        (21, 125.0),
        (26, 118.0),
        (34, 145.0),  # major H
        (42, 130.0),
        (47, 136.0),
        (58, 112.0),  # major L
        (66, 132.0),
        (71, 124.0),
        (82, 165.0),  # major H
        (92, 140.0),
        (98, 148.0),
        (110, 120.0),
    ]
    return generate_synthetic_ohlcv(waypoints).series


def test_coarser_scale_pivots_are_subset_of_finer_scale() -> None:
    """For every N_large > N_small, pivots(N_large) is a strict-type subset of pivots(N_small)."""
    series = _nested_wave_series()

    hierarchy = extract_multiscale_pivots(series, scales=[12, 3, 6, 3])

    assert isinstance(hierarchy, PivotHierarchy)
    assert hierarchy.scales == (3, 6, 12)

    # Every scale is strictly alternating and carries its own scale value.
    for n in hierarchy.scales:
        level = hierarchy.at_scale(n)
        assert all(p.scale == n for p in level)
        for prev, curr in pairwise(level):
            assert prev.kind != curr.kind

    # Strict subset invariant: keys(N_large) ⊆ keys(N_small).
    for small_n, large_n in pairwise(hierarchy.scales):
        small_keys = {(p.index, p.kind, p.price) for p in hierarchy.at_scale(small_n)}
        large_keys = {(p.index, p.kind, p.price) for p in hierarchy.at_scale(large_n)}
        assert large_keys <= small_keys

    # Coarser scale filters out minor swings, so N=12 has fewer pivots than N=3.
    assert len(hierarchy.at_scale(12)) < len(hierarchy.at_scale(3))
    assert len(hierarchy.at_scale(12)) > 0


def test_subset_invariant_holds_even_on_adversarial_overlapping_bars() -> None:
    """Subset invariant holds even when fine-scale alternation drops an intermediate high."""
    # Construct bars where bar 5 (H=110) is an N=4 high, bar 8 (H=120) is an N=2 high
    # with no N=2 low between bars 5 and 8, and bar 11 (H=130) overshadows bar 8 at N=4.
    raw_bars = [
        (0, 90, 92, 80, 91),
        (1, 91, 94, 81, 93),
        (2, 93, 96, 82, 95),
        (3, 95, 98, 83, 97),
        (4, 97, 100, 84, 99),
        (5, 99, 110, 85, 101),   # N=4 high candidate (110)
        (6, 100, 104, 86, 102),
        (7, 101, 106, 87, 103),
        (8, 103, 120, 88, 105),  # N=2 high (120) with rising lows -> drops bar 5 at N=2
        (9, 104, 108, 89, 106),
        (10, 105, 112, 90, 107),
        (11, 107, 130, 91, 110),
        (12, 108, 115, 92, 109),
        (13, 107, 110, 93, 108),
        (14, 106, 108, 94, 107),
        (15, 105, 107, 95, 106),
    ]
    candles = tuple(
        Candle(
            timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * idx),
            open=float(o),
            high=float(h),
            low=float(lo),
            close=float(c),
            volume=100.0,
        )
        for idx, o, h, lo, c in raw_bars
    )
    series = OHLCVSeries(candles=candles)

    hierarchy = extract_multiscale_pivots(series, scales=[2, 4])

    small_keys = {(p.index, p.kind) for p in hierarchy.at_scale(2)}
    large_keys = {(p.index, p.kind) for p in hierarchy.at_scale(4)}
    assert large_keys <= small_keys


def test_highest_scale_pivots_tags_each_pivot_with_coarsest_scale() -> None:
    """highest_scale_pivots assigns every fine pivot its maximum surviving scale."""
    series = _nested_wave_series()
    hierarchy = extract_multiscale_pivots(series, scales=[3, 6, 12])

    tagged = hierarchy.highest_scale_pivots()
    fine = hierarchy.at_scale(3)

    assert len(tagged) == len(fine)
    assert [(p.index, p.kind) for p in tagged] == [(p.index, p.kind) for p in fine]

    coarse_keys = {(p.index, p.kind) for p in hierarchy.at_scale(12)}
    for p in tagged:
        if (p.index, p.kind) in coarse_keys:
            assert p.scale == 12


def test_multiscale_rejects_empty_or_invalid_scales() -> None:
    """Empty scales or invalid N values raise ValueError."""
    series = _nested_wave_series()
    with pytest.raises(ValueError, match="scales"):
        extract_multiscale_pivots(series, scales=[])

    with pytest.raises(ValueError, match="n"):
        extract_multiscale_pivots(series, scales=[3, 0])

    with pytest.raises(KeyError):
        extract_multiscale_pivots(series, scales=[3, 6]).at_scale(9)
