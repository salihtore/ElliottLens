"""P47 (R-UC-5): saving a drawing whose five-wave leg is not at its extremes is refused."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from script_loader import load_script

from elliottlens.api.app import create_app
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labels import validate_label_file

START = datetime(2026, 12, 18, tzinfo=UTC)
STEP = 4  # candles per leg
NAME = "SYNUSDT_5m_20261218T0000Z_20261218T0500Z"


def _time(bar: int) -> str:
    return f"{START + timedelta(minutes=5 * bar):%Y-%m-%dT%H:%M:%SZ}"


def _csv(prices: Sequence[float], spikes: dict[int, float] | None = None) -> str:
    """5m candles through ``prices``, one turning point every ``STEP`` candles.

    ``spikes``: bar -> its high.
    """
    path = [prices[0]]
    for a, b in pairwise(prices):
        path += [a + (b - a) * k / STEP for k in range(1, STEP + 1)]
    rows = ["timestamp,open,high,low,close,volume"]
    for i, p in enumerate(path):
        before = path[max(i - 1, 0)]
        high = (spikes or {}).get(i, max(before, p))
        rows.append(f"{_time(i)},{before},{high},{min(before, p)},{p},1.0")
    return "\n".join(rows) + "\n"


def _count(
    count_id: str,
    structure: str,
    points: Sequence[tuple[str, int, str]],
    parent: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """``points``: (label, turning point number, kind)."""
    return {
        "id": count_id, "root_structure": structure, "degree": None, "confidence": "mid",
        "is_primary": True,
        "parent_id": None if parent is None else parent[0],
        "parent_label": None if parent is None else parent[1],
        "pivots": [
            {"time": _time(turn * STEP), "price": 1.0, "kind": kind, "label": label}
            for label, turn, kind in points
        ],
        "note": "",
    }


def _check(csv: str, *counts: dict[str, Any]) -> tuple[bool, list[dict[str, Any]]]:
    """``ok`` and the R-UC-5 errors of ``POST /labels/check``."""
    doc = {
        "schema_version": 2, "symbol": "SYNUSDT", "interval": "5m", "candles_file": f"{NAME}.csv",
        "labeler": "synthetic", "created_at": "2026-12-19T00:00:00Z", "counts": list(counts),
    }
    client = TestClient(create_app(store=InMemoryCountStore()))
    answer = client.post("/labels/check", json={"label_file": doc, "candles_csv": csv})
    assert answer.status_code == 200, answer.text
    body = answer.json()
    errors = [i for i in body["issues"] if i["severity"] == "error"]
    assert {i["code"] for i in errors} <= {"R-UC-5"}, errors
    return body["ok"], errors


# 0=100, 1=104, 2=102, 3=110, then wave 4 = A 106, B 112, C 105, and wave 5.
RISE = (100.0, 104.0, 102.0, 110.0, 106.0, 112.0, 105.0)
IMPULSE = [("0", 0, "L"), ("1", 1, "H"), ("2", 2, "L"), ("3", 3, "H"), ("4", 6, "L"), ("5", 7, "H")]
FLAT_4 = _count("w4", "flat", [("0", 3, "H"), ("A", 4, "L"), ("B", 5, "H"), ("C", 6, "L")], ("c1", "4"))


def test_a_wrong_end_is_refused_with_the_real_extreme() -> None:
    simple = [("0", 0, "L"), ("1", 1, "H"), ("2", 2, "L"), ("3", 3, "H"), ("4", 4, "L"), ("5", 5, "H")]
    csv = _csv((100.0, 104.0, 102.0, 110.0, 106.0, 113.0), {18: 115.5})
    ok, (error,) = _check(csv, _count("c1", "impulse", simple))
    assert not ok
    assert (error["count_id"], error["label"], error["leg_index"]) == ("c1", "5", 4)
    # Bar 18 opens at 01:30 UTC = 04:30 UTC+3.
    for part in ("R-UC-5", "c1", "5 noktası", _time(18), "UTC+3 18.12.2026 04:30", "115.5"):
        assert part in error["message"]


def test_a_short_fifth_wave_is_refused() -> None:
    simple = [("0", 0, "L"), ("1", 1, "H"), ("2", 2, "L"), ("3", 3, "H"), ("4", 4, "L"), ("5", 5, "H")]
    ok, (error,) = _check(
        _csv((100.0, 104.0, 102.0, 110.0, 106.0, 109.0)), _count("c1", "impulse", simple)
    )
    assert not ok and "110" in error["message"]


def test_a_flat_fourth_may_pass_the_fifth() -> None:
    impulse = _count("c1", "impulse", IMPULSE)
    assert _check(_csv((*RISE, 111.0)), impulse, FLAT_4) == (True, [])
    # Wave 5 does not pass wave 3: no exception.
    for fifth in (109.0, 110.0):
        ok, (error,) = _check(_csv((*RISE, fifth)), impulse, FLAT_4)
        assert not ok and error["label"] == "5" and "112" in error["message"]


def test_without_the_flat_drawn_the_message_says_how_to_save_it() -> None:
    ok, (error,) = _check(_csv((*RISE, 111.0)), _count("c1", "impulse", IMPULSE))
    assert not ok and "iç sayımı olarak çizin" in error["message"]


def test_a_flat_after_the_fifth_may_pass_its_end() -> None:
    prices = (100.0, 104.0, 102.0, 110.0, 106.0, 113.0, 108.0, 115.0, 107.0)
    simple = [("0", 0, "L"), ("1", 1, "H"), ("2", 2, "L"), ("3", 3, "H"), ("4", 4, "L"), ("5", 5, "H")]
    flat = _count("f", "flat", [("0", 5, "H"), ("A", 6, "L"), ("B", 7, "H"), ("C", 8, "L")])
    assert _check(_csv(prices), _count("c1", "impulse", simple), flat) == (True, [])


def test_equal_wicks_and_three_wave_legs_are_saved() -> None:
    simple = [("0", 0, "L"), ("1", 1, "H"), ("2", 2, "L"), ("3", 3, "H"), ("4", 4, "L"), ("5", 5, "H")]
    csv = _csv((100.0, 104.0, 102.0, 110.0, 106.0, 113.0), {18: 113.0})
    assert _check(csv, _count("c1", "impulse", simple)) == (True, [])
    # A double zigzag is a three: a wick beyond the ends of W, X and Y is no error.
    three = [("0", 0, "L"), ("W", 1, "H"), ("X", 2, "L"), ("Y", 3, "H")]
    csv = _csv((100.0, 106.0, 103.0, 110.0), {2: 107.0, 10: 111.0})
    assert _check(csv, _count("c1", "double_zigzag", three)) == (True, [])
    # The same wicks in a zigzag: A and C need a five.
    zigzag = [(label, turn, kind) for (_, turn, kind), label in zip(three, "0ABC", strict=True)]
    ok, errors = _check(csv, _count("c1", "zigzag", zigzag))
    assert not ok and [e["label"] for e in errors] == ["A", "C"]


def test_a_stored_file_still_imports_and_the_script_reports_it(tmp_path: Path) -> None:
    import json

    simple = [("0", 0, "L"), ("1", 1, "H"), ("2", 2, "L"), ("3", 3, "H"), ("4", 4, "L"), ("5", 5, "H")]
    doc = {
        "schema_version": 2, "symbol": "SYNUSDT", "interval": "5m", "candles_file": f"{NAME}.csv",
        "labeler": "synthetic", "created_at": "2026-12-19T00:00:00Z",
        "counts": [_count("c1", "impulse", simple)],
    }
    csv = _csv((100.0, 104.0, 102.0, 110.0, 106.0, 109.0, 100.0))
    (tmp_path / f"{NAME}.csv").write_text(csv, encoding="utf-8")
    path = tmp_path / f"{NAME}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert validate_label_file(path) == ()
    text, ok = load_script("check_label").check_label(path)
    assert not ok and "R-UC-5: c1" in text
