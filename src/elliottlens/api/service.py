"""Service layer wiring OHLCV validation, pivot extraction, parsing, and scoring."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta, timezone
from typing import Literal

from elliottlens.api.models import (
    AnalysisDiagnostics,
    AnalyzeRequest,
    AnalyzeResponse,
    CandleIn,
    FallbackCountOut,
    InProgressWaveOut,
    InvalidationOut,
    LowerWarningOut,
    NearMissLegOut,
    NearMissOut,
    NearMissViolationOut,
    OvershootExtremeOut,
    PivotOut,
    RangeEndOut,
    RangeEndsOut,
    RankedCountOut,
    RuleRejectionDiagnostic,
    ScoreBreakdownOut,
    SelectionOut,
    TentativeExtremeOut,
    UnverifiedCountOut,
    UnverifiedLegOut,
    WaveEndViolationOut,
)
from elliottlens.api.selection import (
    RangeEnds,
    SelectedRange,
    end_price,
    find_range_ends,
    selected_bars,
    split_range,
)
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.data.validation import validate_ohlcv
from elliottlens.parser.count_span import CountSpan
from elliottlens.parser.decision import FALLBACK_LABEL, ParseOutcome, analyze_pivots
from elliottlens.parser.hierarchy import deepen_count
from elliottlens.parser.lower_tf import (
    LOWER_INTERVAL_INVALID,
    LowerTimeframe,
    LowerTimeframeError,
    LowerTimeframeInput,
    LowerTimeframeVerifier,
    align_lower_timeframe,
    check_intervals,
    interval_duration,
    outside_bars_of,
)
from elliottlens.parser.near_miss import NearMiss, TruncatedReason, search_near_misses
from elliottlens.parser.recursive import (
    LegSource,
    RuleRejectionStat,
    WaveNode,
    same_bar_high_low_bars,
    without_outside_bars,
)
from elliottlens.parser.schema import wave_node_to_dict
from elliottlens.parser.unverified import (
    ParsedScale,
    UnverifiedCount,
    UnverifiedSearch,
    explain_legs,
    search_unverified,
)
from elliottlens.parser.variant_search import select_tied_end
from elliottlens.parser.wave_end_report import tree_pivots, wave_end_warnings
from elliottlens.pivots.multiscale import (
    PivotHierarchy,
    PivotMargin,
    extract_multiscale_pivots,
    fine_verification_scales,
)
from elliottlens.pivots.scale_selection import (
    RANGE_EXTRA_N,
    select_pivot_scale,
    select_range_scale,
)
from elliottlens.pivots.types import Pivot, PivotKind
from elliottlens.quality.report import verification_summary
from elliottlens.rules import RuleId
from elliottlens.scoring.harmony import HarmonyChart
from elliottlens.scoring.ranking import (
    RankedCount,
    RankingOutcome,
    merge_rankings,
    rank_counts,
)
from elliottlens.validators.types import MOTIVE_STRUCTURES, StructureKind
from elliottlens.validators.wave_ends import WaveEndWarning, Wicks

# Messages about a candle give the user's clock time besides UTC.
LOCAL_TIME = timezone(timedelta(hours=3))
RECENT_SCALE_MULTIPLIERS: tuple[int, ...] = (1, 2, 4)
# R-DEC-2a (human decisions P38, P52): the unverified list shows at most this many candidates, and
# at most this many with the same first pivot, last pivot and structure.
UNVERIFIED_LIST_SIZE: int = 10
UNVERIFIED_PER_ENDPOINTS: int = 3
# R-PIV-5 (human decision P53): at most this many counts that stop before the end of the range.
EARLY_LIST_SIZE: int = 10
NO_COUNT_FROM_START: str = "bu başlangıçtan sayım bulunamadı"
NO_RANGE_ENDS: str = "seçimde başlangıç ve bitiş olacak iki gerçek dönüş bulunamadı"


@dataclass(frozen=True, slots=True)
class AnalysisLevels:
    """Pivot levels of one analysis: count scales N, 2N, 4N and R-FRC-4 fine scales.

    Attributes:
        base_scale: Base window size N.
        count_scales: N, 2N, 4N (``RECENT_SCALE_MULTIPLIERS``).
        hierarchy: Count-scale pivots (R-PIV-4 filter on 2N, 4N when enabled).
        fine_scales: Verification-only scales below N (R-FRC-4), ascending.
        fine_levels: Pivots of each fine scale (unfiltered, like the base N).
        lower: R-FRC-5 lower timeframe candles aligned to the analyzed ones; ``None``
            without lower candles (behaviour unchanged).
        range_analysis: P36 range analysis: a root triangle is valid (R-TRI-2).
        wicks: R-UC-5: the wicks of the analyzed candles; ``None``: the rule is not applied.
        span: P53: the ends the counts of a range analysis are fixed to (R-PIV-5).
    """

    base_scale: int
    count_scales: tuple[int, ...]
    hierarchy: PivotHierarchy
    fine_scales: tuple[int, ...]
    fine_levels: Mapping[int, tuple[Pivot, ...]]
    lower: LowerTimeframe | None = None
    range_analysis: bool = False
    wicks: Wicks | None = None
    span: CountSpan | None = None

    def lower_verifier(
        self, max_depth: int, *, wave_ends: bool = True
    ) -> LowerTimeframeVerifier | None:
        """R-FRC-5 verifier for these levels (R-PIV-6 scope: outside bars of every scale).

        ``wave_ends=False`` (R-DEC-8): R-UC-5 breaches are noted, not refused (in a range
        analysis only those of the fives that are seen, ``Wicks.for_fallback``).
        """
        if self.lower is None:
            return None
        return LowerTimeframeVerifier(
            self.lower,
            outside_bars=outside_bars_of(self.pivots_by_scale.values()),
            max_depth=max_depth,
            wave_ends=wave_ends and self.wicks is not None,
            note_wave_ends=not wave_ends,
            every_leg=self.wicks is not None and self.wicks.every_leg,
        )

    @property
    def pivots_by_scale(self) -> dict[int, tuple[Pivot, ...]]:
        """Count and fine scales together, as the parser and near-miss search see them."""
        levels = {scale: self.hierarchy.at_scale(scale) for scale in self.count_scales}
        levels.update(self.fine_levels)
        return levels

    @property
    def last_pivot_bars(self) -> frozenset[int]:
        """Bar of the last pivot of every count scale (R-DEC-6)."""
        levels = map(self.hierarchy.at_scale, self.count_scales)
        return frozenset(level[-1].index for level in levels if level)

    @property
    def last_count_pivot_bar(self) -> int:
        """Bar of the latest pivot on any count scale (-1 without one)."""
        return max(self.last_pivot_bars, default=-1)

    def structural(self) -> AnalysisLevels:
        """These levels as the structural analysis reads them (P20.2).

        R-FRC-4 fine pivots only verify legs, and every leg ends at a count pivot, so fine
        pivots after the last count pivot are never verification material. They are dropped
        here, which keeps the structure unchanged while a new candle confirms only such
        fine pivots (a full and an incremental analysis read the same levels).
        """
        last = self.last_count_pivot_bar
        fine = {
            scale: tuple(p for p in pivots if p.index <= last)
            for scale, pivots in self.fine_levels.items()
        }
        # R-FRC-5: likewise only the lower candles of bars up to the last count pivot.
        lower = None if self.lower is None else self.lower.structural(last)
        # R-UC-5 reads the candles inside a leg, so none after the last count pivot either.
        wicks = None if self.wicks is None else self.wicks.until(last)
        return replace(self, fine_levels=fine, lower=lower, wicks=wicks)


def analysis_levels(
    series: OHLCVSeries,
    base_scale: int,
    *,
    significance_filter: bool = True,
    fine_verification: bool = True,
    lower: LowerTimeframeInput | None = None,
    margin: PivotMargin | None = None,
    wave_ends: bool = True,
    span: CountSpan | None = None,
) -> AnalysisLevels:
    """Extract the pivot levels ``run_analysis`` uses for base scale ``base_scale``.

    R-PIV-4: higher degrees (2N, 4N) drop swings smaller than 2 x ATR(14); base N is raw.
    R-FRC-4: verification-only scales below N (N/2, N/4, min 2) are extracted on their own
    (unfiltered, like the base N) so the count levels above stay untouched.
    R-FRC-5: ``lower`` (validated lower candles and their interval) is aligned to ``series``
    and pivoted with the R-FRC-4 numbers of ``base_scale`` (``align_lower_timeframe``).
    P36: ``margin`` (possibly empty) makes this a range analysis of ``series``; its candles
    only confirm pivots at the edges (R-PIV-1). P53: ``span`` fixes the ends of its counts.
    R-UC-5 (P47) is always applied by the product; ``wave_ends=False`` exists only for the
    label audits and reports that were frozen before the rule.

    Raises:
        LowerTimeframeError: unusable lower candles (coded).
    """
    range_analysis = margin is not None
    lower_tf = (
        None
        if lower is None
        else align_lower_timeframe(
            series,
            lower.series,
            lower.interval,
            base_scale=base_scale,
            range_analysis=range_analysis,
        )
    )
    scales = tuple(base_scale * multiplier for multiplier in RECENT_SCALE_MULTIPLIERS)
    hierarchy = extract_multiscale_pivots(
        series, scales, significance_filter=significance_filter, margin=margin
    )
    fine_scales = fine_verification_scales(base_scale) if fine_verification else ()
    fine_levels: dict[int, tuple[Pivot, ...]] = {}
    if fine_scales:
        fine_hierarchy = extract_multiscale_pivots(
            series, (*fine_scales, base_scale), margin=margin
        )
        fine_levels = {scale: fine_hierarchy.at_scale(scale) for scale in fine_scales}
    return AnalysisLevels(
        base_scale,
        scales,
        hierarchy,
        fine_scales,
        fine_levels,
        lower_tf,
        range_analysis,
        # R-UC-5: in a range analysis the three-wave and unseen legs are judged too (P54).
        Wicks.of(series.candles, every_leg=range_analysis) if wave_ends else None,
        span,
    )


def parse_levels(
    levels: AnalysisLevels,
    *,
    mode: Literal["recent", "full"],
    max_depth: int,
    truncated_start: bool = False,
    parsed: list[ParsedScale] | None = None,
    wave_ends: bool = True,
) -> ParseOutcome:
    """Parse every count scale of ``levels`` (pivots, and the wicks between them for R-UC-5).

    R-FRC-4: legs atomic on one scale are verified with the finer scales, down to the fine
    verification scales; count levels stay N, 2N, 4N. Reads ``levels.structural()``.
    P37: ``parsed`` collects each scale's parser after its parse (the outcome is the same).
    ``wave_ends=False`` is the search of the fallback count (R-DEC-8): every rule but R-UC-5, of
    which a range analysis forgives only a seen five (``Wicks.for_fallback``).
    P53: with ``levels.span`` every count starts at its start; the fallback also ends at its end.
    """

    def keep(scale: int) -> Callable[[LegSource, tuple[Pivot, ...]], None] | None:
        if parsed is None:
            return None
        return lambda parser, pivots: parsed.append(ParsedScale(scale, pivots, parser))

    levels = levels.structural()
    scales, hierarchy = levels.count_scales, levels.hierarchy
    fine_descending = tuple(levels.fine_levels[s] for s in reversed(levels.fine_scales))
    # R-FRC-5: one lower timeframe verifier (memo) shared by every count scale.
    lower_verifier = levels.lower_verifier(max_depth, wave_ends=wave_ends)
    # R-PIV-2 above the limit: the fallback search takes the equal-wick candles of the main one.
    tie_rules = None if wave_ends else (levels.lower_verifier(max_depth), levels.wicks)
    span, wicks = levels.span, levels.wicks
    if not wave_ends:
        wicks = None if wicks is None else wicks.for_fallback()
        span = None if span is None else replace(span, to_end_only=True)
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
            lower_verifier=lower_verifier,
            allow_root_triangle=levels.range_analysis,
            on_parsed=keep(scale),
            wicks=wicks,
            tie_rules=tie_rules,
            span=span,
        )
        for position, scale in enumerate(scales)
    ]
    return _combine_outcomes(outcomes)


def rank_parsed(
    series: OHLCVSeries,
    levels: AnalysisLevels,
    outcome: ParseOutcome,
    *,
    mode: Literal["recent", "full"],
    top_k: int | None,
) -> RankingOutcome:
    """Rank the parsed counts on ``series`` (R-DEC-5 price checks read the candles).

    R-DEC-6: equal coverage and score -> the count ending at its scale's last pivot first
    (recent mode). Ranking is before the R-DEC-7 deepening of the returned trees.
    """
    scales, hierarchy = levels.count_scales, levels.hierarchy
    return rank_counts(
        outcome,
        hierarchy.highest_scale_pivots(),
        top_k=max(len(outcome.counts), 1) if top_k is None else top_k,
        candles=series.candles,
        last_pivot_bars=levels.last_pivot_bars if mode == "recent" else frozenset(),
        sub_pivots=_all_scale_pivots(hierarchy, scales, levels.fine_levels),
        # R-DIA-8 is judged only for the root of a recent count.
        recent_scale_pivots=(
            {scale: hierarchy.at_scale(scale) for scale in scales} if mode == "recent" else None
        ),
    )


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

    ``parse_levels`` then ``rank_parsed``.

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
    outcome = parse_levels(
        levels, mode=mode, max_depth=max_depth, truncated_start=truncated_start
    )
    return outcome, rank_parsed(series, levels, outcome, mode=mode, top_k=top_k)


LevelsSignature = tuple[object, ...]


def levels_signature(levels: AnalysisLevels) -> LevelsSignature:
    """Everything of ``levels`` the structural analysis reads: N, every scale's pivots, wicks.

    Two prefixes with the same signature have the same parse, deepening and near-miss result
    (P20.2): a new candle that confirms no pivot on any count scale, keeps N and changes no
    fine pivot up to the last count pivot (``AnalysisLevels.structural``) leaves it unchanged.
    The R-UC-5 wicks end at the last count pivot too, so they do not change before it does.
    """
    levels = levels.structural()
    signature: LevelsSignature = (
        levels.base_scale,
        levels.count_scales,
        levels.fine_scales,
        tuple(levels.hierarchy.at_scale(scale) for scale in levels.count_scales),
        tuple(levels.fine_levels[scale] for scale in levels.fine_scales),
        None if levels.wicks is None else (levels.wicks.lows, levels.wicks.highs),
    )
    # R-FRC-5: the lower candles are verification material too (unchanged without them).
    return signature if levels.lower is None else (*signature, levels.lower.signature)


@dataclass(frozen=True, slots=True)
class StructuralAnalysis:
    """The part of an analysis that depends only on the pivot levels (P20.2).

    Parse outcome, near-miss search and the R-DEC-7 deepening of counts; reads no candle
    after the last count pivot (R-UC-5 reads the wicks before it), so it is reused while no
    new pivot is confirmed. The R-DEC-5 price checks, the
    ranking and ``in_progress`` are recomputed on the candles (``assemble_analysis``).
    """

    levels: AnalysisLevels
    mode: Literal["recent", "full"]
    max_depth: int
    truncated_start: bool
    outcome: ParseOutcome
    near_misses: tuple[NearMiss, ...]
    near_misses_truncated: bool
    near_misses_truncated_reason: TruncatedReason | None
    # P37: candidates whose only violation is R-FRC-3; ``None`` when not asked for.
    unverified: UnverifiedSearch | None = None
    # R-DEC-8 (P48): the counts dropped only for R-UC-5 (``with_fallback``); ``None`` when not
    # searched, as whenever ``outcome`` has a valid count.
    fallback: ParseOutcome | None = None
    # P53 (R-PIV-5): the counts of a range analysis that stop before the range's end; ``outcome``
    # then holds only those that reach it. ``None`` for every other analysis.
    early: ParseOutcome | None = None
    # Memo of ``deepen`` (pure in the node and the levels), keyed by ``id`` of a node of
    # ``outcome.counts`` or ``fallback.counts`` (kept alive by them; hashing a whole tree per
    # lookup is slow).
    _deepened: dict[int, WaveNode] = field(default_factory=dict)

    @property
    def signature(self) -> tuple[object, ...]:
        """``levels_signature`` plus the options the structure depends on."""
        return (levels_signature(self.levels), self.mode, self.max_depth, self.truncated_start)

    @property
    def has_count(self) -> bool:
        """True when a valid count was found, one that stops before the range's end included."""
        return bool(self.outcome.counts or (self.early is not None and self.early.counts))

    @property
    def pivots_by_scale(self) -> dict[int, tuple[Pivot, ...]]:
        """Count and fine scale pivots."""
        return self.levels.pivots_by_scale

    def deepen(self, node: WaveNode) -> WaveNode:
        """R-DEC-7 (P11.2): ``node`` with every leg's verified lower-degree count."""
        found = self._deepened.get(id(node))
        if found is None:
            found = deepen_count(
                node, self.pivots_by_scale, max_depth=self.max_depth, wicks=self.levels.wicks
            )
            self._deepened[id(node)] = found
        return found


@dataclass(frozen=True, slots=True)
class ScaleRun:
    """The analysis of the candles with one base scale N (a range analysis has two, R-PIV-5)."""

    levels: AnalysisLevels
    structure: StructuralAnalysis


def structural_analysis(
    levels: AnalysisLevels,
    *,
    mode: Literal["recent", "full"],
    max_depth: int,
    truncated_start: bool = False,
    include_unverified: bool = False,
    search_rejected: bool = True,
    search_fallback: bool = True,
) -> StructuralAnalysis:
    """Parse ``levels`` and, without a valid count, search the rejected ones.

    Those are the near misses (P13.2, R-DEC-2) and the fallback counts (R-DEC-8).
    Reads only ``levels.structural()`` (kept as ``StructuralAnalysis.levels``).
    ``include_unverified`` (P37) also searches the candidates whose only violation is R-FRC-3;
    nothing else of the result changes. ``search_rejected=False`` skips the near misses and
    ``search_fallback=False`` the fallback (the range analysis has a count on its other N).
    P53: a valid count that stops before a range's end leaves no near misses, but R-DEC-8 still
    gives the fallback.
    """
    levels = levels.structural()
    parsed: list[ParsedScale] | None = [] if include_unverified else None
    found = parse_levels(
        levels,
        mode=mode,
        max_depth=max_depth,
        truncated_start=truncated_start,
        parsed=parsed,
    )
    outcome, early = found, None
    if levels.span is not None:
        outcome, early = _split_at_end(found, levels.span)
    near_misses: tuple[NearMiss, ...] = ()
    truncated = False
    reason: TruncatedReason | None = None
    # ``rank_counts`` returns no count exactly when this holds (top_k >= 1).
    if search_rejected and (found.status != "counted" or not found.counts):
        scales, hierarchy = levels.count_scales, levels.hierarchy
        search = search_near_misses(
            levels.pivots_by_scale,
            max_depth=max_depth,
            count_scales=scales,
            allow_root_triangle=levels.range_analysis,
            start_bars=(
                None
                if mode == "recent"
                else tuple(level[0].index for level in map(hierarchy.at_scale, scales) if level)
            ),
            wicks=levels.wicks,
            span=levels.span,
        )
        near_misses, truncated, reason = search.candidates, search.truncated, search.truncated_reason
    unverified = (
        None
        if parsed is None
        else search_unverified(
            parsed,
            mode=mode,
            max_depth=max_depth,
            allow_root_triangle=levels.range_analysis,
            known=outcome.counts,
            wicks=levels.wicks,
            span=levels.span,
        )
    )
    structure = StructuralAnalysis(
        levels,
        mode,
        max_depth,
        truncated_start,
        outcome,
        near_misses,
        truncated,
        reason,
        unverified,
        early=early,
    )
    return with_fallback(structure) if search_fallback else structure


def _split_at_end(found: ParseOutcome, span: CountSpan) -> tuple[ParseOutcome, ParseOutcome]:
    """P53: ``found`` with the counts that reach the range's end, and with those that do not."""

    def holding(counts: tuple[WaveNode, ...]) -> ParseOutcome:
        return replace(
            found,
            status="counted" if counts else "corrective_or_uncertain",
            counts=counts,
            fallback_label=None if counts else FALLBACK_LABEL,
        )

    reach = tuple(node for node in found.counts if node.end_pivot_index == span.end_bar)
    stop = tuple(node for node in found.counts if node.end_pivot_index != span.end_bar)
    return holding(reach), holding(stop)


def with_fallback(structure: StructuralAnalysis) -> StructuralAnalysis:
    """R-DEC-8: ``structure`` with the counts dropped only for R-UC-5, when it has no valid one.

    The same search without R-UC-5. A count of it that broke no R-UC-5 would be valid, so with
    an empty list every one of them was dropped for that rule alone. In a range analysis only the
    counts that reach the range's end matter: a valid one that stops before it changes nothing.
    """
    if structure.outcome.counts or structure.levels.wicks is None:
        return structure
    fallback = parse_levels(
        structure.levels,
        mode=structure.mode,
        max_depth=structure.max_depth,
        truncated_start=structure.truncated_start,
        wave_ends=False,
    )
    return replace(structure, fallback=fallback)


def prepare_series(request: AnalyzeRequest) -> OHLCVSeries:
    """Validated candles of ``request`` (UTC timestamps).

    Raises:
        OHLCVValidationError: integrity problems (``validate_ohlcv``).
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
    return validate_ohlcv(
        OHLCVSeries(candles=candles, symbol=request.symbol, timeframe=request.timeframe),
        check_gaps=request.check_gaps,
    )


def prepare_lower(
    lower_candles: Sequence[CandleIn] | None,
    lower_interval: str | None,
    *,
    symbol: str | None,
    timeframe: str | None,
) -> LowerTimeframeInput | None:
    """Validated R-FRC-5 lower timeframe candles (``None`` when none are given).

    The intervals are checked first (``check_intervals`` against ``timeframe``), then the
    candles (``validate_ohlcv``).

    Raises:
        LowerTimeframeError: ``LOWER_INTERVAL_INVALID`` (no or bad interval) or
            ``LOWER_INTERVAL_NOT_DIVISOR``.
        OHLCVValidationError: integrity problems of the lower candles (``validate_ohlcv``).
    """
    if lower_candles is None:
        return None
    if lower_interval is None:
        raise LowerTimeframeError(
            LOWER_INTERVAL_INVALID, "lower candles were given without their interval"
        )
    check_intervals(timeframe, lower_interval)
    candles = tuple(
        Candle(
            timestamp=_ensure_utc(c.timestamp),
            open=c.open,
            high=c.high,
            low=c.low,
            close=c.close,
            volume=c.volume,
        )
        for c in lower_candles
    )
    series = validate_ohlcv(OHLCVSeries(candles=candles, symbol=symbol, timeframe=lower_interval))
    return LowerTimeframeInput(series, lower_interval)


def base_scale_for(request: AnalyzeRequest, series: OHLCVSeries) -> int:
    """R-PIV-5: the automatic base scale only when the user gave no N.

    For a range analysis ``series`` is the selection and N follows its length (P36).
    """
    if request.pivot_scale is not None:
        return request.pivot_scale
    if request.selection is not None:
        return select_range_scale(len(series))
    return select_pivot_scale(series)


def extra_base_scales(request: AnalyzeRequest, base_scale: int) -> tuple[int, ...]:
    """R-PIV-5 (P47): the N a range analysis uses besides its automatic ``base_scale``."""
    if request.selection is None or request.pivot_scale is not None:
        return ()
    return () if base_scale == RANGE_EXTRA_N else (RANGE_EXTRA_N,)


def _ensure_utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=UTC)
    return ts.astimezone(UTC)


def _candle_rows(candles: Sequence[CandleIn]) -> list[list[object]]:
    return [
        [_ensure_utc(c.timestamp).isoformat(), c.open, c.high, c.low, c.close, c.volume]
        for c in candles
    ]


def _deterministic_count_id(request: AnalyzeRequest) -> str:
    # R-FRC-5 (P25.3): lower candles enter the id only when given (older ids are unchanged).
    lower: dict[str, object] = (
        {}
        if request.lower_candles is None
        else {
            "lower_interval": request.lower_interval,
            "lower_candles": _candle_rows(request.lower_candles),
        }
    )
    # P36.2: likewise the selection.
    selection: dict[str, object] = (
        {}
        if request.selection is None
        else {
            "selection": [
                _ensure_utc(request.selection.start).isoformat(),
                _ensure_utc(request.selection.end).isoformat(),
            ]
        }
    )
    # P37.1: likewise the flag (the stored response differs).
    unverified: dict[str, object] = (
        {"include_unverified": True} if request.include_unverified else {}
    )
    canonical = json.dumps(
        {
            **lower,
            **selection,
            **unverified,
            "symbol": request.symbol,
            "timeframe": request.timeframe,
            "analysis_mode": request.analysis_mode,
            "pivot_scale": request.pivot_scale,
            "max_depth": request.max_depth,
            "top_k": request.top_k,
            "truncated_start": request.truncated_start,
            "check_gaps": request.check_gaps,
            "candles": _candle_rows(request.candles),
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
    lower_candles: Sequence[CandleIn] | None = None,
    lower_interval: str | None = None,
) -> AnalyzeResponse:
    """Validate OHLCV input, extract pivots, parse valid wave counts, and rank top-k.

    R-FRC-5 (P25.2): optional ``lower_candles`` of one lower timeframe ``lower_interval``
    verify legs no R-FRC-4 scale verifies. Without them the result is byte-identical to the
    analysis without R-FRC-5. Unusable lower candles raise ``LowerTimeframeError`` (coded).

    ``significance_filter`` (R-PIV-4) is on for every API call; ``False`` exists only so the
    quality report can reproduce the pre-P11.3 pipeline for comparison. Likewise
    ``fine_verification`` (R-FRC-4 fine scales N/2, N/4) is on for every API call; ``False``
    reproduces the pre-P13.1 pipeline for comparison reports.

    P20.2: ``prepare_series`` -> ``analysis_levels`` -> ``structural_analysis`` (pivots only)
    -> ``assemble_analysis`` (candles); the live sessions reuse the structural part while no
    new pivot is confirmed.

    P36.2, P53 (range analysis): with ``request.selection`` only the candles from the range's
    real start to its real end are analyzed (``find_range_ends``; bar 0 = the start) and every
    count starts at that start. N is ``select_range_scale`` of the selection (R-PIV-5) unless
    given, and a root triangle is valid (R-TRI-2). Raises ``SelectionError`` (coded).
    P47: with the automatic N the range is also analyzed with ``RANGE_EXTRA_N``; both runs
    give one list (``merge_rankings``).
    """
    series = prepare_series(request)
    bars = (
        None
        if request.selection is None
        else selected_bars(
            series, _ensure_utc(request.selection.start), _ensure_utc(request.selection.end)
        )
    )
    if lower_candles is None and lower_interval is None:
        lower_candles, lower_interval = request.lower_candles, request.lower_interval
    lower = prepare_lower(
        lower_candles, lower_interval, symbol=request.symbol, timeframe=request.timeframe
    )
    # R-PIV-5: N follows the length of the selection, not of the range between the real ends.
    base_scale = base_scale_for(
        request, series if bars is None else split_range(series, *bars).series
    )
    selected: SelectedRange | None = None
    span: CountSpan | None = None
    ends_out: RangeEndsOut | None = None
    if bars is not None:
        ends = find_range_ends(series.candles, *bars)
        if ends is None:  # no start in the selection: nothing to count from (R-PIV-5)
            (first, last), span = bars, CountSpan.nowhere()
        else:
            first, last = _settled_ends(
                series, ends, base_scale, lower, max_depth=request.max_depth
            )
            ends_out = _range_ends_out(series.candles, ends, bars, (first, last))
            span = CountSpan(0, last - first, ends.start_kind)
        selected = split_range(series, first, last)
        series = selected.series
    # R-PIV-4 (2N, 4N filtered), R-FRC-4 fine scales, R-FRC-5 lower: see ``analysis_levels``.
    levels, *extra_levels = (
        analysis_levels(
            series,
            scale,
            significance_filter=significance_filter,
            fine_verification=fine_verification,
            lower=lower,
            margin=None if selected is None else selected.margin,
            span=span,
        )
        for scale in (base_scale, *extra_base_scales(request, base_scale))
    )
    if progress_callback is not None:
        progress_callback(len(series), len(series), "mumları_tarama")
        progress_callback(len(series), len(series), "dalga_sayımı")

    def structure_of(
        levels: AnalysisLevels, *, search_rejected: bool, search_fallback: bool
    ) -> StructuralAnalysis:
        return structural_analysis(
            levels,
            mode=request.analysis_mode,
            max_depth=request.max_depth,
            truncated_start=request.truncated_start,
            include_unverified=request.include_unverified,
            search_rejected=search_rejected,
            search_fallback=search_fallback,
        )

    extra = tuple(
        ScaleRun(more, structure_of(more, search_rejected=False, search_fallback=False))
        for more in extra_levels
    )
    # Near misses and the fallback stand in for an empty list: only when no N has a count. For
    # the fallback (R-DEC-8) only a count that reaches the range's end is one.
    structure = structure_of(
        levels,
        search_rejected=not any(run.structure.has_count for run in extra),
        search_fallback=not any(run.structure.outcome.counts for run in extra),
    )
    # R-DEC-8 (P48): likewise the fallback, decided for all N together.
    if structure.fallback is not None:
        extra = tuple(ScaleRun(run.levels, with_fallback(run.structure)) for run in extra)
    response = assemble_analysis(
        request,
        series,
        levels,
        structure,
        extra=extra,
        margin=None if selected is None else selected.margin,
    )
    if structure.unverified is not None:
        runs = (ScaleRun(levels, structure), *extra)
        listed, groups = unverified_counts(series, runs)
        response = response.model_copy(
            update={
                "unverified_counts": listed,
                "total_unverified_counts": groups,
                "unverified_truncated": any(
                    run.structure.unverified is not None and run.structure.unverified.truncated
                    for run in runs
                ),
            }
        )
    if selected is None:
        return response
    counted = response.ranked_counts or response.early_counts
    nothing = NO_RANGE_ENDS if ends_out is None else NO_COUNT_FROM_START
    return response.model_copy(
        update={
            "range_ends": ends_out,
            "range_message": None if counted else nothing,
            "selection": SelectionOut(
                start=series.candles[0].timestamp,
                end=series.candles[-1].timestamp,
                margin_before=len(selected.margin.before),
                margin_after=len(selected.margin.after),
                margin_full=max(levels.count_scales),
            )
        }
    )


def _settled_ends(
    series: OHLCVSeries,
    ends: RangeEnds,
    base_scale: int,
    lower: LowerTimeframeInput | None,
    *,
    max_depth: int,
) -> tuple[int, int]:
    """The one start and the one end of the range (P53); bars of ``series``.

    Equal wicks at an end (R-PIV-2): the candle whose leg inside the range is verified, the
    first one when that does not decide (``select_tied_end``). The leg runs to the next pivot of
    the other kind on scale N of the widest range the candidates allow.
    """
    first, last = ends.starts[0], ends.ends[-1]
    if len(ends.starts) == len(ends.ends) == 1:
        return first, last
    part = split_range(series, first, last)
    levels = analysis_levels(part.series, base_scale, lower=lower, margin=part.margin)
    verifier = levels.lower_verifier(max_depth)
    level = without_outside_bars(levels.hierarchy.at_scale(base_scale))
    finer = [levels.fine_levels[scale] for scale in reversed(levels.fine_scales)]

    def settle(bars: tuple[int, ...], kind: PivotKind, *, is_start: bool) -> int:
        own = [
            Pivot(bar - first, candle.timestamp, end_price(candle, kind), kind, base_scale)
            for bar, candle in ((bar, series.candles[bar]) for bar in bars)
        ]
        inside = [
            p
            for p in level
            if p.kind != kind
            and (p.index > own[-1].index if is_start else p.index < own[0].index)
        ]
        neighbour = (inside[0] if is_start else inside[-1]) if inside else None
        taken = select_tied_end(
            own,
            neighbour,
            max_depth=max_depth,
            sub_scales=[level, *finer],
            lower_verifier=verifier,
            wicks=levels.wicks,
        )
        return taken.index + first

    return (
        settle(ends.starts, ends.start_kind, is_start=True),
        settle(ends.ends, ends.end_kind, is_start=False),
    )


def _range_ends_out(
    candles: Sequence[Candle], ends: RangeEnds, selected: tuple[int, int], used: tuple[int, int]
) -> RangeEndsOut:
    """The selected and the used ends of the range, as the response shows them (P53)."""
    start, end = (
        RangeEndOut(
            kind=kind,
            selected_timestamp=candles[old].timestamp,
            selected_price=end_price(candles[old], kind),
            timestamp=candles[new].timestamp,
            price=end_price(candles[new], kind),
            shift=new - old,
        )
        for kind, old, new in zip(
            (ends.start_kind, ends.end_kind), selected, used, strict=True
        )
    )
    return RangeEndsOut(direction="up" if ends.rising else "down", start=start, end=end)


def rank_unverified(
    series: OHLCVSeries,
    levels: AnalysisLevels,
    structure: StructuralAnalysis,
    *,
    top_k: int | None,
) -> list[tuple[RankedCount, UnverifiedCount]]:
    """P37: ``structure``'s unverified candidates in the order of the counts (``rank_parsed``).

    Their own ranking: the counts and their ranks are not touched. ``top_k`` ``None`` = all.
    """
    found = () if structure.unverified is None else structure.unverified.candidates
    if not found:
        return []
    by_key = {(item.node.structure, item.node.pivot_indices): item for item in found}
    ranking = rank_parsed(
        series,
        levels,
        ParseOutcome(
            status="counted",
            counts=tuple(item.node for item in found),
            fallback_label=None,
            tentative=False,
        ),
        mode=structure.mode,
        top_k=top_k,
    )
    return [(rc, by_key[rc.count.structure, rc.count.pivot_indices]) for rc in ranking.ranked_counts]


def best_per_endpoints(
    ranked: Sequence[tuple[RankedCount, UnverifiedCount]],
) -> list[tuple[RankedCount, UnverifiedCount]]:
    """R-DEC-2a: the first three candidates of every (first pivot, last pivot, structure).

    ``UNVERIFIED_PER_ENDPOINTS`` of each group. Order is kept: ``ranked`` is in the order of the
    counts, so the first ones of a group are its best.
    """
    seen: Counter[tuple[int, int, StructureKind]] = Counter()
    out = []
    for rc, item in ranked:
        key = _endpoints(rc)
        seen[key] += 1
        if seen[key] <= UNVERIFIED_PER_ENDPOINTS:
            out.append((rc, item))
    return out


def _endpoints(ranked: RankedCount) -> tuple[int, int, StructureKind]:
    """First pivot, last pivot and structure: the group of an unverified candidate (R-DEC-2a)."""
    bars = ranked.count.pivot_indices
    return bars[0], bars[-1], ranked.count.structure


def _merged_ranking(
    rankings: Sequence[RankingOutcome], runs: Sequence[ScaleRun], *, top_k: int
) -> RankingOutcome:
    """``merge_rankings`` of the runs' complete rankings (R-PIV-5, R-DEC-6)."""
    recent = runs[0].structure.mode == "recent"
    last_bars = frozenset().union(*(run.levels.last_pivot_bars for run in runs if recent))
    return merge_rankings(rankings, top_k=top_k, last_pivot_bars=last_bars)


def _ranked_unverified(
    series: OHLCVSeries, runs: Sequence[ScaleRun]
) -> list[tuple[RankedCount, UnverifiedCount, ScaleRun]]:
    """Every run's unverified candidates as one ranked list, each with its run.

    One run is ``rank_unverified`` itself. Of several (P47) the same pattern is listed once and
    a pattern that is a valid count of any run is not listed.
    """
    ranked = [
        [(rc, item, run) for rc, item in rank_unverified(series, run.levels, run.structure, top_k=None)]
        for run in runs
    ]
    if len(runs) == 1:
        return ranked[0]
    known = {
        (count.structure, count.pivot_indices) for run in runs for count in run.structure.outcome.counts
    }
    kept = [
        [x for x in items if (x[0].count.structure, x[0].count.pivot_indices) not in known]
        for items in ranked
    ]
    source = {id(rc.count): (item, run) for items in kept for rc, item, run in items}
    if not source:
        return []
    merged = _merged_ranking(
        [
            RankingOutcome("counted", tuple(rc for rc, _, _ in items), len(items), None, False)
            for items in kept
        ],
        runs,
        top_k=len(source),
    )
    return [(rc, *source[id(rc.count)]) for rc in merged.ranked_counts]


def unverified_counts(
    series: OHLCVSeries, runs: Sequence[ScaleRun]
) -> tuple[list[UnverifiedCountOut], int]:
    """P37.1/P38: the listed unverified candidates and the number of their groups.

    Every candidate is ranked, the first three of each (first pivot, last pivot, structure) are
    kept (``best_per_endpoints``) and the first ``UNVERIFIED_LIST_SIZE`` of those are listed with
    the reason of each unverified leg. The number is that of the groups, not of the kept ones.
    ``verified_same_endpoints``: a valid count of the analysis has the same first and last pivot
    (a warning; nothing is dropped for it).
    """
    ranked = _ranked_unverified(series, runs)
    run_of = {id(item): run for _, item, run in ranked}
    kept = best_per_endpoints([(rc, item) for rc, item, _ in ranked])
    verified_ends = {
        (count.pivot_indices[0], count.pivot_indices[-1])
        for run in runs
        for count in run.structure.outcome.counts
    }
    verifiers = {
        id(run): run.structure.levels.lower_verifier(run.structure.max_depth) for run in runs
    }
    out = []
    for rank, (rc, item) in enumerate(kept[:UNVERIFIED_LIST_SIZE], start=1):
        run = run_of[id(item)]
        reasons = {
            leg.start_bar: leg
            for leg in explain_legs(item, run.structure.pivots_by_scale, verifiers[id(run)])
        }
        legs = []
        for leg in item.candidate.legs:
            why = reasons.get(leg.start_bar)
            legs.append(
                UnverifiedLegOut(
                    label=leg.label,
                    start_bar=leg.start_bar,
                    end_bar=leg.end_bar,
                    wanted="motive" if leg.structure in MOTIVE_STRUCTURES else "corrective",
                    verified=leg.verified,
                    structure=leg.structure.value if leg.verified else None,
                    reason=None if why is None else why.reason,
                    rule_id=None if why is None else why.rule_id.value,
                    message=None if why is None else why.message,
                )
            )
        out.append(
            UnverifiedCountOut(
                rank=rank,
                structure=rc.count.structure.value,
                scale=item.scale,
                pivot_indices=list(rc.count.pivot_indices),
                score=rc.score_breakdown.total,
                invalidation=InvalidationOut(
                    price=rc.invalidation.price,
                    rule_id=rc.invalidation.rule_id.value,
                    reason=rc.invalidation.reason,
                ),
                invalidated_by_price=rc.invalidated_by_price,
                possible_role=rc.possible_role,
                unverified_leg_count=item.unverified_legs,
                legs=legs,
                verified_same_endpoints=(
                    (rc.count.pivot_indices[0], rc.count.pivot_indices[-1]) in verified_ends
                ),
            )
        )
    return out, len({_endpoints(rc) for rc, _ in kept})


def assemble_analysis(
    request: AnalyzeRequest,
    series: OHLCVSeries,
    levels: AnalysisLevels,
    structure: StructuralAnalysis,
    *,
    extra: Sequence[ScaleRun] = (),
    margin: PivotMargin | None = None,
) -> AnalyzeResponse:
    """Rank ``structure``'s counts on ``series`` and build the response (P20.2).

    Everything that reads candles is here: R-DEC-5 invalidation by price and end_provisional
    (``rank_counts``), the ranking they affect, the ``in_progress`` tail and the G-HRM-1 ratio.
    ``levels`` are the current levels of ``series``; ``structure`` must have been built from
    levels with the same ``levels_signature``.

    P47: the counts of the ``extra`` runs (R-PIV-5, range analysis) join the one list; every
    other field describes ``levels``. ``margin``: candles around a range, read only by G-HRM-1
    (the higher timeframe candles at the range's edges). P53: the counts of a range analysis that
    stop before its end are ranked on their own (``early_counts``).
    """
    candles = series.candles
    pivot_scale_auto = request.pivot_scale is None
    base_scale = levels.base_scale
    scales, hierarchy = levels.count_scales, levels.hierarchy
    fine_scales = levels.fine_scales
    # R-PIV-6: a count scale's outside bars are no count boundaries and never enter the map
    # (one bar would otherwise resolve to only one of its two pivots).
    pivots_by_index = {
        pivot.index: pivot
        for scale in scales
        for pivot in without_outside_bars(hierarchy.at_scale(scale))
    }
    pivots = hierarchy.highest_scale_pivots()
    runs = (ScaleRun(levels, structure), *extra)
    ranking, listed = _ranked_with_runs(
        series, runs, [run.structure.outcome for run in runs], top_k=request.top_k
    )
    early_outcomes = [run.structure.early for run in runs if run.structure.early is not None]
    early, early_listed = (
        _ranked_with_runs(series, runs, early_outcomes, top_k=EARLY_LIST_SIZE)
        if early_outcomes
        else (None, [])
    )
    outcome = structure.outcome
    # Verified substructures and near misses stand in for a missing count (R-DEC-2).
    partial_counts = () if ranking.ranked_counts else outcome.partial_counts
    # R-DEC-6 (coverage, then score) and R-DEC-5 ordering come from rank_counts.
    # P13.2 (R-DEC-2): no valid count -> the best rejected candidates (structural part).
    near_misses = structure.near_misses
    near_misses_truncated = structure.near_misses_truncated
    near_misses_truncated_reason = structure.near_misses_truncated_reason
    drawn: dict[int, Pivot] = {}
    for run in runs:
        own = [rc.count for rc, source in (*listed, *early_listed) if source is run]
        found = _verification_pivots(
            (*own, *(partial_counts if run is runs[0] else ())),
            base_bars=frozenset((*pivots_by_index, *drawn)),
            # The count pivots of an extra N need not be pivots of ``levels``.
            fine_levels=(
                run.levels.fine_levels if run is runs[0] else run.structure.pivots_by_scale
            ),
        )
        drawn.update((p.index, p) for p in found)
    verification_pivots = tuple(drawn[bar] for bar in sorted(drawn))
    before = () if margin is None else margin.before
    harmony = HarmonyChart(
        candles if margin is None else (*before, *candles, *margin.after),
        interval_duration(request.timeframe),
        offset=len(before),
    )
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
            _ranked_count_out(rc, run, candles, {**pivots_by_index, **drawn}, harmony)
            for rc, run in listed
        ],
        early_counts=[
            _ranked_count_out(rc, run, candles, {**pivots_by_index, **drawn}, harmony)
            for rc, run in early_listed
        ],
        total_early_counts=0 if early is None else early.total_valid_counts,
        fallback_count=(
            None if ranking.ranked_counts else _fallback_count(series, runs, harmony)
        ),
        verified_substructures=[
            wave_node_to_dict(node) for node in partial_counts
        ],
        near_misses=[_near_miss_out(item) for item in near_misses],
        near_misses_truncated=near_misses_truncated,
        near_misses_truncated_reason=near_misses_truncated_reason,
        variants_truncated=any(run.structure.outcome.variants_truncated for run in runs),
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
        # P24.3: the analyzed sequence (kept when include_candles=false drops ``candles``).
        candle_count=len(candles),
        first_timestamp=candles[0].timestamp,
        last_timestamp=candles[-1].timestamp,
        # P27.2: from the current (not structural) levels, so incremental == full.
        lower_warnings=[
            LowerWarningOut(
                code="LOWER_CANDLES_TICK",
                bar=m.bar,
                timestamp=m.timestamp,
                side=m.side,
                price=m.price,
                lower_price=m.lower_price,
                tick=float(m.tick),
                message=m.message,
            )
            for m in (() if levels.lower is None else levels.lower.tick_mismatches)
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


def _ranked_with_runs(
    series: OHLCVSeries,
    runs: Sequence[ScaleRun],
    outcomes: Sequence[ParseOutcome],
    *,
    top_k: int,
) -> tuple[RankingOutcome, list[tuple[RankedCount, ScaleRun]]]:
    """The counts of ``outcomes`` (one per run) as one list, and its items with their runs.

    R-DEC-7 (P11.2): every leg of a listed count has its verified lower-degree count.
    """
    whole = None if len(runs) > 1 else top_k
    rankings = [
        rank_parsed(series, run.levels, outcome, mode=run.structure.mode, top_k=whole)
        for run, outcome in zip(runs, outcomes, strict=True)
    ]
    ranking = rankings[0] if len(runs) == 1 else _merged_ranking(rankings, runs, top_k=top_k)
    run_of = {
        id(count): run
        for run, outcome in zip(runs, outcomes, strict=True)
        for count in outcome.counts
    }
    listed = []
    for item in ranking.ranked_counts:
        run = run_of[id(item.count)]
        listed.append((replace(item, count=run.structure.deepen(item.count)), run))
    return replace(ranking, ranked_counts=tuple(item for item, _ in listed)), listed


def _ranked_count_out(
    rc: RankedCount,
    run: ScaleRun,
    candles: Sequence[Candle],
    pivots_by_index: Mapping[int, Pivot],
    harmony: HarmonyChart,
) -> RankedCountOut:
    """``rc``, found by ``run``, as the response shows it (listed and fallback counts alike)."""
    summary = verification_summary(rc.count, run.structure.pivots_by_scale)
    return RankedCountOut(
        rank=rc.rank,
        confidence=rc.confidence,
        score_breakdown=ScoreBreakdownOut(
            total=rc.score_breakdown.total,
            fibonacci=rc.score_breakdown.fibonacci,
            alternation=rc.score_breakdown.alternation,
            time_ratio=rc.score_breakdown.time_ratio,
            diagonal_shape=rc.score_breakdown.diagonal_shape,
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
        possible_role=rc.possible_role,
        verified_ratio=summary.ratio,
        out_of_budget=summary.out_of_budget_legs,
        in_progress=_in_progress_wave(
            rc.count,
            candles[-1].close,
            len(candles) - 1,
            pivots_by_index,
            candles=candles,
            end_provisional=rc.end_provisional,
        ),
        harmony_ratio=harmony.ratio(rc.count.pivot_indices),
    )


def _fallback_count(
    series: OHLCVSeries, runs: Sequence[ScaleRun], harmony: HarmonyChart
) -> FallbackCountOut | None:
    """R-DEC-8: the first of the counts dropped only for R-UC-5, in the order of the counts.

    The candidates of all ``runs`` are one list (R-PIV-5, R-DEC-6). ``None`` without one.
    """
    run_of = {
        id(count): run
        for run in runs
        if run.structure.fallback is not None
        for count in run.structure.fallback.counts
    }
    if not run_of:
        return None
    rankings = [
        rank_parsed(
            series, run.levels, run.structure.fallback, mode=run.structure.mode, top_k=None
        )
        for run in runs
        if run.structure.fallback is not None
    ]
    best = _merged_ranking(rankings, runs, top_k=1).ranked_counts[0]
    # Human decision (P48): a count invalidated by price (R-DEC-5) is no fallback. Those are
    # ranked last, so when the first is one, all are.
    if best.invalidated_by_price:
        return None
    run = run_of[id(best.count)]
    count, pivots, warnings = _with_wave_ends(best.count, run.structure, series.candles)
    # The pivots as their scales hold them, the coarsest first (scale and tie group).
    known = {
        (pivot.index, pivot.kind): pivot
        for _, level in sorted(run.structure.pivots_by_scale.items())
        for pivot in level
    }
    return FallbackCountOut(
        count=_ranked_count_out(
            replace(best, count=count, tie_group=None), run, series.candles, pivots, harmony
        ),
        pivots=[
            _pivot_out(known.get((bar, pivots[bar].kind), pivots[bar])) for bar in sorted(pivots)
        ],
        violations=[_wave_end_violation_out(item) for item in warnings],
    )


def _with_wave_ends(
    count: WaveNode, structure: StructuralAnalysis, candles: Sequence[Candle]
) -> tuple[WaveNode, dict[int, Pivot], tuple[WaveEndWarning, ...]]:
    """The fallback ``count`` as it is shown, its pivots and its R-UC-5 breaches.

    Deepened like a listed count (R-DEC-7), unless a deeper reading of a leg would hide a breach
    the count was dropped for: then the count stays as it was judged.
    """
    levels = structure.levels
    assert levels.wicks is not None and count.verification_scale is not None
    first = next(
        pivot
        for pivot in structure.pivots_by_scale[count.verification_scale]
        if pivot.index == count.start_pivot_index
    )
    judged, deep = (
        (node, pivots, wave_end_warnings(node, pivots, candles, levels.wicks))
        for node in (count, structure.deepen(count))
        for pivots in (tree_pivots(node, candles, first.kind),)
    )
    return deep if deep[2] == judged[2] else judged


def _wave_end_violation_out(item: WaveEndWarning) -> WaveEndViolationOut:
    leg = f"{'.'.join(item.path)} bacağı" if item.path else "5 dalgalı sayım"
    frame = "" if item.interval is None else f" ({item.interval} mumlarında)"
    return WaveEndViolationOut(
        message=(
            f"{RuleId.R_UC_5.value}: {leg} uçta {'bitmiyor' if item.end else 'başlamıyor'}: "
            f"{item.point} noktası {_clock(item.time)} mumunda, fiyatı {item.price}; gerçek uç "
            f"{_clock(item.extreme_time)} mumunda, fiyatı {item.extreme_price}{frame}"
        ),
        leg=list(item.path),
        side="end" if item.end else "start",
        point=item.point,
        bar=item.bar,
        timestamp=item.time,
        price=item.price,
        extreme_bar=item.extreme_bar,
        extreme_timestamp=item.extreme_time,
        extreme_price=item.extreme_price,
        interval=item.interval,
    )


def _clock(time: datetime) -> str:
    return f"{time:%Y-%m-%dT%H:%M:%SZ} (UTC+3 {time.astimezone(LOCAL_TIME):%d.%m.%Y %H:%M:%S})"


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


def tentative_extreme(
    candles: Sequence[Candle],
    *,
    start_bar: int,
    start_kind: PivotKind,
) -> TentativeExtremeOut | None:
    """P20.3 (R-DEC-5): unconfirmed extreme of the bars after ``start_bar`` (information only).

    After a High start pivot the lowest low, after a Low one the highest high (the candidate
    for the next pivot); equal prices -> the earliest bar. ``None`` without a later bar.
    """
    after = range(start_bar + 1, len(candles))
    if not after:
        return None
    if start_kind == "H":
        bar = min(after, key=lambda i: (candles[i].low, i))
        price, kind = candles[bar].low, "L"
    else:
        bar = min(after, key=lambda i: (-candles[i].high, i))
        price, kind = candles[bar].high, "H"
    return TentativeExtremeOut(
        bar=bar, timestamp=candles[bar].timestamp, price=price, kind=kind
    )


def overshoot_extreme(
    candles: Sequence[Candle],
    *,
    start_bar: int,
    start_kind: PivotKind,
) -> OvershootExtremeOut | None:
    """P22.1 (R-DEC-5 geçici bitiş): extreme in the count's direction after ``start_bar``.

    After a High end pivot the highest high, after a Low one the lowest low (how far price
    went past the end); equal prices -> the earliest bar. ``None`` without a later bar.
    Information only; the caller sets it only on an ``end_provisional`` count.
    """
    after = range(start_bar + 1, len(candles))
    if not after:
        return None
    if start_kind == "H":
        bar = min(after, key=lambda i: (-candles[i].high, i))
        price = candles[bar].high
    else:
        bar = min(after, key=lambda i: (candles[i].low, i))
        price = candles[bar].low
    return OvershootExtremeOut(
        bar=bar, timestamp=candles[bar].timestamp, price=price, kind=start_kind
    )


def _in_progress_wave(
    count: WaveNode,
    current_price: float,
    last_bar: int,
    pivots_by_index: Mapping[int, Pivot],
    *,
    candles: Sequence[Candle] = (),
    end_provisional: bool = False,
) -> InProgressWaveOut | None:
    """R-DEC-5 tail from the count's end to the last candle, without a synthetic pivot.

    ``None`` when the count ends at the last candle. The tail is never labeled or verified;
    its direction is its net price move (count-end pivot price -> last close); an unchanged
    price reads as the swing after the end, i.e. against the count's last move. P20.3: with
    ``candles`` the tail's unconfirmed extreme is attached as information. P22.1: on an
    ``end_provisional`` count the extreme in the count's direction is attached as well.
    """
    start_bar = count.end_pivot_index
    pivot = pivots_by_index.get(start_bar)
    if start_bar >= last_bar or pivot is None:
        return None
    return InProgressWaveOut(
        tentative_extreme=(
            tentative_extreme(candles, start_bar=start_bar, start_kind=pivot.kind)
            if candles
            else None
        ),
        overshoot_extreme=(
            overshoot_extreme(candles, start_bar=start_bar, start_kind=pivot.kind)
            if candles and end_provisional
            else None
        ),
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
        variants_truncated=any(outcome.variants_truncated for outcome in outcomes),
    )


__all__ = [
    "EARLY_LIST_SIZE",
    "NO_COUNT_FROM_START",
    "RECENT_SCALE_MULTIPLIERS",
    "UNVERIFIED_LIST_SIZE",
    "UNVERIFIED_PER_ENDPOINTS",
    "AnalysisLevels",
    "ScaleRun",
    "StructuralAnalysis",
    "analysis_levels",
    "assemble_analysis",
    "base_scale_for",
    "best_per_endpoints",
    "extra_base_scales",
    "levels_signature",
    "overshoot_extreme",
    "parse_levels",
    "prepare_series",
    "rank_levels",
    "rank_parsed",
    "rank_unverified",
    "run_analysis",
    "structural_analysis",
    "tentative_extreme",
    "unverified_counts",
]
