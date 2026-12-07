"""Bind the P18 rule texts (single diagonal structure, WXYXZ triple three).

Human decisions (P18.2): ``leading_diagonal``/``ending_diagonal`` merge into one ``diagonal``
(5-3-5-3-5 or 3-3-3-3-3, never mixed; positions 1, 5, A, C, never 3) and the triple three
W-X-Y-XX-Z extends R-WXY-1..4. This module pins the wording so a silent edit is caught.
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
    assert "1., 5., A ve C dalgası olabilir" in line
    assert "3. dalga olamaz" in line


@pytest.mark.parametrize(
    "rule_id",
    ["R-DIA-1", "R-DIA-4", "R-DIA-6", "G-DIA-1", "R-WXY-1", "R-WXY-2", "R-WXY-3", "R-WXY-4"],
)
def test_other_rules_are_unchanged(rule_id: str) -> None:
    unchanged = {
        "R-DIA-1": "4. dalga 1. dalga bölgesine girebilir (örtüşme serbest). 3. dalga en kısa "
        "olamaz.",
        "R-DIA-4": "Diyagonalde 2. ve 4. dalgalar flat OLAMAZ (zigzag veya zigzag türevi "
        "olmalı).",
        "R-DIA-6": "2. dalga 1. dalganın başlangıcını geçemez.",
        "G-DIA-1": "Diyagonalde (öncü ve bitiş) 4. dalga 1. dalganın fiyat alanına girmiyorsa",
        "R-WXY-1": "Çift/üçlü düzeltme: W-X-Y(-X-Z); X bağlantı dalgası üçlüdür.",
        "R-WXY-2": "W, Y, Z basit düzeltmelerdir (zigzag, flat); üçgen yalnızca son bileşen "
        "(Y/Z) olarak olabilir.",
        "R-WXY-3": "X dalgası W'nin başlangıcını geçemez (X, W'yi %100'den az geri alır). W ve "
        "Y aynı yöndedir.",
        "R-WXY-4": "W-X-Y sayımının geçersizleşme seviyesi W'nin başlangıcıdır.",
    }
    assert unchanged[rule_id] in _rule_line(rule_id)


@pytest.mark.parametrize(
    "phrase",
    [
        "Üçlü üç (`wxyxz`, etiketler W-X-Y-XX-Z)",
        "R-WXY-1–4 aynı mantıkla genişletilir",
        "X ve XX bağlantı dalgaları üçlüdür",
        "üçgen yalnızca son bileşen (Z) olabilir",
        "X ve XX, W'nin başlangıcını geçemez",
        "Geçersizleşme seviyesi W'nin başlangıcıdır",
    ],
)
def test_r_wxy_5_triple_three(phrase: str) -> None:
    assert phrase in _rule_line("R-WXY-5")


def test_r_wxy_5_is_a_rule_id() -> None:
    assert RuleId("R-WXY-5") is RuleId.R_WXY_5
