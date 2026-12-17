"""P31.2: impulse, diagonal, flat and triangle validators under rule set v2, and R-MEAS-2."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import WaveNode, analyze_pivots, compute_invalidation_level
from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import (
    Leg,
    Result,
    StructureKind,
    Wave,
    WavePosition,
    classify_flat,
    is_diagonal,
    is_flat,
    is_impulse,
    is_triangle,
)

I, D = StructureKind.IMPULSE, StructureKind.DIAGONAL
Z, F, T = StructureKind.ZIGZAG, StructureKind.FLAT, StructureKind.TRIANGLE
C = StructureKind.CORRECTIVE
DZ, TZ = StructureKind.DOUBLE_ZIGZAG, StructureKind.TRIPLE_ZIGZAG
DC, TC = StructureKind.DOUBLE_COMBO, StructureKind.TRIPLE_COMBO
# A double combo whose last component is a triangle (R-CMB-4).
DC_T = "double_combo:triangle_ended"
Kind = StructureKind | str

IMPULSE_PRICES = (100.0, 120.0, 110.0, 150.0, 130.0, 165.0)
DIAGONAL_PRICES = (100.0, 120.0, 108.0, 126.0, 115.0, 130.0)
FLAT_PRICES = (100.0, 80.0, 98.0, 79.0)
TRIANGLE_PRICES = (100.0, 80.0, 96.0, 84.0, 92.0, 86.0)


def _wave(
    prices: tuple[float, ...], kinds: tuple[Kind, ...], position: WavePosition | None = None
) -> Wave:
    up = prices[1] > prices[0]
    pivots = tuple(
        Pivot(
            index=i * 5,
            timestamp=datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=25 * i),
            price=price,
            kind="L" if (i % 2 == 0) == up else "H",
            scale=5,
        )
        for i, price in enumerate(prices)
    )
    legs = tuple(
        Leg(
            start=pivots[i],
            end=pivots[i + 1],
            structure=DC if kind == DC_T else StructureKind(kind),
            triangle_ended=kind == DC_T,
        )
        for i, kind in enumerate(kinds)
    )
    return Wave(legs=legs, position=position)


def _rules(result: Result) -> set[RuleId]:
    return set(result.rule_ids)


# --- R-IMP-4 ---------------------------------------------------------------------------------


@pytest.mark.parametrize("wave_2", [Z, F, DZ, TZ, DC, TC, C])
def test_r_imp_4_allowed_wave_2(wave_2: Kind) -> None:
    assert is_impulse(_wave(IMPULSE_PRICES, (I, wave_2, I, Z, I))).valid


@pytest.mark.parametrize("wave_2", [T, DC_T])
def test_r_imp_4_wave_2_is_no_triangle_or_triangle_ended_combo(wave_2: Kind) -> None:
    result = is_impulse(_wave(IMPULSE_PRICES, (I, wave_2, I, Z, I)))
    assert _rules(result) == {RuleId.R_IMP_4}
    assert "Wave 2" in result.violations[0].message


@pytest.mark.parametrize("wave_4", [Z, F, DZ, TZ, DC, TC, T, DC_T, C])
def test_r_imp_4_allowed_wave_4(wave_4: Kind) -> None:
    assert is_impulse(_wave(IMPULSE_PRICES, (I, Z, I, wave_4, I))).valid


# --- Diagonal --------------------------------------------------------------------------------


def test_r_dia_2_parallel_lines_are_no_violation() -> None:
    """R-DIA-2: no wedge condition; 1-3 and 2-4 lines may be parallel (or expand)."""
    assert is_diagonal(_wave((100.0, 120.0, 105.0, 130.0, 115.0, 140.0), (Z,) * 5)).valid
    assert is_diagonal(_wave((100.0, 115.0, 105.0, 125.0, 110.0, 135.0), (Z,) * 5)).valid


@pytest.mark.parametrize("kind", [Z, DZ, TZ, DC, TC, C])
@pytest.mark.parametrize("slot", [1, 3])
def test_r_dia_4_allowed_waves_2_and_4(kind: Kind, slot: int) -> None:
    kinds: list[Kind] = [Z] * 5
    kinds[slot] = kind
    assert is_diagonal(_wave(DIAGONAL_PRICES, tuple(kinds))).valid


@pytest.mark.parametrize("kind", [F, T, DC_T])
@pytest.mark.parametrize("slot", [1, 3])
def test_r_dia_4_forbidden_waves_2_and_4(kind: Kind, slot: int) -> None:
    kinds: list[Kind] = [I, Z, I, Z, I]
    kinds[slot] = kind
    assert _rules(is_diagonal(_wave(DIAGONAL_PRICES, tuple(kinds)))) == {RuleId.R_DIA_4}


@pytest.mark.parametrize("kind", [Z, F, DZ, TZ, DC, TC, C])
@pytest.mark.parametrize("slot", [0, 2, 4])
def test_r_dia_4_allowed_actionary_legs_of_a_333(kind: Kind, slot: int) -> None:
    kinds: list[Kind] = [Z] * 5
    kinds[slot] = kind
    assert is_diagonal(_wave(DIAGONAL_PRICES, tuple(kinds))).valid


@pytest.mark.parametrize("kind", [T, DC_T])
@pytest.mark.parametrize("slot", [0, 2, 4])
def test_r_dia_4_no_triangle_as_actionary_leg(kind: Kind, slot: int) -> None:
    kinds: list[Kind] = [Z] * 5
    kinds[slot] = kind
    assert _rules(is_diagonal(_wave(DIAGONAL_PRICES, tuple(kinds)))) == {RuleId.R_DIA_4}


@pytest.mark.parametrize("kinds", [(D, Z, I, Z, I), (I, Z, I, Z, D), (D, Z, I, Z, D)])
def test_r_dia_5_waves_1_and_5_of_a_535_may_be_diagonal(kinds: tuple[Kind, ...]) -> None:
    assert is_diagonal(_wave(DIAGONAL_PRICES, kinds)).valid


def test_r_dia_5_wave_3_of_a_535_is_an_impulse() -> None:
    assert _rules(is_diagonal(_wave(DIAGONAL_PRICES, (I, Z, D, Z, I)))) == {RuleId.R_DIA_5}


@pytest.mark.parametrize(
    ("wave_4", "valid"), [(119.99, True), (120.0, True), (120.01, False)]
)
def test_r_dia_7_wave_4_must_enter_wave_1(wave_4: float, valid: bool) -> None:
    """R-DIA-7: wave 4 enters wave 1's territory; the exact touch counts as entered."""
    result = is_diagonal(_wave((100.0, 120.0, 108.0, 130.0, wave_4, 135.0), (Z,) * 5))
    assert _rules(result) == (set() if valid else {RuleId.R_DIA_7})
    mirrored = is_diagonal(
        _wave((200.0, 180.0, 192.0, 170.0, 300.0 - wave_4, 165.0), (Z,) * 5)
    )
    assert mirrored.valid is valid


@pytest.mark.parametrize(
    ("prices", "valid"),
    [
        ((100.0, 120.0, 101.0, 120.0, 110.0, 128.0), True),  # 3 ends exactly at the end of 1
        ((100.0, 120.0, 101.0, 119.0, 110.0, 125.0), False),
        ((100.0, 120.0, 108.0, 126.0, 108.0, 126.0), True),  # 4 ends exactly at the end of 2
        ((100.0, 120.0, 108.0, 126.0, 107.9, 125.0), False),
    ],
)
def test_r_dia_9_wave_3_passes_1_and_wave_4_holds_2(
    prices: tuple[float, ...], valid: bool
) -> None:
    result = is_diagonal(_wave(prices, (Z,) * 5))
    assert _rules(result) == (set() if valid else {RuleId.R_DIA_9})


def test_parallel_535_with_overlap_is_parsed_as_a_diagonal() -> None:
    """R-DIA-2 end to end: parallel lines, wave 4 inside wave 1."""
    pivots = pivots_from_prices(
        fractal_prices((100.0, 120.0, 105.0, 130.0, 115.0, 140.0), "53535")
    )
    outcome = analyze_pivots(pivots, max_depth=2)
    assert any(c.structure is D for c in outcome.counts)


# --- Flat ------------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", [Z, F, DZ, TZ, DC, TC, C])
@pytest.mark.parametrize("slot", [0, 1])
def test_r_flt_1_allowed_a_and_b(kind: Kind, slot: int) -> None:
    kinds: list[Kind] = [Z, Z, I]
    kinds[slot] = kind
    assert is_flat(_wave(FLAT_PRICES, tuple(kinds))).valid


@pytest.mark.parametrize("kind", [T, DC_T])
@pytest.mark.parametrize("slot", [0, 1])
def test_r_flt_1_a_and_b_are_no_triangle(kind: Kind, slot: int) -> None:
    kinds: list[Kind] = [Z, Z, I]
    kinds[slot] = kind
    assert _rules(is_flat(_wave(FLAT_PRICES, tuple(kinds)))) == {RuleId.R_FLT_1}


@pytest.mark.parametrize(
    ("b_end", "expected"),
    [
        (785.0, None),
        (786.0, "regular"),
        (1000.0, "regular"),
        (1001.0, "running"),
        (1235.0, "running"),
        (1236.0, "expanded"),
        (2500.0, "expanded"),  # no upper limit
    ],
)
@pytest.mark.parametrize("c_end", [-100.0, 200.0])
def test_r_flt_2_and_3_kind_is_named_by_b_over_a_alone(
    b_end: float, expected: str | None, c_end: float
) -> None:
    """A falls 1000 -> 0, so B's end is 1000 times B/A; where C ends does not matter."""
    wave = _wave((1000.0, 0.0, b_end, c_end), (Z, Z, I))
    assert classify_flat(wave) == expected
    assert _rules(is_flat(wave)) == (set() if expected else {RuleId.R_FLT_2})


def test_r_flt_3_claimed_kind_must_match_the_ratio() -> None:
    running = _wave((1000.0, 0.0, 1100.0, -100.0), (Z, Z, I))
    assert is_flat(running, kind="running").valid
    assert _rules(is_flat(running, kind="expanded")) == {RuleId.R_FLT_3}
    assert _rules(is_flat(running, kind="regular")) == {RuleId.R_FLT_2}


@pytest.mark.parametrize(("b_end", "level"), [(96.0, 100.0), (106.0, 106.0)])
def test_r_flt_4_invalidation_is_the_more_extreme_of_a_start_and_b_end(
    b_end: float, level: float
) -> None:
    pivots = pivots_from_prices(fractal_prices((100.0, 80.0, b_end, 72.0), "335"))
    outcome = analyze_pivots(pivots, max_depth=1)
    flat = next(c for c in outcome.counts if c.structure is F)
    found = compute_invalidation_level(flat, {p.index: p for p in pivots})
    assert (found.price, found.rule_id) == (level, RuleId.R_FLT_4)


# --- Triangle --------------------------------------------------------------------------------


@pytest.mark.parametrize("kind", [Z, DZ, TZ, F, C])
@pytest.mark.parametrize("slot", range(5))
def test_r_tri_1_allowed_legs(kind: Kind, slot: int) -> None:
    kinds: list[Kind] = [Z] * 5
    kinds[slot] = kind
    assert is_triangle(_wave(TRIANGLE_PRICES, tuple(kinds), WavePosition.WAVE_4)).valid


@pytest.mark.parametrize("kind", [DC, TC, DC_T, T])
@pytest.mark.parametrize("slot", range(5))
def test_r_tri_1_legs_are_no_combo_or_triangle(kind: Kind, slot: int) -> None:
    kinds: list[Kind] = [Z] * 5
    kinds[slot] = kind
    result = is_triangle(_wave(TRIANGLE_PRICES, tuple(kinds), WavePosition.WAVE_4))
    assert _rules(result) == {RuleId.R_TRI_1}


# --- R-MEAS-2 --------------------------------------------------------------------------------

# Wave 2 (120 -> 105) first drops to 98, below wave 1's start, and ends above it.
INTERIOR_BREACH = (
    fractal_prices((100.0, 120.0), "5")
    + (98.0, 110.0, 105.0)
    + fractal_prices((105.0, 150.0, 130.0, 165.0), "535")[1:]
)


def test_r_meas_2_an_interior_extreme_is_no_violation() -> None:
    """Only wave 2's END pivot is compared with wave 1's start (R-IMP-1)."""
    outcome = analyze_pivots(pivots_from_prices(INTERIOR_BREACH), max_depth=1)
    assert any(c.structure is I for c in outcome.counts)


def test_r_meas_2_own_leg_check_reads_the_direct_end_pivots_only() -> None:
    def _leaf(a: int, b: int, children: tuple[WaveNode, ...] = ()) -> WaveNode:
        bars = (a, b) if not children else (a, *(c.end_pivot_index for c in children))
        return WaveNode(Z, 1, "x", a, b, bars, (), children)

    prices = {0: 100.0, 1: 120.0, 2: 98.0, 3: 110.0, 4: 105.0, 5: 140.0, 6: 99.0}
    by_bar = {
        bar: Pivot(bar, datetime(2025, 1, 1, tzinfo=UTC), price, "L" if bar % 2 == 0 else "H", 5)
        for bar, price in prices.items()
    }
    wave_b = _leaf(1, 4, (_leaf(1, 2), _leaf(2, 3), _leaf(3, 4)))
    node = WaveNode(Z, 0, "root", 0, 5, (0, 1, 4, 5), (), (_leaf(0, 1), wave_b, _leaf(4, 5)))
    assert invalidation_breached_by_own_legs(node, by_bar) is None

    bad = WaveNode(Z, 0, "root", 0, 5, (0, 1, 2, 5), (), (_leaf(0, 1), _leaf(1, 2), _leaf(2, 5)))
    breach = invalidation_breached_by_own_legs(bad, by_bar)
    assert breach is not None and breach.rule_id is RuleId.R_ZZ_2
