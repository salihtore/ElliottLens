"""Service layer wiring OHLCV validation, pivot extraction, parsing, and scoring."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import UTC, datetime

from elliottlens.api.models import (
    AnalysisDiagnostics,
    AnalyzeRequest,
    AnalyzeResponse,
    CandleIn,
    InvalidationOut,
    PivotOut,
    RankedCountOut,
    RuleRejectionDiagnostic,
    ScoreBreakdownOut,
)
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.data.validation import validate_ohlcv
from elliottlens.parser.decision import analyze_pivots
from elliottlens.parser.schema import wave_node_to_dict
from elliottlens.pivots.alternation import enforce_alternation
from elliottlens.pivots.detector import extract_pivots, iter_extrema_pivot_scan
from elliottlens.pivots.ties import mark_tie_groups
from elliottlens.scoring.ranking import rank_counts


def _ensure_utc(ts: datetime) -> datetime:
    if ts.tzinfo is None:
        return ts.replace(tzinfo=UTC)
    return ts.astimezone(UTC)


def _deterministic_count_id(request: AnalyzeRequest) -> str:
    canonical = json.dumps(
        {
            "symbol": request.symbol,
            "timeframe": request.timeframe,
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
) -> AnalyzeResponse:
    """Validate OHLCV input, extract pivots, parse valid wave counts, and rank top-k."""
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

    if progress_callback is None:
        pivots = extract_pivots(series, n=request.pivot_scale)
    else:
        raw_pivots = []
        for processed, batch in iter_extrema_pivot_scan(series, request.pivot_scale):
            raw_pivots.extend(batch)
            progress_callback(processed, len(series), "mumları_tarama")
        pivots = mark_tie_groups(enforce_alternation(raw_pivots, preserve_ties=True))
        progress_callback(len(series), len(series), "dalga_sayımı")
    outcome = analyze_pivots(
        pivots,
        max_depth=request.max_depth,
        truncated_start=request.truncated_start,
    )
    ranking = rank_counts(outcome, pivots, top_k=request.top_k)

    return AnalyzeResponse(
        count_id=_deterministic_count_id(request),
        symbol=request.symbol,
        timeframe=request.timeframe,
        pivot_scale=request.pivot_scale,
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
        ranked_counts=[
            RankedCountOut(
                rank=rc.rank,
                confidence=rc.confidence,
                score_breakdown=ScoreBreakdownOut(
                    total=rc.score_breakdown.total,
                    fibonacci=rc.score_breakdown.fibonacci,
                    alternation=rc.score_breakdown.alternation,
                    time_ratio=rc.score_breakdown.time_ratio,
                ),
                invalidation=InvalidationOut(
                    price=rc.invalidation.price,
                    rule_id=rc.invalidation.rule_id.value,
                    reason=rc.invalidation.reason,
                ),
                tree=wave_node_to_dict(rc.count),
            )
            for rc in ranking.ranked_counts
        ],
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
            pivot_counts_by_scale={request.pivot_scale: len(pivots)},
            attempted_groupings=outcome.attempted_groupings,
            rejected_by_rule=[
                RuleRejectionDiagnostic(
                    rule_id=item.rule_id.value,
                    count=item.count,
                    message=item.message,
                )
                for item in outcome.rejected_by_rule
            ],
        ),
    )


__all__ = ["run_analysis"]
