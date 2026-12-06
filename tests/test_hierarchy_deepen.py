"""P11.2 / R-DEC-7: each leg of a selected count gets its verified lower-degree count; legs that
cannot be verified stay unlabeled (R-FRC-3, R-FRC-4).
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import replace

from fractal_fixtures import fractal_prices, major_positions, pivots_from_prices

from elliottlens.parser import WaveNode, analyze_pivots
from elliottlens.parser.hierarchy import deepen_count
from elliottlens.parser.recursive import BASE_UNVERIFIED_LABEL
from elliottlens.pivots import Pivot
from elliottlens.validators import StructureKind

FINE_SCALE = 5
COARSE_SCALE = 10


def _walk(node: WaveNode, depth: int = 0) -> Iterator[tuple[WaveNode, int]]:
    yield node, depth
    for child in node.children:
        yield from _walk(child, depth + 1)


def _two_scale_impulse() -> tuple[tuple[Pivot, ...], tuple[Pivot, ...]]:
    """Impulse 100 -> 150 whose wave 2 is a 5-3-5 zigzag on the fine scale.

    The coarse scale keeps wave 2's A and B ends, so on the coarse scale wave 2 is three legs
    and each of them is verified (5, 3, 5) by the fine scale.
    """
    kinds = "5z535"
    fine = pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 140.0, 130.0, 150.0), kinds), scale=FINE_SCALE
    )
    majors = major_positions(kinds)
    wave2_start = majors[1]
    coarse_positions = sorted({*majors, wave2_start + 5, wave2_start + 8})
    coarse = tuple(replace(fine[i], scale=COARSE_SCALE) for i in coarse_positions)
    return coarse, fine


def _depth1_impulse() -> tuple[WaveNode, dict[int, tuple[Pivot, ...]]]:
    coarse, fine = _two_scale_impulse()
    outcome = analyze_pivots(coarse, max_depth=1, sub_scales=(fine,))
    impulses = [c for c in outcome.counts if c.structure is StructureKind.IMPULSE]
    assert impulses, outcome
    return impulses[0], {COARSE_SCALE: coarse, FINE_SCALE: fine}


def test_depth_limited_count_has_a_geometric_wave_two() -> None:
    """Precondition: at max_depth=1, wave 2 is only a geometric three with unlabeled legs."""
    count, _ = _depth1_impulse()
    wave2 = count.children[1]
    assert wave2.structure is StructureKind.CORRECTIVE
    assert all(not leg.verified for leg in wave2.children)


def test_deepen_labels_wave_two_as_verified_zigzag() -> None:
    """R-DEC-7: wave 2 gets its verified lower-degree count (zigzag A-B-C, depth >= 2)."""
    count, by_scale = _depth1_impulse()

    deep = deepen_count(count, by_scale, max_depth=1)

    wave2 = deep.children[1]
    assert wave2.label == "2"
    assert wave2.structure is StructureKind.ZIGZAG
    assert [c.label for c in wave2.children] == ["A", "B", "C"]
    assert all(c.verified for c in wave2.children)
    labeled_deep = [
        n for n, d in _walk(deep) if d >= 2 and n.verified and n.label != BASE_UNVERIFIED_LABEL
    ]
    assert labeled_deep
    assert (deep.start_pivot_index, deep.end_pivot_index, deep.structure) == (
        count.start_pivot_index,
        count.end_pivot_index,
        count.structure,
    )


def test_unverified_nodes_never_carry_wave_labels() -> None:
    """R-FRC-3/R-FRC-4: every unverified node keeps the base label (never drawn as a wave)."""
    count, by_scale = _depth1_impulse()
    deep = deepen_count(count, by_scale, max_depth=1)
    for node, _ in _walk(deep):
        if not node.verified:
            assert node.label == BASE_UNVERIFIED_LABEL
            assert node.verification_scale is None


def test_deepen_without_finer_scales_changes_nothing() -> None:
    """A leg that cannot be verified more deeply is left as it is (no forced labels)."""
    count, by_scale = _depth1_impulse()
    coarse_only = {COARSE_SCALE: by_scale[COARSE_SCALE]}
    assert deepen_count(count, coarse_only, max_depth=1) == count


def test_deepen_never_breaks_the_parent_rules() -> None:
    """Replacement is only kept when the parent stays valid: a diagonal's wave 2 may not
    become a flat (R-DIA-4); here we check that a deepened count is still a valid impulse."""
    from elliottlens.parser.recursive import wave_node_to_wave
    from elliottlens.validators import is_impulse
    from elliottlens.validators.fractal import check_wave_fractal

    count, by_scale = _depth1_impulse()
    deep = deepen_count(count, by_scale, max_depth=1)
    by_bar = {p.index: p for pivots in by_scale.values() for p in pivots}
    wave = wave_node_to_wave(deep, by_bar)
    assert is_impulse(wave).valid
    assert check_wave_fractal(wave).valid
