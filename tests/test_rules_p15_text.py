"""Bind the P15 rule texts (R-DEC-5/6 recent end, R-FRC-4 finer-scale descent) to the doc.

The behaviour itself is implemented and tested in P15.2 (R-DEC-5/6) and P15.3 (R-FRC-4);
this module pins the human-written wording so that a silent edit of the rules doc is caught.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from elliottlens.pivots.multiscale import fine_verification_scales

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
        "son pivotta ya da bir önceki pivotta bitebilir",
        "aşağı → L, yukarı → H",
        "`in_progress` kuyruğudur: etiketlenmez, doğrulanmaz, sayım düğümü değildir",
        "son muma kadar tüm mumlarla kontrol edilir",
    ],
)
def test_r_dec_5_states_recent_end_and_tail(phrase: str) -> None:
    assert phrase in _rule_line("R-DEC-5")


@pytest.mark.parametrize(
    "phrase",
    [
        "Kapsam = sayım başlangıcı → sayım bitişi",
        "Kapsam ve puan eşitse son pivotta biten önce gelir",
    ],
)
def test_r_dec_6_states_scope_and_tie_break(phrase: str) -> None:
    assert phrase in _rule_line("R-DEC-6")


@pytest.mark.parametrize(
    "phrase",
    [
        "atomik olmadığı ilk ölçekte doğrulanamazsa ya da o ölçekte R-PIV-6 engeli varsa",
        "bir sonraki ince ölçekte denenir",
        "Küme dışına inilmez, sayım derecesi değişmez",
        "`verified_scale`",
    ],
)
def test_r_frc_4_states_finer_scale_descent(phrase: str) -> None:
    assert phrase in _rule_line("R-FRC-4")


@pytest.mark.parametrize("base", [5, 6, 10, 15, 20, 30])
def test_r_frc_4_descent_set_is_bounded_by_fine_scales(base: int) -> None:
    """'Küme dışına inilmez': the finest scale a leg may descend to is min(N/2, N/4) >= 2."""
    fine = fine_verification_scales(base)
    assert min(fine) == max(base // 4, 2)
    assert all(scale >= 2 for scale in fine)
