"""Multi-scale pivot extraction and scale hierarchy (R-PIV-1, R-PIV-3, R-PIV-4)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from types import MappingProxyType

from elliottlens.data.schema import OHLCVSeries
from elliottlens.pivots.alternation import enforce_alternation
from elliottlens.pivots.detector import MIN_WINDOW_N, detect_extrema_pivots
from elliottlens.pivots.significance import filter_significant_swings, wilder_atr
from elliottlens.pivots.ties import mark_tie_groups
from elliottlens.pivots.types import Pivot, PivotKind
from elliottlens.rules import RuleId

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_PIV_1,
    RuleId.R_PIV_2,
    RuleId.R_PIV_3,
    RuleId.R_PIV_4,
)


@dataclass(frozen=True, slots=True)
class PivotHierarchy:
    """Multi-scale pivot hierarchy where coarser scales are subsets of finer scales.

    Attributes:
        scales: Ascending unique window sizes ``N``.
        levels: Immutable mapping from scale ``N`` to its strictly alternating pivots.
    """

    scales: tuple[int, ...]
    levels: Mapping[int, tuple[Pivot, ...]]

    def __post_init__(self) -> None:
        object.__setattr__(self, "levels", MappingProxyType(dict(self.levels)))

    def at_scale(self, n: int) -> tuple[Pivot, ...]:
        """Return alternating pivots extracted at window size ``n``."""
        return self.levels[n]

    def highest_scale_pivots(self) -> tuple[Pivot, ...]:
        """Return finest-scale pivots tagged with the largest scale at which each appears."""
        if not self.scales:
            return ()

        max_scale_by_key: dict[tuple[int, PivotKind], int] = {}
        for scale in self.scales:
            for pivot in self.levels[scale]:
                max_scale_by_key[(pivot.index, pivot.kind)] = scale

        finest = self.levels[self.scales[0]]
        return tuple(
            replace(pivot, scale=max_scale_by_key[(pivot.index, pivot.kind)]) for pivot in finest
        )


def _validate_scales(scales: Sequence[int]) -> tuple[int, ...]:
    if not scales:
        raise ValueError("scales must be a non-empty sequence of positive integers")
    for n in scales:
        if isinstance(n, bool) or not isinstance(n, int) or n < MIN_WINDOW_N:
            raise ValueError(f"Window size n must be an integer >= {MIN_WINDOW_N}, got {n!r}")
    return tuple(sorted(set(scales)))


def extract_multiscale_pivots(
    series: OHLCVSeries,
    scales: Sequence[int],
    *,
    keep_ties: bool = True,
    significance_filter: bool = False,
) -> PivotHierarchy:
    """Extract alternating pivots across multiple N scales as a nested hierarchy.

    For every ``n_small < n_large`` in ``scales``, the set of ``(index, kind)`` pairs
    at ``n_large`` is guaranteed to be a subset of those at ``n_small`` while still
    requiring each pivot at ``n_large`` to be an authentic ``n_large``-bar wick
    extremum (``R-PIV-1``), enforcing alternation (``R-PIV-3``), and optionally
    marking exact-wick double top/bottom ``tie_group`` candidates (``R-PIV-2``).

    Args:
        series: Source immutable ``OHLCVSeries``.
        scales: Non-empty sequence of positive integer window sizes ``N``.
        keep_ties: Whether to retain and tag equal-wick tie groups (default ``True``).
        significance_filter: Apply ``R-PIV-4`` (swings < 2 x ATR(14) at the end pivot's bar
            drop both pivots) to every scale except the smallest; the base scale stays
            unfiltered. Coarser scales are built from the filtered finer level, so nesting
            is preserved (default ``False``).

    Returns:
        An immutable ``PivotHierarchy`` keyed by ascending unique scales.

    Raises:
        ValueError: If ``scales`` is empty or contains any invalid window size.
    """
    ordered_scales = _validate_scales(scales)
    levels: dict[int, tuple[Pivot, ...]] = {}
    prev_keys: set[tuple[int, PivotKind]] | None = None
    atr = wilder_atr(series) if significance_filter else ()

    for n in ordered_scales:
        raw = detect_extrema_pivots(series, n)
        if prev_keys is not None:
            raw = tuple(p for p in raw if (p.index, p.kind) in prev_keys)
        level = enforce_alternation(raw, preserve_ties=keep_ties)
        if significance_filter and prev_keys is not None:
            # R-PIV-4: only higher degrees (2N, 4N, ...) are filtered; base N stays raw.
            level = filter_significant_swings(level, atr)
        if keep_ties:
            level = mark_tie_groups(level)
        levels[n] = level
        prev_keys = {(p.index, p.kind) for p in level}

    return PivotHierarchy(scales=ordered_scales, levels=levels)


__all__ = ["APPLIED_RULES", "PivotHierarchy", "extract_multiscale_pivots"]
