"""P28.2: R-FRC-3 cause (d) "alt veride de doğrulanmadı" and its reason per lower scale.

A leg no R-FRC-4 scale verifies, whose bars the lower candles all cover (R-FRC-5 was tried)
and which the lower candles do not verify either, gets cause (d) instead of (a)/(b)/(c), with
``LowerLegAudit``: the R-FRC-5 reason and ``diagnose_leg`` on the anchored lower scales.
Reporting only: no rule, count or pivot changes. Sets without lower data (the frozen P18/P19
reports) keep their tables: (d) is listed only when some leg has it.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from script_loader import load_script
from strict_audit import audit_count, audit_gold_set
from test_label_lower_tf import LOWER_NAME, PER_BAR, write_label

from elliottlens.labels import LabelIssue, load_label_file
from elliottlens.labels.audit import (
    Frc3Cause,
    LegAudit,
    LowerLegAudit,
    frc3_cause_counts,
)
from elliottlens.labels.goldset import discover_label_set
from elliottlens.rules import RuleId

gold_report = load_script("gold_report")


def _legs(path: Path, count: int = 0, *, lower: bool = True) -> dict[str, LegAudit]:
    label_file = load_label_file(path)
    audit = audit_count(
        label_file.analysis_series(),
        label_file.counts[count],
        key="k",
        lower=label_file.lower if lower else None,
    )
    return {leg.label: leg for leg in audit.legs}


def test_leg_unverified_on_the_lower_data_gets_cause_d(tmp_path: Path) -> None:
    legs = _legs(write_label(tmp_path))
    leg = legs["3"]
    assert leg.verified_scale is None
    assert leg.frc3_cause is Frc3Cause.LOWER_UNVERIFIED
    assert leg.lower is not None
    assert (leg.lower.interval, leg.lower.rule_id, leg.lower.end_beyond_scales) == (
        "15m", RuleId.R_FRC_3, ()
    )
    # Lower scales 3 and 2 (N = 7 -> 3, 2) in 15m candles: atomic on 3, searched on 2.
    assert [(lv.scale, lv.status) for lv in leg.lower.levels] == [(3, "atomic"), (2, "searched")]
    assert leg.lower.levels[1].best == "zigzag: R-FRC-3(B), R-ZZ-1(A)"
    # Verified legs have neither a cause nor a lower audit.
    assert legs["1"].verified_timeframe == "15m"
    assert (legs["1"].frc3_cause, legs["1"].lower) == (None, None)


def test_without_lower_data_the_causes_are_unchanged(tmp_path: Path) -> None:
    legs = _legs(write_label(tmp_path), lower=False)
    assert all(leg.lower is None for leg in legs.values())
    assert Frc3Cause.LOWER_UNVERIFIED not in {leg.frc3_cause for leg in legs.values()}
    assert legs["3"].frc3_cause is not None


def test_lower_data_not_covering_the_leg_keeps_the_r_frc_4_cause(tmp_path: Path) -> None:
    path = write_label(tmp_path)
    lines = (tmp_path / LOWER_NAME).read_text(encoding="utf-8").splitlines()
    # c2 leg A is 8 -> 10: bar 9 loses its 15m candles, so R-FRC-5 is not tried there.
    kept = [line for n, line in enumerate(lines) if not 1 + 9 * PER_BAR <= n < 1 + 10 * PER_BAR]
    (tmp_path / LOWER_NAME).write_text("\n".join(kept) + "\n", encoding="utf-8")
    with_partial = _legs(path, 1)["A"]
    without = _legs(path, 1, lower=False)["A"]
    assert with_partial.lower is None
    assert with_partial.frc3_cause is without.frc3_cause is not None
    assert with_partial.frc3_cause is not Frc3Cause.LOWER_UNVERIFIED


def test_cause_counts_list_d_only_when_present(tmp_path: Path) -> None:
    label_file = load_label_file(write_label(tmp_path))
    args = (label_file.analysis_series(), label_file.counts[0])
    with_lower = frc3_cause_counts([audit_count(*args, key="k", lower=label_file.lower)])
    without = frc3_cause_counts([audit_count(*args, key="k")])
    assert with_lower[Frc3Cause.LOWER_UNVERIFIED] == 3  # c1 legs 3, 4, 5
    assert Frc3Cause.LOWER_UNVERIFIED not in without
    assert list(without) == [c for c in Frc3Cause if c is not Frc3Cause.LOWER_UNVERIFIED]


def test_leg_reason_gives_the_lower_reason_first(tmp_path: Path) -> None:
    leg = _legs(write_label(tmp_path))["3"]
    text = gold_report.leg_reason(leg)
    assert text.startswith(
        "alt veri 15m: ölçek 3: atomik; ölçek 2: zigzag: R-FRC-3(B), R-ZZ-1(A) | üst: "
    )
    blocked = LowerLegAudit("1s", RuleId.R_PIV_3, (8, 4), ())
    assert gold_report.lower_reason(blocked) == (
        "alt veri 1s: ölçek 8: uç aşılıyor (R-PIV-3); ölçek 4: uç aşılıyor (R-PIV-3)"
    )
    outside = LowerLegAudit("1s", RuleId.R_PIV_6, (), ())
    assert gold_report.lower_reason(outside) == "alt veri 1s: R-PIV-6"


def test_p28_report_has_the_cause_d_section(tmp_path: Path) -> None:
    write_label(tmp_path)
    text = gold_report.render_report(tmp_path, phase="P28", shown_dir="t", strict=True)
    assert "## P28.2 — Alt veride de doğrulanmayan bacaklar (R-FRC-5)" in text
    assert "(d) alt veride de doğrulanmadı" in text
    section = text.split("### (d) bacakları: alt ölçek bazında neden", 1)[1]
    assert "| SYNUSDT_1h_20260101T0000Z_20260102T0700Z#c1 | 3 |" in section


def test_reports_without_lower_data_have_no_cause_d(tmp_path: Path) -> None:
    write_label(tmp_path, None)
    for phase in ("P18", "P19"):
        text = gold_report.render_report(tmp_path, phase=phase, shown_dir="t", strict=True)
        assert "(d)" not in text
        assert "P28" not in text


def test_import_table_prefixes_file_level_warnings(tmp_path: Path) -> None:
    # P28.3: a warning of no count (e.g. LBL-LOWER-TICK) is "dosya: <code>", not "None: <code>".
    write_label(tmp_path)
    gold = discover_label_set(tmp_path)
    (entry,) = gold.entries
    assert entry.label_file is not None
    issues = (
        LabelIssue(entry.json_path.name, "LBL-LOWER-TICK", "m"),
        LabelIssue(entry.json_path.name, "LBL-V1-DEGREE", "m", "c1"),
    )
    patched = replace(entry, label_file=replace(entry.label_file, warnings=issues))
    gold = replace(gold, entries=(patched,))
    p28 = gold_report.render_import_table(gold, header="Uyarılar")
    assert "| Uyarılar |" in p28.splitlines()[0]
    assert "dosya: LBL-LOWER-TICK; c1: LBL-V1-DEGREE" in p28
    assert "None" not in p28
    # Frozen phases keep their header (P18/P19 reports are history).
    assert "| Uyarılar (v1 → v2) |" in gold_report.render_import_table(gold).splitlines()[0]


def test_p28_report_uses_the_new_import_header(tmp_path: Path) -> None:
    write_label(tmp_path)
    text = gold_report.render_report(tmp_path, phase="P28", shown_dir="t")
    assert "| Dereceler | Uyarılar |" in text
    assert "Uyarılar (v1 → v2)" not in text


def test_leg_outcomes_cover_every_leg(tmp_path: Path) -> None:
    write_label(tmp_path)
    gold = discover_label_set(tmp_path)
    audits = audit_gold_set(gold)
    table = gold_report.render_leg_outcome_table(gold, audits)
    total = table.splitlines()[-1].split("|")
    legs = sum(len(a.legs) for a in audits)
    assert total[3].strip() == str(legs)
    assert sum(int(c) for c in total[4:-1]) == legs
