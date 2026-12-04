"""Tests for Wave 2 / Wave 4 alternation scoring (P5.2, G-ALT-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.parser import WaveNode
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring import score_alternation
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


def _impulse_node(
    pivots: tuple[Pivot, ...],
    w2_struct: StructureKind,
    w4_struct: StructureKind,
) -> WaveNode:
    structs = (
        StructureKind.IMPULSE,
        w2_struct,
        StructureKind.IMPULSE,
        w4_struct,
        StructureKind.IMPULSE,
    )
    children = tuple(
        WaveNode(
            structure=structs[i],
            degree=1,
            label=str(i + 1),
            start_pivot_index=pivots[i].index,
            end_pivot_index=pivots[i + 1].index,
            pivot_indices=(pivots[i].index, pivots[i + 1].index),
            rules_used=(RuleId.R_MEAS_1,),
        )
        for i in range(5)
    )
    return WaveNode(
        structure=StructureKind.IMPULSE,
        degree=0,
        label="root",
        start_pivot_index=pivots[0].index,
        end_pivot_index=pivots[-1].index,
        pivot_indices=tuple(p.index for p in pivots),
        rules_used=(RuleId.R_IMP_1,),
        children=children,
    )


def test_sharp_vs_sideways_alternation_scores_higher_than_duplicate_structures() -> None:
    """G-ALT-1: Zigzag W2 + Flat W4 scores higher than Zigzag W2 + Zigzag W4."""
    # Deep W2 (60%), shallow W4 (25%)
    pivots = _pivots_from_prices((100.0, 120.0, 108.0, 148.0, 138.0, 165.0))
    by_bar = {p.index: p for p in pivots}

    alternating = _impulse_node(pivots, StructureKind.ZIGZAG, StructureKind.FLAT)
    reverse_alt = _impulse_node(pivots, StructureKind.FLAT, StructureKind.ZIGZAG)
    same_struct = _impulse_node(pivots, StructureKind.ZIGZAG, StructureKind.ZIGZAG)

    s_alt = score_alternation(alternating, by_bar)
    s_rev = score_alternation(reverse_alt, by_bar)
    s_same = score_alternation(same_struct, by_bar)

    assert s_alt == s_rev
    assert 0.0 <= s_same < s_alt <= 1.0
    assert s_alt > 0.9


def test_depth_alternation_rewards_deep_vs_shallow_retracements() -> None:
    """Deep W2 + shallow W4 scores higher than equal-depth W2 and W4."""
    deep_shallow = _pivots_from_prices((100.0, 120.0, 108.0, 148.0, 138.0, 165.0))  # 60% vs 25%
    equal_depth = _pivots_from_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0))   # 50% vs 50%

    n_ds = _impulse_node(deep_shallow, StructureKind.ZIGZAG, StructureKind.ZIGZAG)
    n_eq = _impulse_node(equal_depth, StructureKind.ZIGZAG, StructureKind.ZIGZAG)

    assert score_alternation(n_ds, {p.index: p for p in deep_shallow}) > score_alternation(
        n_eq, {p.index: p for p in equal_depth}
    )


def test_non_motive_wave_returns_neutral_alternation_score() -> None:
    """Corrective patterns (3-leg zigzag) receive neutral 0.5 alternation score."""
    pivots = _pivots_from_prices((100.0, 120.0, 110.0, 135.0))
    zz = WaveNode(
        structure=StructureKind.ZIGZAG,
        degree=0,
        label="root",
        start_pivot_index=0,
        end_pivot_index=15,
        pivot_indices=(0, 5, 10, 15),
        rules_used=(RuleId.R_ZZ_1,),
    )
    assert score_alternation(zz, {p.index: p for p in pivots}) == 0.5
