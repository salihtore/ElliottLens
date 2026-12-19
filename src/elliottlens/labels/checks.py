"""Pure contract checks for label files (docs/contracts/label_format.md, schema_version 1 and 2).

These checks bind hand-made pivots to candles and counts to each other. They never apply
Elliott rules (that is P17.3, via the existing validators).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import datetime
from typing import Any

from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.labels.nesting import check_inner_counts, end_pairs, same_point
from elliottlens.labels.types import (
    LABEL_PRICE_TOLERANCE,
    STRUCTURE_LABELS,
    WAVE_DEGREES,
    LabelCount,
    LabelIssue,
)
from elliottlens.parser.lower_tf import interval_duration

#: Contract "Zaman dilimleri" (v2.4): no candle CSV for a count's timeframe.
LBL_INTERVAL = "LBL-INTERVAL"
#: Note (v2.4): a pivot is drawn off its candle's wick. An error before the free price (P33.2).
LBL_PRICE = "LBL-PRICE"
#: Warning (P33.6, human decision): a count with a pivot after the last candle of its timeframe,
#: or an inner count of one, is left out of the audit; the file is not rejected for it.
LBL_BEYOND_LAST = "LBL-BEYOND-LAST"


def parse_utc(text: str) -> datetime:
    """Parse a contract ``isoUtc`` timestamp (``YYYY-MM-DDTHH:MM:SSZ``)."""
    return datetime.fromisoformat(text)


def count_interval(count: Mapping[str, Any], file_interval: str) -> str:
    """The timeframe of a ``counts[]`` entry: its ``interval`` (v2.4) or the file's."""
    interval: str = count.get("interval") or file_interval
    return interval


def bars_by_time(series: OHLCVSeries) -> dict[datetime, int]:
    """Candle open time -> bar index of ``series``."""
    return {candle.timestamp: index for index, candle in enumerate(series.candles)}


def skip_beyond_last(
    doc: dict[str, Any],
    series_by_interval: Mapping[str, OHLCVSeries],
    file_name: str,
) -> tuple[dict[str, Any], tuple[LabelIssue, ...]]:
    """``doc`` without the counts that reach past the candles, and one warning for each.

    Left out: a count with a pivot at or after the end of the last candle of its own timeframe
    (there is no candle to read it on yet), and every inner count below it. Any other time
    without a candle (inside the last candle, in a gap, before the first one) stays an error
    (``LBL-TIME``). With a repeated id nothing is left out: the file is rejected (``LBL-ID``).
    Pure: ``doc`` is not changed.
    """
    counts: list[dict[str, Any]] = doc["counts"]
    ids = {count["id"] for count in counts}
    if len(ids) != len(counts):
        return doc, ()
    skipped: dict[str, LabelIssue] = {}
    for count in counts:
        interval = count_interval(count, doc["interval"])
        series = series_by_interval.get(interval)
        step = interval_duration(interval)
        if series is None or step is None or not series.candles:
            continue
        last = series.candles[-1].timestamp
        for index, pivot in enumerate(count["pivots"]):
            if parse_utc(pivot["time"]) >= last + step:
                skipped[count["id"]] = LabelIssue(
                    file_name,
                    LBL_BEYOND_LAST,
                    f"pivot zamanı {pivot['time']} son {interval} mumunun "
                    f"({last:%Y-%m-%dT%H:%M:%SZ}) ötesinde; sayım denetlenmedi",
                    count["id"],
                    index,
                    pivot["label"],
                )
                break
    grown = bool(skipped)
    while grown:
        grown = False
        for count in counts:
            if count["id"] not in skipped and count["parent_id"] in skipped:
                skipped[count["id"]] = LabelIssue(
                    file_name,
                    LBL_BEYOND_LAST,
                    f"üst sayım '{count['parent_id']}' denetlenmediği için iç sayım da "
                    "denetlenmedi",
                    count["id"],
                )
                grown = True
    if not skipped:
        return doc, ()
    kept = [count for count in counts if count["id"] not in skipped]
    warnings = tuple(skipped[count["id"]] for count in counts if count["id"] in skipped)
    return {**doc, "counts": kept}, warnings


def check_counts(
    doc: dict[str, Any],
    series: OHLCVSeries,
    file_name: str,
    other_series: Mapping[str, OHLCVSeries] | None = None,
) -> tuple[LabelIssue, ...]:
    """Check every count of a schema-valid document against its candles and each other.

    Args:
        doc: Parsed JSON document that already passed the JSON schema.
        series: Candles from ``candles_file`` (the file's ``interval``).
        file_name: Label file name used in issue locations.
        other_series: v2.4: interval -> candles of the file's other timeframes. A count is
            checked on the candles of its own ``interval``; one without candles is
            ``LBL-INTERVAL``.

    Returns:
        All issues found, in document order (empty when the file is valid).
    """
    by_interval = {**(other_series or {}), doc["interval"]: series}
    bars = {interval: bars_by_time(candles) for interval, candles in by_interval.items()}
    by_id: dict[str, dict[str, Any]] = {}
    for count in doc["counts"]:
        by_id.setdefault(count["id"], count)
    issues: list[LabelIssue] = []
    seen: set[str] = set()
    for count in doc["counts"]:
        count_id = count["id"]
        if count_id in seen:
            issues.append(
                LabelIssue(file_name, "LBL-ID", f"sayım kimliği '{count_id}' yineleniyor", count_id)
            )
        seen.add(count_id)
        interval = count_interval(count, doc["interval"])
        if interval not in by_interval:
            issues.append(
                LabelIssue(
                    file_name,
                    LBL_INTERVAL,
                    f"sayımın zaman dilimi {interval} için mum CSV'si yok "
                    f"(candles_files; bulunanlar: {', '.join(by_interval)})",
                    count_id,
                )
            )
            continue
        ends = _parent_ends(count, by_id, by_interval, bars, doc["interval"])
        issues.extend(
            _check_count_pivots(count, by_interval[interval], bars[interval], file_name, ends)
        )
    broken = {issue.count_id for issue in issues if issue.count_id is not None}
    issues.extend(_check_parents(doc["counts"], file_name))
    issues.extend(_check_inner(doc["counts"], file_name, broken, doc["interval"]))
    return tuple(issues)


def _parent_ends(
    count: dict[str, Any],
    by_id: Mapping[str, dict[str, Any]],
    by_interval: Mapping[str, OHLCVSeries],
    bars: Mapping[str, dict[datetime, int]],
    file_interval: str,
) -> dict[int, float]:
    """v2.4: pivot index -> wick of the parent pivot that end of an inner count stands for.

    A smaller timeframe's end may be drawn on any candle of the parent's; the audit reads the
    parent's price there. Ends that do not match are left out (``LBL-INNER-ENDS``).
    """
    parent = by_id.get(count["parent_id"])
    if parent is None:
        return {}
    pairs = end_pairs(count, parent)
    interval = count_interval(parent, file_interval)
    step = interval_duration(interval)
    if (
        pairs is None
        or step is None
        or interval not in by_interval
        or interval == count_interval(count, file_interval)
    ):
        return {}
    out: dict[int, float] = {}
    for index, target in pairs:
        pivot, end = count["pivots"][index], parent["pivots"][target]
        opened = parse_utc(end["time"])
        bar = bars[interval].get(opened)
        if (
            bar is not None
            and end["kind"] == pivot["kind"]
            and same_point(parse_utc(pivot["time"]), opened, step)
        ):
            out[index] = wick_price(by_interval[interval].candles[bar], end["kind"])
    return out


def _check_count_pivots(
    count: dict[str, Any],
    series: OHLCVSeries,
    bar_by_time: dict[datetime, int],
    file_name: str,
    parent_ends: Mapping[int, float],
) -> list[LabelIssue]:
    count_id = count["id"]
    pivots = count["pivots"]
    expected_labels = STRUCTURE_LABELS[count["root_structure"]]
    issues: list[LabelIssue] = []

    def issue(code: str, message: str, index: int) -> None:
        issues.append(LabelIssue(file_name, code, message, count_id, index, pivots[index]["label"]))

    if not pivots:
        issues.append(LabelIssue(file_name, "LBL-LABEL", "sayımda pivot yok", count_id))
        return issues

    for index, pivot in enumerate(pivots):
        if index < len(expected_labels) and pivot["label"] != expected_labels[index]:
            issue(
                "LBL-LABEL",
                f"{count['root_structure']} için {index}. etiket '{expected_labels[index]}' "
                f"olmalı, '{pivot['label']}' bulundu",
                index,
            )
            break

    times = [parse_utc(pivot["time"]) for pivot in pivots]
    for index in range(1, len(pivots)):
        if times[index] <= times[index - 1]:
            issue(
                "LBL-ORDER",
                f"pivot zamanı {pivots[index]['time']} önceki pivottan "
                f"({pivots[index - 1]['time']}) sonra değil",
                index,
            )

    # v2.4: the candles' wicks (normalized prices) are compared below, not the drawn prices.
    prices = [float(pivot["price"]) for pivot in pivots]
    for index, pivot in enumerate(pivots):
        bar = bar_by_time.get(times[index])
        if bar is None:
            issue("LBL-TIME", f"zaman {pivot['time']} mum dosyasında yok", index)
            continue
        candle, kind = series.candles[bar], pivot["kind"]
        price, own = prices[index], wick_price(candle, kind)
        other = wick_price(candle, "L" if kind == "H" else "H")
        prices[index] = parent_ends.get(index, own)
        if not _same_price(price, own) and _same_price(price, other):
            issue(
                "LBL-KIND",
                f"kind {kind} ama fiyat {price!r} mumun "
                f"{'low' if kind == 'H' else 'high'} değeri ({other!r})",
                index,
            )

    for index in range(1, len(pivots)):
        prev, cur = pivots[index - 1], pivots[index]
        if prev["kind"] == cur["kind"]:
            issue(
                "LBL-ALT",
                f"ardışık iki pivot aynı türde ({prev['kind']}-{cur['kind']}); H/L sırası bozuk",
                index,
            )
            continue
        high, low = (index, index - 1) if cur["kind"] == "H" else (index - 1, index)
        if prices[high] <= prices[low]:
            issue(
                "LBL-ALT",
                f"H pivotu ({prices[high]!r}) bitişik L pivotunun ({prices[low]!r}) üstünde değil",
                index,
            )
    return issues


def wick_price(candle: Candle, kind: str) -> float:
    """The normalized price of a pivot on ``candle``: its high (``H``) or low (``L``), R-MEAS-1."""
    return candle.high if kind == "H" else candle.low


def _same_price(a: float, b: float) -> bool:
    return abs(a - b) <= LABEL_PRICE_TOLERANCE


def free_price_notes(counts: Sequence[LabelCount], file_name: str) -> tuple[LabelIssue, ...]:
    """v2.4: an ``LBL-PRICE`` note for every pivot drawn off its wick; never an error.

    The price on file stays as drawn; the rule checks read the normalized price.
    """
    return tuple(
        LabelIssue(
            file_name,
            LBL_PRICE,
            f"çizilen fiyat {pivot.drawn_price!r}; denetim mumun "
            f"{'high' if pivot.kind == 'H' else 'low'} değerini kullanır ({pivot.price!r})",
            count.id,
            index,
            pivot.label,
        )
        for count in counts
        for index, pivot in enumerate(count.pivots)
        if pivot.drawn_price is not None and not _same_price(pivot.drawn_price, pivot.price)
    )


def _check_parents(counts: list[dict[str, Any]], file_name: str) -> list[LabelIssue]:
    by_id: dict[str, dict[str, Any]] = {}
    for count in counts:
        by_id.setdefault(count["id"], count)
    issues: list[LabelIssue] = []
    for count in counts:
        parent_id = count["parent_id"]
        if parent_id is None:
            continue
        count_id = count["id"]

        def parent_issue(message: str, count_id: str = count_id) -> None:
            issues.append(LabelIssue(file_name, "LBL-PARENT", message, count_id))

        parent_label = count["parent_label"]
        if parent_label is None:
            parent_issue(f"parent_id '{parent_id}' var ama parent_label null")
            continue
        if parent_id == count_id:
            parent_issue("sayım kendisinin alt sayımı olamaz")
            continue
        parent = by_id.get(parent_id)
        if parent is None:
            parent_issue(f"üst sayım '{parent_id}' dosyada yok")
            continue
        if _has_cycle(count_id, by_id):
            parent_issue("parent_id zinciri döngüsel")
            continue
        sequence = STRUCTURE_LABELS[parent["root_structure"]]
        if parent_label not in sequence[1:]:
            parent_issue(
                f"parent_label '{parent_label}' {parent['root_structure']} için bir bacak "
                f"bitişi değil (geçerli: {', '.join(sequence[1:])})"
            )
            continue
        leg_end = sequence.index(parent_label)
        if leg_end >= len(parent["pivots"]):
            parent_issue(
                f"üst sayım '{parent_id}' içinde {sequence[leg_end - 1]}→{parent_label} "
                "bacağının pivotları yok"
            )
    return issues


def _check_inner(
    counts: list[dict[str, Any]], file_name: str, broken: set[str], file_interval: str
) -> list[LabelIssue]:
    """P32.2 (v2.3): ``LBL-INNER-*`` errors (ends, degree, one primary per leg, placement).

    Replaces the old LBL-ALIGN start/end time check. An inner count whose own pivots or whose
    parent's pivots already failed a pivot check (``broken``) is not reported again: its ends
    would only repeat that error.
    """
    parent_of = {count["id"]: count["parent_id"] for count in counts}
    return [
        issue
        for issue in check_inner_counts(counts, WAVE_DEGREES, file_name, file_interval)[0]
        if issue.count_id not in broken and parent_of.get(issue.count_id or "") not in broken
    ]


def _has_cycle(count_id: str, by_id: dict[str, dict[str, Any]]) -> bool:
    visited: set[str] = set()
    current: str | None = count_id
    while current is not None:
        if current in visited:
            return True
        visited.add(current)
        node = by_id.get(current)
        current = None if node is None else node["parent_id"]
    return False


__all__ = [
    "LABEL_PRICE_TOLERANCE",
    "LBL_BEYOND_LAST",
    "LBL_INTERVAL",
    "LBL_PRICE",
    "bars_by_time",
    "check_counts",
    "count_interval",
    "free_price_notes",
    "parse_utc",
    "skip_beyond_last",
    "wick_price",
]
