"""Service layer wiring OHLCV validation, pivot extraction, parsing, and scoring."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal

from elliottlens.api.models import (
    AnalysisDiagnostics,
    AnalyzeRequest,
    AnalyzeResponse,
    CandleIn,
    InProgressWaveOut,
    InvalidationOut,
    NearMissLegOut,
    NearMissOut,
    NearMissViolationOut,
    PivotOut,
    RankedCountOut,
    RuleRejectionDiagnostic,
    ScoreBreakdownOut,
)
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.data.validation import validate_ohlcv
from elliottlens.parser.decision import FALLBACK_LABEL, ParseOutcome, analyze_pivots
from elliottlens.parser.hierarchy import deepen_count
from elliottlens.parser.near_miss import NearMiss, TruncatedReason, search_near_misses
from elliottlens.parser.recursive import (
    RuleRejectionStat,
    WaveNode,
    same_bar_high_low_bars,
    without_outside_bars,
)
from elliottlens.parser.schema import wave_node_to_dict
from elliottlens.pivots.multiscale import (
    PivotHierarchy,
    extract_multiscale_pivots,
    fine_verification_scales,
)
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.pivots.types import Pivot
from elliottlens.quality.report import verification_summary
from elliottlens.rules import RuleId
from elliottlens.scoring.ranking import RankingOutcome, rank_counts

RECENT_SCALE_MULTIPLIERS: tuple[int, ...] = (1, 2, 4)


@dataclass(frozen=True, slots=True)
class AnalysisLevels:
    """Pivot levels of one analysis: count scales N, 2N, 4N and R-FRC-4 fine scales.

    Attributes:
        base_scale: Base window size N.
        count_scales: N, 2N, 4N (``RECENT_SCALE_MULTIPLIERS``).
        hierarchy: Count-scale pivots (R-PIV-4 filter on 2N, 4N when enabled).
        fine_scales: Verification-only scales below N (R-FRC-4), ascending.
        fine_levels: Pivots of each fine scale (unfiltered, like the base N).
    """

    base_scale: int
    count_scales: tuple[int, ...]
    hierarchy: PivotHierarchy
    fine_scales: tuple[int, ...]
    fine_levels: Mapping[int, tuple[Pivot, ...]]

    @property
    def pivots_by_scale(self) -> dict[int, tuple[Pivot, ...]]:
        """Count and fine scales together, as the parser and near-miss search see them."""
        levels = {scale: self.hierarchy.at_scale(scale) for scale in self.count_scales}
        levels.update(self.fine_levels)
        return levels


def analysis_levels(
    series: OHLCVSeries,
    base_scale: int,
    *,
    significance_filter: bool = True,
    fine_verification: bool = True,
) -> AnalysisLevels:
    """Extract the pivot levels ``run_analysis`` uses for base scale ``base_scale``.

    R-PIV-4: higher degrees (2N, 4N) drop swings smaller than 2 x ATR(14); base N is raw.
    R-FRC-4: verification-only scales below N (N/2, N/4, min 2) are extracted on their own
    (unfiltered, like the base N) so the count levels above stay untouched.
    """
    scales = tuple(base_scale * multiplier for multiplier in RECENT_SCALE_MULTIPLIERS)
    hierarchy = extract_multiscale_pivots(
        series, scales, significance_filter=significance_filter
    )
    fine_scales = fine_verification_scales(base_scale) if fine_verification else ()
    fine_levels: dict[int, tuple[Pivot, ...]] = {}
    if fine_scales:
        fine_hierarchy = extract_multiscale_pivots(series, (*fine_scales, base_scale))
        fine_levels = {scale: fine_hierarchy.at_scale(scale) for scale in fine_scales}
    return AnalysisLevels(base_scale, scales, hierarchy, fine_scales, fine_levels)


def rank_levels(
    series: OHLCVSeries,
    levels: AnalysisLevels,
    *,
    mode: Literal["recent", "full"],
    max_depth: int,
    truncated_start: bool = False,
    top_k: int | None,
) -> tuple[ParseOutcome, RankingOutcome]:
    """Parse every count scale and rank the valid counts exactly as ``run_analysis``.

    R-FRC-4: legs atomic on one scale are verified with the finer scales, down to the fine
    verification scales; count levels stay N, 2N, 4N. R-DEC-6: equal coverage and score ->
    the count ending at its scale's last pivot first (recent mode). Ranking is before the
    R-DEC-7 deepening of the returned trees.

    Args:
        series: Validated candles.
        levels: ``analysis_levels`` of the base scale.
        mode: ``"recent"`` or ``"full"``.
        max_depth: Parser depth budget.
        truncated_start: R-DEC-4 tentative marking.
        top_k: Counts kept; ``None`` keeps every valid count (P17.4 comparisons).

    Returns:
        The combined parse outcome and the ranking.
    """
    scales, hierarchy = levels.count_scales, levels.hierarchy
    fine_descending = tuple(levels.fine_levels[s] for s in reversed(levels.fine_scales))
    outcomes = [
        analyze_pivots(
            hierarchy.at_scale(scale),
            mode=mode,
            max_depth=max_depth,
            truncated_start=truncated_start,
            sub_scales=(
                *(hierarchy.at_scale(finer) for finer in reversed(scales[:position])),
                *fine_descending,
            ),
        )
        for position, scale in enumerate(scales)
    ]
    outcome = _combine_outcomes(outcomes)
    last_pivot_bars = frozenset(
        level[-1].index for level in map(hierarchy.at_scale, scales) if level
    )
    ranking = rank_counts(
        outcome,
        hierarchy.highest_scale_pivots(),
        top_k=max(len(outcome.counts), 1) if top_k is None else top_k,
        candles=series.candles,
        last_pivot_bars=last_pivot_bars if mode == "recent" else frozenset(),
        sub_pivots=_all_scale_pivots(hierarchy, scales, levels.fine_levels),
    )
    return outcome, ranking


def _ensure_utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=UTC)
    return ts.astimezone(UTC)


def _deterministic_count_id(request: AnalyzeRequest) -> str:
    canonical = json.dumps(
        {
            "symbol": request.symbol,
            "timeframe": request.timeframe,
            "analysis_mode": request.analysis_mode,
            "pivot_scale": request.pivot_scale,
            "max_depth": request.max_depth,
            "top_k": request.top_k,
            "truncated_start": request.truncated_start,
            "check_gaps": request.check_gaps,
            "candles": [
                [
                    _ensure_utc(c.timestamp).isoformat(),
                    c.open,
                    c.high,
                    c.low,
                    c.close,
                    c.volume,
                ]
                for c in request.candles
            ],
        },
        separators=(",", ":"),
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def run_analysis(
    request: AnalyzeRequest,
    *,
    progress_callback: Callable[[int, int, str], None] | None = None,
    significance_filter: bool = True,
    fine_verification: bool = True,
) -> AnalyzeResponse:
    """Validate OHLCV input, extract pivots, parse valid wave counts, and rank top-k.

    ``significance_filter`` (R-PIV-4) is on for every API call; ``False`` exists only so the
    quality report can reproduce the pre-P11.3 pipeline for comparison. Likewise
    ``fine_verification`` (R-FRC-4 fine scales N/2, N/4) is on for every API call; ``False``
    reproduces the pre-P13.1 pipeline for comparison reports.
    """
    candles = tuple(
        Candle(
            timestamp=_ensure_utc(c.timestamp),
            open=c.open,
            high=c.high,
            low=c.low,
            close=c.close,
            volume=c.volume,
        )
        for c in request.candles
    )
    series = validate_ohlcv(
        OHLCVSeries(candles=candles, symbol=request.symbol, timeframe=request.timeframe),
        check_gaps=request.check_gaps,
    )

    # R-PIV-5: automatic base scale only when the user gave no N.
    pivot_scale_auto = request.pivot_scale is None
    base_scale = (
        select_pivot_scale(series) if request.pivot_scale is None else request.pivot_scale
    )
    # R-PIV-4 (2N, 4N filtered) and R-FRC-4 fine scales: see ``analysis_levels``.
    levels = analysis_levels(
        series,
        base_scale,
        significance_filter=significance_filter,
        fine_verification=fine_verification,
    )
    scales, hierarchy = levels.count_scales, levels.hierarchy
    fine_scales, fine_levels = levels.fine_scales, dict(levels.fine_levels)
    # R-PIV-6: a count scale's outside bars are no count boundaries and never enter the map
    # (one bar would otherwise resolve to only one of its two pivots).
    pivots_by_index = {
        pivot.index: pivot
        for scale in scales
        for pivot in without_outside_bars(hierarchy.at_scale(scale))
    }
    if progress_callback is not None:
        progress_callback(len(series), len(series), "mumları_tarama")
        progress_callback(len(series), len(series), "dalga_sayımı")

    pivots = hierarchy.highest_scale_pivots()
    outcome, ranking = rank_levels(
        series,
        levels,
        mode=request.analysis_mode,
        max_depth=request.max_depth,
        truncated_start=request.truncated_start,
        top_k=request.top_k,
    )
    # R-DEC-7 (P11.2): every leg of a returned count gets its verified lower-degree count.
    pivots_by_scale = {scale: hierarchy.at_scale(scale) for scale in scales}
    pivots_by_scale.update(fine_levels)
    ranking = replace(
        ranking,
        ranked_counts=tuple(
            replace(
                item,
                count=deepen_count(item.count, pivots_by_scale, max_depth=request.max_depth),
            )
            for item in ranking.ranked_counts
        ),
    )
    # R-DEC-6 (coverage, then score) and R-DEC-5 ordering come from rank_counts.
    # P13.2 (R-DEC-2): no valid count -> explain the best rejected candidates (all violations).
    near_misses: tuple[NearMiss, ...] = ()
    near_misses_truncated = False
    near_misses_truncated_reason: TruncatedReason | None = None
    if not ranking.ranked_counts:
        search = search_near_misses(
            pivots_by_scale,
            max_depth=request.max_depth,
            count_scales=scales,
            start_bars=(
                None
                if request.analysis_mode == "recent"
                else tuple(levels[0].index for levels in map(hierarchy.at_scale, scales) if levels)
            ),
        )
        near_misses, near_misses_truncated = search.candidates, search.truncated
        near_misses_truncated_reason = search.truncated_reason
    verification_pivots = _verification_pivots(
        (
            *(item.count for item in ranking.ranked_counts),
            *outcome.partial_counts,
        ),
        base_bars=frozenset(pivots_by_index),
        fine_levels=fine_levels,
    )

    summaries = {
        rc.rank: verification_summary(rc.count, pivots_by_scale) for rc in ranking.ranked_counts
    }
    return AnalyzeResponse(
        count_id=_deterministic_count_id(request),
        symbol=request.symbol,
        timeframe=request.timeframe,
        analysis_mode=request.analysis_mode,
        pivot_scale=base_scale,
        pivot_scale_auto=pivot_scale_auto,
        status=ranking.status,
        fallback_label=ranking.fallback_label,
        tentative=ranking.tentative,
        total_valid_counts=ranking.total_valid_counts,
        pivots=[
            PivotOut(
                index=p.index,
                timestamp=p.timestamp,
                price=p.price,
                kind=p.kind,
                scale=p.scale,
                tie_group=p.tie_group,
            )
            for p in pivots
        ],
        verification_pivots=[_pivot_out(p) for p in verification_pivots],
        # P14.3: legs never attempted (depth budget) leave the verified_ratio denominator.
        ranked_counts=[
            RankedCountOut(
                rank=rc.rank,
                confidence=rc.confidence,
                score_breakdown=ScoreBreakdownOut(
                    total=rc.score_breakdown.total,
                    fibonacci=rc.score_breakdown.fibonacci,
                    alternation=rc.score_breakdown.alternation,
                    time_ratio=rc.score_breakdown.time_ratio,
                    diagonal_overlap=rc.score_breakdown.diagonal_overlap,
                ),
                invalidation=InvalidationOut(
                    price=rc.invalidation.price,
                    rule_id=rc.invalidation.rule_id.value,
                    reason=rc.invalidation.reason,
                ),
                tree=wave_node_to_dict(rc.count),
                invalidated_by_price=rc.invalidated_by_price,
                tie_group=rc.tie_group,
                end_provisional=rc.end_provisional,
                verified_ratio=summaries[rc.rank].ratio,
                out_of_budget=summaries[rc.rank].out_of_budget_legs,
                in_progress=_in_progress_wave(
                    rc.count,
                    candles[-1].close,
                    len(candles) - 1,
                    {**pivots_by_index, **{p.index: p for p in verification_pivots}},
                ),
            )
            for rc in ranking.ranked_counts
        ],
        verified_substructures=[
            wave_node_to_dict(node) for node in outcome.partial_counts
        ],
        near_misses=[_near_miss_out(item) for item in near_misses],
        near_misses_truncated=near_misses_truncated,
        near_misses_truncated_reason=near_misses_truncated_reason,
        candles=[
            CandleIn(
                timestamp=c.timestamp,
                open=c.open,
                high=c.high,
                low=c.low,
                close=c.close,
                volume=c.volume,
            )
            for c in series
        ],
        diagnostics=AnalysisDiagnostics(
            pivot_counts_by_scale={
                scale: len(hierarchy.at_scale(scale)) for scale in scales
            },
            attempted_groupings=outcome.attempted_groupings,
            rejected_by_rule=[
                RuleRejectionDiagnostic(
                    rule_id=item.rule_id.value,
                    count=item.count,
                    message=item.message,
                )
                for item in outcome.rejected_by_rule
            ],
            verification_scales=list(fine_scales),
        ),
    )


def _near_miss_out(item: NearMiss) -> NearMissOut:
    return NearMissOut(
        structure=item.structure.value,
        scale=item.scale,
        start_bar=item.start_bar,
        end_bar=item.end_bar,
        pivot_indices=list(item.pivot_indices),
        violation_count=item.violation_count,
        violations=[
            NearMissViolationOut(rule_id=v.rule_id.value, message=v.message, leg=v.leg)
            for v in item.violations
        ],
        legs=[
            NearMissLegOut(
                label=leg.label,
                start_bar=leg.start_bar,
                end_bar=leg.end_bar,
                verified=leg.verified,
                structure=leg.structure.value,
            )
            for leg in item.legs
        ],
        variant_count=item.variant_count,
    )


def _pivot_out(pivot: Pivot) -> PivotOut:
    return PivotOut(
        index=pivot.index,
        timestamp=pivot.timestamp,
        price=pivot.price,
        kind=pivot.kind,
        scale=pivot.scale,
        tie_group=pivot.tie_group,
    )


def _walk_nodes(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk_nodes(child)


def _verification_pivots(
    trees: Iterable[WaveNode],
    *,
    base_bars: frozenset[int],
    fine_levels: Mapping[int, Sequence[Pivot]],
) -> tuple[Pivot, ...]:
    """Fine-scale pivots (R-FRC-4) drawn by ``trees`` that are not count-level pivots.

    Each bar is taken from the coarsest fine scale that holds it; bars that carry both a
    high and a low pivot on a scale are never referenced by a tree (intra-bar order unknown).
    """
    used = {bar for tree in trees for node in _walk_nodes(tree) for bar in node.pivot_indices}
    wanted = used - base_bars
    found: dict[int, Pivot] = {}
    for scale in sorted(fine_levels, reverse=True):
        outside = same_bar_high_low_bars(fine_levels[scale])
        for pivot in fine_levels[scale]:
            if pivot.index in wanted and pivot.index not in outside:
                found.setdefault(pivot.index, pivot)
    return tuple(found[bar] for bar in sorted(found))


def _in_progress_wave(
    count: WaveNode,
    current_price: float,
    last_bar: int,
    pivots_by_index: Mapping[int, Pivot],
) -> InProgressWaveOut | None:
    """R-DEC-5 tail from the count's end to the last candle, without a synthetic pivot.

    ``None`` when the count ends at the last candle. The tail is never labeled or verified;
    its direction is its net price move (count-end pivot price -> last close); an unchanged
    price reads as the swing after the end, i.e. against the count's last move.
    """
    start_bar = count.end_pivot_index
    pivot = pivots_by_index.get(start_bar)
    if start_bar >= last_bar or pivot is None:
        return None
    return InProgressWaveOut(
        start_bar=start_bar,
        end_bar=last_bar,
        direction=(
            "up"
            if current_price > pivot.price
            else "down"
            if current_price < pivot.price
            else ("down" if pivot.kind == "H" else "up")
        ),
        start_price=pivot.price,
        current_price=current_price,
    )


def _all_scale_pivots(
    hierarchy: PivotHierarchy,
    scales: Sequence[int],
    fine_levels: Mapping[int, Sequence[Pivot]],
) -> tuple[Pivot, ...]:
    """Pivots of every count and fine scale, finest first (scoring price lookup only)."""
    levels = [*(fine_levels[s] for s in sorted(fine_levels)), *map(hierarchy.at_scale, scales)]
    return tuple(p for level in levels for p in level)


def _combine_outcomes(outcomes: list[ParseOutcome]) -> ParseOutcome:
    """Merge valid counts and rejection diagnostics gathered at every pivot scale."""
    counts_by_json: dict[str, WaveNode] = {}
    partial_counts_by_json: dict[str, WaveNode] = {}
    attempted_groupings = 0
    rejection_counts: Counter[RuleId] = Counter()
    rejection_messages: dict[RuleId, str] = {}
    for outcome in outcomes:
        attempted_groupings += outcome.attempted_groupings
        for count in outcome.counts:
            key = json.dumps(wave_node_to_dict(count), sort_keys=True)
            counts_by_json.setdefault(key, count)
        for count in outcome.partial_counts:
            key = json.dumps(wave_node_to_dict(count), sort_keys=True)
            partial_counts_by_json.setdefault(key, count)
        for rejection in outcome.rejected_by_rule:
            rejection_counts[rejection.rule_id] += rejection.count
            rejection_messages.setdefault(rejection.rule_id, rejection.message)

    rejected_by_rule = tuple(
        RuleRejectionStat(
            rule_id=rule_id,
            count=rejection_counts[rule_id],
            message=rejection_messages[rule_id],
        )
        for rule_id in sorted(rejection_counts, key=lambda item: item.value)
    ) if rejection_counts else ()
    counts = tuple(counts_by_json.values())
    return ParseOutcome(
        status="counted" if counts else "corrective_or_uncertain",
        counts=counts,
        fallback_label=None if counts else FALLBACK_LABEL,
        tentative=any(outcome.tentative for outcome in outcomes),
        attempted_groupings=attempted_groupings,
        rejected_by_rule=rejected_by_rule,
        partial_counts=(
            tuple(partial_counts_by_json.values()) if not counts else ()
        ),
    )


__all__ = [
    "RECENT_SCALE_MULTIPLIERS",
    "AnalysisLevels",
    "analysis_levels",
    "rank_levels",
    "run_analysis",
]
