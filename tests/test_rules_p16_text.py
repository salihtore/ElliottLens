"""Bind the P16 rule texts (G-DIA-1 diagonal overlap guideline, R-DEC-5/6 provisional end).

The behaviour is implemented and tested in P16.2 (G-DIA-1) and P16.3 (``end_provisional``);
this module pins the human-written wording so that a silent edit of the rules doc is caught.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from elliottlens.rules import GuidelineId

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
        "Diyagonalde (öncü ve bitiş)",
        "4. dalga 1. dalganın fiyat alanına girmiyorsa",
        "diyagonalin yönerge puanı düşer",
        "Kama şartı yoktur",
    ],
)
def test_g_dia_1_states_overlap_guideline(phrase: str) -> None:
    assert phrase in _rule_line("G-DIA-1")


def test_g_dia_1_is_a_guideline_not_a_rule() -> None:
    assert _section_of("G-DIA-1").startswith("## 7. Yönergeler")
    assert GuidelineId("G-DIA-1") is GuidelineId.G_DIA_1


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
