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
