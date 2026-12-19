"""Bind the pivots of a checked label document to candles (label format v2.4; pure).

The file keeps the time and price the user drew. The rule checks read the *normalized* pivot: the
candle of the count's own timeframe that opens at the pivot's time, and that candle's high
(``H``) or low (``L``), R-MEAS-1.

The first and last pivot of an inner count are the parent leg's two ends (``LBL-INNER-ENDS``), so
they take the parent pivot's normalized price. On a smaller timeframe the parent's candle holds
several candles and the user may have drawn on any of them; the audit point is the R-FRC-5 lower
end, the earliest one holding the extreme. When that candle is not on the right side of the
neighbouring pivot, the drawn candle is kept.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.checks import bars_by_time, count_interval, parse_utc, wick_price
from elliottlens.labels.nesting import end_pairs, same_point
from elliottlens.labels.types import LabelCount, LabelPivot
from elliottlens.parser.lower_tf import interval_duration


def bind_counts(
    doc: Mapping[str, Any], series_by_interval: Mapping[str, OHLCVSeries]
) -> tuple[LabelCount, ...]:
    """The counts of ``doc``, which passed every check, bound to their candles.

    Args:
        doc: v2 label document.
        series_by_interval: Candles of every timeframe the counts use.
    """
    bars = {interval: bars_by_time(series) for interval, series in series_by_interval.items()}
    by_id = {count["id"]: count for count in doc["counts"]}
    bound: dict[str, tuple[LabelPivot, ...]] = {}

    def pivots(count: Mapping[str, Any]) -> tuple[LabelPivot, ...]:
        """Normalized pivots of ``count``, its ancestors' first."""
        if count["id"] not in bound:
            interval = count_interval(count, doc["interval"])
            own = _drawn(count, series_by_interval[interval], bars[interval])
            parent = by_id.get(count["parent_id"])
            if parent is not None:
                parent_interval = count_interval(parent, doc["interval"])
                own = _at_parent_ends(
                    count, own, parent, pivots(parent),
                    series_by_interval[interval],
                    None if interval == parent_interval else parent_interval,
                )
            bound[count["id"]] = own
        return bound[count["id"]]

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


def _drawn(
    count: Mapping[str, Any], series: OHLCVSeries, bar_by_time: Mapping[Any, int]
) -> tuple[LabelPivot, ...]:
    """Every pivot on the candle it was drawn on, at that candle's wick."""
    out = []
    for pivot in count["pivots"]:
        bar = bar_by_time[parse_utc(pivot["time"])]
        candle = series.candles[bar]
        out.append(
            LabelPivot(
                time=candle.timestamp,
                price=wick_price(candle, pivot["kind"]),
                kind=pivot["kind"],
                label=pivot["label"],
                bar=bar,
                drawn_price=float(pivot["price"]),
                drawn_time=candle.timestamp,
            )
        )
    return tuple(out)


def _at_parent_ends(
    count: Mapping[str, Any],
    own: tuple[LabelPivot, ...],
    parent: Mapping[str, Any],
    parent_pivots: tuple[LabelPivot, ...],
    series: OHLCVSeries,
    parent_interval: str | None,
) -> tuple[LabelPivot, ...]:
    """``own`` with its two ends at the parent leg's (``parent_interval``: ``None`` = the same)."""
    pairs = end_pairs(count, parent)
    if pairs is None:
        return own
    out = list(own)
    for index, target in pairs:
        end = parent_pivots[target]
        bar = (
            end.bar
            if parent_interval is None
            else _lower_end(series, end, parent_interval)
        )
        if index == 0:
            in_order = bar is not None and (len(out) == 1 or bar < out[1].bar)
        else:
            in_order = bar is not None and bar > out[index - 1].bar
        if bar is not None and in_order:
            out[index] = replace(out[index], bar=bar, time=series.candles[bar].timestamp)
        out[index] = replace(out[index], price=end.price)
    return tuple(out)


def _lower_end(series: OHLCVSeries, end: LabelPivot, interval: str) -> int | None:
    """R-FRC-5: the earliest candle inside ``end``'s ``interval`` candle holding the extreme."""
    step = interval_duration(interval)
    if step is None:
        return None
    inside = [
        (wick_price(candle, end.kind), bar)
        for bar, candle in enumerate(series.candles)
        if same_point(candle.timestamp, end.time, step)
    ]
    if not inside:
        return None
    prices = [price for price, _ in inside]
    extreme = max(prices) if end.kind == "H" else min(prices)
    return next(bar for price, bar in inside if price == extreme)


__all__ = ["bind_counts"]
