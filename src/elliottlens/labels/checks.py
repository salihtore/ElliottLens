"""Pure contract checks for label files (docs/contracts/label_format.md, schema_version 1 and 2).

These checks bind hand-made pivots to candles and counts to each other. They never apply
Elliott rules (that is P17.3, via the existing validators).
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.types import STRUCTURE_LABELS, LabelIssue

# P17.1 (human spec): label price must equal the candle's high/low within this tolerance.
LABEL_PRICE_TOLERANCE: float = 1e-9


def parse_utc(text: str) -> datetime:
    """Parse a contract ``isoUtc`` timestamp (``YYYY-MM-DDTHH:MM:SSZ``)."""
    return datetime.fromisoformat(text)


def check_counts(
    doc: dict[str, Any], series: OHLCVSeries, file_name: str
) -> tuple[LabelIssue, ...]:
    """Check every count of a schema-valid document against its candles and each other.

    Args:
        doc: Parsed JSON document that already passed the JSON schema.
        series: Candles from ``candles_file``.
        file_name: Label file name used in issue locations.

    Returns:
        All issues found, in document order (empty when the file is valid).
    """
    bar_by_time = {candle.timestamp: index for index, candle in enumerate(series.candles)}
    issues: list[LabelIssue] = []
    seen: set[str] = set()
    for count in doc["counts"]:
        count_id = count["id"]
        if count_id in seen:
            issues.append(
                LabelIssue(file_name, "LBL-ID", f"sayım kimliği '{count_id}' yineleniyor", count_id)
            )
        seen.add(count_id)
        issues.extend(_check_count_pivots(count, series, bar_by_time, file_name))
    issues.extend(_check_parents(doc["counts"], file_name))
    return tuple(issues)


def _check_count_pivots(
    count: dict[str, Any],
    series: OHLCVSeries,
    bar_by_time: dict[datetime, int],
    file_name: str,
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

    for index, pivot in enumerate(pivots):
        bar = bar_by_time.get(times[index])
        if bar is None:
            issue("LBL-TIME", f"zaman {pivot['time']} mum dosyasında yok", index)
            continue
        candle = series.candles[bar]
        own, other = (
            (candle.high, candle.low) if pivot["kind"] == "H" else (candle.low, candle.high)
        )
        side = "high" if pivot["kind"] == "H" else "low"
        price = float(pivot["price"])
        if abs(price - own) <= LABEL_PRICE_TOLERANCE:
            continue
        if abs(price - other) <= LABEL_PRICE_TOLERANCE:
            issue(
                "LBL-KIND",
                f"kind {pivot['kind']} ama fiyat {price!r} mumun "
                f"{'low' if side == 'high' else 'high'} değeri ({other!r})",
                index,
            )
        else:
            issue(
                "LBL-PRICE",
                f"fiyat {price!r}, {pivot['time']} mumunun {side} değeri {own!r} ile eşit değil "
                f"(tolerans {LABEL_PRICE_TOLERANCE})",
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
        high, low = (cur, prev) if cur["kind"] == "H" else (prev, cur)
        if float(high["price"]) <= float(low["price"]):
            issue(
                "LBL-ALT",
                f"H pivotu ({float(high['price'])!r}) bitişik L pivotunun "
                f"({float(low['price'])!r}) üstünde değil",
                index,
            )
    return issues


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
        parent_pivots = parent["pivots"]
        if leg_end >= len(parent_pivots):
            parent_issue(
                f"üst sayım '{parent_id}' içinde {sequence[leg_end - 1]}→{parent_label} "
                "bacağının pivotları yok"
            )
            continue
        pivots = count["pivots"]
        if not pivots:
            continue
        start, end = parent_pivots[leg_end - 1], parent_pivots[leg_end]
        if pivots[0]["time"] != start["time"]:
            issues.append(
                LabelIssue(
                    file_name,
                    "LBL-ALIGN",
                    f"alt sayımın ilk pivotu {pivots[0]['time']}, üst bacağın "
                    f"({parent_id} {sequence[leg_end - 1]}→{parent_label}) başlangıcı "
                    f"{start['time']} ile eşleşmiyor",
                    count_id,
                    0,
                    pivots[0]["label"],
                )
            )
        complete = len(pivots) == len(STRUCTURE_LABELS[count["root_structure"]])
        if complete and pivots[-1]["time"] != end["time"]:
            last = len(pivots) - 1
            issues.append(
                LabelIssue(
                    file_name,
                    "LBL-ALIGN",
                    f"tam alt sayımın son pivotu {pivots[-1]['time']}, üst bacağın "
                    f"({parent_id} {sequence[leg_end - 1]}→{parent_label}) bitişi "
                    f"{end['time']} ile eşleşmiyor",
                    count_id,
                    last,
                    pivots[-1]["label"],
                )
            )
    return issues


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


__all__ = ["LABEL_PRICE_TOLERANCE", "check_counts", "parse_utc"]
