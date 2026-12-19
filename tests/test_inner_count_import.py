"""P32.2: import checks of inner counts (label format v2.3, ``LBL-INNER-*`` codes).

An inner count (``parent_id`` + ``parent_label``) must start and end at the parent leg's two
pivots (same candle and kind), be exactly one degree lower (``null`` on either side:
warning only, P32 decision 3), be the only primary inner count of that leg (decision 2) and have
a structure that the rules permit in that position. ``LBL-PARENT`` keeps reporting a missing
parent, a missing leg, a self link and a cycle. Nesting depth is unlimited.
"""

from __future__ import annotations

import copy
import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.importer import WAVE_DEGREES
from elliottlens.labels.nesting import (
    INNER_ERROR_CODES,
    LBL_INNER_DEGREE,
    LBL_INNER_DEGREE_UNKNOWN,
    LBL_INNER_DUPLICATE,
    LBL_INNER_ENDS,
    LBL_INNER_STRUCTURE,
    check_inner_counts,
    degree_below,
)
from elliottlens.labels.types import STRUCTURE_LABELS

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
CONTRACT = ROOT / "docs" / "contracts" / "label_format.md"


# --- pure documents -------------------------------------------------------------------------


def _count(
    count_id: str,
    structure: str,
    *,
    degree: str | None = "minor",
    parent: tuple[str, str] | None = None,
    primary: bool = True,
    start: int = 0,
    pivots: int | None = None,
) -> dict[str, Any]:
    """A count whose pivot ``i`` sits at hour ``start + i`` (prices only need to alternate)."""
    labels = STRUCTURE_LABELS[structure]
    n = len(labels) if pivots is None else pivots
    first_kind = "L"
    out = []
    for i in range(n):
        kind = first_kind if i % 2 == 0 else ("H" if first_kind == "L" else "L")
        out.append(
            {
                "time": f"T{start + i:04d}",
                "price": 100.0 + (start + i) + (10 if kind == "H" else 0),
                "kind": kind,
                "label": labels[i],
            }
        )
    return {
        "id": count_id,
        "root_structure": structure,
        "degree": degree,
        "confidence": "mid",
        "is_primary": primary,
        "parent_id": None if parent is None else parent[0],
        "parent_label": None if parent is None else parent[1],
        "pivots": out,
        "note": "",
    }


def _inner(
    parent: dict[str, Any],
    leg: str,
    structure: str,
    count_id: str = "i",
    *,
    degree: str | None = None,
    primary: bool = True,
) -> dict[str, Any]:
    """An inner count of ``parent``'s leg ``leg`` whose two ends are that leg's pivots."""
    labels = STRUCTURE_LABELS[parent["root_structure"]]
    end = labels.index(leg)
    a, b = parent["pivots"][end - 1], parent["pivots"][end]
    if degree is None and parent["degree"] is not None:
        degree = degree_below(parent["degree"], WAVE_DEGREES)
    child = _count(count_id, structure, degree=degree, parent=(parent["id"], leg), primary=primary)
    child["pivots"][0] = {**a, "label": "0"}
    child["pivots"][-1] = {**b, "label": STRUCTURE_LABELS[structure][-1]}
    return child


def _check(*counts: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors, warnings = check_inner_counts(list(counts), WAVE_DEGREES, "f.json")
    return [e.code for e in errors], [w.code for w in warnings]


def _errors(*counts: dict[str, Any]) -> list[str]:
    return _check(*counts)[0]


# --- LBL-INNER-ENDS -------------------------------------------------------------------------


def test_inner_count_on_the_leg_ends_is_accepted() -> None:
    parent = _count("p", "impulse")
    assert _check(parent, _inner(parent, "2", "zigzag")) == ([], [])


def test_inner_start_on_another_candle_is_an_error() -> None:
    parent = _count("p", "impulse")
    child = _inner(parent, "2", "zigzag")
    child["pivots"][0]["time"] = "T0099"
    (error,), _ = check_inner_counts([parent, child], WAVE_DEGREES, "f.json")
    assert (error.code, error.pivot_index) == (LBL_INNER_ENDS, 0)


def test_inner_end_drawn_at_another_price_is_the_same_point() -> None:
    # P33.2 (v2.4): the drawn price is free; same candle and kind = same wick (was: an error).
    parent = _count("p", "impulse")
    child = _inner(parent, "2", "zigzag")
    child["pivots"][-1]["price"] += 0.5
    assert _errors(parent, child) == []


def test_inner_end_of_the_other_kind_is_an_error() -> None:
    parent = _count("p", "impulse")
    child = _inner(parent, "2", "zigzag")
    child["pivots"][-1]["kind"] = "H" if child["pivots"][-1]["kind"] == "L" else "L"
    (error,), _ = check_inner_counts([parent, child], WAVE_DEGREES, "f.json")
    assert (error.code, error.pivot_index) == (LBL_INNER_ENDS, 3)


def test_incomplete_inner_count_does_not_reach_the_leg_end() -> None:
    parent = _count("p", "impulse")
    child = _inner(parent, "2", "zigzag")
    child["pivots"] = child["pivots"][:2]
    assert _errors(parent, child) == [LBL_INNER_ENDS]


# --- LBL-INNER-DEGREE / LBL-INNER-DEGREE-UNKNOWN --------------------------------------------


def test_degree_one_below_is_accepted() -> None:
    parent = _count("p", "impulse", degree="millennium")
    assert _check(parent, _inner(parent, "3", "impulse", degree="submillennium")) == ([], [])


@pytest.mark.parametrize(("parent_degree", "degree"), [("minor", "minuette"), ("minor", "minor")])
def test_other_degrees_are_an_error(parent_degree: str, degree: str) -> None:
    parent = _count("p", "impulse", degree=parent_degree)
    assert _errors(parent, _inner(parent, "3", "impulse", degree=degree)) == [LBL_INNER_DEGREE]


def test_nothing_is_below_miniscule() -> None:
    parent = _count("p", "impulse", degree="miniscule")
    assert _errors(parent, _inner(parent, "3", "impulse", degree="submicro")) == [
        LBL_INNER_DEGREE
    ]


@pytest.mark.parametrize(("parent_degree", "degree"), [(None, "minute"), ("minor", None)])
def test_null_degree_skips_the_check_with_a_warning(
    parent_degree: str | None, degree: str | None
) -> None:
    parent = _count("p", "impulse", degree=parent_degree)
    child = _inner(parent, "3", "impulse")
    child["degree"] = degree
    assert _check(parent, child) == ([], [LBL_INNER_DEGREE_UNKNOWN])


# --- LBL-INNER-DUPLICATE --------------------------------------------------------------------


def test_second_primary_inner_count_of_a_leg_is_an_error() -> None:
    parent = _count("p", "impulse")
    first, second = _inner(parent, "2", "zigzag", "a"), _inner(parent, "2", "flat", "b")
    errors, _ = check_inner_counts([parent, first, second], WAVE_DEGREES, "f.json")
    assert [(e.code, e.count_id) for e in errors] == [(LBL_INNER_DUPLICATE, "b")]


def test_alternative_inner_counts_are_allowed_and_checked_on_their_own() -> None:
    parent = _count("p", "impulse")
    primary = _inner(parent, "2", "zigzag", "a")
    alternative = _inner(parent, "2", "flat", "b", primary=False)
    assert _check(parent, primary, alternative) == ([], [])
    wrong = _inner(parent, "2", "impulse", "c", primary=False)
    assert _errors(parent, primary, wrong) == [LBL_INNER_STRUCTURE]


def test_inner_counts_of_different_legs_are_no_duplicates() -> None:
    parent = _count("p", "impulse")
    assert _check(parent, _inner(parent, "2", "zigzag", "a"), _inner(parent, "4", "flat", "b")) == (
        [],
        [],
    )


# --- LBL-INNER-STRUCTURE: placement ---------------------------------------------------------

PLACEMENTS = [
    # R-IMP-4 (and R-DIA-5 for waves 1, 3, 5)
    ("impulse", "1", "diagonal", True),
    ("impulse", "1", "zigzag", False),
    ("impulse", "2", "zigzag", True),
    ("impulse", "2", "triangle", False),
    ("impulse", "3", "impulse", True),
    ("impulse", "3", "diagonal", False),
    ("impulse", "4", "triangle", True),
    ("impulse", "4", "triple_combo", True),
    ("impulse", "5", "flat", False),
    # R-DIA-4
    ("diagonal", "2", "zigzag", True),
    ("diagonal", "2", "flat", False),
    ("diagonal", "4", "triangle", False),
    ("diagonal", "4", "double_combo", True),
    ("diagonal", "1", "zigzag", True),
    ("diagonal", "5", "triangle", False),
    # R-DIA-5
    ("diagonal", "1", "impulse", True),
    ("diagonal", "3", "diagonal", False),
    ("zigzag", "A", "diagonal", True),
    ("flat", "C", "diagonal", True),
    # R-ZZ-1
    ("zigzag", "A", "zigzag", False),
    ("zigzag", "B", "triangle", True),
    ("zigzag", "C", "impulse", True),
    ("zigzag", "C", "flat", False),
    # R-FLT-1
    ("flat", "A", "zigzag", True),
    ("flat", "A", "triangle", False),
    ("flat", "B", "double_combo", True),
    ("flat", "C", "zigzag", False),
    # R-TRI-1
    ("triangle", "A", "triangle", False),
    ("triangle", "C", "double_combo", False),
    ("triangle", "D", "flat", True),
    ("triangle", "E", "double_zigzag", True),
    # R-TRI-2 / R-WXY-1
    ("double_zigzag", "X", "triangle", True),
    ("triple_zigzag", "X", "triangle", False),
    ("triple_zigzag", "XX", "triangle", True),
    ("double_combo", "Y", "triangle", True),
    ("double_zigzag", "Y", "triangle", False),
    ("double_zigzag", "X", "impulse", False),
    ("triple_combo", "X", "double_zigzag", True),
    # R-WXY-2
    ("double_combo", "W", "double_zigzag", False),
    ("double_combo", "W", "triangle", False),
    ("triple_combo", "Z", "triangle", True),
    ("triple_combo", "Y", "triangle", False),
    # R-MZZ-1
    ("double_zigzag", "W", "zigzag", True),
    ("double_zigzag", "Y", "flat", False),
    ("triple_zigzag", "Z", "flat", False),
    # Old untyped labels accept what either possible type accepts (R-WXY-1).
    ("wxy", "W", "flat", True),
    ("wxy", "Y", "triangle", True),
    ("wxyxz", "X", "triangle", False),
]


@pytest.mark.parametrize(("parent", "leg", "structure", "ok"), PLACEMENTS)
def test_structure_must_be_permitted_in_that_position(
    parent: str, leg: str, structure: str, ok: bool
) -> None:
    upper = _count("p", parent)
    errors, _ = check_inner_counts([upper, _inner(upper, leg, structure)], WAVE_DEGREES, "f")
    if ok:
        assert errors == []
    else:
        assert [e.code for e in errors] == [LBL_INNER_STRUCTURE]
        assert "R-" in errors[0].message


def test_placement_message_names_the_rule() -> None:
    upper = _count("p", "impulse")
    (error,), _ = check_inner_counts(
        [upper, _inner(upper, "3", "diagonal")], WAVE_DEGREES, "f.json"
    )
    assert "R-IMP-4" in error.message
    assert "R-DIA-5" in error.message


# --- LBL-INNER-STRUCTURE: R-CMB-4 (triangle-ended combo) ------------------------------------


def _triangle_ended_combo(parent: dict[str, Any], leg: str) -> list[dict[str, Any]]:
    combo = _inner(parent, leg, "double_combo", "k")
    triangle = _inner(combo, "Y", "triangle", "t")
    return [combo, triangle]


@pytest.mark.parametrize(
    ("parent", "leg", "ok"),
    [
        ("impulse", "4", True),
        ("zigzag", "B", True),
        ("double_zigzag", "X", True),
        ("triple_combo", "XX", True),
        ("impulse", "2", False),
        ("flat", "A", False),
        ("triple_zigzag", "X", False),
        ("diagonal", "2", False),
    ],
)
def test_triangle_ended_combo_places(parent: str, leg: str, ok: bool) -> None:
    upper = _count("p", parent, degree="cycle")
    errors, _ = check_inner_counts(
        [upper, *_triangle_ended_combo(upper, leg)], WAVE_DEGREES, "f.json"
    )
    if ok:
        assert errors == []
    else:
        assert [(e.code, e.count_id) for e in errors] == [(LBL_INNER_STRUCTURE, "k")]
        assert "R-CMB-4" in errors[0].message


def test_combo_without_a_triangle_may_be_wave_2() -> None:
    upper = _count("p", "impulse", degree="cycle")
    combo = _inner(upper, "2", "double_combo", "k")
    assert _errors(upper, combo, _inner(combo, "Y", "flat", "f")) == []


# --- LBL-INNER-STRUCTURE: R-CMB-1 / R-CMB-2 across siblings ---------------------------------


def test_double_combo_of_two_zigzags_is_an_error() -> None:
    combo = _count("p", "double_combo", degree="cycle")
    w, y = _inner(combo, "W", "zigzag", "w"), _inner(combo, "Y", "zigzag", "y")
    errors, _ = check_inner_counts([combo, w, y], WAVE_DEGREES, "f.json")
    assert [(e.code, e.count_id) for e in errors] == [(LBL_INNER_STRUCTURE, "y")]
    assert "R-CMB-1" in errors[0].message
    assert _errors(combo, w, _inner(combo, "Y", "flat", "y")) == []


def test_triple_combo_with_two_zigzags_is_an_error() -> None:
    combo = _count("p", "triple_combo", degree="cycle")
    w = _inner(combo, "W", "zigzag", "w")
    z = _inner(combo, "Z", "zigzag", "z")
    errors, _ = check_inner_counts([combo, w, z], WAVE_DEGREES, "f.json")
    assert [(e.code, e.count_id) for e in errors] == [(LBL_INNER_STRUCTURE, "z")]
    assert "R-CMB-2" in errors[0].message
    assert _errors(combo, w, _inner(combo, "Z", "flat", "z")) == []


# --- depth, cycles --------------------------------------------------------------------------


def test_nesting_depth_is_unlimited() -> None:
    counts = [_count("c0", "impulse", degree="supermillennium")]
    for level in range(1, len(WAVE_DEGREES)):
        counts.append(_inner(counts[-1], "3", "impulse", f"c{level}"))
    assert counts[-1]["degree"] == "miniscule"
    assert _check(*counts) == ([], [])


def test_codes_are_distinct_and_named_lbl_inner() -> None:
    codes = (*INNER_ERROR_CODES, LBL_INNER_DEGREE_UNKNOWN)
    assert len(set(codes)) == len(codes)
    assert all(code.startswith("LBL-INNER-") for code in codes)


# --- through the importer -------------------------------------------------------------------


def _doc() -> dict[str, Any]:
    doc: dict[str, Any] = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    doc["schema_version"] = 2
    return doc


def _write(tmp_path: Path, doc: dict[str, Any]) -> Path:
    shutil.copy(FIXTURES / f"{STEM}.csv", tmp_path / f"{STEM}.csv")
    path = tmp_path / f"{STEM}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _codes(path: Path) -> list[str]:
    return [issue.code for issue in validate_label_file(path)]


def test_fixture_inner_count_imports(tmp_path: Path) -> None:
    """c2 (zigzag, minute) is the inner count of c1's wave 2 (impulse, minor)."""
    label_file = load_label_file(_write(tmp_path, _doc()))
    c2 = label_file.counts[1]
    assert (c2.parent_id, c2.parent_label) == ("c1", "2")
    assert label_file.warnings == ()


def test_importer_reports_inner_errors(tmp_path: Path) -> None:
    doc = _doc()
    doc["counts"][1]["degree"] = "minuette"
    assert _codes(_write(tmp_path, doc)) == [LBL_INNER_DEGREE]
    doc = _doc()
    doc["counts"][1]["root_structure"] = "triangle"  # 0 A B C of a triangle as wave 2
    assert _codes(_write(tmp_path, doc)) == [LBL_INNER_STRUCTURE]
    doc = _doc()
    doc["counts"].append({**copy.deepcopy(doc["counts"][1]), "id": "c3"})
    assert _codes(_write(tmp_path, doc)) == [LBL_INNER_DUPLICATE]
    doc["counts"][2]["is_primary"] = False
    assert _codes(_write(tmp_path, doc)) == []


def test_a_broken_parent_pivot_is_reported_once(tmp_path: Path) -> None:
    """The parent's wrong pivot is LBL-KIND; the inner count's ends do not repeat it."""
    doc = _doc()
    doc["counts"][0]["pivots"][1]["price"] = 109.5  # H at the low of bar 8 (c2 starts there)
    assert _codes(_write(tmp_path, doc)) == ["LBL-KIND"]
    doc["counts"][1]["degree"] = "minuette"  # still reported once the pivots are fixed
    doc["counts"][0]["pivots"][1]["price"] = 110.5
    assert _codes(_write(tmp_path, doc)) == [LBL_INNER_DEGREE]


def test_importer_keeps_the_degree_warning(tmp_path: Path) -> None:
    doc = _doc()
    doc["counts"][1]["degree"] = None
    label_file = load_label_file(_write(tmp_path, doc))
    assert [w.code for w in label_file.warnings] == [LBL_INNER_DEGREE_UNKNOWN]


def test_cycle_and_missing_parent_stay_lbl_parent(tmp_path: Path) -> None:
    doc = _doc()
    doc["counts"][0]["parent_id"] = "c2"
    doc["counts"][0]["parent_label"] = "C"
    assert "LBL-PARENT" in _codes(_write(tmp_path, doc))
    doc = _doc()
    doc["counts"][1]["parent_id"] = "nope"
    assert _codes(_write(tmp_path, doc)) == ["LBL-PARENT"]


def test_contract_lists_every_inner_code() -> None:
    text = CONTRACT.read_text(encoding="utf-8")
    for code in (*INNER_ERROR_CODES, LBL_INNER_DEGREE_UNKNOWN):
        assert f"| `{code}` |" in text, code
    assert "| `LBL-ALIGN` |" not in text  # replaced by LBL-INNER-ENDS (P32.2)
