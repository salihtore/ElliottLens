"""Tests for flat corrective wave validator is_flat (P3.5, R-FLT-1..3, R-MEAS-1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, classify_flat, is_flat


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
    )


def _make_flat(
    prices: tuple[float, float, float, float],
    structures: tuple[StructureKind, StructureKind, StructureKind] = (
        StructureKind.ZIGZAG,
        StructureKind.ZIGZAG,
        StructureKind.IMPULSE,
    ),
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
    legs = tuple(Leg(start=pivots[i], end=pivots[i + 1], structure=structures[i]) for i in range(3))
    return Wave(legs=legs)


def test_r_flt_1_requires_3_3_5_structure() -> None:
    """R-FLT-1: Flat requires corrective A, corrective B, and 5-wave motive C."""
    valid = _make_flat((100.0, 80.0, 98.0, 79.0))
    assert is_flat(valid).valid is True

    # Invalid: motive A (5-3-5 is a zigzag, not a flat)
    bad_a = _make_flat(
        (100.0, 80.0, 98.0, 79.0),
        (StructureKind.IMPULSE, StructureKind.ZIGZAG, StructureKind.IMPULSE),
    )
    res_a = is_flat(bad_a)
    assert res_a.valid is False
    assert RuleId.R_FLT_1 in res_a.rule_ids

    # Invalid: corrective C (3-3-3)
    bad_c = _make_flat(
        (100.0, 80.0, 98.0, 79.0),
        (StructureKind.ZIGZAG, StructureKind.ZIGZAG, StructureKind.ZIGZAG),
    )
    res_c = is_flat(bad_c)
    assert res_c.valid is False
    assert RuleId.R_FLT_1 in res_c.rule_ids


def test_r_flt_2_regular_flat_80_percent_retracement_threshold() -> None:
    """R-FLT-2: Regular flat B must retrace at least 80% of A (user-confirmed threshold)."""
    # A = 100 -> 80 (len 20); B = 80 -> 96 (len 16 = exactly 80%) -> valid regular flat
    exact_80 = _make_flat((100.0, 80.0, 96.0, 80.0))
    assert is_flat(exact_80, kind="regular").valid is True
    assert classify_flat(exact_80) == "regular"

    # B retraces only 79% (15.8 / 20) -> fails R-FLT-2
    below_80 = _make_flat((100.0, 80.0, 95.8, 79.0))
    res = is_flat(below_80)
    assert res.valid is False
    assert RuleId.R_FLT_2 in res.rule_ids
    assert classify_flat(below_80) is None


def test_r_flt_3_expanded_and_running_flat_and_138_upper_bound() -> None:
    """R-FLT-3: Expanded (B>A start, C>A end) and Running (B>A start, C<A end) with B<=138%."""
    # Downward A = 100 -> 80 (len 20); B = 80 -> 107.6 (len 27.6 = exactly 138% of A)
    # Expanded: C = 107.6 -> 75.0 (below A end 80.0)
    expanded = _make_flat((100.0, 80.0, 107.6, 75.0))
    assert is_flat(expanded, kind="expanded").valid is True
    assert classify_flat(expanded) == "expanded"

    # Running: B = 80 -> 104 (120% > 100%), C = 104 -> 84 (does not reach A end 80.0)
    running = _make_flat((100.0, 80.0, 104.0, 84.0))
    assert is_flat(running, kind="running").valid is True
    assert classify_flat(running) == "running"

    # Explicit subtype mismatch: running wave checked as expanded fails R-FLT-3
    res_mismatch = is_flat(running, kind="expanded")
    assert res_mismatch.valid is False
    assert RuleId.R_FLT_3 in res_mismatch.rule_ids

    # B exceeds 138% upper bound (len 28.0 / 20.0 = 140%) -> fails R-FLT-3
    too_deep_b = _make_flat((100.0, 80.0, 108.0, 75.0))
    res_over = is_flat(too_deep_b)
    assert res_over.valid is False
    assert RuleId.R_FLT_3 in res_over.rule_ids
    assert classify_flat(too_deep_b) is None


def test_bullish_flat_variants() -> None:
    """Upward A-B-C expanded and running flats validate symmetrically."""
    # Upward A = 100 -> 120 (len 20); B = 120 -> 96 (120%); C = 96 -> 125 (exceeds 120)
    up_expanded = _make_flat((100.0, 120.0, 96.0, 125.0))
    assert is_flat(up_expanded, kind="expanded").valid is True
    assert classify_flat(up_expanded) == "expanded"

    # Upward running: C = 96 -> 115 (below 120)
    up_running = _make_flat((100.0, 120.0, 96.0, 115.0))
    assert is_flat(up_running, kind="running").valid is True
    assert classify_flat(up_running) == "running"
