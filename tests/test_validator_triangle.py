"""Tests for triangle corrective wave validator is_triangle (P3.6, R-TRI-1..2, R-MEAS-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, WavePosition, is_triangle


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
    )


def _make_triangle(
    prices: tuple[float, ...],
    structures: tuple[StructureKind, ...] = (StructureKind.ZIGZAG,) * 5,
    *,
    position: WavePosition | None = WavePosition.WAVE_4,
) -> Wave:
    first_up = prices[1] > prices[0]
    pivots = tuple(
        _pivot(
            i * 5,
            p,
            ("L" if i % 2 == 0 else "H") if first_up else ("H" if i % 2 == 0 else "L"),
        )
        for i, p in enumerate(prices)
    )
    legs = tuple(
        Leg(start=pivots[i], end=pivots[i + 1], structure=structures[i])
        for i in range(len(structures))
    )
    return Wave(legs=legs, position=position)


def test_r_tri_1_valid_converging_triangles_both_directions() -> None:
    """R-TRI-1: 3-3-3-3-3 converging triangles pass in both orientations."""
    # Downward-starting symmetric contracting triangle: 100 -> 80 -> 96 -> 84 -> 92 -> 86
    down_sym = _make_triangle((100.0, 80.0, 96.0, 84.0, 92.0, 86.0))
    assert is_triangle(down_sym).valid is True

    # Ascending barrier triangle (flat upper 96->96, rising lower 80->86): converging!
    asc_barrier = _make_triangle((100.0, 80.0, 96.0, 86.0, 96.0, 90.0))
    assert is_triangle(asc_barrier).valid is True

    # Upward-starting contracting triangle: 100 -> 120 -> 104 -> 116 -> 108 -> 113
    up_sym = _make_triangle((100.0, 120.0, 104.0, 116.0, 108.0, 113.0))
    assert is_triangle(up_sym).valid is True


def test_r_tri_1_rejects_non_converging_or_non_corrective_legs() -> None:
    """R-TRI-1: Expanding/parallel channels, motive legs, or Wave E breakout fail."""
    # Expanding (diverging) lines
    expanding = _make_triangle((100.0, 80.0, 96.0, 76.0, 100.0, 72.0))
    res_exp = is_triangle(expanding)
    assert res_exp.valid is False
    assert RuleId.R_TRI_1 in res_exp.rule_ids

    # Parallel channel (flat top 96->96 and flat bottom 80->80)
    parallel = _make_triangle((100.0, 80.0, 96.0, 80.0, 96.0, 80.0))
    res_par = is_triangle(parallel)
    assert res_par.valid is False
    assert RuleId.R_TRI_1 in res_par.rule_ids

    # Motive leg inside triangle (must be 3-3-3-3-3)
    motive_leg = _make_triangle(
        (100.0, 80.0, 96.0, 84.0, 92.0, 86.0),
        structures=(
            StructureKind.IMPULSE,
            StructureKind.ZIGZAG,
            StructureKind.ZIGZAG,
            StructureKind.ZIGZAG,
            StructureKind.ZIGZAG,
        ),
    )
    res_mot = is_triangle(motive_leg)
    assert res_mot.valid is False
    assert RuleId.R_TRI_1 in res_mot.rule_ids

    # Wave E breaks beyond Wave C extreme (83 < 84)
    e_breakout = _make_triangle((100.0, 80.0, 96.0, 84.0, 92.0, 83.0))
    res_e = is_triangle(e_breakout)
    assert res_e.valid is False
    assert RuleId.R_TRI_1 in res_e.rule_ids


def test_r_tri_2_only_allowed_in_wave_4_b_or_x() -> None:
    """R-TRI-2: Triangle is valid in Wave 4, B, X and invalid in Wave 2/A/C or unknown position.

    Since the approved R-TRI-2 text, a root whose position is unknown may not be a triangle.
    """
    prices = (100.0, 80.0, 96.0, 84.0, 92.0, 86.0)
    for ok_pos in (WavePosition.WAVE_4, WavePosition.WAVE_B, WavePosition.WAVE_X):
        assert is_triangle(_make_triangle(prices, position=ok_pos)).valid is True

    for bad_pos in (WavePosition.WAVE_2, WavePosition.WAVE_A, WavePosition.WAVE_C, None):
        res = is_triangle(_make_triangle(prices, position=bad_pos))
        assert res.valid is False
        assert RuleId.R_TRI_2 in res.rule_ids
