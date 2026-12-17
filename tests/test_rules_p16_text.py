"""Bind the P16 rule texts (diagonal overlap, R-DEC-5/6 provisional end).

This module pins the human-written wording so that a silent edit of the rules doc is caught.
P31 (human decision): the overlap guideline G-DIA-1 became the rule R-DIA-7, and the shape of a
diagonal is the guideline G-DIA-2.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from elliottlens.rules import GuidelineId, RuleId

ROOT = Path(__file__).resolve().parent.parent
RULES_DOC = ROOT / "docs" / "elliott_rules.md"


def _rule_line(rule_id: str) -> str:
    for line in RULES_DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"- **{rule_id}**"):
            return line
    raise AssertionError(f"{rule_id} not defined in the rules doc")


def _section_of(rule_id: str) -> str:
    section = ""
    for line in RULES_DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            section = line
        if line.startswith(f"- **{rule_id}**"):
            return section
    raise AssertionError(f"{rule_id} not defined in the rules doc")


@pytest.mark.parametrize(
    "phrase",
    [
        "[KURAL]",
        "4. dalga 1. dalganın fiyat bölgesine girmek zorundadır",
        "1. dalganın bitişine tam değerse bölgeye girmiş sayılır",
    ],
)
def test_r_dia_7_states_the_overlap_rule(phrase: str) -> None:
    assert phrase in _rule_line("R-DIA-7")


def test_overlap_is_a_rule_and_shape_a_guideline() -> None:
    assert _section_of("R-DIA-7").startswith("## 3. Diyagonal")
    assert RuleId("R-DIA-7") is RuleId.R_DIA_7
    assert _section_of("G-DIA-2").startswith("## 7. Yönergeler")
    assert GuidelineId("G-DIA-2") is GuidelineId.G_DIA_2
    assert "Kama şartı yoktur" in _rule_line("R-DIA-2")
    assert "G-DIA-1" not in {g.value for g in GuidelineId}


@pytest.mark.parametrize(
    "phrase",
    [
        "Geçici bitiş",
        "sayım yönünde bitiş pivotunu aşmışsa",
        "aşağı sayımda daha düşük low, yukarı sayımda daha yüksek high",
        "son dalga açık sayılır",
        "geçersizleşme sayılmaz",
        "`end_provisional: true`",
        '"5?", "C?"',
    ],
)
def test_r_dec_5_states_provisional_end(phrase: str) -> None:
    assert phrase in _rule_line("R-DEC-5")


def test_r_dec_6_provisional_end_does_not_affect_ranking() -> None:
    assert "`end_provisional` sıralamayı etkilemez" in _rule_line("R-DEC-6")
