"""Tests for double/triple corrective combination validator is_wxy (P3.7, R-WXY-1..3; P11.7)."""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, is_wxy


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
    )


def _make_wxy(prices: tuple[float, ...], structures: tuple[StructureKind, ...]) -> Wave:
    first_up = prices[1] > prices[0]
    pivots = tuple(
        _pivot(
            i * 10,
            p,
            ("L" if i % 2 == 0 else "H") if first_up else ("H" if i % 2 == 0 else "L"),
        )
        for i, p in enumerate(prices)
    )
    legs = tuple(
        Leg(start=pivots[i], end=pivots[i + 1], structure=structures[i])
        for i in range(len(structures))
    )
    return Wave(legs=legs)


def test_r_wxy_1_valid_double_and_triple_combinations() -> None:
    """R-WXY-1: Both W-X-Y (3 legs) and W-X-Y-X-Z (5 legs) with corrective X pass."""
    double = _make_wxy(
        (100.0, 80.0, 92.0, 72.0),
        (StructureKind.ZIGZAG, StructureKind.ZIGZAG, StructureKind.FLAT),
    )
    assert is_wxy(double).valid is True

    triple = _make_wxy(
        (100.0, 80.0, 92.0, 72.0, 84.0, 66.0),
        (
            StructureKind.ZIGZAG,
            StructureKind.FLAT,
            StructureKind.FLAT,
            StructureKind.ZIGZAG,
            StructureKind.TRIANGLE,
        ),
    )
    assert is_wxy(triple).valid is True


def test_r_wxy_1_rejects_wrong_leg_count_or_motive_x() -> None:
    """R-WXY-1: Wrong leg count or motive/unknown connector X fails."""
    # Wrong leg count (4 legs)
    four_legs = _make_wxy(
        (100.0, 80.0, 92.0, 72.0, 84.0),
        (StructureKind.ZIGZAG, StructureKind.ZIGZAG, StructureKind.FLAT, StructureKind.ZIGZAG),
    )
    res_len = is_wxy(four_legs)
    assert res_len.valid is False
    assert RuleId.R_WXY_1 in res_len.rule_ids

    # Motive X connector (must be corrective 3-wave)
    motive_x = _make_wxy(
        (100.0, 80.0, 92.0, 72.0),
        (StructureKind.ZIGZAG, StructureKind.IMPULSE, StructureKind.FLAT),
    )
    res_x = is_wxy(motive_x)
    assert res_x.valid is False
    assert RuleId.R_WXY_1 in res_x.rule_ids


def test_r_wxy_2_w_y_z_must_be_simple_corrections() -> None:
    """R-WXY-2: W, Y, Z must be simple corrections (zigzag, flat, or triangle)."""
    # Impulse W -> invalid
    motive_w = _make_wxy(
        (100.0, 80.0, 92.0, 72.0),
        (StructureKind.IMPULSE, StructureKind.ZIGZAG, StructureKind.FLAT),
    )
    res_w = is_wxy(motive_w)
    assert res_w.valid is False
    assert RuleId.R_WXY_2 in res_w.rule_ids

    # Nested WXY in Y -> invalid (must be simple correction)
    complex_y = _make_wxy(
        (100.0, 80.0, 92.0, 72.0),
        (StructureKind.ZIGZAG, StructureKind.ZIGZAG, StructureKind.WXY),
    )
    res_y = is_wxy(complex_y)
    assert res_y.valid is False
    assert RuleId.R_WXY_2 in res_y.rule_ids

    # Unknown Z in triple -> invalid
    unknown_z = _make_wxy(
        (100.0, 80.0, 92.0, 72.0, 84.0, 66.0),
        (
            StructureKind.ZIGZAG,
            StructureKind.ZIGZAG,
            StructureKind.FLAT,
            StructureKind.ZIGZAG,
            StructureKind.UNKNOWN,
        ),
    )
    res_z = is_wxy(unknown_z)
    assert res_z.valid is False
    assert RuleId.R_WXY_2 in res_z.rule_ids


ZZ3 = (StructureKind.ZIGZAG, StructureKind.ZIGZAG, StructureKind.ZIGZAG)


def test_r_wxy_3_x_cannot_move_beyond_w_start() -> None:
    """R-WXY-3: X retraces less than 100% of W; equality is not a violation (R-MEAS-1)."""
    beyond = is_wxy(_make_wxy((100.0, 80.0, 101.0, 72.0), ZZ3))
    assert beyond.valid is False
    assert RuleId.R_WXY_3 in beyond.rule_ids

    assert is_wxy(_make_wxy((100.0, 80.0, 100.0, 72.0), ZZ3)).valid is True
    assert is_wxy(_make_wxy((100.0, 80.0, 99.0, 72.0), ZZ3)).valid is True


def test_r_wxy_3_second_x_of_triple_cannot_move_beyond_w_start() -> None:
    """R-WXY-3: every connector X of a triple combination stays inside W's start."""
    structures = (
        StructureKind.ZIGZAG,
        StructureKind.ZIGZAG,
        StructureKind.FLAT,
        StructureKind.ZIGZAG,
        StructureKind.ZIGZAG,
    )
    res = is_wxy(_make_wxy((100.0, 80.0, 92.0, 72.0, 104.0, 66.0), structures))
    assert res.valid is False
    assert RuleId.R_WXY_3 in res.rule_ids


def test_invariant_3_wxy_depends_on_price_not_only_labels() -> None:
    """Invariant 3: random 4-pivot sequences with valid labels are far from all valid WXY."""
    impossible = is_wxy(_make_wxy((100.0, 101.0, 50.0, 51.0), ZZ3))
    assert impossible.valid is False
    assert RuleId.R_WXY_3 in impossible.rule_ids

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
        valid += is_wxy(_make_wxy(tuple(prices), ZZ3)).valid
    ratio = valid / trials
    assert 0.0 < ratio < 0.75, ratio
