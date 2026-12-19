"""Bind the pivots of a checked label document to candles (label format v2.4; pure).

The file keeps the time and price the user drew. The rule checks read the *normalized* pivot: the
candle of the count's own timeframe that opens at the pivot's time, and that candle's high
(``H``) or low (``L``), R-MEAS-1.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.checks import bars_by_time, count_interval, parse_utc, wick_price
from elliottlens.labels.types import LabelCount, LabelPivot


def bind_counts(
    doc: Mapping[str, Any], series_by_interval: Mapping[str, OHLCVSeries]
) -> tuple[LabelCount, ...]:
    """The counts of ``doc``, which passed every check, bound to their candles.

    Args:
        doc: v2 label document.
        series_by_interval: Candles of every timeframe the counts use.
    """
    bars = {interval: bars_by_time(series) for interval, series in series_by_interval.items()}

    def pivots(count: Mapping[str, Any]) -> tuple[LabelPivot, ...]:
        interval = count_interval(count, doc["interval"])
        candles = series_by_interval[interval].candles
        out = []
        for pivot in count["pivots"]:
            bar = bars[interval][parse_utc(pivot["time"])]
            out.append(
                LabelPivot(
                    time=candles[bar].timestamp,
                    price=wick_price(candles[bar], pivot["kind"]),
                    kind=pivot["kind"],
                    label=pivot["label"],
                    bar=bar,
                    drawn_price=float(pivot["price"]),
                )
            )
        return tuple(out)

    return tuple(
        LabelCount(
            id=count["id"],
            root_structure=count["root_structure"],
            degree=count["degree"],
            confidence=count["confidence"],
            is_primary=count["is_primary"],
            parent_id=count["parent_id"],
            parent_label=count["parent_label"],
            pivots=pivots(count),
            note=count["note"],
            interval=count.get("interval"),
        )
        for count in doc["counts"]
    )


__all__ = ["bind_counts"]
