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
from elliottlens.parser.invalidation import (
    InvalidationLevel,
    compute_invalidation_level,
    invalidation_breached_by_own_legs,
)
from elliottlens.parser.recursive import (
    BASE_UNVERIFIED_LABEL,
    DEFAULT_MAX_COUNTS_PER_SPAN,
    DEFAULT_MAX_DEPTH,
    ParseStats,
    RecursiveParser,
    RuleRejectionStat,
    WaveNode,
    labels_verified,
    parse_pivots,
    wave_node_to_wave,
)
from elliottlens.parser.schema import (
    COUNT_TREE_JSON_SCHEMA,
    SCHEMA_VERSION,
    outcome_from_dict,
    outcome_from_json,
    outcome_to_dict,
    outcome_to_json,
    validate_count_tree_dict,
    wave_node_from_dict,
    wave_node_to_dict,
)

__all__ = [
    "BASE_UNVERIFIED_LABEL",
    "COUNT_TREE_JSON_SCHEMA",
    "DEFAULT_LEG_COUNTS",
    "DEFAULT_MAX_COUNTS_PER_SPAN",
    "DEFAULT_MAX_DEPTH",
    "SCHEMA_VERSION",
    "CountStatus",
    "InvalidationLevel",
    "LegGrouping",
    "ParseOutcome",
    "ParseStats",
    "RecursiveParser",
    "RuleRejectionStat",
    "WaveNode",
    "analyze_pivots",
    "compute_invalidation_level",
    "generate_candidate_groupings",
    "generate_leg_groupings",
    "invalidation_breached_by_own_legs",
    "labels_verified",
    "outcome_from_dict",
    "outcome_from_json",
    "outcome_to_dict",
    "outcome_to_json",
    "parse_pivots",
    "resolve_tie_variants",
    "validate_count_tree_dict",
    "wave_node_from_dict",
    "wave_node_to_dict",
    "wave_node_to_wave",
]
