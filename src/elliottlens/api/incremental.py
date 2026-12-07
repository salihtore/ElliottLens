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
from typing import Literal

from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, CandleIn
from elliottlens.api.service import (
    StructuralAnalysis,
    analysis_levels,
    assemble_analysis,
    base_scale_for,
    levels_signature,
    prepare_series,
    structural_analysis,
)
from elliottlens.scoring.ranking import DEFAULT_TOP_K


@dataclass(slots=True)
class IncrementalStats:
    """How each step was computed."""

    full_analyses: int = 0
    incremental_updates: int = 0


@dataclass(frozen=True, slots=True)
class StepInfo:
    """What the last ``analyze`` call did (P20.5 measurements)."""

    full: bool
    candle_count: int
    base_scale: int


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
    ) -> None:
        self.symbol = symbol
        self.interval = interval
        self.pivot_scale = pivot_scale
        self.analysis_mode: Literal["recent", "full"] = analysis_mode
        self.max_depth = max_depth
        self.top_k = top_k
        self.stats = IncrementalStats()
        self.last_step: StepInfo | None = None
        self._structure: StructuralAnalysis | None = None
        self._signature: tuple[object, ...] | None = None

    def request(self, candles: Sequence[CandleIn]) -> AnalyzeRequest:
        """The ``POST /analyze`` request equivalent to ``candles``."""
        return AnalyzeRequest(
            candles=list(candles),
            symbol=self.symbol,
            timeframe=self.interval,
            analysis_mode=self.analysis_mode,
            pivot_scale=self.pivot_scale,
            max_depth=self.max_depth,
            top_k=self.top_k,
        )

    def analyze(self, candles: Sequence[CandleIn]) -> AnalyzeResponse:
        """Analysis of ``candles`` (equal to ``run_analysis`` of the same request).

        Raises:
            OHLCVValidationError: integrity problems in ``candles``.
        """
        request = self.request(candles)
        series = prepare_series(request)
        base_scale = base_scale_for(request, series)
        levels = analysis_levels(series, base_scale)
        signature = (
            levels_signature(levels),
            self.analysis_mode,
            self.max_depth,
            request.truncated_start,
        )
        full = self._structure is None or signature != self._signature
        if full:
            self._structure = structural_analysis(
                levels,
                mode=self.analysis_mode,
                max_depth=self.max_depth,
                truncated_start=request.truncated_start,
            )
            self._signature = signature
            self.stats.full_analyses += 1
        else:
            self.stats.incremental_updates += 1
        assert self._structure is not None
        self.last_step = StepInfo(full=full, candle_count=len(series), base_scale=base_scale)
        return assemble_analysis(request, series, levels, self._structure)


__all__ = ["IncrementalAnalyzer", "IncrementalStats", "StepInfo"]
