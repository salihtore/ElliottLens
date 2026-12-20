"""P35.1: the label audit trusts the user's legs; ``strict`` keeps the engine's verification.

A leg without a primary inner count is the user's (source ``user``): its inner structure is not
searched and gives no R-FRC-3 finding. Price rules are checked as before. Rules that read a leg's
type are checked only on legs whose type an inner count gives. A leg with an inner count is judged
by it, recursively (P32/P33). The engine (``/analyze``) is unchanged.
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from label_helpers import make_count, series_from_vertices
from nested_fixtures import BASE_SCALE, SERIES, inner_a, inner_w3, json_path, zigzag

from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels import LabelCount
from elliottlens.labels import audit as audit_module
from elliottlens.labels.audit import (
    ENGINE_SOURCE,
    LABEL_SOURCE,
    USER_SOURCE,
    AuditStatus,
    CountAudit,
    audit_count,
    audit_gold_set,
    audit_gold_set_at_scales,
    audit_label_counts,
    wave_position_for_label,
)
from elliottlens.labels.goldset import label_set_of_file
from elliottlens.labels.types import STRUCTURE_LABELS
from elliottlens.parser.near_miss import evaluate_trusted
from elliottlens.parser.recursive import WaveNode
from elliottlens.rules import RuleId
from elliottlens.validators.types import StructureKind, WavePosition

R = RuleId
S = StructureKind
LEG_BARS = 6
N = 2


def _drawn(structure: str, prices: list[float]) -> tuple[OHLCVSeries, LabelCount]:
    """A count on a series that moves straight from pivot to pivot: no leg has an interior."""
    tail = prices[-1] + (prices[-2] - prices[-1]) / 2
    lead = prices[0] + (prices[1] - prices[0]) / 2
    path = [lead, *prices, tail]
    series = series_from_vertices([(i * LEG_BARS, p) for i, p in enumerate(path)])
    kinds = "LHLHLH" if prices[1] > prices[0] else "HLHLHL"
    labels = STRUCTURE_LABELS[structure]
    points = [
        (label, (i + 1) * LEG_BARS, kinds[i])
        for i, label in enumerate(labels[: len(prices)])
    ]
    return series, make_count(series, structure, points)


def _audit(
    structure: str, prices: list[float], position: WavePosition | None = None
) -> CountAudit:
    series, count = _drawn(structure, prices)
    return audit_count(series, count, key="k", base_scale=N, wave_position=position)


def _rules(audit: CountAudit) -> set[RuleId]:
    return {v.rule_id for v in audit.violations}


# --- price rules: one positive and one negative case each -----------------------------------

VALID: dict[str, list[float]] = {
    "impulse": [100, 110, 105, 125, 115, 130],
    "diagonal": [100, 110, 104, 113, 107, 115],
    "zigzag": [100, 110, 105, 115],
    "flat": [100, 110, 101, 114],
    "double_zigzag": [100, 110, 105, 115],
    "double_combo": [100, 110, 105, 115],
    "triple_zigzag": [100, 110, 105, 115, 110, 120],
    "triple_combo": [100, 110, 105, 115, 110, 120],
    "wxy": [100, 110, 105, 115],
    "wxyxz": [100, 110, 105, 115, 110, 120],
}
BROKEN: list[tuple[str, list[float], RuleId]] = [
    ("impulse", [100, 110, 95, 125, 115, 130], R.R_IMP_1),
    ("impulse", [100, 120, 110, 125, 122, 140], R.R_IMP_2),
    ("impulse", [100, 110, 105, 125, 107, 130], R.R_IMP_3),
    ("diagonal", [100, 110, 106, 112, 108, 120], R.R_DIA_1),
    ("diagonal", [100, 110, 95, 113, 107, 115], R.R_DIA_6),
    ("diagonal", [100, 110, 104, 118, 113, 121], R.R_DIA_7),
    ("diagonal", [100, 110, 104, 109, 106, 108], R.R_DIA_9),
    ("zigzag", [100, 110, 98, 115], R.R_ZZ_2),
    ("flat", [100, 110, 105, 114], R.R_FLT_2),
    ("double_zigzag", [100, 110, 98, 115], R.R_MZZ_2),
    ("double_combo", [100, 110, 98, 115], R.R_CMB_3),
    ("triple_zigzag", [100, 110, 105, 115, 103, 120], R.R_WXY_6),
    ("triple_combo", [100, 110, 105, 115, 103, 120], R.R_WXY_6),
]


def _mirror(prices: list[float]) -> list[float]:
    return [300 - p for p in prices]


@pytest.mark.parametrize("down", [False, True])
@pytest.mark.parametrize("structure", VALID)
def test_a_count_that_keeps_the_price_rules_is_valid(structure: str, down: bool) -> None:
    prices = _mirror(VALID[structure]) if down else VALID[structure]
    audit = _audit(structure, prices)
    assert audit.status is AuditStatus.VALID, [str(v) for v in audit.violations]
    assert [leg.source for leg in audit.legs] == [USER_SOURCE] * len(audit.legs)


@pytest.mark.parametrize("down", [False, True])
@pytest.mark.parametrize(("structure", "prices", "rule"), BROKEN)
def test_price_rules_are_still_checked(
    structure: str, prices: list[float], rule: RuleId, down: bool
) -> None:
    audit = _audit(structure, _mirror(prices) if down else prices)
    assert audit.status is AuditStatus.INVALID
    assert _rules(audit) == {rule}
    assert {v.rule_id for v in audit.price_violations} == {rule}


TRIANGLE = [100, 110, 102, 108, 104, 106]


def test_triangle_position_and_shape_are_still_checked() -> None:
    four = WavePosition.WAVE_4
    assert _audit("triangle", TRIANGLE, four).status is AuditStatus.VALID
    # R-TRI-2 (P36, human decision): the user's root triangle is no violation; wave 2 stays one.
    assert _audit("triangle", TRIANGLE).status is AuditStatus.VALID
    series, count = _drawn("triangle", TRIANGLE)
    strict = audit_count(series, count, key="k", base_scale=N, strict=True)
    assert R.R_TRI_2 not in _rules(strict)
    assert R.R_TRI_2 not in {v.rule_id for v in strict.price_violations}
    assert _rules(_audit("triangle", TRIANGLE, WavePosition.WAVE_2)) == {R.R_TRI_2}
    # R-TRI-1: expanding; B beyond A's start (own-leg invalidation, R-MEAS-2).
    assert _rules(_audit("triangle", [100, 110, 104, 112, 102, 114], four)) == {R.R_TRI_1}
    assert _rules(_audit("triangle", [100, 110, 98, 108, 104, 106], four)) == {R.R_TRI_1}


def test_truncated_c_of_unknown_structure_is_trusted() -> None:
    """R-ZZ-3 asks for C's five sub-waves: inner structure, not searched here."""
    prices: list[float] = [100, 110, 104, 108]
    assert _audit("zigzag", prices).status is AuditStatus.VALID
    series, count = _drawn("zigzag", prices)
    strict = audit_count(series, count, key="k", base_scale=N, strict=True)
    assert R.R_ZZ_3 in _rules(strict)


# --- rules that read a leg's type: only on legs an inner count names -------------------------


def _node(index: int, structure: StructureKind, *, triangle_ended: bool = False) -> WaveNode:
    five = structure in (S.IMPULSE, S.DIAGONAL, S.TRIANGLE, S.TRIPLE_ZIGZAG, S.TRIPLE_COMBO)
    return WaveNode(
        structure=structure,
        degree=1,
        label="x",
        start_pivot_index=index,
        end_pivot_index=index + 1,
        pivot_indices=(index, index + 1),
        rules_used=(),
        lower_subwave_count=5 if five else 3,
        triangle_ended=triangle_ended,
    )


TYPE_CASES: list[tuple[str, dict[int, StructureKind], WavePosition | None, set[RuleId]]] = [
    ("impulse", {0: S.DIAGONAL, 2: S.IMPULSE, 3: S.TRIANGLE}, None, set()),
    ("impulse", {0: S.ZIGZAG}, None, {R.R_IMP_4}),
    ("impulse", {1: S.TRIANGLE}, None, {R.R_IMP_4}),
    ("impulse", {1: S.IMPULSE}, None, {R.R_IMP_4}),
    ("impulse", {2: S.DIAGONAL}, None, {R.R_IMP_4}),
    ("diagonal", {0: S.ZIGZAG}, None, set()),
    ("diagonal", {0: S.IMPULSE, 4: S.DIAGONAL}, None, set()),
    ("diagonal", {0: S.IMPULSE, 4: S.ZIGZAG}, None, {R.R_DIA_3}),
    ("diagonal", {1: S.ZIGZAG}, None, set()),
    ("diagonal", {1: S.FLAT}, None, {R.R_DIA_4}),
    ("diagonal", {0: S.TRIANGLE}, None, {R.R_DIA_4}),
    ("diagonal", {2: S.IMPULSE}, None, set()),
    ("diagonal", {2: S.DIAGONAL}, None, {R.R_DIA_5}),
    ("diagonal", {}, WavePosition.WAVE_5, set()),
    ("diagonal", {}, WavePosition.WAVE_3, {R.R_DIA_5}),
    ("zigzag", {0: S.DIAGONAL, 1: S.TRIANGLE, 2: S.IMPULSE}, None, set()),
    ("zigzag", {0: S.FLAT}, None, {R.R_ZZ_1}),
    ("flat", {0: S.FLAT, 1: S.TRIPLE_COMBO}, None, set()),
    ("flat", {0: S.IMPULSE}, None, {R.R_FLT_1}),
    ("flat", {1: S.TRIANGLE}, None, {R.R_FLT_1}),
    ("triangle", {0: S.FLAT}, WavePosition.WAVE_4, set()),
    ("triangle", {0: S.DOUBLE_COMBO}, WavePosition.WAVE_4, {R.R_TRI_1}),
    ("double_combo", {1: S.DOUBLE_COMBO}, None, set()),
    ("double_combo", {1: S.IMPULSE}, None, {R.R_WXY_1}),
    ("triple_combo", {1: S.TRIANGLE}, None, {R.R_WXY_1}),
    ("double_combo", {0: S.DOUBLE_ZIGZAG}, None, {R.R_WXY_2}),
    ("double_combo", {0: S.TRIANGLE}, None, {R.R_WXY_2}),
    ("double_combo", {1: S.TRIANGLE, 2: S.TRIANGLE}, WavePosition.WAVE_4, {R.R_WXY_7}),
    ("double_zigzag", {0: S.ZIGZAG}, None, set()),
    ("double_zigzag", {0: S.FLAT}, None, {R.R_MZZ_1}),
    ("double_combo", {0: S.ZIGZAG}, None, set()),
    ("double_combo", {0: S.ZIGZAG, 2: S.ZIGZAG}, None, {R.R_CMB_1}),
    ("triple_combo", {4: S.ZIGZAG}, None, set()),
    ("triple_combo", {0: S.ZIGZAG, 4: S.ZIGZAG}, None, {R.R_CMB_2}),
    ("double_combo", {2: S.TRIANGLE}, WavePosition.WAVE_4, set()),
    ("double_combo", {2: S.TRIANGLE}, None, {R.R_CMB_4}),
]


@pytest.mark.parametrize(("structure", "known", "position", "rules"), TYPE_CASES)
def test_type_rules_read_only_known_legs(
    structure: str,
    known: dict[int, StructureKind],
    position: WavePosition | None,
    rules: set[RuleId],
) -> None:
    prices: list[float] = TRIANGLE if structure == "triangle" else VALID[structure]
    _, count = _drawn(structure, prices)
    found = evaluate_trusted(
        S(structure),
        audit_module.label_pivots(count),
        {i: _node(i, kind) for i, kind in known.items()},
        position,
    )
    assert {v.rule_id for v in found} == rules, [str(v) for v in found]


def test_messages_name_no_structure_the_user_did_not_give() -> None:
    """The type of an unknown leg is open, so a message never claims one for it."""
    _, count = _drawn("diagonal", VALID["diagonal"])
    known = {0: _node(0, S.IMPULSE), 4: _node(4, S.ZIGZAG)}
    (mixed,) = evaluate_trusted(S.DIAGONAL, audit_module.label_pivots(count), known)
    assert "1: impulse" in mixed.message and "5: zigzag" in mixed.message
    assert "3: " not in mixed.message
    _, count = _drawn("triple_combo", VALID["triple_combo"])
    known = {0: _node(0, S.ZIGZAG), 4: _node(4, S.ZIGZAG)}
    (zigzags,) = evaluate_trusted(S.TRIPLE_COMBO, audit_module.label_pivots(count), known)
    assert zigzags.message.endswith("got W, Z")


def test_triangle_ended_combo_is_read_from_its_inner_count() -> None:
    _, count = _drawn("impulse", VALID["impulse"])
    pivots = audit_module.label_pivots(count)
    ended = _node(1, S.DOUBLE_COMBO, triangle_ended=True)
    plain = _node(1, S.DOUBLE_COMBO)
    assert [v.rule_id for v in evaluate_trusted(S.IMPULSE, pivots, {1: ended})] == [R.R_IMP_4]
    assert evaluate_trusted(S.IMPULSE, pivots, {1: plain}) == ()


def test_truncated_c_with_a_known_structure() -> None:
    _, count = _drawn("zigzag", [100, 110, 104, 108])
    pivots = audit_module.label_pivots(count)
    assert evaluate_trusted(S.ZIGZAG, pivots, {2: _node(2, S.IMPULSE)}) == ()


# --- inner counts ---------------------------------------------------------------------------

ROOT_COUNT = zigzag("c1")
INNER_A = inner_a("c2", "c1")
INNER_W3 = inner_w3("c3", "c2")


def _tree(*counts: LabelCount, strict: bool = False) -> dict[str, CountAudit]:
    return audit_label_counts(
        SERIES, counts, key_prefix="syn", base_scale=BASE_SCALE, strict=strict
    )


def test_a_leg_without_an_inner_count_is_the_users() -> None:
    audit = _tree(ROOT_COUNT)["c1"]
    assert audit.status is AuditStatus.VALID
    for leg in audit.legs:
        assert (leg.source, leg.verified, leg.inner) == (USER_SOURCE, True, None)
        assert (leg.endpoint_scale, leg.verified_scale, leg.frc3_cause) == (None, None, None)
        assert (leg.verified_structures, leg.levels, leg.lower) == ((), (), None)


def test_inner_counts_are_audited_recursively() -> None:
    audits = _tree(ROOT_COUNT, INNER_A, INNER_W3)
    assert {a.status for a in audits.values()} == {AuditStatus.VALID}
    assert [(g.source, g.inner_count_id) for g in audits["c1"].legs] == [
        (LABEL_SOURCE, "c2"),
        (USER_SOURCE, None),
        (USER_SOURCE, None),
    ]
    assert audits["c2"].legs[2].inner is audits["c3"]


def test_an_invalid_inner_count_still_rejects_its_leg() -> None:
    """P32 as before: R-FRC-3 here names an inner count that breaks a rule."""
    diagonal = replace(INNER_A, root_structure="diagonal")  # wave 4 outside wave 1
    audits = _tree(ROOT_COUNT, diagonal)
    assert _rules(audits["c2"]) == {R.R_DIA_7}
    (violation,) = audits["c1"].violations
    assert (violation.rule_id, violation.leg) == (R.R_FRC_3, "A")
    assert "c2" in violation.message and "R-DIA-7" in violation.message
    assert audits["c1"].legs[0].verified is False


def test_the_type_of_an_inner_count_is_used_in_the_parent() -> None:
    """A valid inner count of the wrong type breaks the parent's type rule (R-ZZ-1)."""
    flat_a = replace(INNER_A, root_structure="triple_zigzag", pivots=INNER_A.pivots)
    labels = STRUCTURE_LABELS["triple_zigzag"]
    flat_a = replace(
        flat_a,
        pivots=tuple(replace(p, label=x) for p, x in zip(INNER_A.pivots, labels, strict=True)),
    )
    audits = _tree(ROOT_COUNT, flat_a)
    assert audits["c2"].status is AuditStatus.VALID, [str(v) for v in audits["c2"].violations]
    assert [(v.rule_id, v.leg) for v in audits["c1"].violations] == [(R.R_ZZ_1, "A")]


# --- scales, incomplete counts, the engine ----------------------------------------------------


def test_a_pivot_on_no_scale_is_reported_but_blocks_nothing() -> None:
    """The engine's scales are no rule: the presence table keeps the fact."""
    series, count = _drawn("zigzag", VALID["zigzag"])
    cut = OHLCVSeries(candles=series.candles[: count.pivots[-1].bar + 1])
    audit = audit_count(cut, count, key="k", base_scale=N)
    assert audit.pivots[-1].scales == ()
    assert audit.count_scale is None
    assert audit.status is AuditStatus.VALID
    strict = audit_count(cut, count, key="k", base_scale=N, strict=True)
    assert strict.status is AuditStatus.NOT_ON_SCALE


def test_an_incomplete_count_stays_incomplete_without_findings() -> None:
    series, count = _drawn("impulse", VALID["impulse"])
    audit = audit_count(
        series, replace(count, pivots=count.pivots[:4]), key="k", base_scale=N
    )
    assert audit.status is AuditStatus.INCOMPLETE
    assert audit.violations == ()


def test_the_engine_is_not_asked(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("the engine was asked for an inner structure")

    monkeypatch.setattr(audit_module, "diagnose_leg", refuse)
    monkeypatch.setattr(audit_module, "evaluate_pattern", refuse)
    assert _tree(ROOT_COUNT, INNER_A)["c1"].status is AuditStatus.VALID
    with pytest.raises(AssertionError, match="engine was asked"):
        _tree(ROOT_COUNT, strict=True)


def test_strict_keeps_the_engine_audit() -> None:
    audit = _tree(ROOT_COUNT, strict=True)["c1"]
    assert [(v.rule_id, v.leg) for v in audit.violations] == [(R.R_FRC_3, "A")]
    assert {leg.source for leg in audit.legs} == {ENGINE_SOURCE}


def test_gold_set_audits_trust_by_default_and_read_inner_counts() -> None:
    gold = label_set_of_file(json_path("tree"))
    audits = {a.key.rpartition("#")[2]: a for a in audit_gold_set(gold)}
    assert audits["r1"].legs[0].source == LABEL_SOURCE
    assert {leg.source for a in audits.values() for leg in a.legs} == {LABEL_SOURCE, USER_SOURCE}
    assert [k for k, a in audits.items() if a.status is not AuditStatus.VALID] == ["r3", "d3"]
    scales = {a.key: 4 for a in audits.values()}
    fitted = audit_gold_set_at_scales(gold, scales)
    assert {k: (a.status, a.violations) for k, a in fitted.items()} == {
        a.key: (a.status, a.violations) for a in audits.values()
    }
    strict = audit_gold_set(gold, strict=True)
    assert {leg.source for a in strict for leg in a.legs} == {ENGINE_SOURCE}


def test_inner_position_rules_are_kept() -> None:
    audits = _tree(ROOT_COUNT, INNER_A)
    assert audits["c2"].wave_position == wave_position_for_label("A")
