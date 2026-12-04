"""Recursive Elliott Wave parser and candidate grouping engine."""

from __future__ import annotations

from elliottlens.parser.candidates import (
    DEFAULT_LEG_COUNTS,
    LegGrouping,
    generate_candidate_groupings,
    generate_leg_groupings,
    resolve_tie_variants,
)
from elliottlens.parser.decision import CountStatus, ParseOutcome, analyze_pivots
from elliottlens.parser.recursive import (
    DEFAULT_MAX_COUNTS_PER_SPAN,
    DEFAULT_MAX_DEPTH,
    ParseStats,
    RecursiveParser,
    WaveNode,
    parse_pivots,
)

__all__ = [
    "DEFAULT_LEG_COUNTS",
    "DEFAULT_MAX_COUNTS_PER_SPAN",
    "DEFAULT_MAX_DEPTH",
    "CountStatus",
    "LegGrouping",
    "ParseOutcome",
    "ParseStats",
    "RecursiveParser",
    "WaveNode",
    "analyze_pivots",
    "generate_candidate_groupings",
    "generate_leg_groupings",
    "parse_pivots",
    "resolve_tie_variants",
]
