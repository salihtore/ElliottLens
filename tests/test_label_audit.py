"""P17.3: audit hand-made counts with the existing validators and R-FRC-3/4 verification."""

from __future__ import annotations

import itertools
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.labels import LabelCount, LabelPivot, load_label_file
from elliottlens.labels.audit import AuditStatus, CountAudit, audit_count, audit_gold_set
from elliottlens.labels.goldset import discover_label_set
from elliottlens.rules import RuleId

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
T0 = datetime(2026, 1, 1, tzinfo=UTC)
HALF_RANGE = 0.5


def _series(vertices: list[tuple[int, float]]) -> OHLCVSeries:
    """Doji candles on a piecewise-linear mid path; high/low = mid +/- 0.5."""
    mids: list[float] = []
    for (b0, m0), (b1, m1) in itertools.pairwise(vertices):
        mids.extend(m0 + (m1 - m0) * (b - b0) / (b1 - b0) for b in range(b0, b1))
    mids.append(vertices[-1][1])
    return OHLCVSeries(
        candles=tuple(
            Candle(T0 + timedelta(hours=i), m, m + HALF_RANGE, m - HALF_RANGE, m, 1.0)
            for i, m in enumerate(mids)
        )
    )


def _count(series: OHLCVSeries, structure: str, points: list[tuple[str, int, str]]) -> LabelCount:
    pivots = tuple(
        LabelPivot(
            time=series.candles[bar].timestamp,
            price=series.candles[bar].high if kind == "H" else series.candles[bar].low,
            kind=kind,  # type: ignore[arg-type]
            label=label,
            bar=bar,
        )
        for label, bar, kind in points
    )
    return LabelCount("t1", structure, "", "mid", True, None, None, pivots, "")


def _rule_legs(audit: CountAudit, rule: RuleId) -> set[str | None]:
    return {v.leg for v in audit.violations if v.rule_id is rule}


# A zigzag whose A and C legs are 5 sub-legs and B is 3 sub-legs on fine scales.
ZIGZAG_VERTICES = [
    (0, 112), (10, 100),
    (12, 104), (14, 102), (16, 108), (18, 106), (20, 110),
    (22, 106), (24, 108), (26, 104),
    (28, 108), (30, 106), (32, 112), (34, 110), (36, 114),
    (46, 105),
]  # fmt: skip


def test_verified_zigzag_is_valid() -> None:
    series = _series(ZIGZAG_VERTICES)
    count = _count(
        series, "zigzag", [("0", 10, "L"), ("A", 20, "H"), ("B", 26, "L"), ("C", 36, "H")]
    )
    audit = audit_count(series, count, key="zz", base_scale=8)
    assert audit.status is AuditStatus.VALID, [str(v) for v in audit.violations]
    assert audit.valid is True
    assert audit.violations == ()
    assert audit.count_scale == 8
    assert [leg.label for leg in audit.legs] == ["A", "B", "C"]
    assert all(leg.verified_scale is not None for leg in audit.legs)
    assert {leg.verified_scale for leg in audit.legs} <= {4, 2}


def test_fixture_impulse_legs_without_internal_pivots_violate_frc3() -> None:
    label_file = load_label_file(FIXTURES / f"{STEM}.json")
    impulse = label_file.counts[0]
    audit = audit_count(label_file.series, impulse, key=f"{STEM}#c1", base_scale=4)
    assert audit.count_scale == 4
    assert audit.status is AuditStatus.INVALID
    assert audit.valid is False
    assert _rule_legs(audit, RuleId.R_FRC_3) == {"1", "3", "4", "5"}
    assert {v.rule_id for v in audit.violations} == {RuleId.R_FRC_3}
    legs = {leg.label: leg for leg in audit.legs}
    assert legs["2"].verified_scale == 2  # zigzag A-B-C seen on fine scale 2
    assert legs["1"].verified_scale is None
    # R-FRC-4: leg 1 is atomic on every scale of the set, so no level searched it.
    assert all(level.status == "atomic" for level in legs["1"].levels)


def test_price_rule_violation_is_reported_with_leg() -> None:
    # Wave 4 (bar 21, low 103.5) enters wave 1 territory (top 106.5): R-IMP-3.
    series = _series(
        [(0, 110), (5, 100), (8, 106), (11, 102), (16, 115), (21, 104), (25, 118), (31, 110)]
    )
    count = _count(
        series,
        "impulse",
        [
            ("0", 5, "L"),
            ("1", 8, "H"),
            ("2", 11, "L"),
            ("3", 16, "H"),
            ("4", 21, "L"),
            ("5", 25, "H"),
        ],
    )
    audit = audit_count(series, count, key="imp", base_scale=2)
    assert audit.valid is False
    assert "4" in _rule_legs(audit, RuleId.R_IMP_3)
    assert any(v.rule_id is RuleId.R_IMP_3 for v in audit.price_violations)


def test_pivot_not_on_any_scale_is_reported() -> None:
    series = _series(ZIGZAG_VERTICES[:-1])  # data ends at C (bar 36): C is no confirmed pivot
    count = _count(
        series, "zigzag", [("0", 10, "L"), ("A", 20, "H"), ("B", 26, "L"), ("C", 36, "H")]
    )
    audit = audit_count(series, count, key="zz", base_scale=8)
    assert audit.status is AuditStatus.NOT_ON_SCALE
    assert audit.valid is False
    assert audit.count_scale is None
    presence = {p.label: p.scales for p in audit.pivots}
    assert presence["C"] == ()
    assert 8 in presence["0"]
    legs = {leg.label: leg for leg in audit.legs}
    assert legs["C"].verified_scale is None
    assert legs["C"].endpoint_scale is None
    assert "C" in _rule_legs(audit, RuleId.R_FRC_3)
    assert audit.price_violations == ()


def test_incomplete_count_skips_root_rules() -> None:
    series = _series(ZIGZAG_VERTICES)
    count = _count(series, "zigzag", [("0", 10, "L"), ("A", 20, "H"), ("B", 26, "L")])
    audit = audit_count(series, count, key="zz", base_scale=8)
    assert audit.status is AuditStatus.INCOMPLETE
    assert audit.valid is None
    assert [leg.label for leg in audit.legs] == ["A", "B"]


def test_audit_is_deterministic_and_uses_auto_n_by_default() -> None:
    label_file = load_label_file(FIXTURES / f"{STEM}.json")
    first = audit_count(label_file.series, label_file.counts[0], key="k")
    second = audit_count(label_file.series, label_file.counts[0], key="k")
    assert first == second
    assert first.base_scale_auto is True


def test_audit_gold_set_covers_every_gold_count() -> None:
    audits = audit_gold_set(discover_label_set(FIXTURES))
    assert [a.key for a in audits] == [f"{STEM}#c1", f"{STEM}#c2"]
    assert all(isinstance(a, CountAudit) for a in audits)


@pytest.mark.parametrize("structure", ["leading_diagonal", "ending_diagonal"])
def test_diagonal_structures_are_audited(structure: str) -> None:
    label_file = load_label_file(FIXTURES / f"{STEM}.json")
    impulse = label_file.counts[0]
    count = LabelCount("d1", structure, "", "mid", True, None, None, impulse.pivots, "")
    audit = audit_count(label_file.series, count, key="d", base_scale=4)
    assert audit.root_structure == structure
    assert audit.status in (AuditStatus.VALID, AuditStatus.INVALID)
