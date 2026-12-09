"""Bind the P25 rule text (R-FRC-5, lower timeframe verification).

The human wrote R-FRC-5 into ``docs/elliott_rules.md`` (P25.1). The bullet and its indented
sub-bullets are pinned here so a silent edit is caught. The label-only short-leg check
(``LBL-SHORT-LEG``) is a labelling guideline, not a rule: it must never enter the doc.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from elliottlens.rules import RuleId

ROOT = Path(__file__).resolve().parent.parent
RULES_DOC = ROOT / "docs" / "elliott_rules.md"
FRC5 = "R-FRC-5"


def _doc_lines() -> list[str]:
    return RULES_DOC.read_text(encoding="utf-8").splitlines()


def _rule_block(rule_id: str) -> list[str]:
    """The ``- **rule_id**`` bullet followed by its 2-space indented sub-bullets."""
    lines = _doc_lines()
    for i, line in enumerate(lines):
        if line.startswith(f"- **{rule_id}**"):
            block = [line]
            for sub in lines[i + 1 :]:
                if not sub.startswith("  - "):
                    break
                block.append(sub)
            return block
    raise AssertionError(f"{rule_id} not defined in the rules doc")


def test_r_frc_5_is_a_rule_id() -> None:
    assert RuleId.R_FRC_5.value == FRC5


def test_r_frc_5_appears_exactly_once_in_the_doc() -> None:
    text = RULES_DOC.read_text(encoding="utf-8")
    assert text.count(FRC5) == 1


def test_r_frc_5_is_in_the_fractal_section_after_r_frc_4() -> None:
    lines = _doc_lines()
    frc4 = next(i for i, ln in enumerate(lines) if ln.startswith("- **R-FRC-4**"))
    frc5 = next(i for i, ln in enumerate(lines) if ln.startswith(f"- **{FRC5}**"))
    section6 = next(i for i, ln in enumerate(lines) if ln.startswith("## 6."))
    assert frc4 < frc5 < section6


def test_r_frc_5_has_six_sub_bullets() -> None:
    assert len(_rule_block(FRC5)) == 7


@pytest.mark.parametrize(
    "phrase",
    [
        "(alt zaman dilimiyle doğrulama)",
        "R-FRC-4'ün ölçeklerinin hiçbirinde doğrulanamazsa ya da R-PIV-6 engeli varsa",
        "girdide alt zaman dilimi mumları bulunuyorsa, bacak bu mumlarla doğrulanır",
        "analiz edilen zaman diliminin tam böleni olmalıdır",
        "Yalnızca bir alt zaman dilimi kullanılır",
        "H için en yüksek high, L için en düşük low",
        "Aynı uç fiyat birden çok alt mumda varsa en erken olanı seçilir",
        "5'li bacağın içi 5, 3'lü bacağın içi 3",
        "Ölçekler alt mum birimindedir",
        "R-FRC-4 dizisiyle aynı sayılardır (N/2, N/4, aşağı yuvarlama, en az 2; N sayım ölçeği)",
        "verified_timeframe ve verified_scale taşır",
        "Sayım derecesi ve etiketler değişmez",
        "yalnızca o mumdaki tepe ve dibe bağlı bacaklar için",
        "alt veri tepe ile dibin sırasını gösteriyorsa kalkar",
        "Sıra sayımın gerektirdiğinin tersiyse bacak doğrulanmaz",
        "Tepe ve dip alt veride de aynı mumdaysa engel sürer",
        "Alt veri yoksa ya da bacak alt veride de doğrulanamazsa R-FRC-3 geçerlidir",
    ],
)
def test_r_frc_5_text(phrase: str) -> None:
    assert phrase in " ".join(_rule_block(FRC5))


def test_short_leg_label_check_is_not_a_rule() -> None:
    """``LBL-SHORT-LEG`` is a labelling guideline (human decision, P25): not in doc or RuleId."""
    assert "LBL-SHORT-LEG" not in RULES_DOC.read_text(encoding="utf-8")
    assert all(not rule.value.startswith("LBL") for rule in RuleId)
