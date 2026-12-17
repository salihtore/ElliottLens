"""Tests for diagonal wave validator is_diagonal (P3.3, R-DIA-1..6, R-MEAS-1).

P31.2: R-DIA-4/5/7/9 of rule set v2 are in ``test_rules_p31_validators.py``.

P18.2 (R-DIA-2/3/5, human decision): leading and ending diagonals are one ``diagonal``;
5-3-5-3-5 or 3-3-3-3-3 in every allowed position (1, 5, A, C; never 3).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, WavePosition, is_diagonal


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
    )


def _make_wave(
    prices: tuple[float, ...],
    structures: tuple[StructureKind, ...],
    *,
    position: WavePosition | None = None,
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


ALL_ZIGZAG = (StructureKind.ZIGZAG,) * 5
FIVE_THREE_FIVE = (
    StructureKind.IMPULSE,
    StructureKind.ZIGZAG,
    StructureKind.IMPULSE,
    StructureKind.ZIGZAG,
    StructureKind.IMPULSE,
)


def test_r_dia_1_overlap_allowed_and_wave3_not_shortest() -> None:
    """R-DIA-1: Wave 4 overlapping Wave 1 is valid; Wave 3 strictly shortest fails."""
    # Contracting bullish ending diagonal with W4=115 overlapping W1=120:
    # W1=20, W2=12, W3=18 (108->126), W4=11 (126->115), W5=15 (115->130)
    valid = _make_wave((100.0, 120.0, 108.0, 126.0, 115.0, 130.0), ALL_ZIGZAG)
    assert is_diagonal(valid).valid is True

    # W1=20, W3=10, W5=15 -> W3 strictly shortest -> R-DIA-1
    short_w3 = _make_wave((100.0, 120.0, 112.0, 122.0, 116.0, 131.0), ALL_ZIGZAG)
    res = is_diagonal(short_w3)
    assert res.valid is False
    assert RuleId.R_DIA_1 in res.rule_ids


def test_r_dia_2_diagonal_contracting_expanding_or_parallel() -> None:
    """R-DIA-2: one diagonal structure; P31: no wedge condition, parallel lines are valid."""
    # Contracting bearish ending diagonal:
    # W1=20 (200->180), W2=12 (180->192), W3=18 (192->174), W4=10 (174->184), W5=14 (184->170)
    bear_contracting = _make_wave((200.0, 180.0, 192.0, 174.0, 184.0, 170.0), ALL_ZIGZAG)
    assert is_diagonal(bear_contracting).valid is True

    # Expanding bullish diagonal (confirmed allowed by user):
    # W1=15 (100->115), W2=10 (115->105), W3=20 (105->125), W4=15 (125->110), W5=25 (110->135)
    expanding = _make_wave((100.0, 115.0, 105.0, 125.0, 110.0, 135.0), ALL_ZIGZAG)
    assert is_diagonal(expanding).valid is True

    # P18.2: one diagonal; a 5-3-5-3-5 wedge is a diagonal too (R-DIA-2/3).
    five_three_five = _make_wave((100.0, 120.0, 108.0, 126.0, 115.0, 130.0), FIVE_THREE_FIVE)
    assert is_diagonal(five_three_five).valid is True

    # Parallel channel: p1=120 @5, p3=130 @15 (slope +1.0); p2=105 @10, p4=115 @20 (slope +1.0)
    parallel = _make_wave((100.0, 120.0, 105.0, 130.0, 115.0, 140.0), ALL_ZIGZAG)
    assert is_diagonal(parallel).valid is True

    three_legs = _make_wave((100.0, 120.0, 105.0, 130.0), ALL_ZIGZAG[:3])
    assert is_diagonal(three_legs).rule_ids == (RuleId.R_DIA_2,)


def test_r_dia_3_diagonal_allows_53535_or_33333() -> None:
    """R-DIA-3: a diagonal is 5-3-5-3-5 or 3-3-3-3-3, never mixed."""
    prices = (100.0, 120.0, 108.0, 126.0, 115.0, 130.0)
    assert is_diagonal(_make_wave(prices, FIVE_THREE_FIVE)).valid is True
    assert is_diagonal(_make_wave(prices, ALL_ZIGZAG)).valid is True

    mixed = (
        StructureKind.IMPULSE,
        StructureKind.ZIGZAG,
        StructureKind.ZIGZAG,
        StructureKind.ZIGZAG,
        StructureKind.IMPULSE,
    )
    res = is_diagonal(_make_wave(prices, mixed))
    assert res.valid is False
    assert RuleId.R_DIA_3 in res.rule_ids


def test_r_dia_4_waves_2_and_4_cannot_be_flat() -> None:
    """R-DIA-4: Waves 2 and 4 in a diagonal cannot be FLAT."""
    prices = (100.0, 120.0, 108.0, 126.0, 115.0, 130.0)
    flat_w2 = (
        StructureKind.ZIGZAG,
        StructureKind.FLAT,
        StructureKind.ZIGZAG,
        StructureKind.ZIGZAG,
        StructureKind.ZIGZAG,
    )
    res_w2 = is_diagonal(_make_wave(prices, flat_w2))
    assert res_w2.valid is False
    assert RuleId.R_DIA_4 in res_w2.rule_ids

    flat_w4 = (
        StructureKind.IMPULSE,
        StructureKind.ZIGZAG,
        StructureKind.IMPULSE,
        StructureKind.FLAT,
        StructureKind.IMPULSE,
    )
    res_w4 = is_diagonal(_make_wave(prices, flat_w4))
    assert res_w4.valid is False
    assert RuleId.R_DIA_4 in res_w4.rule_ids


def test_r_dia_5_diagonal_allowed_as_wave_1_5_a_c_but_not_wave_3() -> None:
    """R-DIA-5: a diagonal (either internal form) may be wave 1, 5, A or C, never wave 3."""
    prices = (100.0, 120.0, 108.0, 126.0, 115.0, 130.0)
    for structures in (ALL_ZIGZAG, FIVE_THREE_FIVE):
        for position in (
            WavePosition.WAVE_1,
            WavePosition.WAVE_5,
            WavePosition.WAVE_A,
            WavePosition.WAVE_C,
        ):
            assert is_diagonal(_make_wave(prices, structures, position=position)).valid is True
        res_w3 = is_diagonal(_make_wave(prices, structures, position=WavePosition.WAVE_3))
        assert res_w3.valid is False
        assert RuleId.R_DIA_5 in res_w3.rule_ids


def test_r_dia_6_wave2_cannot_exceed_wave1_start() -> None:
    """R-DIA-6: Wave 2 breaking beyond Wave 1 start fails; exact equality passes (R-MEAS-1)."""
    exact = _make_wave((100.0, 120.0, 100.0, 126.0, 115.0, 130.0), ALL_ZIGZAG)
    assert is_diagonal(exact).valid is True

    broken = _make_wave((100.0, 120.0, 99.5, 126.0, 115.0, 130.0), ALL_ZIGZAG)
    res = is_diagonal(broken)
    assert res.valid is False
    assert RuleId.R_DIA_6 in res.rule_ids
