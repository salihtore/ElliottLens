"""Tests for common validator types: Leg, Wave, Result (P3.1)."""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from datetime import UTC, datetime, timedelta

import pytest

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.validators import Leg, Result, StructureKind, Wave, WavePosition


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
    )


def test_leg_geometry_properties_and_immutability() -> None:
    """Leg computes exact direction, length, signed_change, duration, high/low and is frozen."""
    up_leg = Leg(
        start=_pivot(0, 100.0, "L"),
        end=_pivot(10, 125.0, "H"),
        structure=StructureKind.IMPULSE,
    )
    assert up_leg.direction == "up"
    assert up_leg.length == 25.0
    assert up_leg.signed_change == 25.0
    assert up_leg.duration == 10
    assert up_leg.high == 125.0
    assert up_leg.low == 100.0
    assert up_leg.is_motive_structure is True
    assert up_leg.is_corrective_structure is False

    down_leg = Leg(
        start=_pivot(10, 125.0, "H"),
        end=_pivot(18, 110.0, "L"),
        structure=StructureKind.ZIGZAG,
    )
    assert down_leg.direction == "down"
    assert down_leg.length == 15.0
    assert down_leg.signed_change == -15.0
    assert down_leg.duration == 8
    assert down_leg.is_motive_structure is False
    assert down_leg.is_corrective_structure is True

    with pytest.raises(FrozenInstanceError):
        up_leg.structure = StructureKind.FLAT  # type: ignore[misc]


def test_leg_defaults_to_unknown_and_rejects_invalid_endpoints() -> None:
    """Unverified legs default to UNKNOWN; non-forward or zero-move legs raise ValueError."""
    leg = Leg(start=_pivot(0, 100.0, "L"), end=_pivot(5, 110.0, "H"))
    assert leg.structure is StructureKind.UNKNOWN
    assert leg.subwaves == ()
    assert leg.geometric_three is False

    with pytest.raises(ValueError, match="index"):
        Leg(start=_pivot(5, 100.0, "L"), end=_pivot(5, 110.0, "H"))

    with pytest.raises(ValueError, match="index"):
        Leg(start=_pivot(6, 100.0, "L"), end=_pivot(5, 110.0, "H"))

    with pytest.raises(ValueError, match="price"):
        Leg(start=_pivot(0, 100.0, "L"), end=_pivot(5, 100.0, "H"))


def test_wave_from_pivots_and_continuity_validation() -> None:
    """Wave chains alternating legs from pivots and rejects gaps or same-direction legs."""
    pivots = (
        _pivot(0, 100.0, "L"),
        _pivot(10, 120.0, "H"),
        _pivot(18, 110.0, "L"),
        _pivot(30, 145.0, "H"),
    )
    wave = Wave.from_pivots(
        pivots,
        label="1-2-3",
        structure=StructureKind.IMPULSE,
        position=WavePosition.WAVE_1,
    )

    assert len(wave) == 3
    assert wave.start == pivots[0]
    assert wave.end == pivots[-1]
    assert wave.direction == "up"
    assert wave.pivots == pivots
    assert wave.net_length == 45.0
    assert wave.duration == 30
    assert wave.position is WavePosition.WAVE_1

    with pytest.raises(ValueError, match="at least 1"):
        Wave(legs=())

    with pytest.raises(ValueError, match="at least 2"):
        Wave.from_pivots((_pivot(0, 100.0, "L"),))

    # Disconnected legs (gap between leg 0 end and leg 1 start)
    l1 = Leg(start=_pivot(0, 100.0, "L"), end=_pivot(5, 110.0, "H"))
    l2_gap = Leg(start=_pivot(6, 110.0, "H"), end=_pivot(10, 105.0, "L"))
    with pytest.raises(ValueError, match="continuous"):
        Wave(legs=(l1, l2_gap))

    # Consecutive same-direction legs
    l2_same_dir = Leg(start=_pivot(5, 110.0, "H"), end=_pivot(10, 120.0, "H"))
    with pytest.raises(ValueError, match="alternate"):
        Wave(legs=(l1, l2_same_dir))


def test_result_ok_fail_and_invariant_enforcement() -> None:
    """Result enforces valid == (len(violations) == 0) and exposes rule_ids."""
    ok = Result.ok()
    assert ok.valid is True
    assert ok.violations == ()
    assert ok.rule_ids == ()

    v1 = Violation(RuleId.R_IMP_1, "Wave 2 retraced past Wave 1 start")
    v2 = Violation(RuleId.R_IMP_2, "Wave 3 is the shortest motive wave")
    failed = Result.fail(v1, v2)
    assert failed.valid is False
    assert failed.violations == (v1, v2)
    assert failed.rule_ids == (RuleId.R_IMP_1, RuleId.R_IMP_2)

    assert Result.from_violations(()) == ok
    assert Result.from_violations([v1]) == Result.fail(v1)

    with pytest.raises(ValueError, match="valid=True"):
        Result(valid=True, violations=(v1,))

    with pytest.raises(ValueError, match="valid=False"):
        Result(valid=False, violations=())

    with pytest.raises(ValueError, match="at least one"):
        Result.fail()
