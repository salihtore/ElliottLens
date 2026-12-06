"""Deterministic top-k count ranking with confidence scores and invalidation levels (P5.5)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from elliottlens.data.schema import Candle
from elliottlens.parser.decision import CountStatus, ParseOutcome, coverage
from elliottlens.parser.invalidation import (
    InvalidationLevel,
    compute_invalidation_level,
    end_exceeded_after,
    invalidated_by_price,
)
from elliottlens.parser.recursive import WaveNode, _node_sort_key
from elliottlens.pivots.types import Pivot
from elliottlens.scoring.composite import ScoreBreakdown, score_count
from elliottlens.scoring.config import ScoringConfig, load_scoring_config

DEFAULT_TOP_K: int = 3


@dataclass(frozen=True, slots=True)
class RankedCount:
    """A single ranked Elliott Wave count with confidence score and invalidation level."""

    rank: int
    count: WaveNode
    confidence: float
    score_breakdown: ScoreBreakdown
    invalidation: InvalidationLevel
    invalidated_by_price: bool = False
    # P15.6: counts with the same pivots and every score component equal share this id (the
    # rank of the group's first member); ``None`` without an equal partner. Never merged.
    tie_group: int | None = None
    # R-DEC-5 geçici bitiş: later price passed the end pivot in the count's direction; the
    # last wave is open. Valid, not an invalidation, not in the ranking (R-DEC-6).
    end_provisional: bool = False


@dataclass(frozen=True, slots=True)
class RankingOutcome:
    """Deterministic top-k ranking of valid counts (or uncertain fallback)."""

    status: CountStatus
    ranked_counts: tuple[RankedCount, ...]
    total_valid_counts: int
    fallback_label: str | None
    tentative: bool


def _ranking_sort_key(
    item: tuple[WaveNode, ScoreBreakdown, bool],
    last_pivot_bars: frozenset[int] = frozenset(),
) -> tuple[object, ...]:
    node, breakdown, invalidated = item
    return (
        invalidated,  # R-DEC-5: counts already invalidated by later price go last.
        -coverage(node),  # R-DEC-6: widest valid structure first, then score.
        -round(breakdown.total, 12),
        # R-DEC-6: equal coverage and score -> the count ending at the last pivot first.
        node.end_pivot_index not in last_pivot_bars,
        -round(breakdown.fibonacci, 12),
        -round(breakdown.alternation, 12),
        -round(breakdown.time_ratio, 12),
        -round(breakdown.diagonal_overlap, 12),
        _node_sort_key(node),
    )


def _tie_key(item: tuple[WaveNode, ScoreBreakdown, bool]) -> tuple[object, ...]:
    node, breakdown, invalidated = item
    return (
        node.pivot_indices,
        round(breakdown.total, 12),
        round(breakdown.fibonacci, 12),
        round(breakdown.alternation, 12),
        round(breakdown.time_ratio, 12),
        breakdown.truncated_c_count,
        round(breakdown.diagonal_overlap, 12),
        invalidated,
    )


def _tie_groups(ordered: Sequence[tuple[WaveNode, ScoreBreakdown, bool]]) -> list[int | None]:
    """P15.6: per ranked item, the rank of the first item with equal pivots and scores."""
    first_rank: dict[tuple[object, ...], int] = {}
    sizes: dict[tuple[object, ...], int] = {}
    keys = [_tie_key(item) for item in ordered]
    for rank, key in enumerate(keys, start=1):
        first_rank.setdefault(key, rank)
        sizes[key] = sizes.get(key, 0) + 1
    return [first_rank[key] if sizes[key] > 1 else None for key in keys]


def rank_counts(
    outcome: ParseOutcome,
    pivots: Sequence[Pivot],
    *,
    top_k: int = DEFAULT_TOP_K,
    config: ScoringConfig | None = None,
    candles: Sequence[Candle] | None = None,
    last_pivot_bars: frozenset[int] = frozenset(),
    sub_pivots: Sequence[Pivot] = (),
) -> RankingOutcome:
    """Score and deterministically rank valid counts, returning up to ``top_k`` (default 3).

    Args:
        outcome: ``ParseOutcome`` produced by ``analyze_pivots``.
        pivots: Source pivot sequence used for length and invalidation calculations.
        top_k: Maximum number of top counts to return (must be >= 1; default 3).
        config: Optional ``ScoringConfig`` (defaults to ``config/scoring.yaml``).
        candles: Optional price bars (``candles[i]`` is bar ``i``); when given, counts whose
            invalidation level was exceeded after their end are flagged and ranked last
            (R-DEC-5).
        last_pivot_bars: Bars of the last pivot of each count scale (recent mode). With equal
            coverage and score a count ending there ranks before one ending at the previous
            pivot (R-DEC-6). Empty: no such tie-break.
        sub_pivots: Pivots of the other (finer) scales the counts' nested nodes were parsed
            on (R-FRC-4 descent). Only used to look up those nodes' prices for scoring
            (G-DIA-1, R-ZZ-3); a bar present in ``pivots`` keeps the ``pivots`` entry.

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
    pivots_by_bar = {p.index: p for p in sub_pivots}
    pivots_by_bar.update({p.index: p for p in pivots})

    scored = [
        (
            node,
            score_count(node, pivots_by_bar, config=cfg),
            candles is not None and invalidated_by_price(node, pivots_by_bar, candles),
        )
        for node in outcome.counts
    ]
    ordered = sorted(scored, key=lambda item: _ranking_sort_key(item, last_pivot_bars))
    tie_groups = _tie_groups(ordered)

    top_items = tuple(
        RankedCount(
            rank=idx,
            count=node,
            confidence=breakdown.total,
            score_breakdown=breakdown,
            invalidation=compute_invalidation_level(node, pivots_by_bar),
            invalidated_by_price=invalidated,
            tie_group=tie_groups[idx - 1],
            end_provisional=candles is not None
            and end_exceeded_after(node, pivots_by_bar, candles),
        )
        for idx, (node, breakdown, invalidated) in enumerate(ordered[:top_k], start=1)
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
