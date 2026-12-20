"""P18.5: the audit report splits R-FRC-3 (unverified leg) into its causes; rules unchanged.

(a) resolution limit: the leg is atomic down to the finest R-FRC-4 scale;
(b) R-PIV-6 outside bar: a scale was blocked by a bar that is both high and low;
(c) structure mismatch: interior pivots exist but no 3/5 sub-count is verified.
Legs outside these (no common endpoint scale, depth/search budget) are counted apart.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from script_loader import load_script
from strict_audit import audit_count, audit_gold_set

from elliottlens.labels import load_label_file
from elliottlens.labels.audit import (
    Frc3Cause,
    LegLevel,
    classify_frc3_cause,
    frc3_cause_counts,
)
from elliottlens.labels.goldset import discover_label_set
from elliottlens.rules import RuleId

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"


def _level(scale: int, status: str, *, verified: bool = False) -> LegLevel:
    return LegLevel(
        scale=scale,
        status=status,
        sub_leg_count=None,
        used_by_parser=True,
        verified=verified,
        best=None,
    )


def test_atomic_down_to_the_finest_scale_is_resolution_limit() -> None:
    levels = (_level(8, "atomic"), _level(4, "atomic"), _level(2, "atomic"))
    assert classify_frc3_cause(8, levels) is Frc3Cause.RESOLUTION_LIMIT


def test_outside_bar_block_is_r_piv_6() -> None:
    levels = (_level(8, "atomic"), _level(4, "outside_bar"), _level(2, "outside_bar"))
    assert classify_frc3_cause(8, levels) is Frc3Cause.OUTSIDE_BAR


def test_searched_without_verified_sub_count_is_structure_mismatch() -> None:
    levels = (_level(8, "searched"), _level(4, "outside_bar"))
    assert classify_frc3_cause(8, levels) is Frc3Cause.STRUCTURE_MISMATCH
    assert classify_frc3_cause(8, (_level(4, "atomic"), _level(2, "searched"))) is (
        Frc3Cause.STRUCTURE_MISMATCH
    )


def test_verified_leg_has_no_cause() -> None:
    assert classify_frc3_cause(8, (_level(8, "searched", verified=True),)) is None


def test_other_causes_are_kept_apart() -> None:
    assert classify_frc3_cause(None, ()) is Frc3Cause.NO_ENDPOINT_SCALE
    assert classify_frc3_cause(8, (_level(8, "depth_budget"),)) is Frc3Cause.OTHER
    assert classify_frc3_cause(8, (_level(8, "atomic"), _level(4, "missing_endpoint"))) is (
        Frc3Cause.OTHER
    )


def test_fixture_atomic_impulse_legs_are_resolution_limit() -> None:
    label_file = load_label_file(FIXTURES / f"{STEM}.json")
    audit = audit_count(label_file.series, label_file.counts[0], key="c1", base_scale=4)
    causes = {leg.label: leg.frc3_cause for leg in audit.legs}
    assert causes == {
        "1": Frc3Cause.RESOLUTION_LIMIT,
        "2": None,
        "3": Frc3Cause.RESOLUTION_LIMIT,
        "4": Frc3Cause.RESOLUTION_LIMIT,
        "5": Frc3Cause.RESOLUTION_LIMIT,
    }


def test_every_frc3_violation_has_exactly_one_cause() -> None:
    audits = audit_gold_set(discover_label_set(FIXTURES), base_scale=4)
    counts = frc3_cause_counts(audits)
    frc3 = sum(1 for a in audits for v in a.violations if v.rule_id is RuleId.R_FRC_3)
    unverified = sum(1 for a in audits for leg in a.legs if leg.verified_scale is None)
    assert sum(counts.values()) == unverified
    assert frc3 <= unverified
    # P28.2: (d) is listed only when some leg has it; the fixture set has no lower data.
    assert list(counts) == [c for c in Frc3Cause if c is not Frc3Cause.LOWER_UNVERIFIED]


@pytest.fixture(scope="module")
def report():  # type: ignore[no-untyped-def]
    return load_script("gold_report")


def test_report_summary_table_counts_the_three_categories(report) -> None:  # type: ignore[no-untyped-def]
    audits = audit_gold_set(discover_label_set(FIXTURES), base_scale=4)
    table = report.render_frc3_cause_table(audits)
    lines = table.splitlines()
    assert lines[0].startswith("| Neden |")
    assert any(line.startswith("| (a) çözünürlük sınırı") for line in lines)
    assert any(line.startswith("| (b) R-PIV-6 dış mum") for line in lines)
    assert any(line.startswith("| (c) gerçek yapı uyumsuzluğu") for line in lines)
    counts = frc3_cause_counts(audits)
    assert counts[Frc3Cause.RESOLUTION_LIMIT] >= 4  # at least legs 1, 3, 4, 5 of c1
    row_a = next(line for line in lines if line.startswith("| (a)"))
    assert f"| {counts[Frc3Cause.RESOLUTION_LIMIT]} |" in row_a
    total = next(line for line in lines if line.startswith("| toplam"))
    assert f"| {sum(counts.values())} |" in total


def test_leg_table_shows_the_cause(report) -> None:  # type: ignore[no-untyped-def]
    audits = audit_gold_set(discover_label_set(FIXTURES), base_scale=4)
    table = report.render_leg_table(audits)
    assert table.splitlines()[0].count("R-FRC-3 nedeni") == 1
    row = next(line for line in table.splitlines() if f"{STEM}#c1" in line and "| 1 |" in line)
    assert "(a) çözünürlük sınırı" in row
