"""Tests for zigzag corrective validator is_zigzag (P3.4, R-ZZ-1..3, R-MEAS-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, is_zigzag


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
    )


def _dummy_five_subwaves(start_idx: int, start_p: float, end_p: float) -> tuple[Leg, ...]:
    """Build 5 valid alternating sub-legs from start_p to end_p for truncated-C tests."""
    step = (end_p - start_p) / 5.0
    pts = [
        start_p,
        start_p + 2.0 * step,
        start_p + 1.0 * step,
        start_p + 4.0 * step,
        start_p + 3.0 * step,
        end_p,
    ]
    up = end_p > start_p
    pivots = tuple(
        _pivot(
            start_idx + i,
            p,
            ("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
        )
        for i, p in enumerate(pts)
    )
    structs = (
        StructureKind.IMPULSE,
        StructureKind.ZIGZAG,
        StructureKind.IMPULSE,
        StructureKind.FLAT,
        StructureKind.IMPULSE,
    )
    return tuple(Leg(start=pivots[i], end=pivots[i + 1], structure=structs[i]) for i in range(5))


def _make_zigzag(
    prices: tuple[float, float, float, float],
    structures: tuple[StructureKind, StructureKind, StructureKind] = (
        StructureKind.IMPULSE,
        StructureKind.ZIGZAG,
        StructureKind.IMPULSE,
    ),
    *,
    c_subwaves: tuple[Leg, ...] = (),
) -> Wave:
    first_up = prices[1] > prices[0]
    pivots = tuple(
        _pivot(
            i * 10,
            p,
            ("L" if i % 2 == 0 else "H") if first_up else ("H" if i % 2 == 0 else "L"),
        )
        for i, p in enumerate(prices)
    )
    legs = (
        Leg(start=pivots[0], end=pivots[1], structure=structures[0]),
        Leg(start=pivots[1], end=pivots[2], structure=structures[1]),
        Leg(start=pivots[2], end=pivots[3], structure=structures[2], subwaves=c_subwaves),
    )
    return Wave(legs=legs)


def test_r_zz_1_valid_bullish_and_bearish_zigzag_and_bad_structures() -> None:
    """R-ZZ-1: Valid 5-3-5 bullish and bearish zigzags pass; wrong structures/leg count fail."""
    assert is_zigzag(_make_zigzag((100.0, 120.0, 110.0, 135.0))).valid is True
    assert is_zigzag(_make_zigzag((200.0, 170.0, 185.0, 150.0))).valid is True

    # Diagonal A and ending diagonal C are allowed (R-ZZ-1)
    diag_zz = _make_zigzag(
        (100.0, 120.0, 110.0, 135.0),
        (StructureKind.LEADING_DIAGONAL, StructureKind.TRIANGLE, StructureKind.ENDING_DIAGONAL),
    )
    assert is_zigzag(diag_zz).valid is True

    # Invalid: corrective A (3-3-5 is a flat, not a zigzag)
    bad_a = _make_zigzag(
        (100.0, 120.0, 110.0, 135.0),
        (StructureKind.ZIGZAG, StructureKind.ZIGZAG, StructureKind.IMPULSE),
    )
    res_a = is_zigzag(bad_a)
    assert res_a.valid is False
    assert RuleId.R_ZZ_1 in res_a.rule_ids

    # Invalid: motive B
    bad_b = _make_zigzag(
        (100.0, 120.0, 110.0, 135.0),
        (StructureKind.IMPULSE, StructureKind.IMPULSE, StructureKind.IMPULSE),
    )
    res_b = is_zigzag(bad_b)
    assert res_b.valid is False
    assert RuleId.R_ZZ_1 in res_b.rule_ids


def test_r_zz_2_wave_b_cannot_exceed_wave_a_start() -> None:
    """R-ZZ-2: Wave B exceeding Wave A start fails; exact equality passes (R-MEAS-1)."""
    assert is_zigzag(_make_zigzag((100.0, 120.0, 100.0, 135.0))).valid is True

    bull_bad = _make_zigzag((100.0, 120.0, 99.5, 135.0))
    res = is_zigzag(bull_bad)
    assert res.valid is False
    assert RuleId.R_ZZ_2 in res.rule_ids

    bear_bad = _make_zigzag((200.0, 170.0, 200.5, 150.0))
    res_bear = is_zigzag(bear_bad)
    assert res_bear.valid is False
    assert RuleId.R_ZZ_2 in res_bear.rule_ids


def test_r_zz_3_wave_c_exceeds_a_or_truncated_only_with_verified_5_subwaves() -> None:
    """R-ZZ-3: Truncated C fails without verified 5-wave internal count, passes when verified."""
    # Exact touch C end == A end -> allowed per R-MEAS-1
    assert is_zigzag(_make_zigzag((100.0, 120.0, 110.0, 120.0))).valid is True

    # Truncated C (118 < 120) WITHOUT verified 5 subwaves -> fails R-ZZ-3
    trunc_unverified = _make_zigzag((100.0, 120.0, 110.0, 118.0))
    res_fail = is_zigzag(trunc_unverified)
    assert res_fail.valid is False
    assert RuleId.R_ZZ_3 in res_fail.rule_ids

    # Truncated C (118 < 120) WITH verified 5-wave internal subwaves -> accepted
    subwaves = _dummy_five_subwaves(20, 110.0, 118.0)
    trunc_verified = _make_zigzag((100.0, 120.0, 110.0, 118.0), c_subwaves=subwaves)
    assert is_zigzag(trunc_verified).valid is True
