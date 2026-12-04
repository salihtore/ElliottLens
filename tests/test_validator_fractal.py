"""Tests for fractal consistency checker (P3.8, R-FRC-1..3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import (
    Leg,
    StructureKind,
    Wave,
    check_leg_fractal,
    check_wave_fractal,
    classify_leg_fractal,
)


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
    )


def _subwaves_from_prices(start_idx: int, prices: tuple[float, ...]) -> tuple[Leg, ...]:
    up = prices[1] > prices[0]
    pivots = tuple(
        _pivot(
            start_idx + i * 2,
            p,
            ("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
        )
        for i, p in enumerate(prices)
    )
    return tuple(Leg(start=pivots[i], end=pivots[i + 1]) for i in range(len(prices) - 1))


def test_r_frc_1_five_subwave_motive_and_three_subwave_corrective_pass() -> None:
    """R-FRC-1: 5-subwave motive leg and 3-subwave corrective leg pass fractal check."""
    five_subs = _subwaves_from_prices(0, (100.0, 110.0, 105.0, 122.0, 115.0, 130.0))
    motive_leg = Leg(
        start=five_subs[0].start,
        end=five_subs[-1].end,
        structure=StructureKind.IMPULSE,
        subwaves=five_subs,
    )
    assert classify_leg_fractal(motive_leg) == "motive"
    assert check_leg_fractal(motive_leg).valid is True

    three_subs = _subwaves_from_prices(10, (130.0, 118.0, 124.0, 112.0))
    corr_leg = Leg(
        start=three_subs[0].start,
        end=three_subs[-1].end,
        structure=StructureKind.ZIGZAG,
        subwaves=three_subs,
    )
    assert classify_leg_fractal(corr_leg) == "corrective"
    assert check_leg_fractal(corr_leg).valid is True


def test_r_frc_1_rejects_labeling_three_wave_leg_as_five_wave_motive() -> None:
    """Core failure mode: labeling a 3-subwave leg as 5-wave IMPULSE fails with R-FRC-1."""
    three_subs = _subwaves_from_prices(0, (100.0, 115.0, 108.0, 125.0))
    mislabeled = Leg(
        start=three_subs[0].start,
        end=three_subs[-1].end,
        structure=StructureKind.IMPULSE,
        subwaves=three_subs,
    )
    assert classify_leg_fractal(mislabeled) == "corrective"
    res = check_leg_fractal(mislabeled)
    assert res.valid is False
    assert RuleId.R_FRC_1 in res.rule_ids


def test_r_frc_2_geometric_three_is_corrective_and_cannot_be_motive() -> None:
    """R-FRC-2: Geometrically obvious 3-wave leg is corrective and rejects motive labeling."""
    p0, p1 = _pivot(0, 100.0, "L"), _pivot(10, 120.0, "H")

    corr = Leg(start=p0, end=p1, structure=StructureKind.CORRECTIVE, geometric_three=True)
    assert classify_leg_fractal(corr) == "corrective"
    assert check_leg_fractal(corr).valid is True

    mislabeled = Leg(start=p0, end=p1, structure=StructureKind.IMPULSE, geometric_three=True)
    assert classify_leg_fractal(mislabeled) == "corrective"
    res = check_leg_fractal(mislabeled)
    assert res.valid is False
    assert RuleId.R_FRC_2 in res.rule_ids


def test_r_frc_3_unverified_leg_cannot_be_labeled_five_wave_and_is_uncertain() -> None:
    """R-FRC-3: Leg without verified subwaves is uncertain and cannot be labeled 5-wave."""
    p0, p1 = _pivot(0, 100.0, "L"), _pivot(10, 120.0, "H")

    unverified_motive = Leg(start=p0, end=p1, structure=StructureKind.IMPULSE)
    assert classify_leg_fractal(unverified_motive) == "uncertain"
    res = check_leg_fractal(unverified_motive)
    assert res.valid is False
    assert RuleId.R_FRC_3 in res.rule_ids

    unknown_leg = Leg(start=p0, end=p1, structure=StructureKind.UNKNOWN)
    assert classify_leg_fractal(unknown_leg) == "uncertain"
    assert check_leg_fractal(unknown_leg).valid is True


def test_check_wave_fractal_catches_invalid_leg_inside_wave() -> None:
    """check_wave_fractal inspects every leg of a wave and reports fractal violations."""
    subs_1 = _subwaves_from_prices(0, (100.0, 110.0, 105.0, 118.0, 112.0, 125.0))
    leg_1 = Leg(
        start=subs_1[0].start,
        end=subs_1[-1].end,
        structure=StructureKind.IMPULSE,
        subwaves=subs_1,
    )
    subs_2 = _subwaves_from_prices(10, (125.0, 118.0, 121.0, 114.0))
    leg_2 = Leg(
        start=subs_2[0].start,
        end=subs_2[-1].end,
        structure=StructureKind.ZIGZAG,
        subwaves=subs_2,
    )
    # Leg 3 claims IMPULSE but actually has only 3 subwaves!
    subs_3_bad = _subwaves_from_prices(16, (114.0, 130.0, 122.0, 145.0))
    leg_3_bad = Leg(
        start=subs_3_bad[0].start,
        end=subs_3_bad[-1].end,
        structure=StructureKind.IMPULSE,
        subwaves=subs_3_bad,
    )

    wave = Wave(legs=(leg_1, leg_2, leg_3_bad))
    res = check_wave_fractal(wave)
    assert res.valid is False
    assert RuleId.R_FRC_1 in res.rule_ids
