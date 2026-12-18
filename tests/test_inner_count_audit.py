"""P32.3: a leg with a primary inner count is audited by that count, not by the engine.

Label format v2.3 (``parent_id`` / ``parent_label``): the audit of a count judges each leg that
has a primary inner count with the recursive audit of that inner count (source ``label``): a
valid inner count verifies the leg with its structure, an invalid one leaves it unverified
(R-FRC-3, its violations stay in the inner count). Every other leg is the engine's (R-FRC-3/4/5,
source ``engine``). The analysis (``/analyze``) is unchanged; reports made before P32 keep the
engine-only audit (P32 human decision 4).

Synthetic series: a zigzag 0-A-B-C whose wave A is an impulse two levels deep (each of its five
waves subdivides again), B and C one level deep. With the parser's depth budget the engine does
not verify leg A; the hand-made inner count of A (and of A's wave 3) does.
"""

from __future__ import annotations

import inspect
import json
import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import subdivide
from label_helpers import make_count, series_from_vertices
from script_loader import load_script

from elliottlens.api.app import create_app
from elliottlens.api.models import LabelCheckLegOut
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labeling import SQLiteLabelStore
from elliottlens.labels import LabelCount, load_label_file
from elliottlens.labels.audit import (
    ENGINE_SOURCE,
    LABEL_SOURCE,
    AuditStatus,
    CountAudit,
    audit_count,
    audit_gold_set,
    audit_gold_set_at_scales,
    audit_label_counts,
    primary_inner_counts,
    wave_position_for_label,
)
from elliottlens.labels.check import CheckLeg, check_label_file
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.label_scale import label_scales
from elliottlens.parser.near_miss import evaluate_pattern
from elliottlens.rules import RuleId

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"

STEP = 2  # bars between two finest pivots
BASE_SCALE = 4
SUB_KINDS = {"5": "53535", "3": "535"}


def _expand(start: float, end: float, kind: str, depth: int) -> list[float]:
    """Interior + end prices of a ``kind`` (``"5"`` motive, ``"3"`` corrective) leg."""
    points = subdivide(start, end, kind)
    if depth <= 1:
        return points
    out: list[float] = []
    for (a, b), sub in zip(
        zip([start, *points[:-1]], points, strict=True), SUB_KINDS[kind], strict=True
    ):
        out.extend(_expand(a, b, sub, depth - 1))
    return out


def _leaves(kind: str, depth: int) -> int:
    """Finest legs of a ``kind`` leg subdivided ``depth`` levels."""
    if depth == 0:
        return 1
    return sum(_leaves(sub, depth - 1) for sub in SUB_KINDS[kind])


# Zigzag 0=100 -> A=130 -> B=118 -> C=145; A two levels below its five waves.
LEGS = ((100.0, 130.0, "5", 3), (130.0, 118.0, "3", 2), (118.0, 145.0, "5", 2))
PRICES = [112.0, 100.0]
MAJORS = [1]
for _a, _b, _kind, _depth in LEGS:
    PRICES.extend(_expand(_a, _b, _kind, _depth))
    MAJORS.append(len(PRICES) - 1)
PRICES.append(125.0)
SERIES = series_from_vertices([(i * STEP, p) for i, p in enumerate(PRICES)])

A_WAVES = [MAJORS[0]]
for _kind in SUB_KINDS["5"]:
    A_WAVES.append(A_WAVES[-1] + _leaves(_kind, 2))
W3_WAVES = [A_WAVES[2]]
for _kind in SUB_KINDS["5"]:
    W3_WAVES.append(W3_WAVES[-1] + _leaves(_kind, 1))


def _count(structure: str, labels: str, positions: list[int], count_id: str) -> LabelCount:
    """Every count here starts on a low (the series rises)."""
    kinds = "LH" * 3
    return make_count(
        SERIES,
        structure,
        [(lab, i * STEP, kinds[n]) for n, (lab, i) in enumerate(zip(labels, positions, strict=True))],
        count_id,
    )


ZIGZAG = _count("zigzag", "0ABC", MAJORS, "c1")
INNER_A = replace(_count("impulse", "012345", A_WAVES, "c2"), parent_id="c1", parent_label="A")
INNER_W3 = replace(
    _count("impulse", "012345", W3_WAVES, "c3"), parent_id="c2", parent_label="3"
)
# The same pivots as a diagonal: wave 4 does not enter wave 1 (R-DIA-7), so it is invalid.
DIAGONAL_A = replace(INNER_A, root_structure="diagonal")
DIAGONAL_W3 = replace(INNER_W3, root_structure="diagonal")


def _audit(*counts: LabelCount) -> dict[str, CountAudit]:
    return audit_label_counts(SERIES, counts, key_prefix="syn", base_scale=BASE_SCALE)


def _legs(audit: CountAudit) -> list[tuple[str, str, bool, str | None]]:
    return [(leg.label, leg.source, leg.verified, leg.inner_count_id) for leg in audit.legs]


def _rules(audit: CountAudit) -> list[tuple[RuleId, str | None]]:
    return [(v.rule_id, v.leg) for v in audit.violations]


# --- the synthetic series -------------------------------------------------------------------


def test_synthetic_pivots_sit_on_the_wave_ends() -> None:
    assert A_WAVES[-1] == MAJORS[1]
    assert W3_WAVES[-1] == A_WAVES[3]
    assert [p.price for p in INNER_A.pivots][::5] == [ZIGZAG.pivots[0].price, ZIGZAG.pivots[1].price]


def test_the_engine_alone_does_not_verify_leg_a() -> None:
    audit = audit_count(SERIES, ZIGZAG, key="syn#c1", base_scale=BASE_SCALE)
    assert audit.status is AuditStatus.INVALID
    assert _rules(audit) == [(RuleId.R_FRC_3, "A")]
    assert all(leg.source == ENGINE_SOURCE for leg in audit.legs)


# --- one level ------------------------------------------------------------------------------


def test_a_valid_inner_count_verifies_its_leg() -> None:
    audits = _audit(ZIGZAG, INNER_A)
    inner, outer = audits["c2"], audits["c1"]
    assert inner.status is AuditStatus.VALID, [str(v) for v in inner.violations]
    assert inner.wave_position == wave_position_for_label("A")
    assert inner.key == "syn#c2"
    assert outer.status is AuditStatus.VALID, [str(v) for v in outer.violations]
    assert _legs(outer) == [
        ("A", LABEL_SOURCE, True, "c2"),
        ("B", ENGINE_SOURCE, True, None),
        ("C", ENGINE_SOURCE, True, None),
    ]
    leg_a = outer.legs[0]
    assert leg_a.inner is inner
    # The engine fields stay empty: the inner count, not a scale, verified the leg.
    assert (leg_a.endpoint_scale, leg_a.verified_scale, leg_a.frc3_cause) == (None, None, None)


def test_an_invalid_inner_count_leaves_its_leg_unverified() -> None:
    audits = _audit(ZIGZAG, DIAGONAL_A)
    inner, outer = audits["c2"], audits["c1"]
    assert inner.status is AuditStatus.INVALID
    assert RuleId.R_DIA_7 in {v.rule_id for v in inner.violations}
    assert outer.status is AuditStatus.INVALID
    # One R-FRC-3 on leg A that names the inner count; its violations stay in c2.
    assert _rules(outer) == [(RuleId.R_FRC_3, "A")]
    message = outer.violations[0].message
    assert "c2" in message and "R-DIA-7" in message
    assert _legs(outer)[0] == ("A", LABEL_SOURCE, False, "c2")


def test_an_alternative_inner_count_verifies_nothing() -> None:
    """P32 decision 2: only the primary inner count verifies; an alternative is audited alone."""
    alternative = replace(INNER_A, is_primary=False)
    audits = _audit(ZIGZAG, alternative)
    assert audits["c2"].status is AuditStatus.VALID
    assert audits["c2"].wave_position == wave_position_for_label("A")
    assert _rules(audits["c1"]) == [(RuleId.R_FRC_3, "A")]
    assert all(leg.source == ENGINE_SOURCE for leg in audits["c1"].legs)
    assert primary_inner_counts([ZIGZAG, alternative]) == {}


def test_the_first_primary_inner_count_is_taken() -> None:
    second = replace(INNER_A, id="c9")
    assert primary_inner_counts([ZIGZAG, INNER_A, second]) == {("c1", "A"): INNER_A}


# --- two levels -----------------------------------------------------------------------------


def test_two_levels_of_inner_counts_verify_the_root() -> None:
    audits = _audit(ZIGZAG, INNER_A, INNER_W3)
    assert {k: a.status for k, a in audits.items()} == dict.fromkeys(
        ("c1", "c2", "c3"), AuditStatus.VALID
    )
    assert audits["c3"].wave_position == wave_position_for_label("3")
    assert _legs(audits["c2"])[2] == ("3", LABEL_SOURCE, True, "c3")
    assert [leg.source for leg in audits["c2"].legs].count(LABEL_SOURCE) == 1
    assert _legs(audits["c1"])[0] == ("A", LABEL_SOURCE, True, "c2")


def test_an_invalid_grandchild_invalidates_each_level_once() -> None:
    audits = _audit(ZIGZAG, INNER_A, DIAGONAL_W3)
    assert RuleId.R_DIA_7 in {v.rule_id for v in audits["c3"].violations}
    assert _rules(audits["c2"]) == [(RuleId.R_FRC_3, "3")]
    assert "c3" in audits["c2"].violations[0].message
    assert _rules(audits["c1"]) == [(RuleId.R_FRC_3, "A")]
    assert "c2" in audits["c1"].violations[0].message


def test_order_of_counts_does_not_change_the_audit() -> None:
    a = _audit(ZIGZAG, INNER_A, INNER_W3)
    b = _audit(INNER_W3, INNER_A, ZIGZAG)
    assert {k: (v.status, _legs(v)) for k, v in a.items()} == {
        k: (v.status, _legs(v)) for k, v in b.items()
    }


# --- old files and the pinned condition -----------------------------------------------------


def test_counts_without_inner_counts_audit_as_before() -> None:
    label_file = load_label_file(FIXTURES / f"{STEM}.json")
    roots = [replace(c, parent_id=None, parent_label=None) for c in label_file.counts]
    audits = audit_label_counts(label_file.series, roots, key_prefix=STEM, base_scale=4)
    for count in roots:
        before = audit_count(label_file.series, count, key=f"{STEM}#{count.id}", base_scale=4)
        assert audits[count.id] == before


def test_fixture_leg_2_is_judged_by_its_invalid_inner_count() -> None:
    """The fixture's c2 labels c1's wave 2; its own legs are atomic (R-FRC-3)."""
    gold = discover_label_set(FIXTURES)
    engine = {a.key: a for a in audit_gold_set(gold, base_scale=4)}
    inner = {a.key: a for a in audit_gold_set(gold, base_scale=4, inner=True)}
    assert list(engine) == list(inner) == [f"{STEM}#c1", f"{STEM}#c2"]
    c1_engine, c1_inner = engine[f"{STEM}#c1"], inner[f"{STEM}#c1"]
    assert c1_engine.legs[1].verified_scale == 2  # the engine verifies wave 2 as a zigzag
    assert c1_inner.legs[1].source == LABEL_SOURCE
    assert c1_inner.legs[1].verified is False
    assert inner[f"{STEM}#c2"].status is AuditStatus.INVALID
    assert ("2" in {v.leg for v in c1_inner.violations if v.rule_id is RuleId.R_FRC_3})
    assert inner[f"{STEM}#c2"].wave_position == wave_position_for_label("2")
    assert engine[f"{STEM}#c2"].wave_position is None


def test_audit_gold_set_defaults_to_the_engine_only_condition() -> None:
    gold = discover_label_set(FIXTURES)
    assert audit_gold_set(gold, base_scale=4) == audit_gold_set(gold, base_scale=4, inner=False)
    assert all(
        leg.source == ENGINE_SOURCE for a in audit_gold_set(gold, base_scale=4) for leg in a.legs
    )


def test_n_label_audit_with_inner_counts() -> None:
    gold = discover_label_set(FIXTURES)
    scales = {k: s.n for k, s in label_scales(gold).items()}
    engine = audit_gold_set_at_scales(gold, scales)
    inner = audit_gold_set_at_scales(gold, scales, inner=True)
    assert list(engine) == list(inner)
    key = f"{STEM}#c1"
    assert inner[key].count_scale == scales[key]
    assert inner[key].legs[1].source == LABEL_SOURCE


def test_the_analysis_never_fixes_legs() -> None:
    """``/analyze`` is unchanged: only the label audit passes ``fixed_legs``."""
    assert inspect.signature(evaluate_pattern).parameters["fixed_legs"].default is None
    users = sorted(
        path.relative_to(ROOT / "src").as_posix()
        for path in (ROOT / "src").rglob("*.py")
        if "fixed_legs=" in path.read_text(encoding="utf-8")
    )
    assert users == ["elliottlens/labels/audit.py"]


# --- /labels/check and check_label.py -------------------------------------------------------


def test_check_label_file_lists_each_legs_source() -> None:
    check = check_label_file(FIXTURES / f"{STEM}.json")
    auto = [leg for leg in check.legs if leg.audit == "auto"]
    assert [(leg.count_id, leg.label, leg.leg_index) for leg in auto] == [
        *(("c1", label, i) for i, label in enumerate("12345")),
        *(("c2", label, i) for i, label in enumerate("ABC")),
    ]
    (labelled,) = [leg for leg in check.legs if leg.source == LABEL_SOURCE and leg.audit == "auto"]
    assert labelled == CheckLeg(
        "c1", "2", 1, LABEL_SOURCE, False, "auto", labelled.base_scale, "c2"
    )
    assert all(leg.inner_count_id is None for leg in check.legs if leg.source == ENGINE_SOURCE)
    # N_label rows exist for counts that have an N_label (c1: 4).
    assert {leg.count_id for leg in check.legs if leg.audit == "n_label"} >= {"c1"}
    # The inner count's violations are reported under its own id.
    c2_rules = {i.code for i in check.items if i.count_id == "c2" and i.severity == "warning"}
    assert "R-FRC-3" in c2_rules


def _client(tmp_path: Path) -> TestClient:
    return TestClient(
        create_app(
            store=InMemoryCountStore(), review_store=SQLiteLabelStore(tmp_path / "l.sqlite3")
        )
    )


def test_labels_check_response_lists_legs(tmp_path: Path) -> None:
    body = {
        "label_file": json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8")),
        "candles_csv": (FIXTURES / f"{STEM}.csv").read_text(encoding="utf-8"),
    }
    res = _client(tmp_path).post("/labels/check", json=body)
    assert res.status_code == 200, res.text
    legs = res.json()["legs"]
    assert legs
    assert all(set(leg) == set(LabelCheckLegOut.model_fields) for leg in legs)
    labelled = [leg for leg in legs if leg["source"] == "label"]
    assert {(leg["count_id"], leg["label"], leg["inner_count_id"]) for leg in labelled} == {
        ("c1", "2", "c2")
    }
    assert all(leg["verified"] is False for leg in labelled)


def test_labels_check_of_an_import_error_has_no_legs(tmp_path: Path) -> None:
    folder = FIXTURES / "invalid"
    body = {
        "label_file": json.loads((folder / f"{STEM}.json").read_text(encoding="utf-8")),
        "candles_csv": (folder / f"{STEM}.csv").read_text(encoding="utf-8"),
    }
    assert _client(tmp_path).post("/labels/check", json=body).json()["legs"] == []


@pytest.fixture(scope="module")
def check_script():  # type: ignore[no-untyped-def]
    return load_script("check_label")


def test_check_label_script_shows_the_leg_source(check_script, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    shutil.copy(FIXTURES / f"{STEM}.csv", tmp_path / f"{STEM}.csv")
    shutil.copy(FIXTURES / f"{STEM}.json", tmp_path / f"{STEM}.json")
    out = check_script.render_check(tmp_path / f"{STEM}.json")
    assert "2: iç sayım c2 (geçersiz)" in out
    assert "1: motor" in out


# --- gold_report ----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def report():  # type: ignore[no-untyped-def]
    return load_script("gold_report")


def test_gold_report_inner_leg_table(report) -> None:  # type: ignore[no-untyped-def]
    audits = tuple(_audit(ZIGZAG, INNER_A, DIAGONAL_W3).values())
    table = report.render_inner_leg_table(audits)
    assert "| syn#c2 | 3 |" in table and "c3" in table
    assert "| syn#c1 | A |" in table
    # Engine legs are not listed.
    assert "| syn#c1 | B |" not in table
    assert report.leg_outcome(_audit(ZIGZAG, INNER_A)["c1"].legs[0]) == "iç sayım"
    assert report.leg_outcome(_audit(ZIGZAG, DIAGONAL_A)["c1"].legs[0]) == "iç sayım geçersiz"
    assert "c2" in report.leg_reason(_audit(ZIGZAG, DIAGONAL_A)["c1"].legs[0])


def test_gold_report_inner_flag_is_off_by_default(report) -> None:  # type: ignore[no-untyped-def]
    assert inspect.signature(report.render_report).parameters["inner"].default is False
