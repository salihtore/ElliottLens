"""Composite guideline scoring combining Fibonacci, alternation, and time ratios."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.types import Pivot
from elliottlens.scoring.alternation import score_alternation
from elliottlens.scoring.config import ScoringConfig, load_scoring_config
from elliottlens.scoring.fibonacci import score_fibonacci
from elliottlens.scoring.time_ratio import score_time_ratio


@dataclass(frozen=True, slots=True)
class ScoreBreakdown:
    """Detailed guideline score components and weighted composite confidence in ``[0.0, 1.0]``."""

    total: float
    fibonacci: float
    alternation: float
    time_ratio: float


def score_count(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
    *,
    config: ScoringConfig | None = None,
) -> ScoreBreakdown:
    """Compute a deterministic weighted score breakdown for a valid ``WaveNode``."""
    cfg = config if config is not None else load_scoring_config()
    fib = score_fibonacci(node, pivots_by_bar, config=cfg.fibonacci)
    alt = score_alternation(node, pivots_by_bar)
    tim = score_time_ratio(node)

    w = cfg.weights
    total = w.fibonacci * fib + w.alternation * alt + w.time_ratio * tim
    return ScoreBreakdown(
        total=total,
        fibonacci=fib,
        alternation=alt,
        time_ratio=tim,
    )


__all__ = ["ScoreBreakdown", "score_count"]
