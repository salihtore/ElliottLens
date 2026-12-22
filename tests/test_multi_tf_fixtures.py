"""P33.5: the two-timeframe label files on disk and the LBL code -> case map of label format v2.4.

``tests/fixtures/labels/multi_tf/`` is ``tests/multi_tf_fixtures.py`` written out: a 5m zigzag
whose wave A has a 1m impulse as inner count, drawn exactly (``exact``) and by hand (``free``).
Every code the contract lists with a severity for the count and pivot checks (``LBL-INTERVAL``,
``LBL-CANDLES``, ``LBL-TIME``, ``LBL-BEYOND-LAST``, ``LBL-PRICE``, ``LBL-KIND``, ``LBL-ALT``)
has a positive and a negative case here; ``LBL-PARENT`` and ``LBL-INNER-*`` have theirs in
``tests/test_nested_fixtures.py``.
"""

from __future__ import annotations

import copy
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import multi_tf_fixtures as multi
import nested_fixtures as nested
import pytest

from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.check import check_label_file
from elliottlens.labels.goldset import discover_label_set

LABELS = Path(__file__).resolve().parent / "fixtures" / "labels"
CONTRACT = Path(__file__).resolve().parent.parent / "docs" / "contracts" / "label_format.md"


# --- the files ------------------------------------------------------------------------------


@pytest.mark.parametrize("interval", sorted(multi.SERIES))
def test_csv_files_are_the_generated_ones(interval: str) -> None:
    text = (multi.FOLDER / multi.csv_name(interval)).read_text(encoding="utf-8")
    assert text.replace("\r\n", "\n") == multi.csv_text(interval)


@pytest.mark.parametrize("scenario", multi.SCENARIOS)
def test_json_files_are_the_generated_ones(scenario: str) -> None:
    assert json.loads(multi.json_path(scenario).read_text(encoding="utf-8")) == multi.document(
        scenario
    )


def test_the_folder_is_a_clean_gold_set() -> None:
    gold = discover_label_set(multi.FOLDER)
    assert gold.ok and gold.orphan_csvs == ()
    assert [e.json_path for e in gold.entries] == [multi.json_path(s) for s in multi.SCENARIOS]


def test_both_drawings_are_judged_the_same() -> None:
    exact, free = (check_label_file(multi.json_path(s)) for s in multi.SCENARIOS)
    assert exact.ok and free.ok
    assert exact.legs == free.legs
    assert [i for i in free.items if i.severity != "info"] == list(exact.items)
    for a, b in zip(exact.counts, free.counts, strict=True):
        assert [(p.normalized_time, p.normalized_price) for p in a.pivots] == [
            (p.normalized_time, p.normalized_price) for p in b.pivots
        ]


# --- the old formats ------------------------------------------------------------------------

#: One file of every earlier format: v1, v2 without inner counts, v2.3 with inner counts.
OLD_FILES = {
    "v1": LABELS / "SYNUSDT_1h_20260101T0000Z_20260102T0700Z.json",
    "v2": nested.json_path("old_format"),
    "v2.3": nested.json_path("tree"),
}


@pytest.mark.parametrize("name", sorted(OLD_FILES))
def test_old_files_have_one_timeframe_and_no_notes(name: str) -> None:
    path = OLD_FILES[name]
    doc = json.loads(path.read_text(encoding="utf-8"))
    assert "candles_files" not in doc and not any("interval" in c for c in doc["counts"])
    label_file = load_label_file(path)
    assert label_file.other_intervals == () and label_file.infos == ()
    for count, drawn in zip(label_file.counts, doc["counts"], strict=True):
        assert label_file.interval_of(count) == doc["interval"]
        assert label_file.candles_of(count) == label_file.series
        assert label_file.lower_of(count) is None
        assert [p.price for p in count.pivots] == [p["price"] for p in drawn["pivots"]]
        assert all(p.time == p.drawn_time for p in count.pivots)


# --- LBL code -> case -----------------------------------------------------------------------


def _pivot(doc: dict[str, Any], index: int) -> dict[str, Any]:
    pivot: dict[str, Any] = doc["counts"][1]["pivots"][index]
    return pivot


def _no_csv_for_the_interval(doc: dict[str, Any]) -> None:
    del doc["candles_files"]["1m"]


def _csv_of_another_interval(doc: dict[str, Any]) -> None:
    doc["candles_files"]["1m"] = multi.csv_name("5m")


def _drawn_off_the_wick(doc: dict[str, Any]) -> None:
    _pivot(doc, 1)["price"] += 0.25


def _drawn_at_the_other_wick(doc: dict[str, Any]) -> None:
    _pivot(doc, 1)["price"] = multi.LOWER_SERIES.candles[multi.A_BARS[1]].low


def _high_below_the_low(doc: dict[str, Any]) -> None:
    # Wave 2's L drawn on a candle above wave 1's high.
    bar = multi.A_BARS[1] + 50
    candle = multi.LOWER_SERIES.candles[bar]
    assert candle.low > multi.LOWER_SERIES.candles[multi.A_BARS[1]].high
    _pivot(doc, 2).update(time=multi.iso(candle.timestamp), price=candle.low)


def _before_the_first_candle(doc: dict[str, Any]) -> None:
    _pivot(doc, 0)["time"] = "2025-12-31T23:59:00Z"


def _after_the_last_candle(doc: dict[str, Any]) -> None:
    _pivot(doc, 5)["time"] = "2026-01-01T05:50:00Z"


#: code -> (change of the ``exact`` file, severity of the finding).
CODE_CASES: dict[str, tuple[Callable[[dict[str, Any]], None], str]] = {
    "LBL-INTERVAL": (_no_csv_for_the_interval, "hata"),
    "LBL-CANDLES": (_csv_of_another_interval, "hata"),
    "LBL-TIME": (_before_the_first_candle, "hata"),
    "LBL-BEYOND-LAST": (_after_the_last_candle, "uyarı"),
    "LBL-PRICE": (_drawn_off_the_wick, "bilgi"),
    "LBL-KIND": (_drawn_at_the_other_wick, "hata"),
    "LBL-ALT": (_high_below_the_low, "hata"),
}
CODE_ROW = re.compile(r"^\| `(LBL-[A-Z-]+)` \| (hata|uyarı|bilgi) \|", re.MULTILINE)
CONTRACT_CODES = dict(CODE_ROW.findall(CONTRACT.read_text(encoding="utf-8")))
#: Codes of the contract's severity tables with their cases in another test file.
ELSEWHERE = {
    "LBL-SHORT-LEG": "test_label_lower_tf.py",
    "LBL-LOWER-TICK": "test_lower_tick.py",
    "LBL-PIVOT-SCALE": "test_label_pivot_scale.py",
    "LBL-DATES": "test_label_mixed_dates.py",
}


def test_every_contract_code_has_a_case() -> None:
    inner = {c for c in CONTRACT_CODES if c == "LBL-PARENT" or c.startswith("LBL-INNER-")}
    assert set(CONTRACT_CODES) - inner - set(ELSEWHERE) == set(CODE_CASES)
    for code, name in ELSEWHERE.items():
        assert code in (Path(__file__).parent / name).read_text(encoding="utf-8")


def _codes(path: Path, severity: str) -> list[str]:
    if severity == "bilgi":
        return [issue.code for issue in load_label_file(path).infos]
    if severity == "uyarı":
        return [issue.code for issue in load_label_file(path).warnings]
    return [issue.code for issue in validate_label_file(path)]


@pytest.mark.parametrize("code", sorted(CODE_CASES))
def test_code_case(code: str, tmp_path: Path) -> None:
    """The file as it is has no finding; one change of it has exactly this one."""
    change, severity = CODE_CASES[code]
    assert CONTRACT_CODES[code] == severity
    assert _codes(multi.json_path("exact"), severity) == []
    doc = copy.deepcopy(multi.document())
    change(doc)
    assert _codes(multi.write(tmp_path, doc), severity) == [code]
