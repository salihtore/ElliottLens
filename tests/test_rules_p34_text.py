"""Bind the P34 rule text: R-FLT-2 (flat B limit) and the guideline G-FLT-4.

The human decided both (2026-12-19): B/A < 0.786 is no flat; 0.786 <= B/A < 0.80 is a regular flat
whose score is multiplied by 0.9; from 0.80 on there is no penalty. The two bullets are pinned so a
silent edit is caught.
"""

from __future__ import annotations

from pathlib import Path

from elliottlens.rules import GuidelineId

RULES_DOC = Path(__file__).resolve().parent.parent / "docs" / "elliott_rules.md"
R_FLT_2 = (
    "- **R-FLT-2** [KURAL] B, A'nın en az 0,786'sı kadar geri alır; B/A < 0,786 ise yapı flat "
    "değildir. 0,786 ≤ B/A ≤ 1,0 ise flat düzenlidir (regular); B/A < 0,80 ise geçerli kalır ama "
    "puanı düşer (G-FLT-4)."
)
# Human permission at the P34 gate (2026-12-20): only the closing note was added.
G_FLT_2 = (
    "- **G-FLT-2** [YÖNERGE] Genişleyen flatta B/A genelde 1,236–1,382'dir. B/A > 1,382 ise puan "
    "0,8 ile çarpılır; yapı geçersiz olmaz. Düzenli ve koşan flatta B/A puanlanmaz "
    "(istisna: G-FLT-4)."
)
G_FLT_4 = (
    "- **G-FLT-4** [YÖNERGE] Düzenli flatta B/A genelde en az 0,80'dir. 0,786 ≤ B/A < 0,80 ise "
    "puan 0,9 ile çarpılır; yapı geçersiz olmaz. 0,80 ≤ B/A ≤ 1,0 ise çarpan uygulanmaz. "
    "G-FLT-2'deki \"düzenli flatta B/A puanlanmaz\" hükmünün tek istisnasıdır."
)


def _lines() -> list[str]:
    return RULES_DOC.read_text(encoding="utf-8").splitlines()


def test_g_flt_4_is_a_guideline_id() -> None:
    assert GuidelineId.G_FLT_4.value == "G-FLT-4"


def test_the_two_bullets_read_as_decided() -> None:
    lines = _lines()
    assert lines.count(R_FLT_2) == 1
    assert lines.count(G_FLT_4) == 1


def test_g_flt_2_names_its_exception() -> None:
    assert _lines().count(G_FLT_2) == 1


def test_g_flt_4_follows_g_flt_3_among_the_guidelines() -> None:
    lines = _lines()
    index = lines.index(G_FLT_4)
    assert lines[index - 1].startswith("- **G-FLT-3**")
    assert index > next(i for i, line in enumerate(lines) if line.startswith("## 7."))
    # The section says once that the G-FLT factors are start values (Faz 21).
    assert any("G-FLT maddelerindeki" in line and "Faz 21" in line for line in lines)
