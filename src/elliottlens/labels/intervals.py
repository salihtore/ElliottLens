"""The timeframes of one label file (label format v2.4; pure).

``candles_files`` names one candle CSV per timeframe; the v2.1 fields (``candles_file`` for
``interval``, ``lower_candles_file`` for ``lower_interval``) name the same thing for two of them.
Each timeframe is also R-FRC-5 lower data for the counts drawn on a larger one: R-FRC-5 uses one
lower timeframe, a proper divisor, and the file's nearest one is taken.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import replace
from typing import Any

from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.checks import count_interval
from elliottlens.parser.lower_tf import interval_duration


def interval_files(doc: Mapping[str, Any], *, ignore_lower: bool = False) -> dict[str, str]:
    """Interval -> CSV name of every timeframe but the file's ``interval``, smallest first.

    ``ignore_lower`` (P27): only the timeframes some count is drawn on; the others exist as
    lower data alone.
    """
    files: dict[str, str] = dict(doc.get("candles_files") or {})
    if doc.get("lower_interval") is not None:
        files.setdefault(doc["lower_interval"], doc["lower_candles_file"])
    files.pop(doc["interval"], None)
    if ignore_lower:
        used = {count_interval(count, doc["interval"]) for count in doc["counts"]}
        files = {interval: name for interval, name in files.items() if interval in used}
    return {interval: files[interval] for interval in sorted(files, key=_order)}


def _order(interval: str) -> tuple[float, str]:
    duration = interval_duration(interval)
    return (float("inf") if duration is None else duration.total_seconds(), interval)


def name_conflicts(doc: Mapping[str, Any]) -> list[str]:
    """Why ``candles_files`` contradicts itself or the v2.1 fields (empty when it does not)."""
    files: Mapping[str, str] = doc.get("candles_files") or {}
    problems = [
        f"candles_files[{interval}] '{name}': dosya adındaki zaman dilimi {interval} değil"
        for interval, name in files.items()
        if name.split("_")[1] != interval
    ]
    for interval_field, file_field in (
        ("interval", "candles_file"),
        ("lower_interval", "lower_candles_file"),
    ):
        interval = doc.get(interval_field)
        if interval in files and files[interval] != doc[file_field]:
            problems.append(
                f"candles_files[{interval}] '{files[interval]}', {file_field} "
                f"'{doc[file_field]}' ile aynı değil"
            )
    return problems


def date_conflicts(
    doc: Mapping[str, Any], series: OHLCVSeries, others: Mapping[str, OHLCVSeries]
) -> list[str]:
    """Timeframes whose candles share no moment with the file's own ``interval`` (LBL-DATES).

    One file holds one stretch of the chart: such a timeframe comes from drawings of another
    date that were saved along. ``series`` are the candles of ``interval``, ``others`` those of
    the other timeframes. The message names the counts drawn on the timeframe.
    """
    main = doc["interval"]
    problems = []
    for interval, candles in others.items():
        if _overlap(series, main, candles, interval):
            continue
        ids = [c["id"] for c in doc["counts"] if count_interval(c, main) == interval]
        drawn = f"; {interval} sayımları: {', '.join(ids)}" if ids else ""
        problems.append(
            f"{main} mumları ({_dates(series)}) ile {interval} mumları ({_dates(candles)}) hiç "
            f"örtüşmüyor{drawn}. Dosyada başka tarihten kalmış çizim var: eskisini çizim "
            "aracında silip yeniden kaydedin"
        )
    return problems


def _overlap(a: OHLCVSeries, a_interval: str, b: OHLCVSeries, b_interval: str) -> bool:
    a_step, b_step = interval_duration(a_interval), interval_duration(b_interval)
    if not a.candles or not b.candles or a_step is None or b_step is None:
        return True  # nothing to compare; other checks report it
    return (
        a.candles[0].timestamp < b.candles[-1].timestamp + b_step
        and b.candles[0].timestamp < a.candles[-1].timestamp + a_step
    )


def _dates(series: OHLCVSeries) -> str:
    first, last = series.candles[0].timestamp, series.candles[-1].timestamp
    return f"{first:%Y-%m-%d %H:%M} – {last:%Y-%m-%d %H:%M} UTC"


def divides(lower: str, upper: str) -> bool:
    """R-FRC-5: whether ``lower`` is a proper divisor of ``upper``."""
    small, large = interval_duration(lower), interval_duration(upper)
    return small is not None and large is not None and small < large and not large % small


def nearest_lower(interval: str, candidates: Iterable[str]) -> str | None:
    """The largest of ``candidates`` that properly divides ``interval`` (R-FRC-5), or ``None``."""
    found = [c for c in candidates if divides(c, interval)]
    return max(found, key=_order) if found else None


def whole_upper_candles(
    upper: OHLCVSeries, lower: OHLCVSeries, upper_interval: str, lower_interval: str
) -> OHLCVSeries:
    """``lower`` without the candles of an upper candle it only covers in part at its two ends.

    The CSV of a timeframe starts and ends where its own counts need it, so it may begin or stop
    inside a larger candle. That candle's high or low may then be missing from it, which the
    R-FRC-5 consistency check would report as an error; such a candle simply has no lower data.
    """
    step, lower_step = interval_duration(upper_interval), interval_duration(lower_interval)
    candles = lower.candles
    if step is None or lower_step is None or not candles:
        return lower
    first, end = candles[0].timestamp, candles[-1].timestamp + lower_step
    partial = [
        (c.timestamp, c.timestamp + step)
        for c in upper.candles
        if c.timestamp < first < c.timestamp + step or c.timestamp < end < c.timestamp + step
    ]
    if not partial:
        return lower
    kept = tuple(c for c in candles if not any(a <= c.timestamp < b for a, b in partial))
    return replace(lower, candles=kept)


__all__ = [
    "date_conflicts",
    "divides",
    "interval_files",
    "name_conflicts",
    "nearest_lower",
    "whole_upper_candles",
]
