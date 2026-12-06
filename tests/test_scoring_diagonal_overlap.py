"""P16.2: G-DIA-1 diagonal 4->1 overlap guideline (scoring only, never a violation).

A diagonal (leading or ending) whose wave 4 does not enter wave 1's price territory lowers
the count's guideline score. Applied to every diagonal node in the tree; a count without a
measurable diagonal is not reduced. Exact touch is not entering (R-MEAS-1, as in R-IMP-3).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import WaveNode, analyze_pivots
from elliottlens.pivots import Pivot
from elliottlens.rules import GuidelineId, RuleId
from elliottlens.scoring import load_scoring_config, score_count
from elliottlens.scoring.diagonal import (
    APPLIED_GUIDELINES,
    NO_DIAGONAL_SCORE,
    diagonal_wave4_overlaps,
    score_diagonal_overlap,
)
from elliottlens.scoring.ranking import rank_counts
from elliottlens.validators import StructureKind

# Up five-wave majors; wave 4 end 130 stays above wave 1 end 120 (no overlap).
NO_OVERLAP = ((0, 100.0), (10, 120.0), (16, 110.0), (30, 150.0), (38, 130.0), (50, 165.0))
# Wave 4 end 115 enters wave 1 territory (below 120).
OVERLAP = ((0, 100.0), (10, 120.0), (16, 110.0), (30, 150.0), (38, 115.0), (50, 165.0))
# Wave 4 end exactly at wave 1 end: touch, not entering (R-MEAS-1).
TOUCH = ((0, 100.0), (10, 120.0), (16, 110.0), (30, 150.0), (38, 120.0), (50, 165.0))


def _pivots(spec: tuple[tuple[int, float], ...], *, scale: int = 5) -> tuple[Pivot, ...]:
    up = spec[1][1] > spec[0][1]
    return tuple(
        Pivot(
            index=bar,
            timestamp=datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=5 * bar),
            price=price,
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=scale,
        )
        for i, (bar, price) in enumerate(spec)
    )


def _five(
    pivots: tuple[Pivot, ...],
    structure: StructureKind,
    *,
    degree: int = 0,
    label: str = "root",
    children: tuple[WaveNode, ...] | None = None,
) -> WaveNode:
    if children is None:
        children = tuple(
            WaveNode(
                structure=StructureKind.ZIGZAG if i % 2 else StructureKind.IMPULSE,
                degree=degree + 1,
                label=str(i + 1),
                start_pivot_index=pivots[i].index,
                end_pivot_index=pivots[i + 1].index,
                pivot_indices=(pivots[i].index, pivots[i + 1].index),
                rules_used=(RuleId.R_MEAS_1,),
            )
            for i in range(5)
        )
    return WaveNode(
        structure=structure,
        degree=degree,
        label=label,
        start_pivot_index=pivots[0].index,
        end_pivot_index=pivots[-1].index,
        pivot_indices=tuple(p.index for p in pivots),
        rules_used=(RuleId.R_DIA_1,),
        children=children,
    )


def _map(*groups: tuple[Pivot, ...]) -> dict[int, Pivot]:
    return {p.index: p for g in groups for p in g}


def test_guideline_id_is_declared() -> None:
    assert APPLIED_GUIDELINES == (GuidelineId.G_DIA_1,)


@pytest.mark.parametrize(
    ("spec", "expected"),
    [(NO_OVERLAP, False), (OVERLAP, True), (TOUCH, False)],
)
def test_overlap_measurement_up(spec: tuple[tuple[int, float], ...], expected: bool) -> None:
    pivots = _pivots(spec)
    node = _five(pivots, StructureKind.LEADING_DIAGONAL)
    assert diagonal_wave4_overlaps(node, _map(pivots)) is expected


def test_overlap_measurement_down_is_mirrored() -> None:
    mirrored = tuple((bar, 300.0 - price) for bar, price in OVERLAP)
    pivots = _pivots(mirrored)
    node = _five(pivots, StructureKind.ENDING_DIAGONAL)
    assert diagonal_wave4_overlaps(node, _map(pivots)) is True
    mirrored_no = tuple((bar, 300.0 - price) for bar, price in NO_OVERLAP)
    pivots_no = _pivots(mirrored_no)
    assert diagonal_wave4_overlaps(_five(pivots_no, StructureKind.ENDING_DIAGONAL), _map(pivots_no)) is False


@pytest.mark.parametrize(
    ("structure", "spec", "expected"),
    [
        (StructureKind.LEADING_DIAGONAL, NO_OVERLAP, 0.0),
        (StructureKind.ENDING_DIAGONAL, NO_OVERLAP, 0.0),
        (StructureKind.LEADING_DIAGONAL, OVERLAP, 1.0),
        (StructureKind.ENDING_DIAGONAL, OVERLAP, 1.0),
        (StructureKind.IMPULSE, NO_OVERLAP, NO_DIAGONAL_SCORE),
    ],
)
def test_component_score_for_single_node(
    structure: StructureKind, spec: tuple[tuple[int, float], ...], expected: float
) -> None:
    pivots = _pivots(spec)
    assert score_diagonal_overlap(_five(pivots, structure), _map(pivots)) == expected


def test_no_diagonal_is_not_reduced() -> None:
    assert NO_DIAGONAL_SCORE == 1.0


def test_every_diagonal_node_in_the_tree_counts() -> None:
    # Root impulse (no overlap, valid impulse) whose wave 1 is a nested leading diagonal.
    root_pivots = _pivots(
        ((0, 100.0), (50, 120.0), (60, 110.0), (80, 150.0), (90, 130.0), (100, 165.0))
    )
    w1_no = _pivots(((0, 100.0), (10, 110.0), (20, 104.0), (30, 116.0), (40, 112.0), (50, 120.0)))
    w1_ov = _pivots(((0, 100.0), (10, 110.0), (20, 104.0), (30, 116.0), (40, 108.0), (50, 120.0)))

    def tree(w1_pivots: tuple[Pivot, ...], root_structure: StructureKind) -> WaveNode:
        base = _five(root_pivots, root_structure)
        w1 = _five(w1_pivots, StructureKind.LEADING_DIAGONAL, degree=1, label="1")
        return WaveNode(
            structure=base.structure,
            degree=0,
            label="root",
            start_pivot_index=base.start_pivot_index,
            end_pivot_index=base.end_pivot_index,
            pivot_indices=base.pivot_indices,
            rules_used=base.rules_used,
            children=(w1, *base.children[1:]),
        )

    pm_no = _map(root_pivots, w1_no)
    pm_ov = _map(root_pivots, w1_ov)
    # One diagonal node (wave 1), not overlapping -> reduced.
    assert score_diagonal_overlap(tree(w1_no, StructureKind.IMPULSE), pm_no) == 0.0
    # One diagonal node, overlapping -> not reduced.
    assert score_diagonal_overlap(tree(w1_ov, StructureKind.IMPULSE), pm_ov) == 1.0
    # Two diagonal nodes (root + wave 1): root no overlap, wave 1 overlaps -> half.
    assert score_diagonal_overlap(tree(w1_ov, StructureKind.LEADING_DIAGONAL), pm_ov) == 0.5


def test_weight_is_on_the_scale_of_existing_guidelines() -> None:
    w = load_scoring_config().weights
    total = w.fibonacci + w.alternation + w.time_ratio + w.diagonal_overlap
    assert total == pytest.approx(1.0)
    assert 0.0 < w.diagonal_overlap <= max(w.fibonacci, w.alternation, w.time_ratio)
    assert w.diagonal_overlap == pytest.approx(w.time_ratio)


def test_non_overlapping_diagonal_scores_below_impulse_on_same_pivots() -> None:
    pivots = _pivots(NO_OVERLAP)
    pm = _map(pivots)
    imp = score_count(_five(pivots, StructureKind.IMPULSE), pm)
    dia = score_count(_five(pivots, StructureKind.LEADING_DIAGONAL), pm)
    assert (imp.fibonacci, imp.alternation, imp.time_ratio) == (
        dia.fibonacci,
        dia.alternation,
        dia.time_ratio,
    )
    assert imp.diagonal_overlap == 1.0
    assert dia.diagonal_overlap == 0.0
    assert imp.total > dia.total
    w = load_scoring_config().weights
    assert imp.total - dia.total == pytest.approx(w.diagonal_overlap)


def test_overlapping_diagonal_is_not_reduced() -> None:
    pivots = _pivots(OVERLAP)
    pm = _map(pivots)
    dia = score_count(_five(pivots, StructureKind.LEADING_DIAGONAL), pm)
    assert dia.diagonal_overlap == 1.0


def test_ranking_puts_impulse_before_non_overlapping_diagonal_and_splits_the_tie() -> None:
    majors = (100.0, 120.0, 110.0, 150.0, 130.0, 165.0)  # wave 4 above wave 1 end
    pivots = pivots_from_prices(fractal_prices(majors, "53535"))
    outcome = analyze_pivots(pivots, max_depth=2)
    ranked = rank_counts(outcome, pivots, top_k=len(outcome.counts)).ranked_counts
    full = [rc for rc in ranked if rc.count.pivot_indices == ranked[0].count.pivot_indices]
    kinds = [rc.count.structure for rc in full]
    assert StructureKind.IMPULSE in kinds and StructureKind.LEADING_DIAGONAL in kinds
    first_dia = kinds.index(StructureKind.LEADING_DIAGONAL)
    assert all(k is StructureKind.IMPULSE for k in kinds[:first_dia])
    imp_groups = {rc.tie_group for rc in full if rc.count.structure is StructureKind.IMPULSE}
    dia_groups = {rc.tie_group for rc in full if rc.count.structure is StructureKind.LEADING_DIAGONAL}
    assert not (imp_groups & dia_groups - {None})
