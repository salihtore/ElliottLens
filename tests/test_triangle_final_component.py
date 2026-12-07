"""R-TRI-2 / R-WXY-2 (2026-12-06 text): a triangle may be the LAST component (Y/Z) of a
W-X-Y(-X-Z) combination, never W and never a non-final Y. R-WXY-3 equality per R-MEAS-1.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import analyze_pivots
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, WavePosition, is_triangle, is_wxy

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
    assert is_wxy(_wave((100.0, 80.0, 92.0, 72.0), (Z, Z, T))).valid is True
    assert is_wxy(_wave((100.0, 80.0, 92.0, 72.0, 84.0, 66.0), (Z, F, F, Z, T))).valid is True

    w_triangle = is_wxy(_wave((100.0, 80.0, 92.0, 72.0), (T, Z, Z)))
    assert w_triangle.valid is False
    assert RuleId.R_WXY_2 in w_triangle.rule_ids

    middle_y = is_wxy(_wave((100.0, 80.0, 92.0, 72.0, 84.0, 66.0), (Z, Z, T, Z, Z)))
    assert middle_y.valid is False
    assert RuleId.R_WXY_2 in middle_y.rule_ids


def test_r_wxy_3_exact_equality_is_not_a_violation() -> None:
    """R-WXY-3 + R-MEAS-1: X ending exactly at W's start is valid; beyond is not."""
    assert is_wxy(_wave((100.0, 80.0, 100.0, 72.0), (Z, Z, Z))).valid is True
    beyond = is_wxy(_wave((100.0, 80.0, 100.01, 72.0), (Z, Z, Z)))
    assert beyond.valid is False
    assert RuleId.R_WXY_3 in beyond.rule_ids


def test_parser_finds_wxy_whose_final_y_is_a_triangle() -> None:
    """Parser: W zigzag, X three, Y contracting triangle -> a W-X-Y with a triangle Y."""
    prices = (
        fractal_prices((100.0, 80.0, 92.0), "z3")
        + fractal_prices((92.0, 78.0, 88.0, 80.0, 86.0, 82.0), "33333")[1:]
    )
    pivots = pivots_from_prices(prices)

    outcome = analyze_pivots(pivots, max_depth=2)

    doubles = [c for c in outcome.counts if c.structure is StructureKind.WXY]
    assert any(
        len(c.children) == 3 and c.children[2].structure is StructureKind.TRIANGLE
        for c in doubles
    )


def test_parser_never_counts_w_triangle() -> None:
    """Parser: a W-X-Y whose W is a triangle is never produced (R-TRI-2, R-WXY-2)."""
    prices = (
        fractal_prices((100.0, 84.0, 96.0, 86.0, 92.0, 88.0), "33333")
        + fractal_prices((88.0, 95.0, 75.0), "3z")[1:]
    )
    pivots = pivots_from_prices(prices)

    outcome = analyze_pivots(pivots, max_depth=2)

    for count in (*outcome.counts, *outcome.partial_counts):
        if count.structure is StructureKind.WXY:
            assert count.children[0].structure is not StructureKind.TRIANGLE
