"""Diagonal shape scoring (G-DIA-2; never a violation).

A diagonal is expected to contract; a clearly expanding one lowers the count's guideline
score. The guideline is applied to every diagonal node of the count tree. A count without a
measurable diagonal is not reduced (the guideline only lowers). The 4->1 overlap is a rule
(R-DIA-7) and is checked by the validator, not here.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping

from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.types import Pivot
from elliottlens.rules import GuidelineId
from elliottlens.validators.types import StructureKind

APPLIED_GUIDELINES: tuple[GuidelineId, ...] = (GuidelineId.G_DIA_2,)
FIVE_WAVE_COUNT: int = 5
# The component lowers only: no diagonal in the tree -> no reduction.
NO_DIAGONAL_SCORE: float = 1.0
NOT_EXPANDING_SCORE: float = 1.0
EXPANDING_SCORE: float = 0.0


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def is_expanding_diagonal(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> bool:
    """True when wave 5 > wave 3 > wave 1 and wave 4 > wave 2 by price length (G-DIA-2).

    Lengths are measured between end pivots (R-MEAS-2); equal lengths are not expanding.
    """
    if len(node.children) != FIVE_WAVE_COUNT:
        raise ValueError(f"G-DIA-2: five-wave node required, got {len(node.children)} children")
    w1, w2, w3, w4, w5 = (
        abs(
            pivots_by_bar[c.end_pivot_index].price - pivots_by_bar[c.start_pivot_index].price
        )
        for c in node.children
    )
    return w5 > w3 > w1 and w4 > w2


def score_diagonal_shape(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> float:
    """Shape component in ``[0.0, 1.0]``: share of the tree's diagonals that do not expand.

    Every five-wave diagonal node (root or nested) counts once. ``1.0`` when there is no
    such node.
    """
    scores = [
        EXPANDING_SCORE if is_expanding_diagonal(n, pivots_by_bar) else NOT_EXPANDING_SCORE
        for n in _walk(node)
        if n.structure is StructureKind.DIAGONAL and len(n.children) == FIVE_WAVE_COUNT
    ]
    return sum(scores) / len(scores) if scores else NO_DIAGONAL_SCORE


__all__ = [
    "APPLIED_GUIDELINES",
    "NO_DIAGONAL_SCORE",
    "is_expanding_diagonal",
    "score_diagonal_shape",
]
