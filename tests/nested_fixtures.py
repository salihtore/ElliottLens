"""P32.4: synthetic nested label fixtures (label format v2.3 inner counts).

One rising series, a zigzag 0-A-B-C whose wave A is an impulse two levels deep (each of its five
waves subdivides again), B and C one level deep. With the parser's depth budget the engine does
not verify leg A on its own; a hand-made inner count of A does (P32.3).

The files under ``tests/fixtures/labels/nested/`` are these documents written out; a test keeps
them equal (``tests/test_nested_fixtures.py``):

- ``tree/``: one file, three count trees on the same pivots:
  - ``r1`` (primary): A labelled by ``a1`` (impulse), whose wave 3 is labelled by ``w1``
    (impulse): two valid levels.
  - ``r2``: A labelled by ``a2`` (impulse, no inner count): one valid level.
  - ``r3``: A labelled by ``d3``, the same pivots as a diagonal: wave 4 does not enter wave 1
    (R-DIA-7), so ``d3`` is invalid and leg A of ``r3`` is not verified.
- ``old_format/``: a zigzag alone, no inner count (a file written before v2.3), on the small
  P17 zigzag series of ``label_helpers``.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any

from fractal_fixtures import subdivide
from label_helpers import (
    T0,
    ZIGZAG_POINTS,
    ZIGZAG_VERTICES,
    make_count,
    series_from_vertices,
)

from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.labels import LabelCount

STEP = 2  # bars between two finest pivots
BASE_SCALE = 4
SUB_KINDS = {"5": "53535", "3": "535"}
SYMBOL = "NESTUSDT"
INTERVAL = "1h"
FOLDER = Path(__file__).resolve().parent / "fixtures" / "labels" / "nested"
SCENARIOS = ("tree", "old_format")


def _expand(start: float, end: float, kind: str, depth: int) -> list[float]:
    """Interior + end prices of a ``kind`` (``"5"`` motive, ``"3"`` corrective) leg."""
    points = subdivide(start, end, kind)
    if depth <= 1:
        return points
    out: list[float] = []
    starts = [start, *points[:-1]]
    for a, b, sub in zip(starts, points, SUB_KINDS[kind], strict=True):
        out.extend(_expand(a, b, sub, depth - 1))
    return out


def _leaves(kind: str, depth: int) -> int:
    """Finest legs of a ``kind`` leg subdivided ``depth`` levels."""
    if depth == 0:
        return 1
    return sum(_leaves(sub, depth - 1) for sub in SUB_KINDS[kind])


# Zigzag 0=100 -> A=130 -> B=118 -> C=145; A two levels below its five waves.
LEGS = ((100.0, 130.0, "5", 3), (130.0, 118.0, "3", 2), (118.0, 145.0, "5", 2))
_prices = [112.0, 100.0]
MAJORS = [1]
for _a, _b, _kind, _depth in LEGS:
    _prices.extend(_expand(_a, _b, _kind, _depth))
    MAJORS.append(len(_prices) - 1)
_prices.append(125.0)
PRICE_DECIMALS = 6  # the CSV keeps every price exactly (short, readable fixture)
SERIES: OHLCVSeries = OHLCVSeries(
    candles=tuple(
        Candle(
            c.timestamp,
            round(c.open, PRICE_DECIMALS),
            round(c.high, PRICE_DECIMALS),
            round(c.low, PRICE_DECIMALS),
            round(c.close, PRICE_DECIMALS),
            c.volume,
        )
        for c in series_from_vertices([(i * STEP, p) for i, p in enumerate(_prices)]).candles
    )
)

A_WAVES = [MAJORS[0]]
for _kind in SUB_KINDS["5"]:
    A_WAVES.append(A_WAVES[-1] + _leaves(_kind, 2))
W3_WAVES = [A_WAVES[2]]
for _kind in SUB_KINDS["5"]:
    W3_WAVES.append(W3_WAVES[-1] + _leaves(_kind, 1))


def count(structure: str, labels: str, positions: list[int], count_id: str) -> LabelCount:
    """A count on the series; every count here starts on a low (the series rises)."""
    kinds = "LH" * 3
    points = [(lab, i * STEP, kinds[n]) for n, (lab, i) in enumerate(zip(labels, positions, strict=True))]
    return make_count(SERIES, structure, points, count_id)


def zigzag(count_id: str) -> LabelCount:
    """The root zigzag 0-A-B-C."""
    return replace(count("zigzag", "0ABC", MAJORS, count_id), degree="minor")


def inner_a(count_id: str, parent_id: str, structure: str = "impulse") -> LabelCount:
    """An inner count of the root's wave A."""
    inner = count(structure, "012345", A_WAVES, count_id)
    return replace(inner, parent_id=parent_id, parent_label="A", degree="minute")


def inner_w3(count_id: str, parent_id: str, structure: str = "impulse") -> LabelCount:
    """An inner count of wave 3 of the inner count of A."""
    inner = count(structure, "012345", W3_WAVES, count_id)
    return replace(inner, parent_id=parent_id, parent_label="3", degree="minuette")


def tree_counts() -> tuple[LabelCount, ...]:
    """The counts of ``tree/`` (see the module docstring)."""
    return (
        zigzag("r1"),
        inner_a("a1", "r1"),
        inner_w3("w1", "a1"),
        replace(zigzag("r2"), is_primary=False),
        inner_a("a2", "r2"),
        replace(zigzag("r3"), is_primary=False),
        inner_a("d3", "r3", "diagonal"),
    )


OLD_SERIES: OHLCVSeries = series_from_vertices(ZIGZAG_VERTICES)


def old_format_counts() -> tuple[LabelCount, ...]:
    """The counts of ``old_format/``: a zigzag alone, on the small P17 zigzag series."""
    return (replace(make_count(OLD_SERIES, "zigzag", ZIGZAG_POINTS, "c1"), degree="minor"),)


def series_of(scenario: str) -> OHLCVSeries:
    """The candles of ``scenario``."""
    return SERIES if scenario == "tree" else OLD_SERIES


def _time(bar: int) -> str:
    return (T0 + timedelta(hours=bar)).strftime("%Y-%m-%dT%H:%M:%SZ")


def stem(scenario: str) -> str:
    """``{SYMBOL}_{interval}_{start}_{end}`` of the scenario's series."""
    candles = series_of(scenario).candles
    first, last = candles[0].timestamp, candles[-1].timestamp
    return f"{SYMBOL}_{INTERVAL}_{first:%Y%m%dT%H%MZ}_{last:%Y%m%dT%H%MZ}"


def csv_text(scenario: str) -> str:
    """The candle CSV of ``scenario``."""
    rows = ["timestamp,open,high,low,close,volume"]
    rows.extend(
        f"{_time(i)},"
        + ",".join(repr(float(v)) for v in (c.open, c.high, c.low, c.close, c.volume))
        for i, c in enumerate(series_of(scenario).candles)
    )
    return "\n".join(rows) + "\n"


def _count_doc(item: LabelCount) -> dict[str, Any]:
    return {
        "id": item.id,
        "root_structure": item.root_structure,
        "degree": item.degree,
        "confidence": item.confidence,
        "is_primary": item.is_primary,
        "parent_id": item.parent_id,
        "parent_label": item.parent_label,
        "pivots": [
            {"time": _time(p.bar), "price": p.price, "kind": p.kind, "label": p.label}
            for p in item.pivots
        ],
        "note": item.note,
    }


def document(scenario: str) -> dict[str, Any]:
    """The label JSON of ``scenario`` (``tree`` or ``old_format``)."""
    counts = tree_counts() if scenario == "tree" else old_format_counts()
    return {
        "schema_version": 2,
        "symbol": SYMBOL,
        "interval": INTERVAL,
        "candles_file": f"{stem(scenario)}.csv",
        "labeler": "synthetic",
        "created_at": "2026-12-18T00:00:00Z",
        "counts": [_count_doc(c) for c in counts],
    }


def json_text(scenario: str) -> str:
    """The label JSON file text of ``scenario``."""
    return json.dumps(document(scenario), indent=2, ensure_ascii=False) + "\n"


def json_path(scenario: str) -> Path:
    """The fixture JSON of ``scenario`` on disk."""
    return FOLDER / scenario / f"{stem(scenario)}.json"


def csv_path(scenario: str) -> Path:
    """The fixture CSV of ``scenario`` on disk."""
    return FOLDER / scenario / f"{stem(scenario)}.csv"


if __name__ == "__main__":  # print a file to copy into the fixture folder: <scenario> csv|json
    import sys

    name, kind = sys.argv[1], sys.argv[2]
    sys.stdout.write(csv_text(name) if kind == "csv" else json_text(name))
