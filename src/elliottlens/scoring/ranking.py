"""Deterministic top-k count ranking with confidence scores and invalidation levels (P5.5)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from elliottlens.parser.decision import CountStatus, ParseOutcome
from elliottlens.parser.recursive import WaveNode, _node_sort_key
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring.composite import ScoreBreakdown, score_count
from elliottlens.scoring.config import ScoringConfig, load_scoring_config
from elliottlens.validators.flat import FLAT_MAX_B_RETRACEMENT
from elliottlens.validators.types import StructureKind

DEFAULT_TOP_K: int = 3


@dataclass(frozen=True, slots=True)
class InvalidationLevel:
    """Exact price level whose breach invalidates a wave count per Elliott rules."""

    price: float
    rule_id: RuleId
    reason: str


@dataclass(frozen=True, slots=True)
class RankedCount:
    """A single ranked Elliott Wave count with confidence score and invalidation level."""

    rank: int
    count: WaveNode
    confidence: float
    score_breakdown: ScoreBreakdown
    invalidation: InvalidationLevel


@dataclass(frozen=True, slots=True)
class RankingOutcome:
    """Deterministic top-k ranking of valid counts (or uncertain fallback)."""

    status: CountStatus
    ranked_counts: tuple[RankedCount, ...]
    total_valid_counts: int
    fallback_label: str | None
    tentative: bool


def compute_invalidation_level(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
) -> InvalidationLevel:
    """Compute the canonical structural invalidation price for a parsed ``WaveNode``.

    Uses exact wick prices (``R-MEAS-1``) and cites the governing ``RuleId``.
    """
    origin = pivots_by_bar[node.start_pivot_index].price

    if node.structure is StructureKind.IMPULSE:
        return InvalidationLevel(
            price=origin,
            rule_id=RuleId.R_IMP_1,
            reason=f"Break beyond Wave 1 origin ({origin}) invalidates impulse count",
        )

    if node.structure in (StructureKind.LEADING_DIAGONAL, StructureKind.ENDING_DIAGONAL):
        return InvalidationLevel(
            price=origin,
            rule_id=RuleId.R_DIA_6,
            reason=f"Break beyond Wave 1 origin ({origin}) invalidates diagonal count",
        )

    if node.structure is StructureKind.ZIGZAG:
        return InvalidationLevel(
            price=origin,
            rule_id=RuleId.R_ZZ_2,
            reason=f"Wave B breaking beyond Wave A origin ({origin}) invalidates zigzag",
        )

    if node.structure is StructureKind.FLAT and node.children:
        wa_end = pivots_by_bar[node.children[0].end_pivot_index].price
        limit = origin + (FLAT_MAX_B_RETRACEMENT - 1.0) * (origin - wa_end)
        return InvalidationLevel(
            price=limit,
            rule_id=RuleId.R_FLT_3,
            reason=(
                f"Break beyond {FLAT_MAX_B_RETRACEMENT * 100:.0f}% Wave A retracement "
                f"({limit}) invalidates flat"
            ),
        )

    if node.structure is StructureKind.TRIANGLE:
        return InvalidationLevel(
            price=origin,
            rule_id=RuleId.R_TRI_1,
            reason=f"Break beyond Wave A origin ({origin}) invalidates contracting triangle",
        )

    return InvalidationLevel(
        price=origin,
        rule_id=RuleId.R_WXY_1,
        reason=f"Break beyond pattern origin ({origin}) invalidates combination",
    )


def _ranking_sort_key(
    item: tuple[WaveNode, ScoreBreakdown],
) -> tuple[object, ...]:
    node, breakdown = item
    return (
        -round(breakdown.total, 12),
        -round(breakdown.fibonacci, 12),
        -round(breakdown.alternation, 12),
        -round(breakdown.time_ratio, 12),
        _node_sort_key(node),
    )


def rank_counts(
    outcome: ParseOutcome,
    pivots: Sequence[Pivot],
    *,
    top_k: int = DEFAULT_TOP_K,
    config: ScoringConfig | None = None,
) -> RankingOutcome:
    """Score and deterministically rank valid counts, returning up to ``top_k`` (default 3).

    Args:
        outcome: ``ParseOutcome`` produced by ``analyze_pivots``.
        pivots: Source pivot sequence used for length and invalidation calculations.
        top_k: Maximum number of top counts to return (must be >= 1; default 3).
        config: Optional ``ScoringConfig`` (defaults to ``config/scoring.yaml``).

    Returns:
        Deterministic ``RankingOutcome`` containing up to ``top_k`` ``RankedCount`` items.
    """
    if isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1:
        raise ValueError(f"top_k must be an integer >= 1, got {top_k!r}")

    if outcome.status != "counted" or not outcome.counts:
        return RankingOutcome(
            status=outcome.status,
            ranked_counts=(),
            total_valid_counts=0,
            fallback_label=outcome.fallback_label,
            tentative=outcome.tentative,
        )

    cfg = config if config is not None else load_scoring_config()
    pivots_by_bar = {p.index: p for p in pivots}

    scored = [
        (node, score_count(node, pivots_by_bar, config=cfg))
        for node in outcome.counts
    ]
    ordered = sorted(scored, key=_ranking_sort_key)

    top_items = tuple(
        RankedCount(
            rank=idx,
            count=node,
            confidence=breakdown.total,
            score_breakdown=breakdown,
            invalidation=compute_invalidation_level(node, pivots_by_bar),
        )
        for idx, (node, breakdown) in enumerate(ordered[:top_k], start=1)
    )

    return RankingOutcome(
        status=outcome.status,
        ranked_counts=top_items,
        total_valid_counts=len(outcome.counts),
        fallback_label=None,
        tentative=outcome.tentative,
    )


__all__ = [
    "DEFAULT_TOP_K",
    "InvalidationLevel",
    "RankedCount",
    "RankingOutcome",
    "compute_invalidation_level",
    "rank_counts",
]
