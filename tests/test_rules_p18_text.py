"""Bind the rule texts of the single diagonal structure and the complex corrections.

Human decisions (P18.2): ``leading_diagonal``/``ending_diagonal`` merge into one ``diagonal``
(5-3-5-3-5 or 3-3-3-3-3, never mixed; positions 1, 5, A, C, never 3). P31 (human decision):
the W-X-Y / W-X-Y-XX-Z family is four types (R-WXY, R-MZZ, R-CMB) and R-WXY-5 is gone. This
module pins the wording so a silent edit is caught.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from elliottlens.rules import RuleId

ROOT = Path(__file__).resolve().parent.parent
RULES_DOC = ROOT / "docs" / "elliott_rules.md"


def _rule_line(rule_id: str) -> str:
    for line in RULES_DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"- **{rule_id}**"):
            return line
    raise AssertionError(f"{rule_id} not defined in the rules doc")


@pytest.mark.parametrize(
    "phrase",
    [
        "Diyagonal tek yapıdır (`diagonal`)",
        "`leading_diagonal`",
        "`ending_diagonal`",
        "takma ad olarak kabul edilir",
        "genişleyen diyagonal de kabul edilir",
    ],
)
def test_r_dia_2_single_diagonal_structure(phrase: str) -> None:
    assert phrase in _rule_line("R-DIA-2")


@pytest.mark.parametrize(
    "phrase",
    [
        "5-3-5-3-5 ya da 3-3-3-3-3",
        "karışık olamaz",
        "`diagonal_535`",
        "`diagonal_333`",
    ],
)
def test_r_dia_3_internal_structure_not_mixed(phrase: str) -> None:
    assert phrase in _rule_line("R-DIA-3")


def test_r_dia_5_positions() -> None:
    line = _rule_line("R-DIA-5")
    assert "diyagonal itkinin 1. ya da 5. dalgası" in line
    assert "zigzagın A'sı, zigzagın ya da flatın C'si olabilir" in line
    assert "3. dalga olamaz" in line


RULE_TEXTS: dict[str, str] = {
    "R-DIA-1": "3. dalga 1., 3. ve 5. dalgalar arasında en kısa olamaz.",
    "R-DIA-4": "Diyagonalin düzeltici bacakları:",
    "R-DIA-6": "2. dalga 1. dalganın başlangıcını geçemez.",
    "R-WXY-1": "İkili yapının etiketleri W-X-Y, üçlü yapınınki W-X-Y-XX-Z'dir",
    "R-WXY-2": "W, Y ve Z tekil desendir: zigzag, flat ya da üçgen.",
    "R-WXY-3": "W, Y ve Z aynı yöndedir.",
    "R-WXY-4": "Geçersizleşme seviyesi dört türde de W'nin başlangıcıdır.",
    "R-WXY-6": "ikinci X (XX), birinci X'in bittiği yeri geçemez.",
    "R-WXY-7": "en fazla bir üçgen bulunur",
    "R-MZZ-1": "W, Y ve (üçlüde) Z zigzagdır.",
    "R-MZZ-2": "X (üçlüde X ve XX), W'nin başlangıcını geçemez.",
    "R-CMB-1": "Zigzag-X-zigzag ikili zigzagdır (R-MZZ-1).",
    "R-CMB-2": "W, Y ve Z içinde en fazla bir zigzag bulunur.",
    "R-CMB-3": "X (üçlüde X ve XX), W'nin başlangıcını geçemez.",
    "R-CMB-4": "Kombonun yerleri:",
}


@pytest.mark.parametrize("rule_id", sorted(RULE_TEXTS))
def test_rule_texts_are_pinned(rule_id: str) -> None:
    line = _rule_line(rule_id)
    assert "[KURAL]" in line
    assert RULE_TEXTS[rule_id] in line


@pytest.mark.parametrize("gone", ["R-WXY-5", "R-CMB-5"])
def test_removed_ids_are_not_reused(gone: str) -> None:
    """P31: R-WXY-5 was split; R-CMB-5 was dropped from the draft (R-CMB-3 covers it, D3)."""
    assert gone not in RULES_DOC.read_text(encoding="utf-8")
    assert gone not in {rule.value for rule in RuleId}
