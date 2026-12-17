"""Wave 2 / Wave 4 alternation guideline scoring (G-ALT-1; never a violation)."""

from __future__ import annotations

from collections.abc import Mapping

from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.types import Pivot
from elliottlens.rules import GuidelineId
from elliottlens.validators.types import (
    COMBO_STRUCTURES,
    MOTIVE_STRUCTURES,
    MULTIPLE_ZIGZAG_STRUCTURES,
    StructureKind,
)

APPLIED_GUIDELINES: tuple[GuidelineId, ...] = (GuidelineId.G_ALT_1,)
NEUTRAL_ALTERNATION_SCORE: float = 0.5
FIVE_WAVE_COUNT: int = 5
# G-ALT-1 classes: sharp = zigzag types, sideways = flat, triangle and combos.
SHARP_STRUCTURES: frozenset[StructureKind] = MULTIPLE_ZIGZAG_STRUCTURES | {
    StructureKind.ZIGZAG
}
SIDEWAYS_STRUCTURES: frozenset[StructureKind] = COMBO_STRUCTURES | {
    StructureKind.FLAT,
    StructureKind.TRIANGLE,
}

STRUCTURE_COMPONENT_WEIGHT: float = 0.6
DEPTH_COMPONENT_WEIGHT: float = 0.4
SHARP_SIDEWAYS_SCORE: float = 1.0
DIFFERENT_STRUCTURE_SCORE: float = 0.7
SAME_STRUCTURE_SCORE: float = 0.2
FULL_DEPTH_DIFF_THRESHOLD: float = 0.30


def _leg_length(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> float:
    return abs(
        pivots_by_bar[node.end_pivot_index].price - pivots_by_bar[node.start_pivot_index].price
    )


def score_alternation(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
) -> float:
    """Score Wave 2 vs Wave 4 alternation in ``[0.0, 1.0]`` (guideline G-ALT-1).

    Combines structure alternation (sharp zigzag types vs sideways flat/triangle/combo)
    and retracement-depth alternation (deep vs shallow pullback). Non-motive or
    non-5-wave nodes receive a neutral ``0.5`` score.

    Args:
        node: Parsed ``WaveNode`` to evaluate.
        pivots_by_bar: Mapping from bar index to ``Pivot``.

    Returns:
        Deterministic alternation score in ``[0.0, 1.0]``.
    """
    if node.structure not in MOTIVE_STRUCTURES or len(node.children) != FIVE_WAVE_COUNT:
        return NEUTRAL_ALTERNATION_SCORE

    w1, w2, w3, w4, _w5 = node.children
    s2, s4 = w2.structure, w4.structure

    is_sharp_sideways = (s2 in SHARP_STRUCTURES and s4 in SIDEWAYS_STRUCTURES) or (
        s4 in SHARP_STRUCTURES and s2 in SIDEWAYS_STRUCTURES
    )
    if is_sharp_sideways:
        struct_score = SHARP_SIDEWAYS_SCORE
    elif s2 != s4:
        struct_score = DIFFERENT_STRUCTURE_SCORE
    else:
        struct_score = SAME_STRUCTURE_SCORE

    len1 = _leg_length(w1, pivots_by_bar)
    len2 = _leg_length(w2, pivots_by_bar)
    len3 = _leg_length(w3, pivots_by_bar)
    len4 = _leg_length(w4, pivots_by_bar)

    if len1 == 0.0 or len3 == 0.0:
        depth_score = NEUTRAL_ALTERNATION_SCORE
    else:
        depth_diff = abs((len2 / len1) - (len4 / len3))
        depth_score = min(depth_diff / FULL_DEPTH_DIFF_THRESHOLD, 1.0)

    return STRUCTURE_COMPONENT_WEIGHT * struct_score + DEPTH_COMPONENT_WEIGHT * depth_score


__all__ = [
    "APPLIED_GUIDELINES","NEUTRAL_ALTERNATION_SCORE", "score_alternation"]
