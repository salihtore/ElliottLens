"""P35.3: ``gold_report.py`` trusts the user's legs by default; ``--strict`` is the old report.

The frozen phase reports are reproduced with ``strict=True`` (``test_gold_regression.py``,
``test_p18_report.py``); their text, command line included, does not change.
"""

from __future__ import annotations

import inspect
from pathlib import Path

import pytest
from nested_fixtures import json_path
from script_loader import load_script

from elliottlens.labels.audit import audit_gold_set
from elliottlens.labels.goldset import label_set_of_file

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"


@pytest.fixture(scope="module")
def report():  # type: ignore[no-untyped-def]
    return load_script("gold_report")


@pytest.fixture(scope="module")
def texts(report) -> dict[bool, str]:  # type: ignore[no-untyped-def]
    return {s: report.render_report(FIXTURES, phase="P28", strict=s) for s in (False, True)}


def test_trust_is_the_default(report, texts: dict[bool, str]) -> None:  # type: ignore[no-untyped-def]
    for name in ("render_report", "render_label_scale_section"):
        assert inspect.signature(getattr(report, name)).parameters["strict"].default is False
    assert report.TRUST_TEXT in texts[False]
    assert report.TRUST_TEXT not in texts[True]


def test_the_trusted_report_has_no_engine_findings(texts: dict[bool, str]) -> None:
    trusted, strict = texts[False], texts[True]
    for heading in ("### R-FRC-3 nedenleri", "### (d) bacakları", "R-FRC-3 nedenleri:"):
        assert heading in strict, heading
        assert heading not in trusted, heading
    assert "1: kullanıcı" in trusted and "kullanıcı" not in strict
    # Inner counts are always read: their table is always there.
    assert "### Bacak kaynağı: iç sayımlar (P32.3)" in trusted
    assert "### Bacak kaynağı" not in strict


def test_the_comparison_with_the_tool_is_the_same(texts: dict[bool, str]) -> None:
    """The engine's analysis does not depend on the audit's condition."""
    trusted, strict = (t.split("## P17.4 — Araçla karşılaştırma", 1)[1] for t in texts.values())
    assert trusted == strict


def test_user_legs_in_the_tables(report) -> None:  # type: ignore[no-untyped-def]
    gold = label_set_of_file(json_path("tree"))
    audits = audit_gold_set(gold)
    user = next(leg for a in audits for leg in a.legs if leg.source == "user")
    assert report.leg_outcome(user) == "kullanıcı"
    assert report.leg_reason(user) == "kullanıcıya güvenildi (iç yapı aranmadı)"
    table = report.render_leg_outcome_table(gold, audits)
    legs = sum(len(a.legs) for a in audits)
    header = [c.strip() for c in table.splitlines()[0].split("|")[1:-1]]
    total = [c.strip() for c in table.splitlines()[-1].split("|")[1:-1]]
    assert header[3:] == ["iç sayım", "iç sayım geçersiz", "kullanıcı"]
    assert total[2:] == [str(legs), "3", "1", str(legs - 4)]


def test_the_strict_flag(report, texts: dict[bool, str], tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    args = ["--dir", str(FIXTURES), "--phase", "P28", "--out"]
    for strict, text in texts.items():
        out = tmp_path / f"{strict}.md"
        assert report.main([*args, str(out), *(["--strict"] if strict else [])]) == 0
        assert out.read_text(encoding="utf-8") == text
