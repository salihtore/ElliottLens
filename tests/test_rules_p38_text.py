"""P38.1: rule text of the R-PIV-2 equal-wick variant limit.

The human decided the sentence (2026-12-21). It is pinned so a silent edit is caught.
"""

from __future__ import annotations

from pathlib import Path

RULES_DOC = Path(__file__).resolve().parent.parent / "docs" / "elliott_rules.md"
R_PIV_2_LIMIT = (
    " Bir sayım ölçeğinde eşit fitil seçeneklerinin çarpımı 1024'ü aşarsa her grubun ilk mumu "
    "alınır ve sonuç 'varyantlar kesildi' diye işaretlenir."
)
R_PIV_2_BEFORE = (
    "- **R-PIV-2** Fitilleri tam eşit ikili tepe/dip: pivot motoru ikisini de aday olarak "
    "işaretler (`tie_group`). Seçim sayım katmanında, iç sayıma veya önceki yapının parçası olup "
    "olmamasına göre yapılır."
)


def _bullet(rule_id: str) -> str:
    lines = RULES_DOC.read_text(encoding="utf-8").splitlines()
    found = [line for line in lines if line.startswith(f"- **{rule_id}**")]
    assert len(found) == 1
    return found[0]


def test_r_piv_2_is_the_old_text_followed_only_by_the_decided_sentence() -> None:
    assert _bullet("R-PIV-2") == R_PIV_2_BEFORE + R_PIV_2_LIMIT
