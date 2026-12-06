"""Synthetic series and hand-made counts shared by the P17 label tests."""

from __future__ import annotations

import itertools
from datetime import UTC, datetime, timedelta

from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.labels import LabelCount, LabelPivot

T0 = datetime(2026, 1, 1, tzinfo=UTC)
HALF_RANGE = 0.5

# A zigzag whose A and C legs are 5 sub-legs and B is 3 sub-legs on fine scales.
ZIGZAG_VERTICES = [
    (0, 112), (10, 100),
    (12, 104), (14, 102), (16, 108), (18, 106), (20, 110),
    (22, 106), (24, 108), (26, 104),
    (28, 108), (30, 106), (32, 112), (34, 110), (36, 114),
    (46, 105),
]  # fmt: skip
ZIGZAG_POINTS = [("0", 10, "L"), ("A", 20, "H"), ("B", 26, "L"), ("C", 36, "H")]


def series_from_vertices(vertices: list[tuple[int, float]]) -> OHLCVSeries:
    """Doji candles on a piecewise-linear mid path; high/low = mid +/- 0.5."""
    mids: list[float] = []
    for (b0, m0), (b1, m1) in itertools.pairwise(vertices):
        mids.extend(m0 + (m1 - m0) * (b - b0) / (b1 - b0) for b in range(b0, b1))
    mids.append(vertices[-1][1])
    return OHLCVSeries(
        candles=tuple(
            Candle(T0 + timedelta(hours=i), m, m + HALF_RANGE, m - HALF_RANGE, m, 1.0)
            for i, m in enumerate(mids)
        )
    )


def make_count(
    series: OHLCVSeries, structure: str, points: list[tuple[str, int, str]], count_id: str = "t1"
) -> LabelCount:
    """A hand-made count whose pivots sit on the given bars' high (H) or low (L)."""
    pivots = tuple(
        LabelPivot(
            time=series.candles[bar].timestamp,
            price=series.candles[bar].high if kind == "H" else series.candles[bar].low,
            kind=kind,  # type: ignore[arg-type]
            label=label,
            bar=bar,
        )
        for label, bar, kind in points
    )
    return LabelCount(count_id, structure, "", "mid", True, None, None, pivots, "")
