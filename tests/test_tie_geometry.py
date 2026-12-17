"""P15.6: measure wave 4 / wave 1 overlap and 1-3 / 2-4 trend lines of tied counts.

Measurement only: no rule or guideline changes (docs/elliott_rules.md is quoted, not edited).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from script_loader import load_script

from elliottlens.data.schema import OHLCVSeries

ROOT = Path(__file__).resolve().parent.parent
dr = load_script("diagnosis_report")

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
    # P31: R-DIA-1 only says which wave may not be the shortest; the overlap is R-DIA-7.
    assert "**R-DIA-1** [KURAL] 3. dalga 1., 3. ve 5. dalgalar arasında en kısa olamaz." in quote
    assert "**R-IMP-3**" in quote


def test_real_xrp_n10_top_four_tie_geometry(real_xrp_series: OHLCVSeries) -> None:
    section = dr.tie_geometry_section(real_xrp_series)
    rows = [line for line in section if line.startswith("| ") and "sıra" not in line]
    # P31.2: until P30 the first counts were the impulse and the diagonal on
    # 99-360-386-572-619-960, whose wave 4 does not enter wave 1. Such a diagonal is no
    # diagonal any more (R-DIA-7), neither as the root nor as the impulse's wave 1.
    counts = dr.rank_all_counts(real_xrp_series, 10).ranked_counts
    assert (99, 360, 386, 572, 619, 960) not in {rc.count.pivot_indices for rc in counts}
    top = [rc for rc in counts[:4] if len(rc.count.pivot_indices) == 6]
    assert len(rows) == len(top)
    for row, rc in zip(rows, top, strict=True):
        assert "-".join(str(b) for b in rc.count.pivot_indices) in row
        assert rc.count.structure.value in row
    # Every five-wave diagonal among the counts overlaps.
    by_bar = {p.index: p for scale in dr.levels_for(real_xrp_series, 10)[1].values() for p in scale}
    diagonals = [rc.count for rc in counts if rc.count.structure.value == "diagonal"]
    assert diagonals
    for node in diagonals:
        prices = [by_bar[bar].price for bar in node.pivot_indices]
        assert dr.five_wave_geometry(node.pivot_indices, prices).overlap >= 0.0
