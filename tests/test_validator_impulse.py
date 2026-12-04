"""Tests for impulse wave validator is_impulse (P3.2, R-IMP-1..4, R-MEAS-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, is_impulse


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
    structures: tuple[StructureKind, ...] | None = None,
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
    default_structs = (
        StructureKind.IMPULSE,
        StructureKind.ZIGZAG,
        StructureKind.IMPULSE,
        StructureKind.FLAT,
        StructureKind.IMPULSE,
    )
    chosen = structures if structures is not None else default_structs[: len(prices) - 1]
    legs = tuple(
        Leg(start=pivots[i], end=pivots[i + 1], structure=chosen[i]) for i in range(len(chosen))
    )
    return Wave(legs=legs)


def test_valid_bullish_and_bearish_impulse() -> None:
    """Valid 5-3-5-3-5 bullish and bearish impulses pass with zero violations."""
    bull = _make_wave((100.0, 120.0, 110.0, 150.0, 130.0, 165.0))
    assert is_impulse(bull).valid is True

    bear = _make_wave((200.0, 180.0, 190.0, 140.0, 160.0, 125.0))
    assert is_impulse(bear).valid is True


def test_r_imp_1_wave2_cannot_exceed_wave1_start() -> None:
    """R-IMP-1: Wave 2 breaking beyond Wave 1 start fails; exact equality passes (R-MEAS-1)."""
    # Exact touch at 100.0 -> allowed per R-MEAS-1
    exact_touch = _make_wave((100.0, 120.0, 100.0, 150.0, 130.0, 165.0))
    assert is_impulse(exact_touch).valid is True

    # Bullish violation: W2 low 99.99 < W1 start 100.0
    bull_bad = _make_wave((100.0, 120.0, 99.99, 150.0, 130.0, 165.0))
    res = is_impulse(bull_bad)
    assert res.valid is False
    assert RuleId.R_IMP_1 in res.rule_ids

    # Bearish violation: W2 high 200.01 > W1 start 200.0
    bear_bad = _make_wave((200.0, 180.0, 200.01, 140.0, 160.0, 125.0))
    res_bear = is_impulse(bear_bad)
    assert res_bear.valid is False
    assert RuleId.R_IMP_1 in res_bear.rule_ids


def test_r_imp_2_wave3_cannot_be_shortest() -> None:
    """R-IMP-2: Wave 3 strictly shortest fails; equal to W1 or W5 passes (R-MEAS-1)."""
    # W1=20, W3=20, W5=30 -> W3 is NOT strictly shortest -> valid
    equal_len = _make_wave((100.0, 120.0, 110.0, 130.0, 125.0, 155.0))
    assert is_impulse(equal_len).valid is True

    # W1=30, W3=15, W5=25 -> W3 strictly shortest -> R-IMP-2
    short_w3 = _make_wave((100.0, 130.0, 120.0, 135.0, 132.0, 157.0))
    res = is_impulse(short_w3)
    assert res.valid is False
    assert RuleId.R_IMP_2 in res.rule_ids


def test_r_imp_3_wave4_cannot_overlap_wave1_territory() -> None:
    """R-IMP-3: Wave 4 entering Wave 1 territory fails; exact touch passes (R-MEAS-1)."""
    # Exact touch W4 end == W1 end (120.0) -> allowed per R-MEAS-1
    exact_touch = _make_wave((100.0, 120.0, 110.0, 150.0, 120.0, 165.0))
    assert is_impulse(exact_touch).valid is True

    # Bullish overlap: W4 end 119.99 < W1 end 120.0
    bull_overlap = _make_wave((100.0, 120.0, 110.0, 150.0, 119.99, 165.0))
    res = is_impulse(bull_overlap)
    assert res.valid is False
    assert RuleId.R_IMP_3 in res.rule_ids

    # Bearish overlap: W4 end 180.01 > W1 end 180.0
    bear_overlap = _make_wave((200.0, 180.0, 190.0, 140.0, 180.01, 125.0))
    res_bear = is_impulse(bear_overlap)
    assert res_bear.valid is False
    assert RuleId.R_IMP_3 in res_bear.rule_ids


def test_r_imp_4_internal_structure_and_leg_count() -> None:
    """R-IMP-4: 1/3/5 must be motive (5-wave), 2/4 corrective, and total 5 legs."""
    # Valid: W1 as ending diagonal (R-DIA-5), W5 as ending diagonal, W2 zigzag, W4 triangle
    valid_diag_ends = _make_wave(
        (100.0, 120.0, 110.0, 150.0, 130.0, 165.0),
        structures=(
            StructureKind.ENDING_DIAGONAL,
            StructureKind.ZIGZAG,
            StructureKind.IMPULSE,
            StructureKind.TRIANGLE,
            StructureKind.ENDING_DIAGONAL,
        ),
    )
    assert is_impulse(valid_diag_ends).valid is True

    # Invalid: W3 is UNKNOWN (unverified)
    unknown_w3 = _make_wave(
        (100.0, 120.0, 110.0, 150.0, 130.0, 165.0),
        structures=(
            StructureKind.IMPULSE,
            StructureKind.ZIGZAG,
            StructureKind.UNKNOWN,
            StructureKind.FLAT,
            StructureKind.IMPULSE,
        ),
    )
    res_unknown = is_impulse(unknown_w3)
    assert res_unknown.valid is False
    assert RuleId.R_IMP_4 in res_unknown.rule_ids

    # Invalid: W2 is IMPULSE instead of corrective
    motive_w2 = _make_wave(
        (100.0, 120.0, 110.0, 150.0, 130.0, 165.0),
        structures=(
            StructureKind.IMPULSE,
            StructureKind.IMPULSE,
            StructureKind.IMPULSE,
            StructureKind.FLAT,
            StructureKind.IMPULSE,
        ),
    )
    res_w2 = is_impulse(motive_w2)
    assert res_w2.valid is False
    assert RuleId.R_IMP_4 in res_w2.rule_ids

    # Invalid: wrong leg count (3 legs instead of 5)
    three_legs = _make_wave((100.0, 120.0, 110.0, 150.0))
    res_len = is_impulse(three_legs)
    assert res_len.valid is False
    assert RuleId.R_IMP_4 in res_len.rule_ids
