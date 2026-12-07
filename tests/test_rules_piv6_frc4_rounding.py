"""Bind the existing behavior to R-FRC-4 (rounding of N/2, N/4) and R-PIV-6 (outside bars).

R-FRC-4: N/2 and N/4 use integer division (rounded down; N=15 -> 7 and 3), at least 2.
R-PIV-6: a bar carrying both a high and a low pivot has unknown intra-bar order; legs that
start or end at it are not verified on that scale (another scale may verify them) and the
pivots themselves are never changed.
"""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

import pytest
from fractal_fixtures import fractal_prices, major_positions, pivots_from_prices

from elliottlens.data.loader import load_csv
from elliottlens.parser import RecursiveParser, analyze_pivots
from elliottlens.parser.recursive import same_bar_high_low_bars
from elliottlens.pivots import Pivot
from elliottlens.pivots.detector import extract_pivots
from elliottlens.pivots.multiscale import fine_verification_scales
from elliottlens.rules import RuleId

ROOT = Path(__file__).resolve().parent.parent
RULES_DOC = ROOT / "docs" / "elliott_rules.md"


def _rule_line(rule_id: str) -> str:
    for line in RULES_DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith(f"- **{rule_id}**"):
            return line
    raise AssertionError(f"{rule_id} not defined in the rules doc")


# --- R-FRC-4 rounding ------------------------------------------------------------------------


def test_r_frc_4_states_integer_division_rounding_down() -> None:
    line = _rule_line("R-FRC-4")
    assert "aşağı yuvarlama" in line
    assert "N=15 → 7 ve 3" in line


@pytest.mark.parametrize(
    ("base", "expected"),
    [(15, (3, 7)), (13, (3, 6)), (11, (2, 5)), (9, (2, 4)), (7, (2, 3)), (6, (2, 3))],
)
def test_fine_scales_for_odd_and_even_n_are_rounded_down_at_least_2(
    base: int, expected: tuple[int, ...]
) -> None:
    """R-FRC-4: N//2 and N//4 (floor), clamped to the minimum scale 2."""
    assert fine_verification_scales(base) == expected
    assert fine_verification_scales(base) == tuple(
        sorted({max(base // 2, 2), max(base // 4, 2)})
    )


# --- R-PIV-6 outside bars --------------------------------------------------------------------


def test_r_piv_6_is_a_rule_id() -> None:
    assert RuleId.R_PIV_6.value == "R-PIV-6"
    assert "mum içi sıra bilinmez" in _rule_line("R-PIV-6")


def _impulse_levels() -> tuple[tuple[Pivot, ...], tuple[Pivot, ...]]:
    """Coarse scale holds the 6 majors; the fine scale holds every sub-leg (5-3-5-3-5)."""
    kinds = "53535"
    fine = pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 140.0, 130.0, 150.0), kinds), scale=2
    )
    coarse = tuple(replace(fine[i], scale=10) for i in major_positions(kinds))
    return coarse, fine


def _with_outside_bar_at(fine: tuple[Pivot, ...], bar: int) -> tuple[Pivot, ...]:
    """Add the opposite-kind pivot on ``bar`` so the bar carries both a high and a low."""
    pos = next(i for i, p in enumerate(fine) if p.index == bar)
    pivot = fine[pos]
    if pivot.kind == "H":
        twin = replace(pivot, kind="L", price=pivot.price - 0.5)
        return (*fine[: pos + 1], twin, *fine[pos + 1 :])
    twin = replace(pivot, kind="H", price=pivot.price + 0.5)
    return (*fine[: pos + 1], twin, *fine[pos + 1 :])


def _leg_options(
    coarse: tuple[Pivot, ...], fine: tuple[Pivot, ...], start_pos: int
) -> tuple[RecursiveParser, int]:
    parser = RecursiveParser(max_depth=2, sub_scales=(fine,))
    parser.prepare(coarse)
    options = parser.leg_options(
        coarse, start_pos=start_pos, end_pos=start_pos + 1, remaining_depth=1, position=None
    )
    return parser, len(options)


def test_leg_ending_at_outside_bar_is_not_verified_on_that_scale() -> None:
    coarse, fine = _impulse_levels()
    _, clean = _leg_options(coarse, fine, start_pos=0)
    assert clean > 0  # wave 1 verifies on the fine scale without the outside bar

    end_bar = coarse[1].index
    outside_fine = _with_outside_bar_at(fine, end_bar)
    assert same_bar_high_low_bars(outside_fine) == frozenset({end_bar})
    parser, count = _leg_options(coarse, outside_fine, start_pos=0)
    assert count == 0
    assert RuleId.R_PIV_6 in {stat.rule_id for stat in parser.stats.rejected_by_rule}


def test_leg_starting_at_outside_bar_is_not_verified_on_that_scale() -> None:
    coarse, fine = _impulse_levels()
    _, clean = _leg_options(coarse, fine, start_pos=1)
    assert clean > 0  # wave 2 verifies on the fine scale without the outside bar

    parser, count = _leg_options(coarse, _with_outside_bar_at(fine, coarse[1].index), 1)
    assert count == 0
    assert RuleId.R_PIV_6 in {stat.rule_id for stat in parser.stats.rejected_by_rule}


def test_outside_bar_does_not_block_legs_that_do_not_touch_it() -> None:
    """Only the legs starting/ending at the outside bar lose verification on that scale."""
    coarse, fine = _impulse_levels()
    outside_fine = _with_outside_bar_at(fine, coarse[1].index)
    for start_pos in (2, 3, 4):
        _, clean = _leg_options(coarse, fine, start_pos)
        _, count = _leg_options(coarse, outside_fine, start_pos)
        assert count == clean > 0


def test_outside_bar_pivots_are_not_changed_by_the_analysis() -> None:
    """R-PIV-6: 'Pivotlar değiştirilmez' -- the parser never edits its input pivots."""
    coarse, fine = _impulse_levels()
    outside_fine = _with_outside_bar_at(fine, coarse[1].index)
    snapshot = tuple(outside_fine)
    analyze_pivots(coarse, max_depth=2, sub_scales=(outside_fine,))
    assert outside_fine == snapshot
    bar = coarse[1].index
    assert {p.kind for p in outside_fine if p.index == bar} == {"H", "L"}


def _real_xrp_path() -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    path = Path(env) if env else ROOT / "data" / "xrpusdt_5m.csv"
    return path if path.exists() else None


@pytest.mark.skipif(_real_xrp_path() is None, reason="real XRP CSV not available (git-ignored)")
def test_real_xrp_outside_bars_keep_both_pivots() -> None:
    """Gate P13: N=2 has outside bars 273/748/930, N=3 has 930; both pivots are kept."""
    path = _real_xrp_path()
    assert path is not None
    series = load_csv(path)
    for scale, bars in ((2, {273, 748, 930}), (3, {930})):
        pivots = extract_pivots(series, scale)
        assert same_bar_high_low_bars(pivots) == frozenset(bars)
        for bar in bars:
            assert {p.kind for p in pivots if p.index == bar} == {"H", "L"}
