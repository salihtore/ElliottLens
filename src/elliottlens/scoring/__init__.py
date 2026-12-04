"""Guideline-based scoring and alternative count ranking."""

from __future__ import annotations

from elliottlens.scoring.alternation import score_alternation
from elliottlens.scoring.composite import ScoreBreakdown, score_count
from elliottlens.scoring.config import (
    DEFAULT_SCORING_CONFIG_PATH,
    FibonacciConfig,
    FibonacciTargetSpec,
    ScoringConfig,
    ScoringWeights,
    load_fibonacci_config,
    load_scoring_config,
)
from elliottlens.scoring.fibonacci import ratio_proximity, score_fibonacci
from elliottlens.scoring.time_ratio import score_time_ratio

__all__ = [
    "DEFAULT_SCORING_CONFIG_PATH",
    "FibonacciConfig",
    "FibonacciTargetSpec",
    "ScoreBreakdown",
    "ScoringConfig",
    "ScoringWeights",
    "load_fibonacci_config",
    "load_scoring_config",
    "ratio_proximity",
    "score_alternation",
    "score_count",
    "score_fibonacci",
    "score_time_ratio",
]
