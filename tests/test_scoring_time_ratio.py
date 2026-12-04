"""Tests for wave duration / time-ratio guideline scoring (P5.3, G-TIME-1)."""

from __future__ import annotations

from elliottlens.parser import WaveNode
from elliottlens.rules import RuleId
from elliottlens.scoring import score_time_ratio
from elliottlens.validators import StructureKind


def _wave_from_bar_indices(
    structure: StructureKind,
    bar_indices: tuple[int, ...],
) -> WaveNode:
    children = tuple(
        WaveNode(
            structure=StructureKind.IMPULSE if i % 2 == 0 else StructureKind.ZIGZAG,
            degree=1,
            label=str(i + 1),
            start_pivot_index=bar_indices[i],
            end_pivot_index=bar_indices[i + 1],
            pivot_indices=(bar_indices[i], bar_indices[i + 1]),
            rules_used=(RuleId.R_MEAS_1,),
        )
        for i in range(len(bar_indices) - 1)
    )
    return WaveNode(
        structure=structure,
        degree=0,
        label="root",
        start_pivot_index=bar_indices[0],
        end_pivot_index=bar_indices[-1],
        pivot_indices=bar_indices,
        rules_used=(RuleId.R_IMP_1,),
        children=children,
    )


def test_balanced_fibonacci_durations_score_higher_than_extreme_skew() -> None:
    """G-TIME-1: Impulse with proportional/Fibonacci durations outscores wildly skewed durations."""
    # Durations: d1=10, d2=6, d3=16 (1.6x d1), d4=10 (1.67x d2), d5=10 (1.0x d1)
    balanced = _wave_from_bar_indices(StructureKind.IMPULSE, (0, 10, 16, 32, 42, 52))
    # Durations: d1=2, d2=1, d3=50 (25x d1), d4=40 (40x d2), d5=60 (30x d1)
    skewed = _wave_from_bar_indices(StructureKind.IMPULSE, (0, 2, 3, 53, 93, 153))

    s_bal = score_time_ratio(balanced)
    s_skew = score_time_ratio(skewed)

    assert 0.0 <= s_skew < s_bal <= 1.0
    assert s_bal > 0.9


def test_corrective_zigzag_time_symmetry_scores_high() -> None:
    """3-leg corrective wave with A and C equal duration scores higher than extreme skew."""
    # Durations: da=10, db=6, dc=10
    sym = _wave_from_bar_indices(StructureKind.ZIGZAG, (0, 10, 16, 26))
    # Durations: da=2, db=30, dc=80
    skew = _wave_from_bar_indices(StructureKind.ZIGZAG, (0, 2, 32, 112))

    assert score_time_ratio(sym) > score_time_ratio(skew)


def test_childless_node_returns_neutral_time_score() -> None:
    """Node without children returns neutral 0.5 time score."""
    leaf = WaveNode(
        structure=StructureKind.IMPULSE,
        degree=0,
        label="root",
        start_pivot_index=0,
        end_pivot_index=10,
        pivot_indices=(0, 10),
        rules_used=(RuleId.R_MEAS_1,),
    )
    assert score_time_ratio(leaf) == 0.5
