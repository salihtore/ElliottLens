"""P33.3: an inner count's ends on a smaller timeframe than its parent (label format v2.4).

The first/last pivot of an inner count is the parent leg's start/end when its candle opens inside
the parent pivot's candle, ``[t, t + parent interval)``, and the kind is the same. The audit then
reads the parent's normalized price there, on the R-FRC-5 lower end: the earliest candle of that
range holding the extreme. The inner count's timeframe is the parent's or a smaller one.
"""

from __future__ import annotations

import copy
from datetime import timedelta
from pathlib import Path
from typing import Any

import multi_tf_fixtures as multi
import pytest

from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.nesting import LBL_INNER_ENDS, LBL_INNER_INTERVAL, check_inner_counts
from elliottlens.labels.types import WAVE_DEGREES, LabelCount, LabelFile

CONTRACT = Path(__file__).resolve().parent.parent / "docs" / "contracts" / "label_format.md"
START, END = multi.A_BARS[0], multi.A_BARS[-1]  # minutes 2 and 0 of their 5m candles


def _at(doc: dict[str, Any], index: int, bar: int, count: int = 1) -> dict[str, Any]:
    """``doc`` with pivot ``index`` of ``count`` drawn on 1m candle ``bar``, at its wick."""
    out = copy.deepcopy(doc)
    pivot = out["counts"][count]["pivots"][index]
    candle = multi.LOWER_SERIES.candles[bar]
    pivot["time"] = multi.iso(candle.timestamp)
    pivot["price"] = candle.high if pivot["kind"] == "H" else candle.low
    return out


def _load(folder: Path, doc: dict[str, Any]) -> tuple[LabelFile, LabelCount, LabelCount]:
    label_file = load_label_file(multi.write(folder, doc))
    parent, inner = label_file.counts[:2]
    return label_file, parent, inner


# --- the range ------------------------------------------------------------------------------


@pytest.mark.parametrize("minute", range(multi.PER_BAR))
def test_every_minute_of_the_parent_candle_is_the_same_point(minute: int, tmp_path: Path) -> None:
    first = START - START % multi.PER_BAR + minute
    last = END - END % multi.PER_BAR + minute
    doc = _at(_at(multi.document(), 0, first), 5, last)
    _, parent, inner = _load(tmp_path, doc)
    # The audit point is the same wherever it is drawn: parent price, the 1m extreme's candle.
    assert [p.bar for p in inner.pivots] == multi.A_BARS
    assert inner.pivots[0].price == parent.pivots[0].price
    assert inner.pivots[-1].price == parent.pivots[1].price
    assert inner.pivots[0].time == multi.LOWER_SERIES.candles[START].timestamp
    # The file's own point is kept.
    assert inner.pivots[0].drawn_time == multi.LOWER_SERIES.candles[first].timestamp
    assert inner.pivots[-1].drawn_time == multi.LOWER_SERIES.candles[last].timestamp


@pytest.mark.parametrize(
    ("index", "bar"),
    [
        (0, START - START % multi.PER_BAR - 1),  # the minute before the parent's candle
        (0, START - START % multi.PER_BAR + multi.PER_BAR),  # t + 5m: the next candle
        (5, END - END % multi.PER_BAR - 1),
        (5, END - END % multi.PER_BAR + multi.PER_BAR),
    ],
)
def test_outside_the_parent_candle_is_an_error(index: int, bar: int, tmp_path: Path) -> None:
    (issue,) = validate_label_file(multi.write(tmp_path, _at(multi.document(), index, bar)))
    assert (issue.code, issue.count_id, issue.pivot_index) == (LBL_INNER_ENDS, "a1", index)
    assert "5m" in issue.message


def test_the_other_kind_is_an_error() -> None:
    doc = multi.document()
    doc["counts"][1]["pivots"][0]["kind"] = "H"
    found, _ = check_inner_counts(doc["counts"], WAVE_DEGREES, "f.json", doc["interval"])
    assert [(i.code, i.pivot_index) for i in found] == [(LBL_INNER_ENDS, 0)]


def test_the_drawn_prices_are_not_compared(tmp_path: Path) -> None:
    label_file, parent, inner = _load(tmp_path, multi.document("free"))
    assert [p.price for p in (inner.pivots[0], inner.pivots[-1])] == [
        p.price for p in parent.pivots[:2]
    ]
    _, _, exact = _load(tmp_path, multi.document())
    assert [(p.bar, p.price) for p in inner.pivots] == [(p.bar, p.price) for p in exact.pivots]
    assert {i.code for i in label_file.infos} == {"LBL-PRICE"}


def test_inner_pivots_are_not_moved(tmp_path: Path) -> None:
    """Only the two ends are the parent's points; the pivots between stay on their candle."""
    doc = _at(multi.document(), 1, multi.A_BARS[1] + 1)
    _, _, inner = _load(tmp_path, doc)
    candle = multi.LOWER_SERIES.candles[multi.A_BARS[1] + 1]
    assert (inner.pivots[1].bar, inner.pivots[1].price) == (multi.A_BARS[1] + 1, candle.high)


def test_an_end_is_not_moved_past_its_neighbour(tmp_path: Path) -> None:
    """Wave 1 drawn at the minute of the extreme: the start stays on its drawn candle."""
    doc = _at(_at(_at(multi.document(), 0, START - 1), 1, START), 2, START + 1)
    _, parent, inner = _load(tmp_path, doc)
    assert (inner.pivots[0].bar, inner.pivots[1].bar) == (START - 1, START)
    assert inner.pivots[0].price == parent.pivots[0].price


def test_an_alternative_inner_count_is_bound_the_same_way(tmp_path: Path) -> None:
    doc = multi.document("free")
    doc["counts"][1]["is_primary"] = False
    _, _, inner = _load(tmp_path, doc)
    assert [p.bar for p in inner.pivots] == multi.A_BARS


# --- nesting below the inner count ----------------------------------------------------------


def _with_grandchild(doc: dict[str, Any]) -> dict[str, Any]:
    """``doc`` plus ``w1``, an inner count of ``a1``'s wave 1 on the same timeframe."""
    out = copy.deepcopy(doc)
    inner = out["counts"][1]
    grandchild = {
        **copy.deepcopy(inner),
        "id": "w1",
        "degree": "minuette",
        "parent_id": "a1",
        "parent_label": "1",
        "pivots": copy.deepcopy(inner["pivots"][:2]),
    }
    out["counts"].append(grandchild)
    return out


def test_a_grandchild_follows_its_parents_audit_point(tmp_path: Path) -> None:
    """Same timeframe as ``a1``: the same drawn candle, so the same audit point."""
    label_file = load_label_file(multi.write(tmp_path, _with_grandchild(multi.document("free"))))
    _, inner, grandchild = label_file.counts
    assert grandchild.pivots[0] == inner.pivots[0]
    assert grandchild.pivots[0].bar == START


def test_same_timeframe_needs_the_same_candle(tmp_path: Path) -> None:
    doc = _at(_with_grandchild(multi.document()), 0, START + 1, count=2)
    (issue,) = validate_label_file(multi.write(tmp_path, doc))
    assert (issue.code, issue.count_id) == (LBL_INNER_ENDS, "w1")


# --- LBL-INNER-INTERVAL ---------------------------------------------------------------------


def test_a_larger_inner_timeframe_is_an_error(tmp_path: Path) -> None:
    (issue,) = validate_label_file(multi.write(tmp_path, multi.larger_inner()))
    assert (issue.code, issue.count_id) == (LBL_INNER_INTERVAL, "a1")
    assert "5m" in issue.message and "1m" in issue.message


def test_an_unknown_duration_is_only_accepted_when_equal() -> None:
    doc = multi.document()
    parent, inner = doc["counts"]
    parent["interval"] = inner["interval"] = "1M"
    inner["pivots"][0]["time"] = parent["pivots"][0]["time"]
    inner["pivots"][-1]["time"] = parent["pivots"][1]["time"]
    assert check_inner_counts(doc["counts"], WAVE_DEGREES, "f.json", "5m")[0] == []
    inner["interval"] = "1d"
    found, _ = check_inner_counts(doc["counts"], WAVE_DEGREES, "f.json", "5m")
    assert [i.code for i in found] == [LBL_INNER_INTERVAL]


def test_the_wick_of_the_parent_decides_the_alternation(tmp_path: Path) -> None:
    """Wave 5's end drawn on a minute below wave 4 is still the parent's high (no LBL-ALT)."""
    low_minute = END + 2
    lower = multi.LOWER_SERIES.candles
    doc = _at(_at(_at(multi.document(), 5, low_minute), 4, END - 1), 3, END - 4)
    assert lower[END - 1].low > lower[low_minute].high  # else this proves nothing
    _, parent, inner = _load(tmp_path, doc)
    assert inner.pivots[-1].price == parent.pivots[1].price


def test_contract_describes_the_range() -> None:
    text = CONTRACT.read_text(encoding="utf-8")
    assert "[t, t + üst zaman dilimi)" in text
    assert f"| `{LBL_INNER_INTERVAL}` | hata |" in text


def test_fixture_candles_are_minutes() -> None:
    step = multi.LOWER_SERIES.candles[1].timestamp - multi.LOWER_SERIES.candles[0].timestamp
    assert step == timedelta(minutes=1)
