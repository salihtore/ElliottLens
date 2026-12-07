"""Resolution indicator of a gold count (P19.3; reporting only, rules unchanged).

For each leg of a hand-made count: its length in candles (both end candles included) and the
number of detector pivots strictly inside it on the finest scale of the analysis levels
(R-FRC-4: N/2, N/4, min 2; the base N when there is no finer scale). R-FRC-4 verifies a leg by
the sub-legs a lower scale shows, and the smallest sub-structure is 3 legs (R-FRC-1), so a
leg's inner structure can be seen only with at least 2 interior pivots on the finest scale.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from elliottlens.api.service import analysis_levels
from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.types import LabelCount
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.pivots.types import Pivot

# R-FRC-1/R-FRC-4: the smallest sub-structure is 3 sub-legs, i.e. 2 interior pivots.
MIN_VISIBLE_INTERIOR_PIVOTS: int = 2


@dataclass(frozen=True, slots=True)
class LegResolution:
    """One leg: candles (end candles included) and interior pivots on the finest scale."""

    label: str
    start_bar: int
    end_bar: int
    candles: int
    interior_pivots: int
    visible: bool


@dataclass(frozen=True, slots=True)
class CountResolution:
    """Resolution of one gold count at one base scale N.

    Attributes:
        key: Gold count key.
        base_scale: Base scale N of the analysis levels.
        base_scale_auto: True when N came from R-PIV-5.
        finest_scale: Finest scale of the levels (R-FRC-4).
        legs: Per leg, in count order.
        shortest: The shortest leg (fewest candles; earliest on equality).
        visible_legs: Legs whose inner structure can be seen on ``finest_scale``.
    """

    key: str
    base_scale: int
    base_scale_auto: bool
    finest_scale: int
    legs: tuple[LegResolution, ...]
    shortest: LegResolution
    visible_legs: int


def count_resolution(
    series: OHLCVSeries,
    count: LabelCount,
    *,
    key: str,
    base_scale: int | None = None,
    levels: Mapping[int, Sequence[Pivot]] | None = None,
) -> CountResolution:
    """Resolution indicator of one gold count; pure and deterministic.

    Args:
        series: The count's candles.
        count: The hand-made count (at least two pivots).
        key: Gold count key.
        base_scale: Base scale N; ``None`` = R-PIV-5 automatic N.
        levels: ``analysis_levels(series, N).pivots_by_scale`` when already computed.

    Returns:
        Per-leg candles and finest-scale interior pivots, the shortest leg and how many legs
        show their inner structure.
    """
    auto = base_scale is None
    n = select_pivot_scale(series) if base_scale is None else base_scale
    by_scale = analysis_levels(series, n).pivots_by_scale if levels is None else levels
    finest = min(by_scale)
    bars = sorted(p.index for p in by_scale[finest])
    legs = []
    for a, b in pairwise(count.pivots):
        interior = sum(1 for bar in bars if a.bar < bar < b.bar)
        legs.append(
            LegResolution(
                b.label,
                a.bar,
                b.bar,
                b.bar - a.bar + 1,
                interior,
                interior >= MIN_VISIBLE_INTERIOR_PIVOTS,
            )
        )
    shortest = min(legs, key=lambda leg: (leg.candles, leg.start_bar))
    return CountResolution(
        key, n, auto, finest, tuple(legs), shortest, sum(leg.visible for leg in legs)
    )


__all__ = [
    "MIN_VISIBLE_INTERIOR_PIVOTS",
    "CountResolution",
    "LegResolution",
    "count_resolution",
]
