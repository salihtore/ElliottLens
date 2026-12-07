"""P11.7: WXY and related constraints in the parser (R-WXY-3/4, R-TRI-1/2, R-FLT-2).

End-to-end invariants covered here:
    3. (validator part in test_validator_wxy.py) WXY validity depends on price relations.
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


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _span_prices(node: WaveNode, by_bar: dict[int, Pivot]) -> list[float]:
    bars = {i for sub in _walk(node) for i in sub.pivot_indices}
    return [by_bar[i].price for i in bars]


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

    wxy = [c for c in outcome.counts if c.structure is StructureKind.WXY]
    assert wxy
    level = compute_invalidation_level(wxy[0], by_bar)
    assert level.price == 100.0
    assert level.rule_id is RuleId.R_WXY_4
    assert ranking_invalidation(wxy[0], by_bar) == level


def test_r_wxy_3_parser_rejects_x_beyond_w_start() -> None:
    """R-WXY-3: a W-X-Y whose X moves beyond W's start is never counted."""
    pivots = pivots_from_prices(fractal_prices((100.0, 80.0, 104.0, 72.0), "z3z"))
    outcome = analyze_pivots(pivots, max_depth=2)
    assert all(c.structure is not StructureKind.WXY for c in outcome.counts)


def test_r_tri_2_root_triangle_requires_known_position() -> None:
    """R-TRI-2: a triangle is not allowed at a root whose position is unknown."""
    pivots = pivots_from_prices(fractal_prices((100.0, 80.0, 96.0, 84.0, 92.0, 86.0), "33333"))

    unknown = analyze_pivots(pivots, max_depth=1)
    assert all(c.structure is not StructureKind.TRIANGLE for c in unknown.counts)

    wave4 = analyze_pivots(pivots, max_depth=1, position=WavePosition.WAVE_4)
    assert any(c.structure is StructureKind.TRIANGLE for c in wave4.counts)


def test_children_positions_follow_parent_type_so_x_may_be_a_triangle() -> None:
    """R-TRI-2: children of a W-X-Y-X-Z get W/X/Y/X/Z positions, so X may be a triangle."""
    prices = (
        fractal_prices((100.0, 80.0), "z")  # W: zigzag down
        + fractal_prices((80.0, 92.0, 84.0, 90.0, 86.0, 88.0), "33333")[1:]  # X1: triangle
        + fractal_prices((88.0, 70.0, 78.0, 60.0), "z3z")[1:]  # Y, X2, Z
    )
    pivots = pivots_from_prices(prices)

    outcome = analyze_pivots(pivots, max_depth=2)

    # R-WXY-5 (P18.2): the five-component combination is ``wxyxz``, connectors X and XX.
    triples = [c for c in outcome.counts if c.structure is StructureKind.WXYXZ]
    assert triples
    assert any(c.children[1].structure is StructureKind.TRIANGLE for c in triples)
    for count in triples:
        assert [child.label for child in count.children] == ["W", "X", "Y", "XX", "Z"]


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


def test_invariant_4_interior_breach_of_wave_one_start_rejects_impulse() -> None:
    """R-IMP-1: wave 2's interior may not break wave 1's start either (wick, R-MEAS-1)."""
    # Wave 2 (120 -> 105) first drops to 98, below wave 1's start (100).
    prices = (
        fractal_prices((100.0, 120.0), "5")
        + (98.0, 110.0, 105.0)
        + fractal_prices((105.0, 150.0, 130.0, 165.0), "535")[1:]
    )
    pivots = pivots_from_prices(prices)
    outcome = analyze_pivots(pivots, max_depth=1)
    assert all(c.structure is not StructureKind.IMPULSE for c in outcome.counts)
