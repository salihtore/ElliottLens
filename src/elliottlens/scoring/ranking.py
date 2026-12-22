"""Deterministic top-k count ranking with confidence scores and invalidation levels (P5.5)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from elliottlens.data.schema import Candle
from elliottlens.parser.decision import CountStatus, ParseOutcome, coverage
from elliottlens.parser.invalidation import (
    InvalidationLevel,
    compute_invalidation_level,
    end_exceeded_after,
    invalidated_by_price,
    is_possible_diagonal_wave_1,
)
from elliottlens.parser.recursive import WaveNode, _node_sort_key
from elliottlens.pivots.types import Pivot
from elliottlens.scoring.composite import ScoreBreakdown, score_count
from elliottlens.scoring.config import ScoringConfig, load_scoring_config
from elliottlens.validators.types import StructureKind

DEFAULT_TOP_K: int = 3
PossibleRole = Literal["diagonal_wave_1", "triangle_4bx"]
DIAGONAL_WAVE_1: PossibleRole = "diagonal_wave_1"
TRIANGLE_4BX: PossibleRole = "triangle_4bx"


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
    # R-DIA-8: a finished triple structure whose end price passed after an opposite pivot is
    # no correction but possibly wave 1 of a 3-3-3-3-3 diagonal (waves 2-5 are not labeled).
    # R-TRI-2 (P36): a root triangle (range analysis) is possibly a wave 4, B or X.
    possible_role: PossibleRole | None = None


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
        -round(breakdown.diagonal_shape, 12),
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
        round(breakdown.diagonal_shape, 12),
        breakdown.flat_b_over_max_count,
        breakdown.flat_triple_leg_count,
        breakdown.flat_shallow_b_count,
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
    recent_scale_pivots: Mapping[int, Sequence[Pivot]] | None = None,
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
            (G-DIA-2, R-ZZ-3); a bar present in ``pivots`` keeps the ``pivots`` entry.
        recent_scale_pivots: Recent mode only: the pivots of every count scale. With
            ``candles`` they decide R-DIA-8 for each ranked root (``possible_role``), which
            then is not ``end_provisional`` (R-DEC-5 exception). ``None``: R-DIA-8 is off.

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

    def _role(node: WaveNode) -> PossibleRole | None:
        # R-TRI-2: a root triangle exists only in a range analysis; its position is open.
        if node.structure is StructureKind.TRIANGLE:
            return TRIANGLE_4BX
        # R-DIA-8: judged on the pivots of the scale the root was found on.
        if candles is None or recent_scale_pivots is None or node.verification_scale is None:
            return None
        scale_pivots = recent_scale_pivots.get(node.verification_scale, ())
        if is_possible_diagonal_wave_1(node, pivots_by_bar, candles, scale_pivots):
            return DIAGONAL_WAVE_1
        return None

    roles = [_role(node) for node, _, _ in ordered[:top_k]]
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
            and roles[idx - 1] != DIAGONAL_WAVE_1
            and end_exceeded_after(node, pivots_by_bar, candles),
            possible_role=roles[idx - 1],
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


def merge_rankings(
    rankings: Sequence[RankingOutcome],
    *,
    top_k: int,
    last_pivot_bars: frozenset[int] = frozenset(),
) -> RankingOutcome:
    """One list from the complete rankings of the same candles on several base scales (R-PIV-5).

    The same structure on the same pivots is one count: its best ranked reading is kept (the
    earlier ranking on full equality). The order is ``rank_counts``' own (R-DEC-5, R-DEC-6);
    ``last_pivot_bars`` are those of every ranking together.
    """
    found: dict[tuple[StructureKind, tuple[int, ...]], RankedCount] = {}
    for rc in sorted(
        (rc for ranking in rankings for rc in ranking.ranked_counts),
        key=lambda rc: _ranking_sort_key(_scored(rc), last_pivot_bars),
    ):
        found.setdefault((rc.count.structure, rc.count.pivot_indices), rc)
    if not found:
        return rankings[0]
    ordered = list(found.values())
    tie_groups = _tie_groups([_scored(rc) for rc in ordered])
    return RankingOutcome(
        status="counted",
        ranked_counts=tuple(
            replace(rc, rank=rank, tie_group=tie_groups[rank - 1])
            for rank, rc in enumerate(ordered[:top_k], start=1)
        ),
        total_valid_counts=len(ordered),
        fallback_label=None,
        tentative=any(ranking.tentative for ranking in rankings),
    )


def _scored(rc: RankedCount) -> tuple[WaveNode, ScoreBreakdown, bool]:
    return rc.count, rc.score_breakdown, rc.invalidated_by_price


__all__ = [
    "DEFAULT_TOP_K",
    "DIAGONAL_WAVE_1",
    "InvalidationLevel",
    "PossibleRole",
    "RankedCount",
    "RankingOutcome",
    "compute_invalidation_level",
    "merge_rankings",
    "rank_counts",
]
