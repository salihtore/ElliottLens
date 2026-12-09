"""Lower timeframe data each gold label needs (P25.5; since P26.1
``docs/quality/P26_lower_tf_needs.json``, the frozen P25 file is history).

crypto-chart fetches lower timeframe candles for a saved label with this list (its request
10, ``docs/elliottlens_requests.md``). For every label file: the lower interval
(``LOWER_INTERVAL_FOR``, crypto-chart's mapping; R-FRC-5 needs a proper divisor) and the time
range R-FRC-5 reads, i.e. every bar from the first to the last pivot of the file's counts
(each leg ends at a count pivot). The ``LBL-SHORT-LEG`` legs (without lower data) are listed
per count. Pure and deterministic; nothing is fetched here.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from elliottlens.labels.goldset import GoldSet
from elliottlens.labels.short_leg import SHORT_LEG_MIN_CANDLES, short_legs
from elliottlens.labels.types import LabelFile
from elliottlens.parser.lower_tf import check_intervals, interval_duration

#: crypto-chart's lower timeframe per label interval (request 10); a data-fetch convention,
#: not an Elliott rule. Every value is a proper divisor of its key (R-FRC-5, tested).
#: P26.1: 1m -> 1s (human decision at the P25 gate).
LOWER_INTERVAL_FOR: dict[str, str] = {
    "1m": "1s",
    "5m": "1m",
    "15m": "5m",
    "1h": "5m",
    "4h": "15m",
    "1d": "1h",
}
NEEDS_FORMAT_VERSION = 1


def _iso(moment: datetime) -> str:
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def _compact(moment: datetime) -> str:
    return moment.strftime("%Y%m%dT%H%MZ")


def label_needs(json_name: str, label_file: LabelFile) -> dict[str, Any]:
    """The lower timeframe need of one label file (see the module docstring)."""
    pivots = [p for count in label_file.counts for p in count.pivots]
    first = min(p.time for p in pivots) if pivots else None
    last = max(p.time for p in pivots) if pivots else None
    step = interval_duration(label_file.interval)
    lower_interval = LOWER_INTERVAL_FOR.get(label_file.interval)
    counts = [
        {
            "id": count.id,
            "start": _iso(min(p.time for p in count.pivots)),
            "end_pivot": _iso(max(p.time for p in count.pivots)),
            "short_legs": [leg.label for leg in short_legs(label_file, count)],
        }
        for count in label_file.counts
        if count.pivots
    ]
    entry: dict[str, Any] = {
        "json": json_name,
        "symbol": label_file.symbol,
        "interval": label_file.interval,
        "lower_interval": None,
        "start": None,
        "end": None,
        "lower_candles": None,
        "lower_candles_file": None,
        "reason": None,
        "counts": counts,
    }
    if lower_interval is None:
        entry["reason"] = f"{label_file.interval} için alt zaman dilimi eşlemesi yok"
        return entry
    if first is None or last is None or step is None:
        entry["reason"] = "sayımlarda pivot yok"
        return entry
    _, lower_step = check_intervals(label_file.interval, lower_interval)
    end = last + step  # the last pivot bar closes here (exclusive)
    entry.update(
        lower_interval=lower_interval,
        start=_iso(first),
        end=_iso(end),
        lower_candles=(end - first) // lower_step,
        lower_candles_file=(
            f"{label_file.symbol}_{lower_interval}_{_compact(first)}_"
            f"{_compact(end - lower_step)}.csv"
        ),
    )
    return entry


def lower_tf_needs(gold: GoldSet) -> dict[str, Any]:
    """The whole needs document of a gold set, in gold-set (file name) order."""
    labels = []
    for entry in gold.entries:
        if entry.label_file is None:
            labels.append(
                {"json": entry.json_path.name, "reason": "içe aktarılamadı", "counts": []}
            )
            continue
        labels.append(label_needs(entry.json_path.name, entry.label_file))
    return {
        "format_version": NEEDS_FORMAT_VERSION,
        "generated_by": "scripts/lower_tf_needs.py",
        "contract": "docs/contracts/label_format.md (v2.1: lower_interval, lower_candles_file)",
        "range": (
            "start = first pivot candle open time; end = last pivot candle close time "
            "(exclusive); lower candles are every lower candle in [start, end)"
        ),
        "short_leg_min_candles": SHORT_LEG_MIN_CANDLES,
        "lower_interval_for": dict(LOWER_INTERVAL_FOR),
        "labels": labels,
    }


__all__ = ["LOWER_INTERVAL_FOR", "NEEDS_FORMAT_VERSION", "label_needs", "lower_tf_needs"]
