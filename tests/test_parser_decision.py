"""Tests for multi-count decision procedure and R-DEC-1..4 (P4.3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fractal_fixtures import fractal_prices, subdivide

from elliottlens.parser import ParseOutcome, analyze_pivots
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import StructureKind


def _pivots_from_prices(prices: tuple[float, ...]) -> tuple[Pivot, ...]:
    up = prices[1] > prices[0]
    return tuple(
        Pivot(
            index=i * 5,
            timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=25 * i),
            price=p,
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=5,
        )
        for i, p in enumerate(prices)
    )


def test_r_dec_2_no_valid_count_returns_corrective_or_uncertain_never_forces_impulse() -> None:
    """R-DEC-2: When no valid pattern fits, returns corrective_or_uncertain with zero counts."""
    # Only 2 pivots (1 leg) -> cannot form any 3-leg or 5-leg Elliott pattern
    too_short = _pivots_from_prices((100.0, 120.0))
    out = analyze_pivots(too_short, max_depth=1)

    assert isinstance(out, ParseOutcome)
    assert out.status == "corrective_or_uncertain"
    assert out.counts == ()
    assert out.fallback_label == "düzeltici/belirsiz"
    assert RuleId.R_DEC_2 in out.rules_applied

    # 3 pivots (2 legs) -> still no valid 3-leg or 5-leg pattern
    two_legs = _pivots_from_prices((100.0, 120.0, 90.0))
    out2 = analyze_pivots(two_legs, max_depth=1)
    assert out2.status == "corrective_or_uncertain"
    assert out2.counts == ()


def test_r_dec_1_returns_all_valid_counts_deterministically() -> None:
    """R-DEC-1: Multiple valid counts are all returned in deterministic priority order."""
    # 5-3-5-3-5 bullish sequence whose wave 4 ends exactly at the end of wave 1: valid as an
    # impulse (equality is no overlap, R-MEAS-1) and as a diagonal (the touch enters, R-DIA-7).
    pivots = _pivots_from_prices(fractal_prices((100.0, 120.0, 110.0, 150.0, 120.0, 165.0), "53535"))

    first = analyze_pivots(pivots, max_depth=1)
    second = analyze_pivots(pivots, max_depth=1)

    assert first == second
    assert first.status == "counted"
    assert first.fallback_label is None
    assert len(first.counts) >= 2
    assert first.counts[0].structure is StructureKind.IMPULSE


def test_recent_mode_finds_latest_valid_suffix_when_full_series_has_no_count() -> None:
    """Recent mode searches ranges ending at the last (or, R-DEC-5, the previous) pivot."""
    prefix = (130.0, 95.0, 125.0)
    pivots = _pivots_from_prices(
        prefix + fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    )

    full = analyze_pivots(pivots, max_depth=1, mode="full")
    recent = analyze_pivots(pivots, max_depth=1, mode="recent")

    assert full.status == "corrective_or_uncertain"
    assert full.counts == ()
    assert recent.status == "counted"
    assert recent.counts
    assert all(node.start_pivot_index >= pivots[3].index for node in recent.counts)
    # R-DEC-5 (P15.2): the end is the last or the previous pivot, kind matching the last move.
    assert all(
        node.end_pivot_index in {pivots[-1].index, pivots[-2].index} for node in recent.counts
    )
    assert any(node.end_pivot_index == pivots[-1].index for node in recent.counts)


def test_r_dec_3_resolves_tie_groups_without_mutating_pivots() -> None:
    """R-DEC-3 + R-PIV-2: Consecutive equal-wick ties are evaluated across variants immutably."""
    t0 = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)

    def _p(index: int, price: float, kind: str, tie: int | None = None) -> Pivot:
        return Pivot(index, t0 + timedelta(minutes=5 * index), price, kind, 5, tie_group=tie)

    # Zigzag: A = 5 sub-legs ending in an equal-wick double top (bars 25 and 27),
    # B = 3 sub-legs, C = 5 sub-legs.
    a_leg = (_p(0, 100.0, "L"), _p(5, 106.0, "H"), _p(10, 103.0, "L"), _p(15, 115.0, "H"),
             _p(20, 112.0, "L"), _p(25, 120.0, "H", 1), _p(27, 120.0, "H", 1))
    b_prices = subdivide(120.0, 110.0, "3")
    c_prices = subdivide(110.0, 135.0, "5")
    rest = tuple(
        _p(32 + 5 * i, price, "L" if i % 2 == 0 else "H")
        for i, price in enumerate((*b_prices, *c_prices))
    )
    pivots = a_leg + rest
    original = tuple(pivots)

    out = analyze_pivots(pivots, max_depth=1)

    assert pivots == original
    assert out.status == "counted"
    # Both tie candidate bar indices (25 and 27) appear in separate valid counts.
    all_boundaries = {node.pivot_indices for node in out.counts}
    assert (0, 25, 42, 67) in all_boundaries
    assert (0, 27, 42, 67) in all_boundaries


def test_r_dec_4_truncated_start_marks_counts_tentative() -> None:
    """R-DEC-4: truncated_start=True marks outcome and root/leading leg as tentative."""
    pivots = _pivots_from_prices(fractal_prices((100.0, 120.0, 110.0, 135.0), "535"))
    out = analyze_pivots(pivots, max_depth=1, truncated_start=True)

    assert out.status == "counted"
    assert out.tentative is True
    assert all(node.tentative is True for node in out.counts)
    assert all(node.children[0].tentative is True for node in out.counts if node.children)


def test_recent_no_count_exposes_only_valid_non_terminal_substructures() -> None:
    """P10.4: verified patterns before the final pivot remain available for partial display."""
    # 5-3-5 zigzag down, then two atomic (unverified) legs: nothing ends at the last pivot.
    pivots = _pivots_from_prices(
        fractal_prices((157.0, 138.0, 148.0, 128.0), "535") + (150.0, 140.0)
    )

    out = analyze_pivots(pivots, max_depth=2, mode="recent")

    assert out.status == "corrective_or_uncertain"
    assert out.counts == ()
    assert out.partial_counts
    assert all(len(node.pivot_indices) >= 4 for node in out.partial_counts)
    assert all(node.end_pivot_index < pivots[-1].index for node in out.partial_counts)
    assert all(child.verified for node in out.partial_counts for child in node.children)

    truncated = analyze_pivots(pivots, max_depth=2, mode="recent", truncated_start=True)
    assert truncated.partial_counts
    assert all(node.tentative for node in truncated.partial_counts)
