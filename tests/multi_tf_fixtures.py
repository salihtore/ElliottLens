"""P33: synthetic label files with counts on two timeframes (label format v2.4).

The rising zigzag of ``nested_fixtures`` (0-A-B-C, wave A an impulse two levels deep) on 1m
candles, and the same candles aggregated to 5m. The root ``r1`` is a 5m count (the file's
interval, so it has no ``interval``), ``a1`` is the 1m impulse inside its wave A.

Inside their 5m candles the 1m extremes of 0, A, B and C sit at minutes 2, 0, 1 and 3, so the 5m
pivot times differ from the 1m ones (``a1`` starts at 00:42, inside the 5m candle of 00:40).

Scenarios (written out as ``tests/fixtures/labels/multi_tf/MULTIUSDT_5m_{scenario}.json`` with
the two CSVs; ``tests/test_multi_tf_fixtures.py`` compares them with this module):

- ``exact``: every price is the candle's wick and ``a1``'s ends are the 1m extremes.
- ``free``: the same counts as drawn by hand: prices off the wicks, and ``a1``'s ends on another
  minute of the parent's 5m end candles (still the same points, v2.4).
"""

from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import nested_fixtures as nested
from label_helpers import T0, series_from_vertices

from elliottlens.data.schema import Candle, OHLCVSeries

SYMBOL = "MULTIUSDT"
UPPER, LOWER = "5m", "1m"
PER_BAR = 5
LEAD = 42  # 1m bar of the root's pivot 0
TAIL = 60  # falling 1m bars after C
FOLDER = Path(__file__).resolve().parent / "fixtures" / "labels" / "multi_tf"
SCENARIOS = ("exact", "free")


def _bar(position: int) -> int:
    """1m bar of the finest pivot ``position`` of ``nested_fixtures``."""
    return LEAD + (position - nested.MAJORS[0]) * nested.STEP


def _lower_series() -> OHLCVSeries:
    prices = nested._prices[:-1]
    vertices = [(0, prices[0])]
    vertices += [(_bar(i), price) for i, price in enumerate(prices) if i >= nested.MAJORS[0]]
    end = vertices[-1][0] + TAIL
    end += PER_BAR - 1 - end % PER_BAR  # whole 5m candles
    vertices.append((end, nested._prices[-1]))
    digits = nested.PRICE_DECIMALS
    return OHLCVSeries(
        candles=tuple(
            Candle(
                T0 + timedelta(minutes=i),
                round(c.open, digits),
                round(c.high, digits),
                round(c.low, digits),
                round(c.close, digits),
                c.volume,
            )
            for i, c in enumerate(series_from_vertices(vertices).candles)
        ),
        timeframe=LOWER,
    )


def _aggregate(series: OHLCVSeries) -> OHLCVSeries:
    chunks = [series.candles[i : i + PER_BAR] for i in range(0, len(series), PER_BAR)]
    return OHLCVSeries(
        candles=tuple(
            Candle(
                chunk[0].timestamp,
                chunk[0].open,
                max(c.high for c in chunk),
                min(c.low for c in chunk),
                chunk[-1].close,
                sum(c.volume for c in chunk),
            )
            for chunk in chunks
        ),
        timeframe=UPPER,
    )


LOWER_SERIES = _lower_series()
UPPER_SERIES = _aggregate(LOWER_SERIES)
SERIES = {UPPER: UPPER_SERIES, LOWER: LOWER_SERIES}
#: 1m bars of the root's 0, A, B, C and of the six pivots of wave A.
ROOT_BARS = [_bar(i) for i in nested.MAJORS]
A_BARS = [_bar(i) for i in nested.A_WAVES]


def iso(moment: datetime) -> str:
    """Contract ``isoUtc`` text."""
    return moment.strftime("%Y-%m-%dT%H:%M:%SZ")


def csv_name(interval: str) -> str:
    """``{SYMBOL}_{interval}_{start}_{end}.csv`` of the series of ``interval``."""
    candles = SERIES[interval].candles
    first, last = candles[0].timestamp, candles[-1].timestamp
    return f"{SYMBOL}_{interval}_{first:%Y%m%dT%H%MZ}_{last:%Y%m%dT%H%MZ}.csv"


JSON_NAME = csv_name(UPPER).replace(".csv", ".json")


def csv_text(interval: str) -> str:
    """The candle CSV of ``interval``."""
    rows = ["timestamp,open,high,low,close,volume"]
    rows.extend(
        f"{iso(c.timestamp)},"
        + ",".join(repr(float(v)) for v in (c.open, c.high, c.low, c.close, c.volume))
        for c in SERIES[interval].candles
    )
    return "\n".join(rows) + "\n"


def _count(
    count_id: str,
    structure: str,
    labels: str,
    interval: str,
    bars: list[int],
    degree: str,
    parent: tuple[str, str] | None = None,
) -> dict[str, Any]:
    series = SERIES[interval]
    pivots = []
    for n, (label, bar) in enumerate(zip(labels, bars, strict=True)):
        candle, kind = series.candles[bar], "LH"[n % 2]
        pivots.append(
            {
                "time": iso(candle.timestamp),
                "price": candle.high if kind == "H" else candle.low,
                "kind": kind,
                "label": label,
            }
        )
    doc: dict[str, Any] = {
        "id": count_id,
        "root_structure": structure,
        "degree": degree,
        "confidence": "mid",
        "is_primary": True,
        "parent_id": None if parent is None else parent[0],
        "parent_label": None if parent is None else parent[1],
        "pivots": pivots,
        "note": "",
    }
    if interval != UPPER:
        doc["interval"] = interval
    return doc


def _exact() -> dict[str, Any]:
    return {
        "schema_version": 2,
        "symbol": SYMBOL,
        "interval": UPPER,
        "candles_file": csv_name(UPPER),
        "candles_files": {UPPER: csv_name(UPPER), LOWER: csv_name(LOWER)},
        "labeler": "synthetic",
        "created_at": "2026-12-19T00:00:00Z",
        "counts": [
            _count("r1", "zigzag", "0ABC", UPPER, [b // PER_BAR for b in ROOT_BARS], "minor"),
            _count("a1", "impulse", "012345", LOWER, A_BARS, "minute", ("r1", "A")),
        ],
    }


#: ``free/``: how far every price is drawn beyond the wick (H above, L below).
FREE_OFFSET = 0.3
#: ``free/``: minutes ``a1``'s first and last pivot are drawn after the 1m extreme.
FREE_SHIFT = {0: -1, 5: 2}


def free(doc: dict[str, Any]) -> dict[str, Any]:
    """``doc`` as drawn by hand (see ``free/`` in the module docstring)."""
    out = copy.deepcopy(doc)
    for item in out["counts"]:
        for pivot in item["pivots"]:
            offset = FREE_OFFSET if pivot["kind"] == "H" else -FREE_OFFSET
            pivot["price"] = round(pivot["price"] + offset, nested.PRICE_DECIMALS)
    for index, minutes in FREE_SHIFT.items():
        moment = LOWER_SERIES.candles[A_BARS[index] + minutes].timestamp
        out["counts"][1]["pivots"][index]["time"] = iso(moment)
    return out


def document(scenario: str = "exact") -> dict[str, Any]:
    """The label JSON of ``scenario``."""
    return _exact() if scenario == "exact" else free(_exact())


def unlinked(doc: dict[str, Any] | None = None) -> dict[str, Any]:
    """``doc`` (default ``exact``) with ``a1`` as a second root: no inner count."""
    out = copy.deepcopy(document() if doc is None else doc)
    out["counts"][1].update(parent_id=None, parent_label=None)
    return out


def larger_inner() -> dict[str, Any]:
    """``r1`` drawn on 1m and ``a1`` (its pivots 0 and 1 only) on 5m: an inner count too large."""
    out = document()
    root, inner = out["counts"]
    root.update(_count("r1", "zigzag", "0ABC", LOWER, ROOT_BARS, "minor"))
    bars = [ROOT_BARS[0] // PER_BAR, ROOT_BARS[1] // PER_BAR]
    inner["pivots"] = _count("a1", "impulse", "01", UPPER, bars, "minute")["pivots"]
    del inner["interval"]
    return out


def write(
    folder: Path, doc: dict[str, Any] | None = None, *, csvs: dict[str, str] | None = None
) -> Path:
    """Write ``doc`` (default ``exact``) and the CSVs (``csvs``: changed texts) to ``folder``."""
    for interval in SERIES:
        text = (csvs or {}).get(interval, csv_text(interval))
        (folder / csv_name(interval)).write_text(text, encoding="utf-8", newline="")
    path = folder / JSON_NAME
    path.write_text(json.dumps(document() if doc is None else doc), encoding="utf-8")
    return path


def json_path(scenario: str) -> Path:
    """The label JSON file of ``scenario`` on disk."""
    return FOLDER / f"{SYMBOL}_{UPPER}_{scenario}.json"


def json_text(scenario: str) -> str:
    """The label JSON file text of ``scenario``."""
    return json.dumps(document(scenario), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":  # print a fixture file: <scenario> json | <scenario> <interval>
    import sys

    name, what = sys.argv[1], sys.argv[2]
    sys.stdout.write(json_text(name) if what == "json" else csv_text(what))
