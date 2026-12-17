"""Flat score penalties (G-FLT-2, G-FLT-3; never a violation).

The counts returned here are used as exponents of the factors in ``config/scoring.yaml``,
the same way as the truncated c of a zigzag (R-ZZ-3). The ratio targets (G-FLT-1, B/A of
G-FLT-2) are part of the Fibonacci component.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from decimal import Decimal

from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.types import Pivot
from elliottlens.rules import GuidelineId
from elliottlens.validators.measure import exact_length
from elliottlens.validators.types import TRIPLE_STRUCTURES, StructureKind

APPLIED_GUIDELINES: tuple[GuidelineId, ...] = (GuidelineId.G_FLT_2, GuidelineId.G_FLT_3)
FLAT_LEG_COUNT: int = 3
# G-FLT-2: an expanded flat's B/A is usually at most this; above it the score is lowered.
FLAT_B_USUAL_MAX = Decimal("1.382")


def _flats(node: WaveNode) -> Iterator[WaveNode]:
    if node.structure is StructureKind.FLAT and len(node.children) == FLAT_LEG_COUNT:
        yield node
    for child in node.children:
        yield from _flats(child)


def _length(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> Decimal:
    return exact_length(
        pivots_by_bar[node.start_pivot_index].price, pivots_by_bar[node.end_pivot_index].price
    )


def count_flat_b_over_max(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> int:
    """Number of flats in the tree with B/A > 1.382 (G-FLT-2; equality is not above)."""
    count = 0
    for flat in _flats(node):
        a = _length(flat.children[0], pivots_by_bar)
        b = _length(flat.children[1], pivots_by_bar)
        if b > FLAT_B_USUAL_MAX * a:
            count += 1
    return count


def count_flat_triple_legs(node: WaveNode) -> int:
    """Number of flats in the tree with a triple structure as A or B (G-FLT-3)."""
    return sum(
        any(leg.structure in TRIPLE_STRUCTURES for leg in flat.children[:2])
        for flat in _flats(node)
    )


__all__ = [
    "APPLIED_GUIDELINES",
    "FLAT_B_USUAL_MAX",
    "count_flat_b_over_max",
    "count_flat_triple_legs",
]
