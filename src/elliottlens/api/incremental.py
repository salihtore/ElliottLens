"""Incremental analysis of a growing candle stream (P20.2).

Each step re-extracts the pivot levels (cheap, exact) and compares them with the previous
step's. A new closed candle that confirms no new pivot on any count scale, keeps the base scale
N (R-PIV-5 with "auto") and changes no verification pivot up to the last count pivot
(``AnalysisLevels.structural``) leaves ``levels_signature`` unchanged: the parse,
the near-miss search and the R-DEC-7 deepening are reused, and only the candle-dependent part
is recomputed (``assemble_analysis``: R-DEC-5 invalidation by price, end_provisional, the
ranking they affect and in_progress). Otherwise a full analysis runs.

Invariant: every result equals ``run_analysis`` on the same prefix, because the full analysis
is the same two functions composed and the reused part reads nothing but the levels.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, NamedTuple

from elliottlens.api.cache import StructureCache, content_digest, pickled_size
from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, CandleIn
from elliottlens.api.service import (
    AnalysisLevels,
    StructuralAnalysis,
    analysis_levels,
    assemble_analysis,
    base_scale_for,
    levels_signature,
    prepare_lower,
    prepare_series,
    structural_analysis,
)
from elliottlens.data.schema import OHLCVSeries
from elliottlens.scoring.ranking import DEFAULT_TOP_K


def structure_size(structure: StructuralAnalysis) -> int:
    """Estimated bytes of a cached structure (P20.4): counts, near misses, fallback, pivots."""
    return pickled_size(
        (
            structure.outcome,
            structure.near_misses,
            structure.fallback,
            levels_signature(structure.levels),
        )
    )


def new_structure_cache(max_bytes: int | None = None) -> StructureCache[StructuralAnalysis]:
    """A ``StructureCache`` for structural analyses (limit from the environment if ``None``)."""
    limit = StructureCache.from_env().max_bytes if max_bytes is None else max_bytes
    return StructureCache(limit, size_of=structure_size)


@dataclass(slots=True)
class IncrementalStats:
    """How each step was computed: parsed, taken from the shared cache, or reused."""

    full_analyses: int = 0
    incremental_updates: int = 0
    cache_hits: int = 0


@dataclass(frozen=True, slots=True)
class StepInfo:
    """What the last ``analyze`` call did (P20.5 measurements).

    ``full``: the parser ran. ``structure_changed``: a new pivot was confirmed (or N changed),
    so the structure was parsed or taken from the shared cache (``cache_hit``).
    """

    full: bool
    candle_count: int
    base_scale: int
    structure_changed: bool = False
    cache_hit: bool = False


class _Prepared(NamedTuple):
    """The cheap, exact part of one step: request, series, N, pivot levels and signature."""

    request: AnalyzeRequest
    series: OHLCVSeries
    base_scale: int
    levels: AnalysisLevels
    signature: tuple[object, ...]


class IncrementalAnalyzer:
    """Analyze successive prefixes of one candle stream, reusing the structure when possible."""

    def __init__(
        self,
        *,
        symbol: str | None,
        interval: str | None,
        pivot_scale: int | None,
        analysis_mode: Literal["recent", "full"] = "recent",
        max_depth: int = 2,
        top_k: int = DEFAULT_TOP_K,
        cache: StructureCache[StructuralAnalysis] | None = None,
        lower_interval: str | None = None,
    ) -> None:
        self.cache = cache
        self.symbol = symbol
        self.interval = interval
        # R-FRC-5 (P25.3): interval of the lower candles passed to ``analyze`` (if any).
        self.lower_interval = lower_interval
        self.pivot_scale = pivot_scale
        self.analysis_mode: Literal["recent", "full"] = analysis_mode
        self.max_depth = max_depth
        self.top_k = top_k
        self.stats = IncrementalStats()
        self.last_step: StepInfo | None = None
        self._structure: StructuralAnalysis | None = None
        self._signature: tuple[object, ...] | None = None

    def request(
        self, candles: Sequence[CandleIn], lower_candles: Sequence[CandleIn] | None = None
    ) -> AnalyzeRequest:
        """The ``POST /analyze`` request equivalent to ``candles`` (and ``lower_candles``)."""
        lower = (
            {}
            if lower_candles is None
            else {"lower_candles": list(lower_candles), "lower_interval": self.lower_interval}
        )
        return AnalyzeRequest(
            candles=list(candles),
            symbol=self.symbol,
            timeframe=self.interval,
            analysis_mode=self.analysis_mode,
            pivot_scale=self.pivot_scale,
            max_depth=self.max_depth,
            top_k=self.top_k,
            **lower,
        )

    def _prepare(
        self, candles: Sequence[CandleIn], lower_candles: Sequence[CandleIn] | None = None
    ) -> _Prepared:
        request = self.request(candles, lower_candles)
        series = prepare_series(request)
        base_scale = base_scale_for(request, series)
        lower = prepare_lower(
            request.lower_candles,
            request.lower_interval,
            symbol=request.symbol,
            timeframe=request.timeframe,
        )
        levels = analysis_levels(series, base_scale, lower=lower)
        signature = (
            levels_signature(levels),
            self.analysis_mode,
            self.max_depth,
            request.truncated_start,
        )
        return _Prepared(request, series, base_scale, levels, signature)

    def structure_changed(
        self, candles: Sequence[CandleIn], lower_candles: Sequence[CandleIn] | None = None
    ) -> bool:
        """P24.5: would ``analyze(candles)`` rebuild the structure (``StepInfo.structure_changed``)?

        True when the structural signature of ``candles`` (pivot levels, N, options) differs
        from the one of the last ``analyze`` call, or nothing was analyzed yet. Only the pivot
        levels are computed (no parse); the analyzer's state is not changed.

        Raises:
            OHLCVValidationError: integrity problems in ``candles``.
        """
        return (
            self._structure is None
            or self._prepare(candles, lower_candles).signature != self._signature
        )

    def analyze(
        self, candles: Sequence[CandleIn], lower_candles: Sequence[CandleIn] | None = None
    ) -> AnalyzeResponse:
        """Analysis of ``candles`` (equal to ``run_analysis`` of the same request).

        R-FRC-5 (P25.3): ``lower_candles`` (interval ``lower_interval``) enter the levels and
        their signature, so the reuse rule and the equality with ``run_analysis`` hold with
        lower candles too.

        Raises:
            OHLCVValidationError: integrity problems in ``candles``.
            LowerTimeframeError: unusable lower candles (coded).
        """
        request, series, base_scale, levels, signature = self._prepare(candles, lower_candles)
        changed = self._structure is None or signature != self._signature
        full = False
        if changed:
            # P20.4: (symbol, interval, N, content up to the last count pivot) + signature.
            key = (
                self.symbol,
                self.interval,
                base_scale,
                content_digest(candles, levels.last_count_pivot_bar),
                signature,
            )
            cached = self.cache.get(key) if self.cache is not None else None
            if cached is not None:
                self._structure = cached
                self.stats.cache_hits += 1
            else:
                self._structure = structural_analysis(
                    levels,
                    mode=self.analysis_mode,
                    max_depth=self.max_depth,
                    truncated_start=request.truncated_start,
                )
                if self.cache is not None:
                    self.cache.put(key, self._structure)
                self.stats.full_analyses += 1
                full = True
            self._signature = signature
        else:
            self.stats.incremental_updates += 1
        assert self._structure is not None
        self.last_step = StepInfo(
            full=full,
            candle_count=len(series),
            base_scale=base_scale,
            structure_changed=changed,
            cache_hit=changed and not full,
        )
        return assemble_analysis(request, series, levels, self._structure)


__all__ = [
    "IncrementalAnalyzer",
    "IncrementalStats",
    "StepInfo",
    "new_structure_cache",
    "structure_size",
]
