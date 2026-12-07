"""Tests for top-down recursive Elliott Wave parser with memoization (P4.2)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fractal_fixtures import fractal_prices, major_positions, subdivide

from elliottlens.parser import ParseStats, RecursiveParser, WaveNode, parse_pivots
from elliottlens.pivots import Pivot
from elliottlens.validators import StructureKind


def _pivots_from_prices(prices: tuple[float, ...]) -> tuple[Pivot, ...]:
    up = prices[1] > prices[0]
    return tuple(
        Pivot(
            index=i * 5,
            timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=25 * i),
            price=p,
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=5,
        )
        for i, p in enumerate(prices)
    )


def _zigzag_interior(start: float, end: float) -> list[float]:
    """5-3-5 zigzag interior from ``start`` to ``end`` (A=70%, B back to 40%, C to end)."""
    a_end = start + (end - start) * 0.7
    b_end = start + (end - start) * 0.4
    return subdivide(start, a_end, "5") + subdivide(a_end, b_end, "3") + subdivide(b_end, end, "5")


def _fractal_impulse_pivots() -> tuple[Pivot, ...]:
    """Build a 42-pivot (41-leg) 3-level fractal bullish impulse.

    Major boundaries (R-FRC-4: every labeled leg has verified interior pivots):
      W1: 100 -> 120 (5 sub-legs)
      W2: 120 -> 110 (zigzag 5-3-5 = 13 sub-legs)
      W3: 110 -> 155 (5 sub-legs, longest)
      W4: 155 -> 135 (zigzag 5-3-5 = 13 sub-legs, above W1=120)
      W5: 135 -> 165 (5 sub-legs)
    """
    prices = (
        [100.0]
        + subdivide(100.0, 120.0, "5")
        + _zigzag_interior(120.0, 110.0)
        + subdivide(110.0, 155.0, "5")
        + _zigzag_interior(155.0, 135.0)
        + subdivide(135.0, 165.0, "5")
    )
    return _pivots_from_prices(tuple(prices))


def test_parse_pivots_parses_impulse_with_base_degree_subwaves_deterministically() -> None:
    """A 5-3-5-3-5 sequence parses into a deterministic IMPULSE with labeled 1..5 children.

    Since P11.6 an atomic 6-pivot impulse is no longer countable (R-FRC-4); the waves carry
    their own sub-legs instead, which stay unlabeled base degree.
    """
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    pivots = _pivots_from_prices(prices)
    majors = tuple(pivots[i].index for i in major_positions("53535"))

    first = parse_pivots(pivots, max_depth=1)
    second = parse_pivots(pivots, max_depth=1)

    assert first == second
    impulses = [n for n in first if n.structure is StructureKind.IMPULSE]
    assert len(impulses) == 1
    node = impulses[0]
    assert isinstance(node, WaveNode)
    assert node.degree == 0
    assert node.pivot_indices == majors
    assert [c.label for c in node.children] == ["1", "2", "3", "4", "5"]
    assert all(c.degree == 1 for c in node.children)
    assert all(c.verified for c in node.children)


def test_parse_pivots_parses_two_level_fractal_impulse() -> None:
    """42-pivot fractal impulse is parsed recursively with verified 1-ZZ-3-ZZ-5 children."""
    pivots = _fractal_impulse_pivots()

    counts = parse_pivots(pivots, max_depth=2)
    impulses = [n for n in counts if n.structure is StructureKind.IMPULSE]

    assert len(impulses) >= 1
    canonical = [
        n
        for n in impulses
        if n.pivot_indices == tuple(pivots[i].index for i in (0, 5, 18, 23, 36, 41))
    ]
    assert len(canonical) >= 1
    pure = [
        n
        for n in canonical
        if tuple(c.structure for c in n.children)
        == (
            StructureKind.IMPULSE,
            StructureKind.ZIGZAG,
            StructureKind.IMPULSE,
            StructureKind.ZIGZAG,
            StructureKind.IMPULSE,
        )
    ]
    assert len(pure) == 1
    top = pure[0]
    assert [c.label for c in top.children] == ["1", "2", "3", "4", "5"]
    assert top.children[0].structure is StructureKind.IMPULSE
    assert top.children[1].structure in (StructureKind.ZIGZAG, StructureKind.FLAT)
    assert top.children[2].structure is StructureKind.IMPULSE
    assert top.children[3].structure in (StructureKind.ZIGZAG, StructureKind.FLAT)
    assert top.children[4].structure is StructureKind.IMPULSE
    assert [c.label for c in top.children[1].children] == ["A", "B", "C"]


def test_parse_pivots_rejects_impulse_when_leg_1_is_internally_3_wave() -> None:
    """If Wave 1 contains a 3-leg sub-structure, it cannot be parsed as a 5-wave IMPULSE."""
    # Leg 1 has 3 sub-legs (100->112->106->120), then 4 atomic legs -> 8 pivots total.
    # At max_depth=2, any grouping spanning (0, 3) has 3 sub-legs so it is corrective, not motive.
    pivots = _pivots_from_prices((100.0, 112.0, 106.0, 120.0, 110.0, 150.0, 130.0, 165.0))

    counts = parse_pivots(pivots, max_depth=2)
    # No IMPULSE can have boundary (0, 15, 20, 25, 30, 35) where leg 1 spans 3 sub-legs!
    for node in counts:
        if node.structure is StructureKind.IMPULSE:
            assert node.pivot_indices != (0, 15, 20, 25, 30, 35)


def test_recursive_parser_uses_memoization_cache() -> None:
    """Memoization records cache hits when overlapping sub-spans are evaluated."""
    pivots = _pivots_from_prices(
        (100.0, 120.0, 105.0, 135.0, 115.0, 145.0, 125.0, 160.0, 138.0, 175.0)
    )
    parser = RecursiveParser(max_depth=2)
    counts = parser.parse(pivots)

    assert isinstance(parser.stats, ParseStats)
    assert parser.stats.cache_hits > 0
    assert parser.stats.memo_entries > 0
    assert counts == RecursiveParser(max_depth=2).parse(pivots)
