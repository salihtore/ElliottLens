"""P33.2/P33.3: free labels (label format v2.4).

A pivot's price stays as drawn; the rule checks read the wick of its candle (the normalized
price). The difference is an ``LBL-PRICE`` note, not an error.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import multi_tf_fixtures as multi
import pytest
from fastapi.testclient import TestClient
from script_loader import load_script

from elliottlens.api.app import create_app
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.audit import audit_count
from elliottlens.labels.check import check_label_file
from elliottlens.labels.checks import LBL_PRICE

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
CONTRACT = ROOT / "docs" / "contracts" / "label_format.md"


def _doc() -> dict[str, Any]:
    doc: dict[str, Any] = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    doc["schema_version"] = 2
    return doc


def _write(tmp_path: Path, doc: dict[str, Any]) -> Path:
    shutil.copy(FIXTURES / f"{STEM}.csv", tmp_path / f"{STEM}.csv")
    path = tmp_path / f"{STEM}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _moved(doc: dict[str, Any], offset: float) -> dict[str, Any]:
    """``doc`` with every price drawn ``offset`` beyond its wick."""
    for count in doc["counts"]:
        for pivot in count["pivots"]:
            pivot["price"] += offset if pivot["kind"] == "H" else -offset
    return doc


# --- free price -----------------------------------------------------------------------------


def test_a_price_off_the_wick_is_a_note_and_stays_as_drawn(tmp_path: Path) -> None:
    doc = _doc()
    doc["counts"][0]["pivots"][3]["price"] = 127.25  # bar 18: high 125.5
    path = _write(tmp_path, doc)
    assert validate_label_file(path) == ()
    label_file = load_label_file(path)
    assert label_file.warnings == ()
    (note,) = label_file.infos
    assert (note.code, note.count_id, note.pivot_index, note.label) == (LBL_PRICE, "c1", 3, "3")
    assert "127.25" in note.message and "125.5" in note.message
    pivot = label_file.counts[0].pivots[3]
    assert (pivot.drawn_price, pivot.price, pivot.bar) == (127.25, 125.5, 18)


@pytest.mark.parametrize("offset", [0.3, 40.0, -0.2])
def test_the_audit_reads_the_wicks_not_the_drawn_prices(tmp_path: Path, offset: float) -> None:
    exact = load_label_file(FIXTURES / f"{STEM}.json")
    drawn = load_label_file(_write(tmp_path, _moved(_doc(), offset)))
    assert len(drawn.infos) == sum(len(c.pivots) for c in drawn.counts)
    for before, after in zip(exact.counts, drawn.counts, strict=True):
        assert audit_count(exact.series, before, key="k", base_scale=4) == audit_count(
            drawn.series, after, key="k", base_scale=4
        )


def test_prices_on_the_wick_have_no_note() -> None:
    label_file = load_label_file(FIXTURES / f"{STEM}.json")
    assert label_file.infos == ()
    for count in label_file.counts:
        assert all(p.drawn_price == p.price for p in count.pivots)


def test_each_count_is_normalized_on_its_own_timeframe(tmp_path: Path) -> None:
    """The 5m candle of bar 8 and the 1m candle of minute 43 have different lows."""
    doc = multi.unlinked()
    a1 = doc["counts"][1]
    candle = multi.LOWER_SERIES.candles[multi.A_BARS[0] + 1]
    a1["pivots"][0]["time"] = multi.iso(candle.timestamp)
    label_file = load_label_file(multi.write(tmp_path, doc))
    r1, a1_count = label_file.counts
    assert a1_count.pivots[0].price == candle.low
    assert r1.pivots[0].price == multi.UPPER_SERIES.candles[r1.pivots[0].bar].low
    assert a1_count.pivots[0].price != r1.pivots[0].price
    assert [n.count_id for n in label_file.infos] == ["a1"]


def test_alternation_is_judged_on_the_wicks(tmp_path: Path) -> None:
    """An H drawn below the next L is fine when the candles' wicks are in order."""
    doc = _doc()
    doc["counts"] = doc["counts"][:1]
    doc["counts"][0]["pivots"][1]["price"] = 90.0
    assert validate_label_file(_write(tmp_path, doc)) == ()


def test_the_time_is_not_free(tmp_path: Path) -> None:
    """Only the price is: a pivot is still the open time of a candle of its timeframe."""
    doc = multi.unlinked()
    doc["counts"][0]["pivots"][0]["time"] = "2026-01-01T00:42:00Z"  # inside the 5m candle 00:40
    (issue,) = validate_label_file(multi.write(tmp_path, doc))
    assert (issue.code, issue.count_id) == ("LBL-TIME", "r1")


# --- check, API, scripts --------------------------------------------------------------------


def test_check_lists_the_note_as_info(tmp_path: Path) -> None:
    doc = _moved(_doc(), 0.3)
    exact = check_label_file(_write(tmp_path, _doc()))
    check = check_label_file(_write(tmp_path, doc))
    notes = [i for i in check.items if i.severity == "info"]
    assert {i.code for i in notes} == {LBL_PRICE}
    assert len(notes) == 10
    assert [(i.label, i.leg_index) for i in notes[:3]] == [("0", 0), ("1", 0), ("2", 1)]
    # Nothing else changes: same errors and warnings, same ``ok``.
    assert [i for i in check.items if i.severity != "info"] == list(exact.items)
    assert check.ok == exact.ok


def test_labels_check_returns_the_info_severity(tmp_path: Path) -> None:
    body = {
        "label_file": _moved(_doc(), 0.3),
        "candles_csv": (FIXTURES / f"{STEM}.csv").read_text(encoding="utf-8"),
    }
    res = TestClient(create_app(store=InMemoryCountStore())).post("/labels/check", json=body)
    assert res.status_code == 200, res.text
    assert {i["severity"] for i in res.json()["issues"] if i["code"] == LBL_PRICE} == {"info"}


def test_scripts_show_the_notes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = _write(tmp_path, _moved(_doc(), 0.3))
    assert "Serbest fiyat: 10 pivot" in load_script("check_label").render_check(path)
    assert "Serbest fiyat" not in load_script("check_label").render_check(
        FIXTURES / f"{STEM}.json"
    )
    script = load_script("import_labels")
    assert script.main(["--dir", str(tmp_path), "--json"]) == 0
    (item,) = json.loads(capsys.readouterr().out)["files"]
    assert len(item["infos"]) == 10 and item["warnings"] == []


# --- contract -------------------------------------------------------------------------------


def test_contract_describes_the_free_price() -> None:
    text = CONTRACT.read_text(encoding="utf-8")
    assert "| `LBL-PRICE` | bilgi |" in text
    assert "normalize fiyat" in text
