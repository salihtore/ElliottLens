"""Lower timeframe data each gold label needs (P25.5; since P29.4
``docs/quality/P29_lower_tf_needs.json``, the frozen P25-P28 files are history).

crypto-chart fetches lower timeframe candles for a saved label with this list (its request
10, ``docs/elliottlens_requests.md``). For every label file: the lower interval
(``LOWER_INTERVAL_FOR``, crypto-chart's mapping; R-FRC-5 needs a proper divisor) and the time
range R-FRC-5 reads, i.e. every bar from the first to the last pivot of the file's counts
(each leg ends at a count pivot). P28.6 (human decision 2026-12-10): the range is widened on
both sides by the largest lower scale (N/2 lower candles, N = the label's automatic count
scale, R-PIV-5), so lower pivots near the ends can be found (R-PIV-1 needs that many
neighbours). P29.4 (human decision 2026-12-10): the widened range is rounded outwards to whole
upper candles that cover the whole margin; a partly covered upper candle would lack its high or
low and the import would reject the file (``LBL-LOWER``). This is a data-fetch convention, not
an Elliott rule. Without the rounding (``whole_bars=False``) the list is the frozen P28 file's,
without the margin (``margin=False``) the pivot range of the frozen P26 file. The ``LBL-SHORT-LEG``
legs (without lower data) are listed per count. Pure and deterministic; nothing is fetched.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from elliottlens.labels.goldset import GoldSet, discover_label_set
from elliottlens.labels.short_leg import SHORT_LEG_MIN_CANDLES, short_legs
from elliottlens.labels.types import LabelFile
from elliottlens.parser.lower_tf import check_intervals, interval_duration
from elliottlens.pivots.multiscale import fine_verification_scales
from elliottlens.pivots.scale_selection import select_pivot_scale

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


def margin_lower_candles(label_file: LabelFile) -> int:
    """P28.6: lower candles added on each side, the largest R-FRC-4 number of the auto N."""
    scales = fine_verification_scales(select_pivot_scale(label_file.analysis_series()))
    return max(scales, default=0)


def label_needs(
    json_name: str, label_file: LabelFile, *, margin: bool = True, whole_bars: bool = True
) -> dict[str, Any]:
    """The lower timeframe need of one label file (see the module docstring).

    ``margin=False``: the pivot range only (the frozen P26 condition, ``--ignore-lower``).
    ``whole_bars=False``: the margin without rounding (the frozen P28 condition). The range is
    that of the counts drawn on the file's ``interval``; a count on another timeframe (v2.4) has
    its own candles and lower data in ``candles_files``.
    """
    own = [c for c in label_file.counts if label_file.interval_of(c) == label_file.interval]
    pivots = [p for count in own for p in count.pivots]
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
        for count in own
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
    pad = margin_lower_candles(label_file) if margin else 0
    widening = lower_step * pad
    if whole_bars:
        # P29.4: ``first`` and ``end`` are upper candle boundaries, so whole upper steps keep
        # them on the grid; rounded up, they cover the whole margin.
        widening = step * -(-widening // step)
    first -= widening
    end += widening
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
    if margin:
        entry["margin_lower_candles"] = pad
    return entry


def lower_tf_needs(
    gold: GoldSet, *, margin: bool = True, whole_bars: bool = True
) -> dict[str, Any]:
    """The whole needs document of a gold set, in gold-set (file name) order.

    ``margin=False``: pivot ranges only, the frozen P26 file's condition.
    ``whole_bars=False``: the margin without rounding, the frozen P28 file's condition.
    """
    labels = []
    for entry in gold.entries:
        if entry.label_file is None:
            labels.append(
                {"json": entry.json_path.name, "reason": "içe aktarılamadı", "counts": []}
            )
            continue
        labels.append(
            label_needs(
                entry.json_path.name, entry.label_file, margin=margin, whole_bars=whole_bars
            )
        )
    range_text = (
        "start = first pivot candle open time; end = last pivot candle close time "
        "(exclusive); lower candles are every lower candle in [start, end)"
    )
    if margin:
        range_text = (
            "start = first pivot candle open time - margin; end = last pivot candle close "
            "time + margin (exclusive); margin = margin_lower_candles lower candles (the "
            "largest lower scale, N/2 of the label's auto N); lower candles are every lower "
            "candle in [start, end)"
        )
    if margin and whole_bars:
        range_text = (
            "start = first pivot candle open time - margin, rounded down to an upper candle "
            "open; end = last pivot candle close time + margin, rounded up to an upper candle "
            "close (exclusive); margin = margin_lower_candles lower candles (the largest lower "
            "scale, N/2 of the label's auto N); lower candles are every lower candle in "
            "[start, end), so every upper candle touched is covered completely"
        )
    return {
        "format_version": NEEDS_FORMAT_VERSION,
        "generated_by": "scripts/lower_tf_needs.py",
        "contract": "docs/contracts/label_format.md (v2.1: lower_interval, lower_candles_file)",
        "range": range_text,
        "short_leg_min_candles": SHORT_LEG_MIN_CANDLES,
        "lower_interval_for": dict(LOWER_INTERVAL_FOR),
        "labels": labels,
    }


def discover_without_lower(directory: str | Path) -> GoldSet:
    """The gold set as it was before lower timeframe data existed (P27, ``--ignore-lower``).

    Files are read without their lower CSVs (``discover_label_set(ignore_lower=True)``), and the
    lower CSVs this list names for them (``lower_candles_file`` of ``label_needs``, the names the
    backfill writes) are not listed as orphans either: in that condition they did not exist.
    Used to reproduce reports made before the backfill; new reports use the lower data.
    """
    gold = discover_label_set(directory, ignore_lower=True)
    # The names of every range (pivots only, P28.6 margin, P29.4 whole candles): a backfill may
    # have written any of them.
    named = {
        label_needs(
            entry.json_path.name, entry.label_file, margin=margin, whole_bars=whole_bars
        )["lower_candles_file"]
        for entry in gold.entries
        if entry.label_file is not None
        for margin, whole_bars in ((False, False), (True, False), (True, True))
    }
    orphans = tuple(path for path in gold.orphan_csvs if path.name not in named)
    return replace(gold, orphan_csvs=orphans)


__all__ = [
    "LOWER_INTERVAL_FOR",
    "NEEDS_FORMAT_VERSION",
    "discover_without_lower",
    "label_needs",
    "lower_tf_needs",
    "margin_lower_candles",
]
