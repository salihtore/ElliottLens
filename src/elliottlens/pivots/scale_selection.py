"""Automatic base pivot scale selection (R-PIV-5)."""

from __future__ import annotations

from collections.abc import Sequence

from elliottlens.data.schema import OHLCVSeries
from elliottlens.pivots.detector import extract_pivots
from elliottlens.rules import RuleId

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_PIV_5,)

# R-PIV-5: N candidates are every integer within 5-30 and the target base-scale density
# per 1000 candles.
AUTO_SCALE_MIN_N: int = 5
AUTO_SCALE_MAX_N: int = 30
AUTO_SCALE_CANDIDATES: tuple[int, ...] = tuple(range(AUTO_SCALE_MIN_N, AUTO_SCALE_MAX_N + 1))
TARGET_PIVOTS_PER_1000_MIN: int = 20
TARGET_PIVOTS_PER_1000_MAX: int = 60
DENSITY_CANDLE_UNIT: int = 1000
# R-PIV-5 range analysis exception (P36): N = max(2, floor(selected candles / 25)), at most 5.
RANGE_CANDLES_PER_N: int = 25
RANGE_SCALE_MIN_N: int = 2
RANGE_SCALE_MAX_N: int = 5
# R-PIV-5 (P47): a range analysis with the automatic N is also made with this N.
RANGE_EXTRA_N: int = 9


def pivots_per_1000_candles(pivot_count: int, candle_count: int) -> float:
    """Normalize a pivot count to pivots per 1000 candles (R-PIV-5)."""
    if candle_count <= 0:
        return 0.0
    return pivot_count * DENSITY_CANDLE_UNIT / candle_count


def _distance_to_target(density: float) -> float:
    if density < TARGET_PIVOTS_PER_1000_MIN:
        return TARGET_PIVOTS_PER_1000_MIN - density
    if density > TARGET_PIVOTS_PER_1000_MAX:
        return density - TARGET_PIVOTS_PER_1000_MAX
    return 0.0


def select_pivot_scale(
    series: OHLCVSeries,
    candidates: Sequence[int] = AUTO_SCALE_CANDIDATES,
) -> int:
    """Return the smallest candidate ``N`` whose base-scale density is 20-60 per 1000 candles.

    Implements ``R-PIV-5``. The base scale is unfiltered (``R-PIV-4``), so density is
    measured on the alternating, tie-preserving pivots of ``extract_pivots``. Only used
    when the user gave no ``N``.

    If no candidate lands in the target range, the candidate whose density is nearest to
    the range is returned, ties broken by the smaller ``N`` (``R-PIV-5``).

    Args:
        series: Source OHLCV series.
        candidates: Ascending candidate window sizes (default ``AUTO_SCALE_CANDIDATES``).

    Returns:
        The selected base window size ``N``.

    Raises:
        ValueError: If ``candidates`` is empty.
    """
    ordered = tuple(sorted(set(candidates)))
    if not ordered:
        raise ValueError("R-PIV-5: at least one scale candidate is required")
    densities = {
        n: pivots_per_1000_candles(len(extract_pivots(series, n)), len(series)) for n in ordered
    }
    for n in ordered:
        if _distance_to_target(densities[n]) == 0.0:
            return n
    return min(ordered, key=lambda n: (_distance_to_target(densities[n]), n))


def select_range_scale(selection_candles: int) -> int:
    """Return the base ``N`` of a range analysis: ``max(2, candles // 25)``, at most 5.

    ``R-PIV-5`` range analysis exception (P36). ``selection_candles`` counts the candles the
    user selected; the margin candles on both sides are not part of it. Live analysis and
    sessions keep ``select_pivot_scale``.

    Raises:
        ValueError: If the selection holds no candle.
    """
    if selection_candles < 1:
        raise ValueError(f"R-PIV-5: a selection needs at least 1 candle, got {selection_candles}")
    return min(max(selection_candles // RANGE_CANDLES_PER_N, RANGE_SCALE_MIN_N), RANGE_SCALE_MAX_N)


__all__ = [
    "APPLIED_RULES",
    "AUTO_SCALE_CANDIDATES",
    "AUTO_SCALE_MAX_N",
    "AUTO_SCALE_MIN_N",
    "DENSITY_CANDLE_UNIT",
    "RANGE_CANDLES_PER_N",
    "RANGE_EXTRA_N",
    "RANGE_SCALE_MAX_N",
    "RANGE_SCALE_MIN_N",
    "TARGET_PIVOTS_PER_1000_MAX",
    "TARGET_PIVOTS_PER_1000_MIN",
    "pivots_per_1000_candles",
    "select_pivot_scale",
    "select_range_scale",
]
