"""P19.5: ``docs/quality/P19_gold_report.md`` — the P18 report plus Oto N and N_label side by side
(P19.2), the resolution indicator (P19.3) and the R-FRC-3 cause distribution for both N;
reproducible with ``scripts/gold_report.py --phase P19``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from script_loader import load_script

from elliottlens.labels.audit import (
    Frc3Cause,
    audit_gold_set,
    audit_gold_set_at_scales,
    frc3_cause_counts,
)
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.label_scale import label_scales

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
COMMAND = "scripts/gold_report.py --phase P19 --out docs/quality/P19_gold_report.md"


@pytest.fixture(scope="module")
def report():  # type: ignore[no-untyped-def]
    return load_script("gold_report")


@pytest.fixture(scope="module")
def p19_text(report) -> str:  # type: ignore[no-untyped-def]
    return report.render_report(FIXTURES, phase="P19")


def test_p19_is_a_report_phase(report) -> None:  # type: ignore[no-untyped-def]
    assert "P19" in report.REPORT_PHASES


def test_p19_report_has_p18_sections_and_p19_additions(p19_text: str) -> None:
    for heading in (
        "# P19 — Altın etiket kümesi raporu",
        "## Özet",
        "## Altın küme",
        "## P18.3 — İçe aktarım (schema_version 1 ve 2)",
        "## P19.2 — Etiket-uyumlu N: oto N ve N_label yan yana",
        "## P19.3 — Çözünürlük göstergesi",
        "## P17.3 — İnsan sayımlarının kural denetimi",
        "### R-FRC-3 nedenleri: oto N ve N_label (P19.5)",
        "## P17.4 — Araçla karşılaştırma",
        "### Alt sayımlar (P18.4)",
        "## P17.6 — `data/xrp_c_5m.csv`",
    ):
        assert heading in p19_text, heading
    assert COMMAND in p19_text
    assert p19_text.index("## P19.2") < p19_text.index("## P17.3")
    assert "- P19.2 N_label:" in p19_text


def test_cause_table_counts_both_n(report) -> None:  # type: ignore[no-untyped-def]
    gold = discover_label_set(FIXTURES)
    audits = audit_gold_set(gold)
    scales = label_scales(gold)
    label_audits = audit_gold_set_at_scales(gold, {k: s.n for k, s in scales.items()})
    table = report.render_frc3_cause_comparison(audits, label_audits)
    header = table.splitlines()[0]
    assert "Oto N (tüm sayımlar)" in header
    assert "Oto N (N_label'lı sayımlar)" in header
    assert "N_label" in header
    auto = frc3_cause_counts(audits)
    same = frc3_cause_counts([a for a in audits if a.key in label_audits])
    fit = frc3_cause_counts(list(label_audits.values()))
    for cause in Frc3Cause:
        row = next(
            line for line in table.splitlines() if line.startswith(f"| {report.FRC3_CAUSE_TEXT[cause]} |")
        )
        cells = [c.strip() for c in row.split("|")[1:-1]]
        assert cells[1:4] == [str(auto[cause]), str(same[cause]), str(fit[cause])]


def test_p18_report_has_no_p19_sections(report) -> None:  # type: ignore[no-untyped-def]
    text = report.render_report(FIXTURES, phase="P18")
    assert "P19" not in text


def test_committed_p19_report_is_reproducible(report) -> None:  # type: ignore[no-untyped-def]
    labels = ROOT / "data" / "labels"
    if not labels.is_dir() or not any(labels.glob("*.json")):
        pytest.skip("data/labels/ not present (data/ is git-ignored).")
    committed = (ROOT / "docs" / "quality" / "P19_gold_report.md").read_text(encoding="utf-8")
    assert committed == report.render_report(labels, phase="P19"), f"regenerate: {COMMAND}"
