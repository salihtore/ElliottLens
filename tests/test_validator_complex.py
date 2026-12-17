"""P31.1: the four complex corrections (R-WXY-1..7, R-MZZ-1..2, R-CMB-1..4).

Replaces ``test_validator_wxy.py`` (the former ``wxy``/``wxyxz`` kinds no longer exist).
"""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

import pytest

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import (
    Leg,
    Result,
    StructureKind,
    Wave,
    WavePosition,
    complex_structure,
    is_complex,
    is_double_combo,
    is_double_zigzag,
    is_triple_combo,
    is_triple_zigzag,
)

Z, F, T, I, C, U = (
    StructureKind.ZIGZAG,
    StructureKind.FLAT,
    StructureKind.TRIANGLE,
    StructureKind.IMPULSE,
    StructureKind.CORRECTIVE,
    StructureKind.UNKNOWN,
)
DZ, TZ, DC, TC = (
    StructureKind.DOUBLE_ZIGZAG,
    StructureKind.TRIPLE_ZIGZAG,
    StructureKind.DOUBLE_COMBO,
    StructureKind.TRIPLE_COMBO,
)
DOUBLE = (100.0, 80.0, 92.0, 72.0)
TRIPLE = (100.0, 80.0, 92.0, 72.0, 84.0, 66.0)
W4 = WavePosition.WAVE_4


def _wave(
    prices: tuple[float, ...],
    structures: tuple[StructureKind, ...],
    *,
    position: WavePosition | None = None,
    triangle_ended: tuple[int, ...] = (),
) -> Wave:
    up = prices[1] > prices[0]
    t0 = datetime(2025, 1, 1, tzinfo=UTC)
    pivots = tuple(
        Pivot(
            index=i * 10,
            timestamp=t0 + timedelta(minutes=50 * i),
            price=p,
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=5,
        )
        for i, p in enumerate(prices)
    )
    legs = tuple(
        Leg(
            start=pivots[i],
            end=pivots[i + 1],
            structure=s,
            triangle_ended=i in triangle_ended,
        )
        for i, s in enumerate(structures)
    )
    return Wave(legs=legs, position=position)


def test_structure_kinds_are_the_four_types() -> None:
    """R-WXY-1: four named types; the old ``wxy``/``wxyxz`` names are gone."""
    assert [k.value for k in (DZ, TZ, DC, TC)] == [
        "double_zigzag",
        "triple_zigzag",
        "double_combo",
        "triple_combo",
    ]
    values = {kind.value for kind in StructureKind}
    assert not {"wxy", "wxyxz"} & values


@pytest.mark.parametrize(
    ("structures", "expected"),
    [
        ((Z, Z, Z), DZ),
        ((Z, F, F), DC),
        ((Z, F, T), DC),
        ((F, Z, T), DC),
        ((F, Z, Z), DC),
        ((F, Z, F), DC),
        ((Z, Z, Z, F, Z), TZ),
        ((Z, Z, F, Z, F), TC),
        ((F, Z, Z, Z, T), TC),
        ((F, Z, F, Z, F), TC),
    ],
)
def test_valid_sequences_and_their_type(
    structures: tuple[StructureKind, ...], expected: StructureKind
) -> None:
    """R-MZZ-1, R-CMB-1, R-CMB-2: W, Y (and Z) decide the type."""
    wave = _wave(DOUBLE if len(structures) == 3 else TRIPLE, structures, position=W4)
    assert complex_structure(wave) is expected
    assert is_complex(wave).valid, is_complex(wave).violations


def test_claimed_type_must_match_the_components() -> None:
    """R-MZZ-1, R-CMB-1, R-CMB-2: zigzag-X-zigzag is no combo and a flat makes no zigzag type."""
    zz = _wave(DOUBLE, (Z, Z, Z))
    assert is_double_zigzag(zz).valid
    assert RuleId.R_CMB_1 in is_double_combo(zz).rule_ids
    zf = _wave(DOUBLE, (Z, Z, F))
    assert is_double_combo(zf).valid
    assert RuleId.R_MZZ_1 in is_double_zigzag(zf).rule_ids
    zzz = _wave(TRIPLE, (Z, Z, Z, Z, Z))
    assert is_triple_zigzag(zzz).valid
    assert RuleId.R_CMB_2 in is_triple_combo(zzz).rule_ids
    # Two zigzags among W, Y, Z: neither a triple zigzag nor a triple combo.
    two = _wave(TRIPLE, (Z, Z, F, Z, Z))
    assert RuleId.R_CMB_2 in is_triple_combo(two).rule_ids
    assert RuleId.R_MZZ_1 in is_triple_zigzag(two).rule_ids
    assert not is_complex(two).valid


@pytest.mark.parametrize("check", [is_double_zigzag, is_double_combo, is_complex])
def test_r_wxy_1_leg_count(check: object) -> None:
    """R-WXY-1: 3 (W-X-Y) or 5 (W-X-Y-XX-Z) legs; nothing else, nothing longer."""
    result = check(_wave((100.0, 80.0, 92.0, 72.0, 84.0), (Z, Z, F, Z)))  # type: ignore[operator]
    assert isinstance(result, Result)
    assert RuleId.R_WXY_1 in result.rule_ids
    longer = is_complex(
        _wave((100.0, 80.0, 92.0, 72.0, 84.0, 66.0, 70.0, 60.0), (Z, Z, Z, Z, Z, Z, Z))
    )
    assert RuleId.R_WXY_1 in longer.rule_ids


@pytest.mark.parametrize("x", [Z, F, T, C, DZ, TZ, DC, TC])
def test_r_wxy_1_x_may_be_any_correction(x: StructureKind) -> None:
    """R-WXY-1: X (and XX) may be any correction, complex ones included."""
    assert is_double_zigzag(_wave(DOUBLE, (Z, x, Z))).valid
    assert is_triple_zigzag(_wave(TRIPLE, (Z, Z, Z, x, Z))).valid


@pytest.mark.parametrize("x", [I, U])
def test_r_wxy_1_motive_or_unknown_x_is_rejected(x: StructureKind) -> None:
    assert RuleId.R_WXY_1 in is_complex(_wave(DOUBLE, (Z, x, F))).rule_ids


def test_r_wxy_1_first_x_of_a_triple_is_no_triangle() -> None:
    """R-WXY-1: only XX of a triple may be a triangle or a triangle-ended combo."""
    assert RuleId.R_WXY_1 in is_triple_zigzag(_wave(TRIPLE, (Z, T, Z, Z, Z))).rule_ids
    ended = _wave(TRIPLE, (Z, DC, Z, Z, Z), triangle_ended=(1,))
    assert RuleId.R_WXY_1 in is_triple_zigzag(ended).rule_ids
    assert is_triple_zigzag(_wave(TRIPLE, (Z, DC, Z, Z, Z))).valid
    assert is_triple_zigzag(_wave(TRIPLE, (Z, Z, Z, DC, Z), triangle_ended=(3,))).valid
    # A double's only X may be both.
    assert is_double_zigzag(_wave(DOUBLE, (Z, T, Z))).valid
    assert is_double_zigzag(_wave(DOUBLE, (Z, DC, Z), triangle_ended=(1,))).valid


@pytest.mark.parametrize("bad", [I, U, C, DZ, TZ, DC, TC])
def test_r_wxy_2_components_are_single_patterns(bad: StructureKind) -> None:
    """R-WXY-2: W, Y, Z are zigzag, flat or triangle; generic and complex ones are not."""
    for structures in ((bad, Z, F), (F, Z, bad)):
        assert RuleId.R_WXY_2 in is_complex(_wave(DOUBLE, structures)).rule_ids
    assert RuleId.R_WXY_2 in is_complex(_wave(TRIPLE, (F, Z, F, Z, bad))).rule_ids


def test_r_wxy_2_w_is_no_triangle() -> None:
    assert RuleId.R_WXY_2 in is_double_combo(_wave(DOUBLE, (T, Z, F), position=W4)).rule_ids


def test_r_cmb_2_middle_y_is_no_triangle() -> None:
    """R-CMB-2: Y of a triple combo is zigzag or flat; only Z may be a triangle."""
    result = is_triple_combo(_wave(TRIPLE, (F, Z, T, Z, F), position=W4))
    assert RuleId.R_CMB_2 in result.rule_ids


def test_r_wxy_3_w_y_and_z_share_one_direction() -> None:
    assert is_complex(_wave(DOUBLE, (Z, Z, Z))).valid
    assert is_complex(_wave(TRIPLE, (Z, Z, Z, Z, Z))).valid
    # Y (then Z) rising although W falls cannot even be built: legs alternate direction.
    with pytest.raises(ValueError, match="alternate direction"):
        _wave((100.0, 80.0, 92.0, 95.0), (Z, Z, Z))
    with pytest.raises(ValueError, match="alternate direction"):
        _wave((100.0, 80.0, 92.0, 72.0, 84.0, 88.0), (Z, Z, Z, Z, Z))


def test_r_wxy_6_xx_may_not_pass_the_end_of_x() -> None:
    """R-WXY-6: equality is not a violation (R-MEAS-1)."""
    equal = (100.0, 80.0, 92.0, 72.0, 92.0, 66.0)
    beyond = (100.0, 80.0, 92.0, 72.0, 92.01, 66.0)
    for structures, check in (
        ((Z, Z, Z, Z, Z), is_triple_zigzag),
        ((F, Z, F, Z, F), is_triple_combo),
    ):
        assert check(_wave(equal, structures)).valid
        assert RuleId.R_WXY_6 in check(_wave(beyond, structures)).rule_ids


def test_r_wxy_7_at_most_one_triangle_among_direct_components() -> None:
    assert is_double_combo(_wave(DOUBLE, (F, Z, T), position=W4)).valid
    two = is_double_combo(_wave(DOUBLE, (F, T, T), position=W4))
    assert RuleId.R_WXY_7 in two.rule_ids
    # A triangle inside a component (the triangle-ended X combo) is not counted.
    inside = _wave(DOUBLE, (F, DC, T), position=W4, triangle_ended=(1,))
    assert is_double_combo(inside).valid


def test_r_mzz_2_x_of_a_zigzag_type_stays_inside_w_start() -> None:
    """R-MZZ-2 + R-MEAS-1: beyond W's start is a violation, an exact touch is not."""
    assert is_double_zigzag(_wave((100.0, 80.0, 100.0, 72.0), (Z, Z, Z))).valid
    beyond = is_double_zigzag(_wave((100.0, 80.0, 100.01, 72.0), (Z, Z, Z)))
    assert RuleId.R_MZZ_2 in beyond.rule_ids
    triple = is_triple_zigzag(_wave((100.0, 80.0, 101.0, 72.0, 84.0, 66.0), (Z,) * 5))
    assert RuleId.R_MZZ_2 in triple.rule_ids
    xx = is_triple_zigzag(_wave((100.0, 80.0, 92.0, 72.0, 101.0, 66.0), (Z,) * 5))
    assert RuleId.R_MZZ_2 in xx.rule_ids


def test_r_cmb_3_x_of_a_double_combo_stays_inside_w_start() -> None:
    """R-CMB-3 + R-MEAS-1: the zigzag types' limit holds for combos; a touch is allowed."""
    assert is_double_combo(_wave((100.0, 80.0, 100.0, 75.0), (F, Z, F))).valid
    beyond = is_double_combo(_wave((100.0, 80.0, 100.01, 75.0), (F, Z, F)))
    assert beyond.rule_ids == (RuleId.R_CMB_3,)
    up = is_double_combo(_wave((100.0, 120.0, 99.99, 125.0), (F, Z, F)))
    assert up.rule_ids == (RuleId.R_CMB_3,)


def test_r_cmb_3_x_and_xx_of_a_triple_combo_stay_inside_w_start() -> None:
    structures = (F, Z, F, Z, F)
    assert is_triple_combo(_wave((100.0, 80.0, 100.0, 72.0, 100.0, 66.0), structures)).valid
    x = is_triple_combo(_wave((100.0, 80.0, 101.0, 72.0, 84.0, 66.0), structures))
    assert RuleId.R_CMB_3 in x.rule_ids
    xx = is_triple_combo(_wave((100.0, 80.0, 92.0, 72.0, 101.0, 66.0), structures))
    assert RuleId.R_CMB_3 in xx.rule_ids


@pytest.mark.parametrize(
    ("position", "allowed"),
    [
        (WavePosition.WAVE_4, True),
        (WavePosition.WAVE_B, True),
        (WavePosition.WAVE_X, True),
        (WavePosition.WAVE_2, False),
        (WavePosition.WAVE_A, False),
        (WavePosition.WAVE_1, False),
        (WavePosition.WAVE_Y, False),
        (None, False),
    ],
)
def test_r_cmb_4_positions_of_a_triangle_ended_combo(
    position: WavePosition | None, allowed: bool
) -> None:
    """R-CMB-4: only impulse 4, zigzag B, X of a double, XX of a triple; no unknown root."""
    double = is_double_combo(_wave(DOUBLE, (F, Z, T), position=position))
    triple = is_triple_combo(_wave(TRIPLE, (F, Z, F, Z, T), position=position))
    for result in (double, triple):
        assert result.valid is allowed
        assert allowed or RuleId.R_CMB_4 in result.rule_ids


@pytest.mark.parametrize(
    ("position", "allowed"),
    [
        (None, True),
        (WavePosition.WAVE_2, True),
        (WavePosition.WAVE_4, True),
        (WavePosition.WAVE_A, True),
        (WavePosition.WAVE_B, True),
        (WavePosition.WAVE_X, True),
        (WavePosition.WAVE_1, True),  # 3-3-3-3-3 diagonal legs
        (WavePosition.WAVE_D, False),  # no combo is a triangle leg
        (WavePosition.WAVE_E, False),
        (WavePosition.WAVE_W, False),
        (WavePosition.WAVE_Z, False),
    ],
)
def test_r_cmb_4_positions_of_other_combos(
    position: WavePosition | None, allowed: bool
) -> None:
    result = is_double_combo(_wave(DOUBLE, (F, Z, F), position=position))
    assert result.valid is allowed
    assert allowed or RuleId.R_CMB_4 in result.rule_ids
    # R-CMB-4 places combos only; a double zigzag may be a triangle leg (R-MZZ-1).
    assert is_double_zigzag(_wave(DOUBLE, (Z, Z, Z), position=WavePosition.WAVE_D)).valid


def test_triangle_ended_is_read_from_the_subwaves_or_the_flag() -> None:
    inner = _wave(DOUBLE, (F, Z, T), position=W4).legs
    leg = Leg(start=inner[0].start, end=inner[-1].end, structure=DC, subwaves=inner)
    assert leg.is_triangle_ended_combo
    flagged = Leg(start=inner[0].start, end=inner[-1].end, structure=TC, triangle_ended=True)
    assert flagged.is_triangle_ended_combo
    plain = Leg(start=inner[0].start, end=inner[-1].end, structure=DC)
    assert not plain.is_triangle_ended_combo
    zigzag = Leg(start=inner[0].start, end=inner[-1].end, structure=DZ, subwaves=inner)
    assert not zigzag.is_triangle_ended_combo


def test_invariant_3_double_zigzag_depends_on_price_not_only_labels() -> None:
    """Invariant 3: random 4-pivot sequences with valid labels are far from all valid."""
    impossible = is_complex(_wave((100.0, 101.0, 50.0, 51.0), (Z, Z, Z)))
    assert RuleId.R_MZZ_2 in impossible.rule_ids

    rng = random.Random(611)
    trials = 500
    valid = 0
    for _ in range(trials):
        up = rng.random() < 0.5
        prices = [100.0]
        for leg in range(3):
            step = rng.uniform(1.0, 50.0)
            rising = up if leg % 2 == 0 else not up
            prices.append(prices[-1] + (step if rising else -step))
        valid += is_complex(_wave(tuple(prices), (Z, Z, Z))).valid
    ratio = valid / trials
    assert 0.0 < ratio < 0.75, ratio
