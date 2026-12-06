"""P17.3/P17.4/P17.7: ``scripts/gold_report.py`` tables on the synthetic fixture set."""

from __future__ import annotations

from pathlib import Path

import pytest
from script_loader import load_script

from elliottlens.labels.audit import audit_gold_set
from elliottlens.labels.goldset import discover_label_set

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"


@pytest.fixture(scope="module")
def report():
    return load_script("gold_report")


def test_audit_table_lists_each_gold_count_with_rules_and_scales(report) -> None:
    audits = audit_gold_set(discover_label_set(FIXTURES), base_scale=4)
    table = report.render_audit_table(audits)
    lines = table.splitlines()
    assert lines[0].startswith("| Altın sayım |")
    assert any(f"{STEM}#c1" in line and "impulse" in line for line in lines)
    row = next(line for line in lines if f"{STEM}#c1" in line)
    assert "geçersiz" in row
    assert "R-FRC-3 (1, 3, 4, 5)" in row
    assert "2: 2" in row  # leg 2 verified on scale 2


def test_audit_legs_table_explains_unverified_legs(report) -> None:
    audits = audit_gold_set(discover_label_set(FIXTURES), base_scale=4)
    table = report.render_leg_table(audits)
    row = next(line for line in table.splitlines() if f"{STEM}#c1" in line and "| 1 |" in line)
    assert "atomik" in row


def test_pivot_note_for_end_of_data(report) -> None:
    assert report.pivot_note(bar=91, scales=(), candle_count=93) == "yok (veri sonuna 1 mum)"
    assert report.pivot_note(bar=50, scales=(2, 3), candle_count=93) == "2, 3"
    assert report.pivot_note(bar=50, scales=(), candle_count=93) == "yok"


def test_compare_table_rows_per_scale(report) -> None:
    from elliottlens.labels.compare import compare_gold_set

    rows = compare_gold_set(discover_label_set(FIXTURES))
    table = report.render_compare_table(rows)
    lines = table.splitlines()
    assert lines[0].startswith("| Altın sayım | N |")
    assert "±2 bar" in lines[0]
    body = [line for line in lines[2:] if f"{STEM}#c1" in line]
    assert len(body) == 4
    assert "oto → " in body[0]
    assert body[1].split("|")[2].strip() == "10"


def test_compare_table_shows_analysis_errors(report) -> None:
    from elliottlens.labels.compare import Comparison

    row = Comparison(
        "k", "zigzag", (1, 2, 3, 4), 10, 10, False, 0, None, None, None, "ValueError: x"
    )
    assert "analiz hatası: ValueError: x" in report.render_compare_table([row])


def test_xrp_golden_window_search(report) -> None:
    from test_golden_xrp_pivots import _build_reconstructed_series, _load_golden

    n, entries = _load_golden()
    series, _ = _build_reconstructed_series(n, entries)
    assert report.golden_window_match(series) is True
    from elliottlens.labels import load_label_file

    other = load_label_file(FIXTURES / f"{STEM}.json").series
    assert report.golden_window_match(other) is False


def test_xrp_section_reports_missing_file(report, tmp_path) -> None:
    text = report.render_xrp_section(tmp_path)
    assert "data/xrp_c_5m.csv" in text
    assert "yok" in text
    assert "test_golden_xrp_real_ohlcv_when_provided_in_data_dir" in text
    assert "test_invariant_5_real_xrp_has_no_zigzag_with_three_leg_impulses" in text


def test_full_report_has_every_section(report) -> None:
    text = report.render_report(FIXTURES)
    for heading in (
        "# P17 — Altın etiket kümesi raporu",
        "## Özet",
        "## Altın küme",
        "## P17.3 — İnsan sayımlarının kural denetimi",
        "## P17.4 — Araçla karşılaştırma",
        "## P17.6 — `data/xrp_c_5m.csv`",
    ):
        assert heading in text
    assert "scripts/gold_report.py --out docs/quality/P17_gold_report.md" in text
    assert f"{STEM}#c1" in text


def test_committed_report_is_reproducible(report) -> None:
    labels = ROOT / "data" / "labels"
    if not labels.is_dir() or not any(labels.glob("*.json")):
        pytest.skip("data/labels/ not present (data/ is git-ignored).")
    committed = (ROOT / "docs" / "quality" / "P17_gold_report.md").read_text(encoding="utf-8")
    assert committed == report.render_report(labels), (
        "regenerate: scripts/gold_report.py --out docs/quality/P17_gold_report.md"
    )
