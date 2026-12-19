"""P31.4: ratio limits hold exactly on decimal prices (R-MEAS-1: no tolerance, no rounding).

Binary floats put about a third of the exact 0.786 / 1.236 / 1.382 ratios on the wrong side of
the limit; the sweep below uses ordinary price steps for which every ratio is exact.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import WaveNode, analyze_pivots
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring.flat import count_flat_b_over_max, count_flat_shallow_b
from elliottlens.validators import Leg, StructureKind, Wave, classify_flat, is_diagonal
from elliottlens.validators.measure import exact_length

Z, I, F, D = (
    StructureKind.ZIGZAG,
    StructureKind.IMPULSE,
    StructureKind.FLAT,
    StructureKind.DIAGONAL,
)
TICK = Decimal("0.001")
A_LENGTHS = tuple(Decimal(n) / 2 for n in range(1, 60))
A_ENDS = tuple(Decimal(n) / 1000 for n in (80000, 95137, 103459, 771, 64012))


def _pivots(prices: tuple[Decimal, ...]) -> tuple[Pivot, ...]:
    return pivots_from_prices(tuple(float(p) for p in prices))


def _flat(a_end: Decimal, a: Decimal, b: Decimal) -> tuple[Wave, tuple[Pivot, ...]]:
    pivots = _pivots((a_end + a, a_end, a_end + b, a_end - a))
    legs = tuple(
        Leg(start=pivots[i], end=pivots[i + 1], structure=s) for i, s in enumerate((Z, Z, I))
    )
    return Wave(legs=legs), pivots


@pytest.mark.parametrize(
    ("limit", "below", "at", "above"),
    [
        ("0.786", None, "regular", "regular"),
        ("1.0", "regular", "regular", "running"),
        ("1.236", "running", "expanded", "expanded"),
    ],
)
def test_flat_limits_are_exact_for_every_price_step(
    limit: str, below: str | None, at: str, above: str
) -> None:
    """R-FLT-2 (0.786, 1.0) and R-FLT-3 (1.236)."""
    for a_end in A_ENDS:
        for a in A_LENGTHS:
            b = a * Decimal(limit)
            for b_length, expected in ((b - TICK / 10, below), (b, at), (b + TICK / 10, above)):
                wave, _ = _flat(a_end, a, b_length)
                assert classify_flat(wave) == expected, (a_end, a, b_length)


def _flat_node(pivots: tuple[Pivot, ...]) -> tuple[WaveNode, dict[int, Pivot]]:
    children = tuple(
        WaveNode(s, 1, "ABC"[i], p.index, q.index, (p.index, q.index), ())
        for i, (s, p, q) in enumerate(zip((Z, Z, I), pivots, pivots[1:], strict=False))
    )
    bars = tuple(p.index for p in pivots)
    node = WaveNode(F, 0, "root", bars[0], bars[-1], bars, (), children)
    return node, {p.index: p for p in pivots}


def test_1382_penalty_limit_is_exact_for_every_price_step() -> None:
    """G-FLT-2: B/A = 1.382 is not above the limit."""
    for a_end in A_ENDS:
        for a in A_LENGTHS:
            b = a * Decimal("1.382")
            for b_length, expected in ((b, 0), (b + TICK / 10, 1)):
                _, pivots = _flat(a_end, a, b_length)
                found = count_flat_b_over_max(*_flat_node(pivots))
                assert found == expected, (a_end, a, b_length)


@pytest.mark.parametrize(
    ("ratio", "kind", "penalized"),
    [
        ("0.7859", None, 0),  # R-FLT-2: no flat at all
        ("0.786", "regular", 1),
        ("0.7999", "regular", 1),
        ("0.80", "regular", 0),
        ("1.0", "regular", 0),
        ("1.1", "running", 0),
    ],
)
def test_shallow_b_limits_are_exact_for_every_price_step(
    ratio: str, kind: str | None, penalized: int
) -> None:
    """R-FLT-2 and G-FLT-4: 0.786 <= B/A < 0.80 is a flat with a lower score."""
    for a_end in A_ENDS:
        for a in A_LENGTHS:
            wave, pivots = _flat(a_end, a, a * Decimal(ratio))
            assert classify_flat(wave) == kind, (a_end, a)
            assert count_flat_shallow_b(*_flat_node(pivots)) == penalized, (a_end, a)


def test_shallow_b_limit_would_be_rounded_by_floats() -> None:
    """The sweep holds lengths whose float ratio falls on the wrong side of 0.80."""
    wrong = 0
    for a_end in A_ENDS:
        for a in A_LENGTHS:
            start, end, b_end = (float(x) for x in (a_end + a, a_end, a_end + a * Decimal("0.80")))
            wrong += (b_end - end) / (start - end) < 0.80
    assert wrong > 0


def test_exact_length_removes_the_float_rounding() -> None:
    assert (95.72 - 80.0) / 20.0 < 0.786  # what the limit test used to compare
    assert exact_length(80.0, 95.72) == Decimal("15.72")
    assert exact_length(95.72, 80.0) == Decimal("0.786") * exact_length(100.0, 80.0)


@pytest.mark.parametrize(
    ("b_end", "is_flat_count"), [(95.72, True), (95.71, False), (100.0, True), (104.72, True)]
)
def test_parser_finds_a_flat_from_the_exact_lower_limit_on(
    b_end: float, is_flat_count: bool
) -> None:
    """R-FLT-2 end to end: A is 20, so 95.72 is exactly 0.786."""
    pivots = pivots_from_prices(fractal_prices((100.0, 80.0, b_end, 78.0), "335"))
    outcome = analyze_pivots(pivots, max_depth=1)
    full = (pivots[0].index, pivots[-1].index)
    found = any(
        c.structure is F and (c.start_pivot_index, c.end_pivot_index) == full
        for c in outcome.counts
    )
    assert found is is_flat_count


@pytest.mark.parametrize(
    ("wave_4", "structures"),
    [(120.0, {I, D}), (119.99, {D}), (120.01, {I})],
)
def test_parser_exact_touch_of_wave_1_allows_impulse_and_diagonal(
    wave_4: float, structures: set[StructureKind]
) -> None:
    """R-DIA-7 and R-IMP-3: the touch counts as entered for the diagonal only."""
    pivots = pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 150.0, wave_4, 165.0), "53535")
    )
    outcome = analyze_pivots(pivots, max_depth=1)
    full = (pivots[0].index, pivots[-1].index)
    found = {
        c.structure
        for c in outcome.counts
        if (c.start_pivot_index, c.end_pivot_index) == full and c.structure in (I, D)
    }
    assert found == structures


def test_validator_touch_carries_the_rule_id_only_above_wave_1() -> None:
    def rules(wave_4: float) -> tuple[RuleId, ...]:
        pivots = pivots_from_prices((100.0, 120.0, 110.0, 150.0, wave_4, 165.0))
        legs = tuple(
            Leg(start=pivots[i], end=pivots[i + 1], structure=s)
            for i, s in enumerate((I, Z, I, Z, I))
        )
        return is_diagonal(Wave(legs=legs)).rule_ids

    assert rules(120.0) == ()
    assert rules(120.01) == (RuleId.R_DIA_7,)
