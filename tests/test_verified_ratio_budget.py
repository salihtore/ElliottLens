"""P14.3: verified_ratio excludes out-of-budget leaves (R-FRC-3, R-FRC-4, R-PIV-6).

An unverified leaf whose span still has interior pivots on some scale was never verified
because the tree stops there (depth budget, max_depth): it is ``out_of_budget`` and leaves the
denominator. Only legs where verification was attempted and failed stay in it ("doğrulanamadı"):
no interior pivot on any scale (R-FRC-4 base degree) or only through an R-PIV-6 outside bar.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from elliottlens.parser import WaveNode
from elliottlens.pivots import Pivot
from elliottlens.quality import verification_summary, verified_ratio
from elliottlens.validators import StructureKind

T0 = datetime(2025, 1, 1, tzinfo=UTC)


def _pivot(bar: int, kind: str, price: float, scale: int) -> Pivot:
    return Pivot(bar, T0 + timedelta(minutes=5 * bar), price, kind, scale)  # type: ignore[arg-type]


def _leaf(start: int, end: int, *, verified: bool) -> WaveNode:
    return WaveNode(
        structure=StructureKind.CORRECTIVE if verified else StructureKind.UNKNOWN,
        degree=2, label="x", start_pivot_index=start, end_pivot_index=end,
        pivot_indices=(start, end), rules_used=(), verified=verified,
    )


def _tree() -> WaveNode:
    """Root -> A (geometric 3: base leaves 0-10, 10-20, 20-30), B (verified), C (verified)."""
    a = WaveNode(
        structure=StructureKind.CORRECTIVE, degree=1, label="A", start_pivot_index=0,
        end_pivot_index=30, pivot_indices=(0, 10, 20, 30), rules_used=(),
        children=(
            _leaf(0, 10, verified=False),
            _leaf(10, 20, verified=False),
            _leaf(20, 30, verified=False),
        ),
    )
    b = WaveNode(
        structure=StructureKind.CORRECTIVE, degree=1, label="B", start_pivot_index=30,
        end_pivot_index=40, pivot_indices=(30, 40), rules_used=(), verified=True,
    )
    c = WaveNode(
        structure=StructureKind.CORRECTIVE, degree=1, label="C", start_pivot_index=40,
        end_pivot_index=50, pivot_indices=(40, 50), rules_used=(), verified=True,
    )
    return WaveNode(
        structure=StructureKind.ZIGZAG, degree=0, label="root", start_pivot_index=0,
        end_pivot_index=50, pivot_indices=(0, 30, 40, 50), rules_used=(), children=(a, b, c),
    )


def _levels(fine_extra: tuple[Pivot, ...] = ()) -> dict[int, tuple[Pivot, ...]]:
    count = tuple(
        _pivot(bar, "L" if i % 2 == 0 else "H", 100.0 + i, 10)
        for i, bar in enumerate((0, 10, 20, 30, 40, 50))
    )
    fine = sorted(
        (*(_pivot(p.index, p.kind, p.price, 2) for p in count), *fine_extra),
        key=lambda p: (p.index, p.kind),
    )
    return {10: count, 2: tuple(fine)}


def test_without_interior_pivots_every_unverified_leaf_failed() -> None:
    summary = verification_summary(_tree(), _levels())
    assert (summary.verified_legs, summary.total_legs, summary.out_of_budget_legs) == (3, 6, 0)
    assert summary.failed_legs == 3
    assert summary.ratio == pytest.approx(3 / 6)


def test_leaf_with_interior_pivots_on_a_finer_scale_is_out_of_budget() -> None:
    # Leaf 0 -> 10 (L -> H) has interior pivots 3 (H), 6 (L) on scale 2.
    extra = (_pivot(3, "H", 100.6, 2), _pivot(6, "L", 100.3, 2))
    summary = verification_summary(_tree(), _levels(extra))
    assert summary.out_of_budget_legs == 1
    assert summary.failed_legs == 2
    assert summary.ratio == pytest.approx(3 / (6 - 1))
    assert summary.out_of_budget_by_degree == ((1, 0), (2, 1))
    assert verified_ratio(_tree(), _levels(extra)) == pytest.approx(3 / 5)


def test_interior_pivots_only_through_an_outside_bar_count_as_failed() -> None:
    """R-PIV-6: bar 5 is both a high and a low on scale 2: no verification through it."""
    extra = (_pivot(5, "H", 100.6, 2), _pivot(5, "L", 100.2, 2))
    summary = verification_summary(_tree(), _levels(extra))
    assert summary.out_of_budget_legs == 0
    assert summary.failed_legs == 3


def test_without_pivot_information_the_old_definition_applies() -> None:
    summary = verification_summary(_tree())
    assert summary.out_of_budget_legs == 0
    assert summary.ratio == pytest.approx(0.5)


def test_tree_with_only_out_of_budget_leaves_has_ratio_of_verified_legs() -> None:
    extra = tuple(
        p
        for a in (0, 10, 20)
        for p in (
            _pivot(a + 3, "H" if a % 20 == 0 else "L", 100.6 + a / 10, 2),
            _pivot(a + 6, "L" if a % 20 == 0 else "H", 100.3 + a / 10, 2),
        )
    )
    summary = verification_summary(_tree(), _levels(extra))
    assert summary.out_of_budget_legs == 3
    assert summary.ratio == pytest.approx(1.0)
