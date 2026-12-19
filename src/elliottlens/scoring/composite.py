"""Composite guideline scoring combining Fibonacci, alternation, and time ratios."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.types import Pivot
from elliottlens.scoring.alternation import score_alternation
from elliottlens.scoring.config import ScoringConfig, load_scoring_config
from elliottlens.scoring.diagonal import NO_DIAGONAL_SCORE, score_diagonal_shape
from elliottlens.scoring.fibonacci import score_fibonacci
from elliottlens.scoring.flat import (
    count_flat_b_over_max,
    count_flat_shallow_b,
    count_flat_triple_legs,
)
from elliottlens.scoring.time_ratio import score_time_ratio
from elliottlens.validators.types import StructureKind

ZIGZAG_CHILD_COUNT: int = 3


@dataclass(frozen=True, slots=True)
class ScoreBreakdown:
    """Detailed guideline score components and weighted composite confidence in ``[0.0, 1.0]``."""

    total: float
    fibonacci: float
    alternation: float
    time_ratio: float
    truncated_c_count: int = 0
    # G-DIA-2: share of the tree's diagonals that do not expand (1.0 without diagonal).
    diagonal_shape: float = NO_DIAGONAL_SCORE
    flat_b_over_max_count: int = 0  # G-FLT-2: flats with B/A > 1.382
    flat_triple_leg_count: int = 0  # G-FLT-3: flats with a triple structure as A or B
    flat_shallow_b_count: int = 0  # G-FLT-4: flats with 0.786 <= B/A < 0.80


def _walk(node: WaveNode) -> list[WaveNode]:
    nodes = [node]
    for child in node.children:
        nodes.extend(_walk(child))
    return nodes


def _is_truncated_c(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> bool:
    """R-ZZ-3: zigzag whose c does not pass A's end (wick, equality reaches it; R-MEAS-1)."""
    if node.structure is not StructureKind.ZIGZAG or len(node.children) != ZIGZAG_CHILD_COUNT:
        return False
    wa, _, wc = node.children
    a_start = pivots_by_bar[wa.start_pivot_index].price
    a_end = pivots_by_bar[wa.end_pivot_index].price
    c_end = pivots_by_bar[wc.end_pivot_index].price
    return c_end < a_end if a_end > a_start else c_end > a_end


def count_truncated_c(node: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> int:
    """Number of zigzags with a truncated c anywhere in ``node``'s tree (R-ZZ-3)."""
    return sum(_is_truncated_c(n, pivots_by_bar) for n in _walk(node))


def score_count(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
    *,
    config: ScoringConfig | None = None,
) -> ScoreBreakdown:
    """Compute a deterministic weighted score breakdown for a valid ``WaveNode``.

    Guidelines (G-FIB, G-ALT, G-TIME, G-DIA-2) form a weighted sum. It is multiplied, per
    node in the tree, by ``truncated_c_factor`` for a truncated-c zigzag (R-ZZ-3: "puanı
    düşürülür"), ``flat_b_over_max_factor`` for a flat with B/A > 1.382 (G-FLT-2),
    ``flat_triple_leg_factor`` for a flat with a triple structure as A or B (G-FLT-3) and
    ``flat_shallow_b_factor`` for a flat with 0.786 <= B/A < 0.80 (G-FLT-4).
    """
    cfg = config if config is not None else load_scoring_config()
    fib = score_fibonacci(node, pivots_by_bar, config=cfg.fibonacci)
    alt = score_alternation(node, pivots_by_bar)
    tim = score_time_ratio(node)
    dia = score_diagonal_shape(node, pivots_by_bar)

    w = cfg.weights
    truncated = count_truncated_c(node, pivots_by_bar)
    b_over_max = count_flat_b_over_max(node, pivots_by_bar)
    triple_legs = count_flat_triple_legs(node)
    shallow_b = count_flat_shallow_b(node, pivots_by_bar)
    total = (
        w.fibonacci * fib + w.alternation * alt + w.time_ratio * tim + w.diagonal_shape * dia
    )
    total *= cfg.truncated_c_factor**truncated
    total *= cfg.flat_b_over_max_factor**b_over_max
    total *= cfg.flat_triple_leg_factor**triple_legs
    total *= cfg.flat_shallow_b_factor**shallow_b
    return ScoreBreakdown(
        total=total,
        fibonacci=fib,
        alternation=alt,
        time_ratio=tim,
        truncated_c_count=truncated,
        diagonal_shape=dia,
        flat_b_over_max_count=b_over_max,
        flat_triple_leg_count=triple_legs,
        flat_shallow_b_count=shallow_b,
    )


__all__ = ["ScoreBreakdown", "count_truncated_c", "score_count"]
