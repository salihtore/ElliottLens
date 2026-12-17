"""R-TRI-2 / R-WXY-2 / R-CMB-2: a triangle may be the LAST component (Y/Z) of a combo, never W
and never a non-final Y. R-MZZ-2 equality per R-MEAS-1.

P31.1: a triangle-ended combo is valid only where a triangle is (R-CMB-4), so the positive
cases stand in impulse wave 4.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import analyze_pivots
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, WavePosition, is_complex, is_triangle
from elliottlens.validators.types import COMPLEX_STRUCTURES

Z = StructureKind.ZIGZAG
F = StructureKind.FLAT
T = StructureKind.TRIANGLE


def _wave(
    prices: tuple[float, ...],
    structures: tuple[StructureKind, ...],
    *,
    position: WavePosition | None = None,
) -> Wave:
    up = prices[1] > prices[0]
    t0 = datetime(2025, 1, 1, tzinfo=UTC)
    pivots = tuple(
        Pivot(
            index=i * 5,
            timestamp=t0 + timedelta(minutes=25 * i),
            price=p,
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=5,
        )
        for i, p in enumerate(prices)
    )
    legs = tuple(
        Leg(start=pivots[i], end=pivots[i + 1], structure=s) for i, s in enumerate(structures)
    )
    return Wave(legs=legs, position=position)


TRIANGLE_PRICES = (100.0, 80.0, 96.0, 84.0, 92.0, 86.0)


def test_r_tri_2_triangle_allowed_as_y_or_z_but_not_w() -> None:
    """R-TRI-2: Y/Z (final component) may be a triangle; W may not."""
    for ok in (WavePosition.WAVE_Y, WavePosition.WAVE_Z):
        assert is_triangle(_wave(TRIANGLE_PRICES, (Z,) * 5, position=ok)).valid is True
    res = is_triangle(_wave(TRIANGLE_PRICES, (Z,) * 5, position=WavePosition.WAVE_W))
    assert res.valid is False
    assert RuleId.R_TRI_2 in res.rule_ids


def test_r_wxy_2_triangle_only_as_final_component() -> None:
    """R-WXY-2: W, Y, Z are zigzag/flat; a triangle only as the final Y (double) or Z (triple)."""
    double = (100.0, 80.0, 92.0, 72.0)
    triple = (100.0, 80.0, 92.0, 72.0, 84.0, 66.0)
    wave_4 = WavePosition.WAVE_4
    assert is_complex(_wave(double, (Z, Z, T), position=wave_4)).valid is True
    assert is_complex(_wave(triple, (Z, F, F, Z, T), position=wave_4)).valid is True

    w_triangle = is_complex(_wave(double, (T, Z, Z)))
    assert w_triangle.valid is False
    assert RuleId.R_WXY_2 in w_triangle.rule_ids

    middle_y = is_complex(_wave(triple, (Z, Z, T, Z, F)))
    assert middle_y.valid is False
    assert RuleId.R_CMB_2 in middle_y.rule_ids


def test_r_mzz_2_exact_equality_is_not_a_violation() -> None:
    """R-MZZ-2 + R-MEAS-1: X ending exactly at W's start is valid; beyond is not."""
    assert is_complex(_wave((100.0, 80.0, 100.0, 72.0), (Z, Z, Z))).valid is True
    beyond = is_complex(_wave((100.0, 80.0, 100.01, 72.0), (Z, Z, Z)))
    assert beyond.valid is False
    assert RuleId.R_MZZ_2 in beyond.rule_ids


def test_parser_finds_combo_whose_final_y_is_a_triangle() -> None:
    """Parser: W zigzag, X three, Y triangle -> a double combo in wave 4, none at a root."""
    prices = (
        fractal_prices((100.0, 80.0, 92.0), "z3")
        + fractal_prices((92.0, 78.0, 88.0, 80.0, 86.0, 82.0), "33333")[1:]
    )
    pivots = pivots_from_prices(prices)

    def triangle_ended(position: WavePosition | None) -> bool:
        outcome = analyze_pivots(pivots, max_depth=2, position=position)
        return any(
            c.structure is StructureKind.DOUBLE_COMBO
            and c.children[2].structure is StructureKind.TRIANGLE
            for c in outcome.counts
        )

    assert triangle_ended(WavePosition.WAVE_4)
    assert not triangle_ended(None)  # R-CMB-4: unknown root
    assert not triangle_ended(WavePosition.WAVE_2)


def test_parser_never_counts_w_triangle() -> None:
    """Parser: a W-X-Y whose W is a triangle is never produced (R-TRI-2, R-WXY-2)."""
    prices = (
        fractal_prices((100.0, 84.0, 96.0, 86.0, 92.0, 88.0), "33333")
        + fractal_prices((88.0, 95.0, 75.0), "3z")[1:]
    )
    pivots = pivots_from_prices(prices)

    outcome = analyze_pivots(pivots, max_depth=2)

    for count in (*outcome.counts, *outcome.partial_counts):
        if count.structure in COMPLEX_STRUCTURES:
            assert count.children[0].structure is not StructureKind.TRIANGLE
