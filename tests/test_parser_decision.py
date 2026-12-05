"""Tests for multi-count decision procedure and R-DEC-1..4 (P4.3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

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
    # Valid 6-pivot bullish impulse (also valid as other 3-leg/5-leg interpretations)
    pivots = _pivots_from_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0))

    first = analyze_pivots(pivots, max_depth=1)
    second = analyze_pivots(pivots, max_depth=1)

    assert first == second
    assert first.status == "counted"
    assert first.fallback_label is None
    assert len(first.counts) >= 2
    assert first.counts[0].structure is StructureKind.IMPULSE


def test_recent_mode_finds_latest_valid_suffix_when_full_series_has_no_count() -> None:
    """Recent mode searches suffixes ending at the last pivot; full mode remains unchanged."""
    pivots = _pivots_from_prices(
        (80.0, 120.0, 90.0, 100.0, 120.0, 110.0, 150.0, 130.0, 165.0)
    )

    full = analyze_pivots(pivots, max_depth=1, mode="full")
    recent = analyze_pivots(pivots, max_depth=1, mode="recent")

    assert full.status == "corrective_or_uncertain"
    assert full.counts == ()
    assert recent.status == "counted"
    assert recent.counts
    assert all(node.start_pivot_index >= pivots[3].index for node in recent.counts)
    assert all(node.end_pivot_index == pivots[-1].index for node in recent.counts)


def test_r_dec_3_resolves_tie_groups_without_mutating_pivots() -> None:
    """R-DEC-3 + R-PIV-2: Consecutive equal-wick ties are evaluated across variants immutably."""
    t0 = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    pivots = (
        Pivot(0, t0, 100.0, "L", 5),
        Pivot(5, t0 + timedelta(minutes=25), 120.0, "H", 5, tie_group=1),
        Pivot(7, t0 + timedelta(minutes=35), 120.0, "H", 5, tie_group=1),
        Pivot(12, t0 + timedelta(minutes=60), 110.0, "L", 5),
        Pivot(18, t0 + timedelta(minutes=90), 135.0, "H", 5),
    )
    out = analyze_pivots(pivots, max_depth=1)

    assert out.status == "counted"
    # Both tie candidate bar indices (5 and 7) appear in separate valid counts.
    all_boundaries = {node.pivot_indices for node in out.counts}
    assert (0, 5, 12, 18) in all_boundaries
    assert (0, 7, 12, 18) in all_boundaries


def test_r_dec_4_truncated_start_marks_counts_tentative() -> None:
    """R-DEC-4: truncated_start=True marks outcome and root/leading leg as tentative."""
    pivots = _pivots_from_prices((100.0, 120.0, 110.0, 135.0))
    out = analyze_pivots(pivots, max_depth=1, truncated_start=True)

    assert out.status == "counted"
    assert out.tentative is True
    assert all(node.tentative is True for node in out.counts)
    assert all(node.children[0].tentative is True for node in out.counts if node.children)


def test_recent_no_count_exposes_only_valid_non_terminal_substructures() -> None:
    """P10.4: verified patterns before the final pivot remain available for partial display."""
    pivots = _pivots_from_prices((100.0, 97.5, 130.0, 120.2, 112.9, 157.1))

    out = analyze_pivots(pivots, max_depth=2, mode="recent")

    assert out.status == "corrective_or_uncertain"
    assert out.counts == ()
    assert out.partial_counts
    assert all(len(node.pivot_indices) >= 4 for node in out.partial_counts)
    assert all(node.end_pivot_index < pivots[-1].index for node in out.partial_counts)

    truncated = analyze_pivots(pivots, max_depth=2, mode="recent", truncated_start=True)
    assert truncated.partial_counts
    assert all(node.tentative for node in truncated.partial_counts)
