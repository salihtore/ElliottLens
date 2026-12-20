"""P33.6 (human decisions 2026-12-19): pivots past the last candle, and the ``candles_csvs`` field.

A count with a pivot after the last candle of its timeframe cannot be bound to candles. The file
is not rejected: that count and its inner counts are left out of the audit with the
``LBL-BEYOND-LAST`` warning, and every other count is judged as if they were not in the file.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import multi_tf_fixtures as multi
from fastapi.testclient import TestClient
from script_loader import load_script

from elliottlens.api.app import create_app
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.check import check_label_file
from elliottlens.labels.checks import LBL_BEYOND_LAST

ROOT = Path(__file__).resolve().parent.parent
LABEL_CONTRACT = ROOT / "docs" / "contracts" / "label_format.md"
API_CONTRACT = ROOT / "docs" / "contracts" / "analysis_api.md"
#: The 5m CSV ends with the candle of 05:45, the 1m CSV with that of 05:49.
NEXT_5M = "2026-01-01T05:50:00Z"
NEXT_1M = "2026-01-01T05:50:00Z"


def _with_extra(**change: Any) -> dict[str, Any]:
    """The exact file plus ``c9``, an alternative copy of ``r1`` with its C at ``NEXT_5M``."""
    doc = copy.deepcopy(multi.document())
    extra = copy.deepcopy(doc["counts"][0])
    extra.update(id="c9", is_primary=False)
    extra["pivots"][3].update(time=NEXT_5M, **change)
    doc["counts"].append(extra)
    return doc


def _skipped(path: Path) -> list[tuple[str | None, str | None]]:
    warnings = load_label_file(path).warnings
    return [(w.count_id, w.label) for w in warnings if w.code == LBL_BEYOND_LAST]


def test_the_file_imports_and_only_that_count_is_left_out(tmp_path: Path) -> None:
    path = multi.write(tmp_path, _with_extra())
    assert validate_label_file(path) == ()
    assert [c.id for c in load_label_file(path).counts] == ["r1", "a1"]
    assert _skipped(path) == [("c9", "C")]
    check, plain = check_label_file(path), check_label_file(multi.json_path("exact"))
    assert check.ok
    assert (check.legs, check.counts) == (plain.legs, plain.counts)
    (item,) = [i for i in check.items if i.code == LBL_BEYOND_LAST]
    assert (item.severity, item.count_id, item.label, item.leg_index) == ("warning", "c9", "C", 2)
    assert NEXT_5M in item.message and "2026-01-01T05:45:00Z" in item.message
    assert [i for i in check.items if i != item] == list(plain.items)


def test_inner_counts_go_with_their_parent(tmp_path: Path) -> None:
    doc = copy.deepcopy(multi.document())
    doc["counts"][0]["pivots"][3]["time"] = NEXT_5M
    grandchild = copy.deepcopy(doc["counts"][1])
    grandchild.update(id="w1", parent_id="a1", parent_label="1", degree="minuette")
    doc["counts"].insert(0, grandchild)  # before its parent: the file's order does not matter
    path = multi.write(tmp_path, doc)
    assert _skipped(path) == [("w1", None), ("r1", "C"), ("a1", None)]
    check = check_label_file(path)
    assert check.ok and check.legs == () and check.counts == ()
    messages = {i.count_id: i.message for i in check.items}
    assert "'a1'" in messages["w1"] and "'r1'" in messages["a1"]


def test_the_parent_of_a_skipped_inner_count_is_judged(tmp_path: Path) -> None:
    """Only the 1m CSV stops early: ``a1`` is left out, the engine judges r1's wave A."""
    doc = copy.deepcopy(multi.document())
    path = multi.write(tmp_path, doc)
    csv_path = tmp_path / multi.csv_name("1m")
    lines = csv_path.read_text(encoding="utf-8").splitlines(keepends=True)
    csv_path.write_text("".join(lines[: 1 + 200]), encoding="utf-8")  # ends at 03:19
    assert _skipped(path) == [("a1", "5")]
    check = check_label_file(path, strict=True)
    assert {leg.count_id for leg in check.legs} == {"r1"}
    assert {leg.source for leg in check.legs} == {"engine"}


def test_other_times_without_a_candle_are_still_errors(tmp_path: Path) -> None:
    """Inside the last candle, or before the first one, is a misplaced pivot (``LBL-TIME``)."""
    for index, time in ((3, "2026-01-01T05:47:00Z"), (0, "2025-12-31T23:55:00Z")):
        doc = multi.unlinked()
        doc["counts"][0]["pivots"][index]["time"] = time
        (issue,) = validate_label_file(multi.write(tmp_path, doc))
        assert (issue.code, issue.count_id, issue.pivot_index) == ("LBL-TIME", "r1", index)


def test_errors_of_other_counts_still_reject_the_file(tmp_path: Path) -> None:
    doc = _with_extra()
    doc["counts"][1]["pivots"][5]["time"] = "2026-01-01T03:45:00Z"  # outside [03:40, 03:45)
    (issue,) = validate_label_file(multi.write(tmp_path, doc))
    assert (issue.code, issue.count_id) == ("LBL-INNER-ENDS", "a1")


def test_a_repeated_id_is_still_an_error(tmp_path: Path) -> None:
    doc = _with_extra()
    doc["counts"][2]["id"] = "r1"
    issues = validate_label_file(multi.write(tmp_path, doc))
    assert "LBL-ID" in {issue.code for issue in issues}


def test_scripts_show_the_skipped_count(tmp_path: Path) -> None:
    text = load_script("check_label").render_check(multi.write(tmp_path, _with_extra()))
    assert LBL_BEYOND_LAST in text and "Sayım MULTIUSDT" in text
    assert "#c9:" not in text


# --- POST /labels/check: candles_csvs --------------------------------------------------------


def _post(doc: dict[str, Any], **fields: Any) -> dict[str, Any]:
    body = {"label_file": doc, "candles_csv": multi.csv_text("5m"), **fields}
    res = TestClient(create_app(store=InMemoryCountStore())).post("/labels/check", json=body)
    assert res.status_code == 200, res.text
    out: dict[str, Any] = res.json()
    return out


def test_the_response_warns_about_the_skipped_count() -> None:
    body = _post(_with_extra(), candles_csvs={"1m": multi.csv_text("1m")})
    assert body["ok"] is True
    assert [c["count_id"] for c in body["counts"]] == ["r1", "a1"]
    codes = [(i["code"], i["severity"], i["count_id"]) for i in body["issues"]]
    assert (LBL_BEYOND_LAST, "warning", "c9") in codes


def test_candles_csvs_may_repeat_the_files_interval_and_name_others() -> None:
    """``candles_csv`` wins for the file's interval; an interval not in the file is ignored."""
    plain = _post(multi.document(), candles_csvs={"1m": multi.csv_text("1m")})
    extra = {"5m": "ignored", "15m": "ignored", "1m": multi.csv_text("1m")}
    assert _post(multi.document(), candles_csvs=extra) == plain


def test_the_lower_csv_may_come_in_either_field() -> None:
    doc = multi.document()
    doc.update(lower_interval="1m", lower_candles_file=multi.csv_name("1m"))
    in_map = _post(doc, candles_csvs={"1m": multi.csv_text("1m")})
    assert in_map["ok"] is True
    assert _post(doc, lower_candles_csv=multi.csv_text("1m")) == in_map


def test_contracts_fix_the_code_and_the_field() -> None:
    label, api = (p.read_text(encoding="utf-8") for p in (LABEL_CONTRACT, API_CONTRACT))
    assert f"| `{LBL_BEYOND_LAST}` | uyarı |" in label
    assert f"`{LBL_BEYOND_LAST}`" in api
    examples = [
        json.loads(part.split("```json")[1].split("```")[0])
        for part in api.split("<!-- example: LabelCheckRequest -->")[1:]
    ]
    (body,) = [example for example in examples if "candles_csvs" in example]
    names = body["label_file"]["candles_files"]
    assert set(body["candles_csvs"]) == set(names) - {body["label_file"]["interval"]}
