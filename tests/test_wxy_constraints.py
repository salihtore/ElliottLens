"""P11.7: WXY and related constraints in the parser (R-MZZ-2, R-WXY-4, R-TRI-1/2, R-FLT-2).

End-to-end invariants covered here:
    3. (validator part in test_validator_complex.py) validity depends on price relations.
    4. No count's invalidation level is already breached by the count's own legs.
"""

from __future__ import annotations

import random
from collections.abc import Iterator

from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import WaveNode, analyze_pivots, compute_invalidation_level
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring import compute_invalidation_level as ranking_invalidation
from elliottlens.scoring import rank_counts
from elliottlens.validators import StructureKind, WavePosition
from elliottlens.validators.types import COMPLEX_STRUCTURES, TRIPLE_STRUCTURES


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _span_prices(node: WaveNode, by_bar: dict[int, Pivot]) -> list[float]:
    """End prices of the node's own legs (R-MEAS-2: an extreme inside a leg is no violation)."""
    return [by_bar[child.end_pivot_index].price for child in node.children]


def _assert_invalidation_not_breached(node: WaveNode, by_bar: dict[int, Pivot]) -> None:
    level = compute_invalidation_level(node, by_bar)
    first_up = by_bar[node.children[0].end_pivot_index].price > by_bar[node.start_pivot_index].price
    prices = _span_prices(node, by_bar)
    if first_up:
        assert min(prices) >= level.price, (node.structure.value, node.pivot_indices, level)
    else:
        assert max(prices) <= level.price, (node.structure.value, node.pivot_indices, level)


def test_r_wxy_4_invalidation_is_w_start() -> None:
    """R-WXY-4: the invalidation level of a W-X-Y count is the start of W."""
    pivots = pivots_from_prices(fractal_prices((100.0, 80.0, 92.0, 72.0), "z3z"))
    outcome = analyze_pivots(pivots, max_depth=2)
    by_bar = {p.index: p for p in pivots}

    wxy = [c for c in outcome.counts if c.structure is StructureKind.DOUBLE_ZIGZAG]
    assert wxy
    level = compute_invalidation_level(wxy[0], by_bar)
    assert level.price == 100.0
    assert level.rule_id is RuleId.R_WXY_4
    assert ranking_invalidation(wxy[0], by_bar) == level


def test_r_mzz_2_parser_rejects_x_beyond_w_start() -> None:
    """R-MZZ-2, R-CMB-3: a W-X-Y whose X moves beyond W's start is never counted."""
    pivots = pivots_from_prices(fractal_prices((100.0, 80.0, 104.0, 72.0), "z3z"))
    outcome = analyze_pivots(pivots, max_depth=2)
    assert all(c.structure not in COMPLEX_STRUCTURES for c in outcome.counts)


def test_r_tri_2_root_triangle_requires_known_position() -> None:
    """R-TRI-2: a triangle is not allowed at a root whose position is unknown."""
    pivots = pivots_from_prices(fractal_prices((100.0, 80.0, 96.0, 84.0, 92.0, 86.0), "33333"))

    unknown = analyze_pivots(pivots, max_depth=1)
    assert all(c.structure is not StructureKind.TRIANGLE for c in unknown.counts)

    wave4 = analyze_pivots(pivots, max_depth=1, position=WavePosition.WAVE_4)
    assert any(c.structure is StructureKind.TRIANGLE for c in wave4.counts)


def test_children_positions_follow_parent_type_so_xx_may_be_a_triangle() -> None:
    """R-TRI-2, R-WXY-1: in W-X-Y-XX-Z the second connector may be a triangle, the first not."""
    xx_triangle = (
        fractal_prices((100.0, 80.0, 90.0, 70.0), "z3z")  # W, X, Y
        + fractal_prices((70.0, 82.0, 74.0, 80.0, 76.0, 78.0), "33333")[1:]  # XX: triangle
        + fractal_prices((78.0, 60.0), "z")[1:]  # Z
    )
    x_triangle = (
        fractal_prices((100.0, 80.0), "z")  # W
        + fractal_prices((80.0, 92.0, 84.0, 90.0, 86.0, 88.0), "33333")[1:]  # X: triangle
        + fractal_prices((88.0, 70.0, 78.0, 60.0), "z3z")[1:]  # Y, XX, Z
    )

    def triples(prices: tuple[float, ...]) -> list[WaveNode]:
        outcome = analyze_pivots(pivots_from_prices(prices), max_depth=2)
        return [c for c in outcome.counts if c.structure in TRIPLE_STRUCTURES]

    found = triples(xx_triangle)
    assert any(c.children[3].structure is StructureKind.TRIANGLE for c in found)
    for count in (*found, *triples(x_triangle)):
        assert [child.label for child in count.children] == ["W", "X", "Y", "XX", "Z"]
        assert count.children[1].structure is not StructureKind.TRIANGLE


def test_invariant_4_invalidation_never_breached_by_own_legs() -> None:
    """Invariant 4: no count (or partial) has an invalidation level its own legs already broke."""
    rng = random.Random(1206)
    checked = 0
    for _ in range(60):
        legs = rng.randint(3, 5)
        majors = [100.0]
        up = rng.random() < 0.5
        for leg in range(legs):
            step = rng.uniform(5.0, 40.0)
            rising = up if leg % 2 == 0 else not up
            majors.append(round(majors[-1] + (step if rising else -step), 2))
        kinds = "".join(rng.choice("35") for _ in range(legs))
        pivots = pivots_from_prices(fractal_prices(majors, kinds))
        by_bar = {p.index: p for p in pivots}
        for mode in ("full", "recent"):
            outcome = analyze_pivots(pivots, max_depth=2, mode=mode)
            for count in (*outcome.counts, *outcome.partial_counts):
                for node in _walk(count):
                    if node.children and node.structure is not StructureKind.CORRECTIVE:
                        _assert_invalidation_not_breached(node, by_bar)
                        checked += 1
            ranked = rank_counts(outcome, pivots)
            for item in ranked.ranked_counts:
                _assert_invalidation_not_breached(item.count, by_bar)
    assert checked > 0


def test_invariant_4_wave_two_ending_below_wave_one_start_rejects_impulse() -> None:
    """R-IMP-1, R-MEAS-2: wave 2's END may not lie beyond wave 1's start.

    P31.2: an extreme inside wave 2 is no violation any more (R-MEAS-2); that positive case is
    ``test_rules_p31_validators.test_r_meas_2_an_interior_extreme_is_no_violation``.
    """
    prices = (
        fractal_prices((100.0, 120.0), "5")
        + (105.0, 110.0, 98.0)
        + fractal_prices((98.0, 150.0, 130.0, 165.0), "535")[1:]
    )
    pivots = pivots_from_prices(prices)
    outcome = analyze_pivots(pivots, max_depth=1)
    assert all(c.structure is not StructureKind.IMPULSE for c in outcome.counts)
