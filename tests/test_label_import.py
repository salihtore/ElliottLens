"""P17.1: importer for hand-made label files (docs/contracts/label_format.md, schema_version 1)."""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from elliottlens.labels import (
    LabelFile,
    LabelImportError,
    LabelIssue,
    load_label_file,
    validate_label_file,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
CSV_NAME = f"{STEM}.csv"
JSON_NAME = f"{STEM}.json"


def _base_doc() -> dict[str, Any]:
    return json.loads((FIXTURES / JSON_NAME).read_text(encoding="utf-8"))


def _write(tmp_path: Path, doc: dict[str, Any], *, copy_csv: bool = True) -> Path:
    if copy_csv:
        shutil.copy(FIXTURES / CSV_NAME, tmp_path / CSV_NAME)
    path = tmp_path / JSON_NAME
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _codes(issues: tuple[LabelIssue, ...]) -> set[str]:
    return {issue.code for issue in issues}


def _only(issues: tuple[LabelIssue, ...], code: str) -> LabelIssue:
    matching = [issue for issue in issues if issue.code == code]
    assert matching, f"no {code} in {[str(i) for i in issues]}"
    return matching[0]


def test_valid_fixture_loads_with_bar_indices() -> None:
    label_file = load_label_file(FIXTURES / JSON_NAME)
    assert isinstance(label_file, LabelFile)
    assert label_file.symbol == "SYNUSDT"
    assert label_file.interval == "1h"
    assert len(label_file.series) == 32
    assert [c.id for c in label_file.counts] == ["c1", "c2"]
    impulse, zigzag = label_file.counts
    assert [p.bar for p in impulse.pivots] == [5, 8, 13, 18, 21, 25]
    assert [p.label for p in impulse.pivots] == ["0", "1", "2", "3", "4", "5"]
    assert [p.kind for p in impulse.pivots] == ["L", "H", "L", "H", "L", "H"]
    assert [p.bar for p in zigzag.pivots] == [8, 10, 11, 13]
    assert zigzag.parent_id == "c1"
    assert zigzag.parent_label == "2"
    assert impulse.root_structure == "impulse"
    assert validate_label_file(FIXTURES / JSON_NAME) == ()


def test_schema_violation_reports_count_and_pivot(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"][0]["pivots"][2]["bar_index"] = 13
    issues = validate_label_file(_write(tmp_path, doc))
    issue = _only(issues, "LBL-SCHEMA")
    assert issue.file == JSON_NAME
    assert issue.count_id == "c1"
    assert issue.pivot_index == 2
    assert "bar_index" in issue.message


def test_schema_version_must_be_supported(tmp_path: Path) -> None:
    # P18.3: the contract reads versions 1 and 2 (tests/test_label_format_v2.py); 3 is unknown.
    doc = _base_doc()
    doc["schema_version"] = 3
    issues = validate_label_file(_write(tmp_path, doc))
    assert "LBL-SCHEMA" in _codes(issues)
    with pytest.raises(LabelImportError) as exc:
        load_label_file(tmp_path / JSON_NAME)
    assert JSON_NAME in str(exc.value)
    assert "LBL-SCHEMA" in str(exc.value)


def test_missing_candles_file(tmp_path: Path) -> None:
    issues = validate_label_file(_write(tmp_path, _base_doc(), copy_csv=False))
    issue = _only(issues, "LBL-CANDLES")
    assert CSV_NAME in issue.message


def test_candles_header_must_match_contract(tmp_path: Path) -> None:
    path = _write(tmp_path, _base_doc())
    csv_path = tmp_path / CSV_NAME
    text = csv_path.read_text(encoding="utf-8")
    csv_path.write_text(text.replace("timestamp,", "time,", 1), encoding="utf-8")
    assert "LBL-CANDLES" in _codes(validate_label_file(path))


def test_unmatched_time_is_error(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"][0]["pivots"][3]["time"] = "2026-01-01T18:30:00Z"
    issues = validate_label_file(_write(tmp_path, doc))
    issue = _only(issues, "LBL-TIME")
    assert (issue.count_id, issue.pivot_index, issue.label) == ("c1", 3, "3")
    assert "2026-01-01T18:30:00Z" in issue.message


def test_price_off_the_bar_extreme_is_a_note(tmp_path: Path) -> None:
    # P33.2 (v2.4): the drawn price is free; the audit reads the bar's extreme (was: an error).
    doc = _base_doc()
    doc["counts"][0]["pivots"][1]["price"] = 110.0  # bar 8 high is 110.5
    path = _write(tmp_path, doc)
    assert validate_label_file(path) == ()
    label_file = load_label_file(path)
    issue = _only(label_file.infos, "LBL-PRICE")
    assert (issue.count_id, issue.pivot_index) == ("c1", 1)
    assert "110.5" in issue.message
    pivot = label_file.counts[0].pivots[1]
    assert (pivot.price, pivot.drawn_price) == (110.5, 110.0)


def test_price_within_tolerance_is_accepted(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"][0]["pivots"][1]["price"] = 110.5 + 1e-10
    assert validate_label_file(_write(tmp_path, doc)) == ()


def test_kind_inconsistent_with_price(tmp_path: Path) -> None:
    doc = _base_doc()
    pivot = doc["counts"][0]["pivots"][1]  # bar 8, H, high 110.5, low 109.5
    pivot["price"] = 109.5
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-KIND")
    assert (issue.count_id, issue.pivot_index) == ("c1", 1)


def test_consecutive_same_kind_is_error(tmp_path: Path) -> None:
    doc = _base_doc()
    pivot = doc["counts"][0]["pivots"][1]
    pivot["kind"] = "L"
    pivot["price"] = 109.5
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-ALT")
    assert issue.count_id == "c1"
    assert issue.pivot_index == 1


def test_high_below_previous_low_is_error(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"] = [
        {
            "id": "z1",
            "root_structure": "zigzag",
            "degree": "",
            "confidence": "low",
            "is_primary": True,
            "parent_id": None,
            "parent_label": None,
            "pivots": [
                {"time": "2026-01-02T01:00:00Z", "price": 129.5, "kind": "L", "label": "0"},
                {"time": "2026-01-02T07:00:00Z", "price": 120.5, "kind": "H", "label": "A"},
            ],
            "note": "",
        }
    ]
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-ALT")
    assert (issue.count_id, issue.pivot_index) == ("z1", 1)


def test_label_sequence_must_follow_structure(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"][0]["pivots"][2]["label"] = "3"
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-LABEL")
    assert (issue.count_id, issue.pivot_index) == ("c1", 2)


def test_pivots_must_be_chronological(tmp_path: Path) -> None:
    doc = _base_doc()
    pivots = doc["counts"][1]["pivots"]
    pivots[1]["time"], pivots[2]["time"] = pivots[2]["time"], pivots[1]["time"]
    issues = validate_label_file(_write(tmp_path, doc))
    issue = _only(issues, "LBL-ORDER")
    assert issue.count_id == "c2"


def test_duplicate_count_id(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"][1]["id"] = "c1"
    doc["counts"][1]["parent_id"] = None
    doc["counts"][1]["parent_label"] = None
    assert "LBL-ID" in _codes(validate_label_file(_write(tmp_path, doc)))


@pytest.mark.parametrize(
    ("parent_id", "parent_label"),
    [("nope", "2"), ("c1", "9"), ("c1", "0"), ("c1", None), ("c2", "B")],
)
def test_parent_link_errors(tmp_path: Path, parent_id: str, parent_label: str | None) -> None:
    doc = _base_doc()
    doc["counts"][1]["parent_id"] = parent_id
    doc["counts"][1]["parent_label"] = parent_label
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-PARENT")
    assert issue.count_id == "c2"


# P32.2: LBL-ALIGN became LBL-INNER-ENDS (same candle, kind and price at both ends of the leg).


def test_child_start_must_match_parent_leg_start(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"][1]["parent_label"] = "4"  # leg 3→4 starts at bar 18, child starts at bar 8
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-INNER-ENDS")
    assert issue.count_id == "c2"
    assert issue.pivot_index == 0


def test_complete_child_end_must_match_parent_leg_end(tmp_path: Path) -> None:
    doc = _base_doc()
    child = copy.deepcopy(doc["counts"][1])
    # Parent leg 1→2 ends at bar 13; move parent pivot 2 to bar 10 (low 104.5 → valid L).
    doc["counts"][0]["pivots"][2] = {
        "time": "2026-01-01T10:00:00Z",
        "price": 104.5,
        "kind": "L",
        "label": "2",
    }
    doc["counts"][1] = child
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-INNER-ENDS")
    assert issue.count_id == "c2"
    assert issue.pivot_index == 3


def test_incomplete_child_must_still_end_at_the_leg_end(tmp_path: Path) -> None:
    # P32.2 (v2.3): the inner count's last pivot is the leg's end, complete or not (was: an
    # incomplete child only had to match the leg start).
    doc = _base_doc()
    doc["counts"][1]["pivots"] = doc["counts"][1]["pivots"][:3]
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-INNER-ENDS")
    assert (issue.count_id, issue.pivot_index) == ("c2", 2)


def test_parent_leg_missing_is_error(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"][0]["pivots"] = doc["counts"][0]["pivots"][:2]  # only 0 1
    issue = _only(validate_label_file(_write(tmp_path, doc)), "LBL-PARENT")
    assert issue.count_id == "c2"


def test_all_errors_are_collected_with_readable_messages(tmp_path: Path) -> None:
    doc = _base_doc()
    doc["counts"][0]["pivots"][1]["price"] = 109.5  # H at the low of bar 8 (v2.4: not LBL-PRICE)
    doc["counts"][0]["pivots"][3]["time"] = "2026-01-01T18:30:00Z"
    issues = validate_label_file(_write(tmp_path, doc))
    assert {"LBL-KIND", "LBL-TIME"} <= _codes(issues)
    text = str(_only(issues, "LBL-KIND"))
    assert JSON_NAME in text and "c1" in text and "LBL-KIND" in text and "#1" in text
