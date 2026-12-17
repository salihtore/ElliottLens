"""Ratio guideline scoring (G-FIB-1, G-FIB-2, G-FLT-1, G-FLT-2; never a violation)."""

from __future__ import annotations

import math
from collections.abc import Mapping

from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.types import Pivot
from elliottlens.rules import GuidelineId
from elliottlens.scoring.config import (
    FibonacciConfig,
    FibonacciTargetSpec,
    load_fibonacci_config,
)
from elliottlens.validators.flat import FlatKind, flat_kind
from elliottlens.validators.types import StructureKind

APPLIED_GUIDELINES: tuple[GuidelineId, ...] = (
    GuidelineId.G_FIB_1,
    GuidelineId.G_FIB_2,
    GuidelineId.G_FLT_1,
    GuidelineId.G_FLT_2,
)
NEUTRAL_SCORE: float = 0.5
FIVE_WAVE_COUNT: int = 5
THREE_WAVE_COUNT: int = 3
TRIANGLE_RATIO_SPEC: FibonacciTargetSpec = FibonacciTargetSpec(
    targets=(0.618, 0.786),
    sigma=0.30,
)


def ratio_proximity(actual: float, spec: FibonacciTargetSpec) -> float:
    """Compute smooth Gaussian proximity in ``(0.0, 1.0]`` to the nearest target ratio."""
    min_dist = min(abs(actual - target) for target in spec.targets)
    return math.exp(-0.5 * (min_dist / spec.sigma) ** 2)


def _score_flat(
    kind: FlatKind | None, b_ratio: float, c_ratio: float, cfg: FibonacciConfig
) -> float:
    """G-FLT-1, G-FLT-2: expanded flats score B/A and C/A, the other kinds only a long C."""
    if kind == "expanded":
        s_b = ratio_proximity(b_ratio, cfg.flat_expanded_b_vs_a)
        s_c = ratio_proximity(c_ratio, cfg.flat_expanded_c_vs_a)
        return (s_b + s_c) / 2.0
    if c_ratio <= min(cfg.flat_c_vs_a.targets):
        return 1.0  # G-FLT-1: a shorter C does not lower the score
    return ratio_proximity(c_ratio, cfg.flat_c_vs_a)


def _child_length(child: WaveNode, pivots_by_bar: Mapping[int, Pivot]) -> float:
    start_p = pivots_by_bar[child.start_pivot_index].price
    end_p = pivots_by_bar[child.end_pivot_index].price
    return abs(end_p - start_p)


def score_fibonacci(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
    *,
    config: FibonacciConfig | None = None,
) -> float:
    """Score a parsed ``WaveNode`` against the ratio guidelines of its structure.

    G-FIB-1 and G-FIB-2 belong to the impulse only; a diagonal stays neutral.
    Returns a deterministic score in ``[0.0, 1.0]``. Guidelines never invalidate a count.

    Args:
        node: Parsed ``WaveNode`` to score.
        pivots_by_bar: Mapping from bar index to ``Pivot``.
        config: Optional ``FibonacciConfig`` (defaults to ``config/scoring.yaml``).

    Returns:
        Normalized Fibonacci proximity score in ``[0.0, 1.0]``.
    """
    cfg = config if config is not None else load_fibonacci_config()
    children = node.children
    if not children:
        return NEUTRAL_SCORE

    lengths = [_child_length(child, pivots_by_bar) for child in children]
    if any(length == 0.0 for length in lengths):
        return NEUTRAL_SCORE

    if node.structure is StructureKind.IMPULSE and len(lengths) == FIVE_WAVE_COUNT:
        w1, w2, w3, w4, w5 = lengths
        dist_1_to_3 = abs(
            pivots_by_bar[children[2].end_pivot_index].price
            - pivots_by_bar[children[0].start_pivot_index].price
        )
        s_w2 = ratio_proximity(w2 / w1, cfg.wave2_retracement)
        s_w4 = ratio_proximity(w4 / w3, cfg.wave4_retracement)
        s_w3 = ratio_proximity(w3 / w1, cfg.wave3_vs_wave1)
        s_w5_vs_1 = ratio_proximity(w5 / w1, cfg.wave5_vs_wave1)
        s_w5_vs_13 = (
            ratio_proximity(w5 / dist_1_to_3, cfg.wave5_vs_wave1_to_3)
            if dist_1_to_3 > 0.0
            else 0.0
        )
        s_w5 = max(s_w5_vs_1, s_w5_vs_13)
        return (s_w2 + s_w4 + s_w3 + s_w5) / 4.0

    if node.structure is StructureKind.FLAT and len(lengths) == THREE_WAVE_COUNT:
        wa, wb, wc = lengths
        kind = flat_kind(
            pivots_by_bar[children[0].start_pivot_index].price,
            pivots_by_bar[children[0].end_pivot_index].price,
            pivots_by_bar[children[1].end_pivot_index].price,
        )
        return _score_flat(kind, wb / wa, wc / wa, cfg)

    if node.structure is StructureKind.ZIGZAG and len(lengths) == THREE_WAVE_COUNT:
        wa, wb, wc = lengths
        s_b = ratio_proximity(wb / wa, cfg.zigzag_b_vs_a)
        s_c = ratio_proximity(wc / wa, cfg.wave_c_vs_a)
        return (s_b + s_c) / 2.0

    if node.structure is StructureKind.TRIANGLE and len(lengths) == FIVE_WAVE_COUNT:
        ratios = [lengths[i + 2] / lengths[i] for i in range(3)]
        return sum(ratio_proximity(r, TRIANGLE_RATIO_SPEC) for r in ratios) / len(ratios)

    return NEUTRAL_SCORE


__all__ = [
    "APPLIED_GUIDELINES","NEUTRAL_SCORE", "ratio_proximity", "score_fibonacci"]
