"""P32.4: the synthetic nested label fixture set (``tests/fixtures/labels/nested/``).

The files are ``tests/nested_fixtures.py`` written out (checked here). ``tree/`` holds a leg
verified by its inner count (``r2`` -> ``a2``), two levels of inner counts (``r1`` -> ``a1`` ->
``w1``) and a leg whose inner count is invalid (``r3`` -> ``d3``); ``old_format/`` a file without
inner counts. Every inner-count code of the label contract (``LBL-PARENT``, ``LBL-INNER-*``) has
a case here: the tree file is the positive case, one change of it the negative case. A code in
the contract without a case breaks ``test_every_contract_code_has_a_case``.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
from collections.abc import Callable
from pathlib import Path
from typing import Any

import multi_tf_fixtures
import pytest
from nested_fixtures import (
    SCENARIOS,
    csv_path,
    csv_text,
    document,
    json_path,
)
from strict_audit import audit_gold_set, audit_label_counts

from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.audit import ENGINE_SOURCE, LABEL_SOURCE, AuditStatus
from elliottlens.labels.check import check_label_file
from elliottlens.labels.goldset import label_set_of_file
from elliottlens.rules import RuleId

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "docs" / "contracts" / "label_format.md"
CODE_ROW = re.compile(r"^\| `(LBL-(?:PARENT|INNER-[A-Z-]+))` \|", re.MULTILINE)


# --- the files ------------------------------------------------------------------------------


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_fixture_files_are_the_generated_ones(scenario: str) -> None:
    on_disk = csv_path(scenario).read_text(encoding="utf-8").replace("\r\n", "\n")
    assert on_disk == csv_text(scenario)
    assert json.loads(json_path(scenario).read_text(encoding="utf-8")) == document(scenario)


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_fixture_files_import_without_issues(scenario: str) -> None:
    assert validate_label_file(json_path(scenario)) == ()
    assert load_label_file(json_path(scenario)).warnings == ()


# --- the audit of the tree ------------------------------------------------------------------


def _tree_audits() -> dict[str, Any]:
    label_file = load_label_file(json_path("tree"))
    return audit_label_counts(label_file.series, label_file.counts, key_prefix="tree")


def _sources(audit: Any) -> list[tuple[str, str, bool, str | None]]:
    return [(leg.label, leg.source, leg.verified, leg.inner_count_id) for leg in audit.legs]


def test_tree_statuses() -> None:
    audits = _tree_audits()
    assert {k: a.status for k, a in audits.items()} == {
        "r1": AuditStatus.VALID,
        "a1": AuditStatus.VALID,
        "w1": AuditStatus.VALID,
        "r2": AuditStatus.VALID,
        "a2": AuditStatus.VALID,
        "r3": AuditStatus.INVALID,
        "d3": AuditStatus.INVALID,
    }


def test_leg_verified_by_its_inner_count() -> None:
    r2 = _tree_audits()["r2"]
    assert _sources(r2) == [
        ("A", LABEL_SOURCE, True, "a2"),
        ("B", ENGINE_SOURCE, True, None),
        ("C", ENGINE_SOURCE, True, None),
    ]


def test_leg_with_an_invalid_inner_count() -> None:
    audits = _tree_audits()
    assert RuleId.R_DIA_7 in {v.rule_id for v in audits["d3"].violations}
    r3 = audits["r3"]
    assert _sources(r3)[0] == ("A", LABEL_SOURCE, False, "d3")
    assert [(v.rule_id, v.leg) for v in r3.violations] == [(RuleId.R_FRC_3, "A")]
    assert "d3" in r3.violations[0].message


def test_two_levels_of_inner_counts() -> None:
    audits = _tree_audits()
    assert _sources(audits["r1"])[0] == ("A", LABEL_SOURCE, True, "a1")
    assert _sources(audits["a1"])[2] == ("3", LABEL_SOURCE, True, "w1")
    assert all(leg.source == ENGINE_SOURCE for leg in audits["w1"].legs)


def test_engine_only_audit_of_the_tree() -> None:
    """The pinned condition (P32 decision 4): every leg A is the engine's and fails R-FRC-3."""
    engine = {a.key.split("#")[1]: a for a in audit_gold_set(label_set_of_file(json_path("tree")))}
    for root in ("r1", "r2", "r3"):
        assert [(v.rule_id, v.leg) for v in engine[root].violations] == [(RuleId.R_FRC_3, "A")]
        assert all(leg.source == ENGINE_SOURCE for leg in engine[root].legs)


def test_labels_check_of_the_tree_lists_the_label_legs() -> None:
    check = check_label_file(json_path("tree"))
    labelled = {
        (leg.count_id, leg.label, leg.inner_count_id, leg.verified)
        for leg in check.legs
        if leg.source == LABEL_SOURCE and leg.audit == "auto"
    }
    assert labelled == {
        ("r1", "A", "a1", True),
        ("a1", "3", "w1", True),
        ("r2", "A", "a2", True),
        ("r3", "A", "d3", False),
    }


# --- the old format -------------------------------------------------------------------------


def test_old_format_file_audits_as_before() -> None:
    gold = label_set_of_file(json_path("old_format"))
    assert audit_gold_set(gold, inner=True) == audit_gold_set(gold)
    check = check_label_file(json_path("old_format"), strict=True)
    assert check.legs and all(leg.source == ENGINE_SOURCE for leg in check.legs)


# --- LBL code -> case -----------------------------------------------------------------------


def _count(doc: dict[str, Any], count_id: str) -> dict[str, Any]:
    return next(c for c in doc["counts"] if c["id"] == count_id)


def _missing_parent(doc: dict[str, Any]) -> None:
    _count(doc, "a1")["parent_id"] = "nope"


def _inner_end_elsewhere(doc: dict[str, Any]) -> None:
    # w1 ends four candles before a1's wave 3 ends (bar 132: high 121.2).
    _count(doc, "w1")["pivots"][-1].update(time="2026-01-05T12:00:00Z", price=121.2)


def _same_degree(doc: dict[str, Any]) -> None:
    _count(doc, "w1")["degree"] = "minute"


def _null_degree(doc: dict[str, Any]) -> None:
    _count(doc, "w1")["degree"] = None


def _second_primary(doc: dict[str, Any]) -> None:
    doc["counts"].append({**copy.deepcopy(_count(doc, "a2")), "id": "a9"})


def _diagonal_wave_3(doc: dict[str, Any]) -> None:
    _count(doc, "w1")["root_structure"] = "diagonal"  # R-IMP-4: wave 3 is an impulse


def _inner_on_a_larger_timeframe(doc: dict[str, Any]) -> None:
    # v2.4: needs two timeframes, so the whole document is the two-timeframe one (a 1m parent
    # with a 5m inner count); ``_write`` adds its CSVs.
    doc.clear()
    doc.update(multi_tf_fixtures.larger_inner())


#: code -> (change of the tree file, "error" or "warning").
CODE_CASES: dict[str, tuple[Callable[[dict[str, Any]], None], str]] = {
    "LBL-PARENT": (_missing_parent, "error"),
    "LBL-INNER-INTERVAL": (_inner_on_a_larger_timeframe, "error"),
    "LBL-INNER-ENDS": (_inner_end_elsewhere, "error"),
    "LBL-INNER-DEGREE": (_same_degree, "error"),
    "LBL-INNER-DEGREE-UNKNOWN": (_null_degree, "warning"),
    "LBL-INNER-DUPLICATE": (_second_primary, "error"),
    "LBL-INNER-STRUCTURE": (_diagonal_wave_3, "error"),
}
CONTRACT_CODES = tuple(dict.fromkeys(CODE_ROW.findall(CONTRACT.read_text(encoding="utf-8"))))


def test_every_contract_code_has_a_case() -> None:
    assert CONTRACT_CODES, "no inner-count code rows found in label_format.md"
    assert set(CONTRACT_CODES) == set(CODE_CASES)


def _write(tmp_path: Path, doc: dict[str, Any]) -> Path:
    if "candles_files" in doc:
        return multi_tf_fixtures.write(tmp_path, doc)
    shutil.copy(csv_path("tree"), tmp_path / csv_path("tree").name)
    path = tmp_path / json_path("tree").name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _codes(path: Path, severity: str) -> list[str]:
    if severity == "error":
        return [issue.code for issue in validate_label_file(path)]
    return [warning.code for warning in load_label_file(path).warnings]


@pytest.mark.parametrize("code", CONTRACT_CODES)
def test_code_positive_case(code: str, tmp_path: Path) -> None:
    """The tree file as it is: no issue with this code."""
    _, severity = CODE_CASES[code]
    assert code not in _codes(_write(tmp_path, document("tree")), severity)


@pytest.mark.parametrize("code", CONTRACT_CODES)
def test_code_negative_case(code: str, tmp_path: Path) -> None:
    """One change of the tree file: exactly this code."""
    change, severity = CODE_CASES[code]
    doc = copy.deepcopy(document("tree"))
    change(doc)
    assert _codes(_write(tmp_path, doc), severity) == [code]
