"""P38.1: rule text of the R-PIV-2 equal-wick variant limit, and of R-DEC-2a (unverified list).

The human decided both texts (2026-12-21; R-DEC-2a revised the same day: draft labels when
selected, order of the counts within a group). P52 (2026-12-22): above the limit the candle is
chosen by the inner structure of its two legs; the list keeps the first three of a group. They
are pinned so a silent edit is caught.
"""

from __future__ import annotations

from pathlib import Path

RULES_DOC = Path(__file__).resolve().parent.parent / "docs" / "elliott_rules.md"
R_PIV_2_LIMIT = (
    " Bir sayım ölçeğinde eşit fitil seçeneklerinin çarpımı 1024'ü aşarsa, her eşit fitil "
    "grubunda komşu iki bacağından daha çoğunun iç yapısı doğrulanan mum seçilir; eşitlikte ilk "
    "mum alınır. Sonuç 'varyantlar kesildi' diye işaretlenir."
)
R_PIV_2_BEFORE = (
    "- **R-PIV-2** Fitilleri tam eşit ikili tepe/dip: pivot motoru ikisini de aday olarak "
    "işaretler (`tie_group`). Seçim sayım katmanında, iç sayıma veya önceki yapının parçası olup "
    "olmamasına göre yapılır."
)
R_DEC_2A = (
    "- **R-DEC-2a** [KURAL] İsteğe bağlı tanı listesi: tek ihlali R-FRC-3 olan aday (bütün fiyat "
    "kurallarına uyar, en az bir bacağının iç yapısı doğrulanamaz) \"iç yapısı doğrulanamadı\" "
    "listesinde ayrıca gösterilebilir. Bu aday sayım değildir: kesin etiketle gösterilmez, etiket "
    "kümesine kaydedilmez; sayım listesine, puanlara ve sıraya girmez. Seçildiğinde soluk ve soru "
    "işaretli (ör. W?, 3?) taslak etiketle gösterilebilir. Doğrulanmış ama ters türde olan bacak "
    "(5 gereken yerde 3) eksik doğrulama sayılmaz; o aday listeye girmez. Aynı ilk pivot, son "
    "pivot ve yapıda sayımlarla aynı sıralamada (R-DEC-5, R-DEC-6) en çok ilk 3 aday kalır; "
    "liste bu sırayla verilir ve en çok 10 adaydır. Aynı ilk ve son pivotta geçerli bir sayım "
    "varsa aday \"aynı uçlarda doğrulanmış sayım var\" uyarısını taşır. Her doğrulanamayan bacak "
    "nedenini taşır: bacak çok kısa (R-FRC-4), ölçekte iç pivot yok (R-FRC-4), dış mum "
    "(R-PIV-6), iç sayım doğrulanmadı (R-FRC-3)."
)


def _bullet(rule_id: str) -> str:
    lines = RULES_DOC.read_text(encoding="utf-8").splitlines()
    found = [line for line in lines if line.startswith(f"- **{rule_id}**")]
    assert len(found) == 1
    return found[0]


def test_r_piv_2_is_the_old_text_followed_only_by_the_decided_sentence() -> None:
    assert _bullet("R-PIV-2") == R_PIV_2_BEFORE + R_PIV_2_LIMIT


def test_r_dec_2a_is_the_decided_text_right_below_r_dec_2() -> None:
    lines = RULES_DOC.read_text(encoding="utf-8").splitlines()
    index = lines.index(_bullet("R-DEC-2"))
    assert lines[index + 1] == R_DEC_2A
    assert _bullet("R-DEC-2a") == R_DEC_2A
    assert "TODO(user)" not in R_DEC_2A
