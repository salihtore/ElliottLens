"""Diagonal 4->1 overlap scoring (the R-DIA-7 condition; never a violation here).

P31: the overlap became a rule (R-DIA-7); the shape guideline G-DIA-2 replaces this component
in P31.3. A diagonal whose wave 4 does not enter wave 1's price territory lowers
the count's guideline score. The guideline is applied to every diagonal node of the count
tree. A count without a measurable diagonal is not reduced (the guideline only lowers).
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping

from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.types import Pivot
from elliottlens.rules import GuidelineId
from elliottlens.validators.types import StructureKind

APPLIED_GUIDELINES: tuple[GuidelineId, ...] = (GuidelineId.G_DIA_2,)
DIAGONAL_STRUCTURES: frozenset[StructureKind] = frozenset(
    {StructureKind.DIAGONAL}
)
FIVE_WAVE_COUNT: int = 5
# The component lowers only: no diagonal in the tree -> no reduction.
NO_DIAGONAL_SCORE: float = 1.0
OVERLAP_SCORE: float = 1.0
NO_OVERLAP_SCORE: float = 0.0


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _measurable_diagonals(node: WaveNode) -> list[WaveNode]:
    return [
        n
        for n in _walk(node)
        if n.structure in DIAGONAL_STRUCTURES and len(n.children) == FIVE_WAVE_COUNT
    ]


def diagonal_wave4_overlaps(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> bool:
    """True when wave 4 of five-wave ``node`` enters wave 1's price territory (R-DIA-7).

    Measured with wick pivots and no tolerance (R-MEAS-1); an exact touch of wave 1's end
    is not entering, the same comparison R-IMP-3 uses.
    """
    if len(node.children) != FIVE_WAVE_COUNT:
        raise ValueError(f"R-DIA-7: five-wave node required, got {len(node.children)} children")
    w1, _w2, _w3, w4, _w5 = node.children
    w1_start = pivots_by_bar[w1.start_pivot_index].price
    w1_end = pivots_by_bar[w1.end_pivot_index].price
    w4_end = pivots_by_bar[w4.end_pivot_index].price
    return w4_end < w1_end if w1_end > w1_start else w4_end > w1_end


def score_diagonal_overlap(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> float:
    """Overlap component in ``[0.0, 1.0]``: share of the tree's diagonals whose wave 4 overlaps.

    Every five-wave diagonal node (root or nested) counts once. ``1.0`` when there is no
    such node.
    """
    diagonals = _measurable_diagonals(node)
    if not diagonals:
        return NO_DIAGONAL_SCORE
    scores = [
        OVERLAP_SCORE if diagonal_wave4_overlaps(d, pivots_by_bar) else NO_OVERLAP_SCORE
        for d in diagonals
    ]
    return sum(scores) / len(scores)


__all__ = [
    "APPLIED_GUIDELINES",
    "DIAGONAL_STRUCTURES",
    "NO_DIAGONAL_SCORE",
    "diagonal_wave4_overlaps",
    "score_diagonal_overlap",
]
