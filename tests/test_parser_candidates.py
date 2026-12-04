"""Tests for candidate leg grouping generation from pivot sequences (P4.1, R-DEC-3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from elliottlens.parser import (
    LegGrouping,
    generate_candidate_groupings,
    generate_leg_groupings,
    resolve_tie_variants,
)
from elliottlens.pivots import Pivot


def _pivot(index: int, price: float, kind: str, tie_group: int | None = None) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
        tie_group=tie_group,
    )


def _alternating_pivots(prices: tuple[float, ...]) -> tuple[Pivot, ...]:
    up = prices[1] > prices[0]
    return tuple(
        _pivot(
            i * 5,
            p,
            ("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
        )
        for i, p in enumerate(prices)
    )


def test_generate_leg_groupings_produces_all_valid_3_leg_groupings_on_8_pivots() -> None:
    """On an 8-pivot alternating sequence, all 6 valid 3-leg groupings are produced in order."""
    # L0, H1, L2, H3, L4, H5, L6, H7 (all highs > all lows so every (L,H,L,H) alternates)
    pivots = _alternating_pivots((100.0, 130.0, 105.0, 135.0, 110.0, 140.0, 115.0, 150.0))

    groupings = generate_leg_groupings(pivots, leg_count=3)

    expected_boundaries = [
        (0, 1, 2, 7),
        (0, 1, 4, 7),
        (0, 1, 6, 7),
        (0, 3, 4, 7),
        (0, 3, 6, 7),
        (0, 5, 6, 7),
    ]
    assert [g.boundary_indices for g in groupings] == expected_boundaries
    assert all(isinstance(g, LegGrouping) for g in groupings)
    assert all(g.leg_count == 3 for g in groupings)
    assert groupings[0].spans == ((0, 1), (1, 2), (2, 7))
    assert groupings[0].pivots == (pivots[0], pivots[1], pivots[2], pivots[7])


def test_generate_leg_groupings_exact_5_leg_and_short_sequence() -> None:
    """6-pivot sequence yields 1 exact 5-leg grouping; shorter sequence yields empty."""
    pivots_6 = _alternating_pivots((100.0, 120.0, 110.0, 140.0, 125.0, 155.0))
    g5 = generate_leg_groupings(pivots_6, leg_count=5)
    assert [g.boundary_indices for g in g5] == [(0, 1, 2, 3, 4, 5)]

    pivots_4 = _alternating_pivots((100.0, 120.0, 110.0, 140.0))
    assert generate_leg_groupings(pivots_4, leg_count=5) == ()


def test_generate_leg_groupings_enforces_price_direction_alternation() -> None:
    """Groupings where a chosen leg fails to alternate price direction are excluded."""
    # H1=120, L4=125 (L4 > H1!) -> (0, 1, 4, 5) would have leg 2 going UP (120->125) after UP!
    pivots = _alternating_pivots((100.0, 120.0, 110.0, 140.0, 125.0, 155.0))
    g3 = generate_leg_groupings(pivots, leg_count=3)

    # (0, 1, 4, 5) must be excluded; (0, 1, 2, 5) and (0, 3, 4, 5) are valid!
    assert [g.boundary_indices for g in g3] == [(0, 1, 2, 5), (0, 3, 4, 5)]


def test_generate_candidate_groupings_combines_3_and_5_deterministically() -> None:
    """generate_candidate_groupings returns all 3-leg and 5-leg groupings deterministically."""
    pivots = _alternating_pivots((100.0, 120.0, 110.0, 140.0, 125.0, 155.0))
    first = generate_candidate_groupings(pivots, leg_counts=(3, 5))
    second = generate_candidate_groupings(pivots, leg_counts=(3, 5))
    assert first == second
    assert [g.leg_count for g in first] == [3, 3, 5]


def test_resolve_tie_variants_expands_consecutive_equal_wick_candidates() -> None:
    """Consecutive equal-wick tied pivots expand into separate candidate pivot sequences."""
    pivots = (
        _pivot(0, 100.0, "L"),
        _pivot(5, 120.0, "H", tie_group=1),
        _pivot(7, 120.0, "H", tie_group=1),
        _pivot(12, 105.0, "L"),
    )
    variants = resolve_tie_variants(pivots)
    assert len(variants) == 2
    assert [[p.index for p in v] for v in variants] == [[0, 5, 12], [0, 7, 12]]


def test_generate_leg_groupings_rejects_invalid_leg_count() -> None:
    """Non-positive leg_count raises ValueError."""
    pivots = _alternating_pivots((100.0, 120.0, 110.0, 140.0))
    with pytest.raises(ValueError, match="leg_count"):
        generate_leg_groupings(pivots, leg_count=0)
