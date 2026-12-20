"""Multi-scale pivot extraction and scale hierarchy (R-PIV-1, R-PIV-3, R-PIV-4)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from types import MappingProxyType

from elliottlens.data.schema import Candle, OHLCVSeries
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
    RuleId.R_FRC_4,
)

# R-FRC-4: verification-only scales below the base N are N/2 and N/4, never below N=2.
FINE_SCALE_DIVISORS: tuple[int, ...] = (2, 4)
MIN_FINE_SCALE: int = 2


def fine_verification_scales(base_n: int) -> tuple[int, ...]:
    """Return the ascending verification-only scales below ``base_n`` (R-FRC-4).

    Each divisor ``d`` of ``FINE_SCALE_DIVISORS`` gives ``max(base_n // d, MIN_FINE_SCALE)``
    (R-FRC-4: integer division, rounded down; N=15 -> 7 and 3); scales not strictly below ``base_n`` are dropped.
    These scales only verify legs; they never become count levels.

    Args:
        base_n: Base pivot window size ``N``.

    Returns:
        Ascending unique fine scales (empty when ``base_n <= MIN_FINE_SCALE``).
    """
    scales = {max(base_n // divisor, MIN_FINE_SCALE) for divisor in FINE_SCALE_DIVISORS}
    return tuple(sorted(s for s in scales if s < base_n))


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


@dataclass(frozen=True, slots=True)
class PivotMargin:
    """Candles right before and after an analyzed range (P36 range analysis).

    They only complete the ``N`` candles on each side that ``R-PIV-1`` compares a candle of
    the range with; they carry no pivot themselves.
    """

    before: tuple[Candle, ...] = ()
    after: tuple[Candle, ...] = ()


def _detect_in_range(
    series: OHLCVSeries, n: int, margin: PivotMargin | None
) -> tuple[Pivot, ...]:
    """R-PIV-1 extrema of ``series``, compared with up to ``n`` margin candles on each side."""
    if margin is None:
        return detect_extrema_pivots(series, n)
    before = margin.before[-n:]
    offset, count = len(before), len(series.candles)
    extended = replace(series, candles=(*before, *series.candles, *margin.after[:n]))
    return tuple(
        replace(pivot, index=pivot.index - offset)
        for pivot in detect_extrema_pivots(extended, n)
        if 0 <= pivot.index - offset < count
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
    margin: PivotMargin | None = None,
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
        margin: P36 range analysis: candles around ``series`` read only by ``R-PIV-1``.
            Alternation, ties and ``R-PIV-4`` see the pivots and candles of ``series`` alone,
            so an extreme outside the range never replaces one inside it.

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
        raw = _detect_in_range(series, n, margin)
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


__all__ = [
    "APPLIED_RULES",
    "FINE_SCALE_DIVISORS",
    "MIN_FINE_SCALE",
    "PivotHierarchy",
    "PivotMargin",
    "extract_multiscale_pivots",
    "fine_verification_scales",
]
