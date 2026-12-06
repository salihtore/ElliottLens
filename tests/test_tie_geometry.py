"""P15.6: measure wave 4 / wave 1 overlap and 1-3 / 2-4 trend lines of tied counts.

Measurement only: no rule or guideline changes (docs/elliott_rules.md is quoted, not edited).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "diagnosis_report", ROOT / "scripts" / "diagnosis_report.py"
)
assert _spec is not None and _spec.loader is not None
dr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dr)

REAL_CSV = ROOT / "data" / "xrpusdt_5m.csv"


def test_geometry_of_a_contracting_overlapping_up_wedge() -> None:
    # Up: 1 = 100->130, 2 -> 115, 3 -> 138, 4 -> 128 (below wave 1's end 130: overlap 2).
    g = dr.five_wave_geometry((0, 10, 20, 30, 40, 50), (100.0, 130.0, 115.0, 138.0, 128.0, 148.0))
    assert g.direction == "up"
    assert g.wave4_enters_wave1 is True
    assert g.overlap == pytest.approx(2.0)
    assert g.lines == "daralıyor"  # 1-3 (slope 0.4) rises slower than 2-4 (0.65)


def test_geometry_of_a_non_overlapping_expanding_down_count() -> None:
    g = dr.five_wave_geometry((0, 10, 20, 30, 40, 50), (100.0, 90.0, 95.0, 70.0, 85.0, 50.0))
    assert g.direction == "down"
    assert g.wave4_enters_wave1 is False  # 85 stays below wave 1's end 90
    assert g.overlap == pytest.approx(-5.0)
    assert g.lines == "genişliyor"


def test_rules_quote_contains_r_dia_and_r_imp_3_lines() -> None:
    quote = "\n".join(dr.rule_quotes(("R-IMP-3", "R-DIA-1", "R-DIA-2", "R-DIA-3")))
    assert "**R-DIA-1** 4. dalga 1. dalga bölgesine girebilir (örtüşme serbest)" in quote
    assert "**R-IMP-3**" in quote


def test_real_xrp_n10_top_four_tie_geometry() -> None:
    if not REAL_CSV.is_file():
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    section = "\n".join(dr.tie_geometry_section(dr.load_csv(REAL_CSV)))
    assert "99-360-386-572-619-960" in section
    assert "| 1 | 1 | impulse |" in section
    # P16.2 (G-DIA-1): the non-overlapping leading diagonal on the same pivots no longer ties
    # with the impulse (P15.6 had it at #4 in tie group 1); only the two impulses stay tied.
    assert "| 2 | 1 | impulse |" in section
    assert "| 1 | leading_diagonal |" not in section
    assert "hayır" in section  # wave 4 does not enter wave 1
    assert "genişliyor" in section
