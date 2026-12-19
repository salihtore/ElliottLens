"""P31.3: scoring guidelines of rule set v2 (G-ALT-1, G-FIB-1/2, G-DIA-2, G-FLT-1..3, R-DEC-1).

Guidelines only change the score; none of them makes a count invalid.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import WaveNode, analyze_pivots
from elliottlens.parser.decision import _has_alternation
from elliottlens.pivots import Pivot
from elliottlens.rules import GuidelineId, RuleId
from elliottlens.scoring import (
    load_scoring_config,
    ratio_proximity,
    score_alternation,
    score_count,
    score_fibonacci,
)
from elliottlens.scoring.config import DEFAULT_SCORING_CONFIG_PATH
from elliottlens.scoring.diagonal import (
    APPLIED_GUIDELINES as DIAGONAL_GUIDELINES,
)
from elliottlens.scoring.diagonal import (
    NO_DIAGONAL_SCORE,
    is_expanding_diagonal,
    score_diagonal_shape,
)
from elliottlens.scoring.flat import (
    APPLIED_GUIDELINES as FLAT_GUIDELINES,
)
from elliottlens.scoring.flat import (
    FLAT_B_USUAL_MAX,
    count_flat_b_over_max,
    count_flat_triple_legs,
)
from elliottlens.scoring.ranking import rank_counts
from elliottlens.validators import StructureKind as S

IMP = S.IMPULSE
ZZ = S.ZIGZAG


def _node(
    prices: tuple[float, ...],
    structure: S,
    legs: tuple[S, ...],
) -> tuple[WaveNode, dict[int, Pivot]]:
    pivots = pivots_from_prices(prices)
    children = tuple(
        WaveNode(
            structure=leg,
            degree=1,
            label=str(i + 1),
            start_pivot_index=pivots[i].index,
            end_pivot_index=pivots[i + 1].index,
            pivot_indices=(pivots[i].index, pivots[i + 1].index),
            rules_used=(RuleId.R_MEAS_1,),
        )
        for i, leg in enumerate(legs)
    )
    node = WaveNode(
        structure=structure,
        degree=0,
        label="root",
        start_pivot_index=pivots[0].index,
        end_pivot_index=pivots[-1].index,
        pivot_indices=tuple(p.index for p in pivots),
        rules_used=(RuleId.R_MEAS_1,),
        children=children,
    )
    return node, {p.index: p for p in pivots}


def _mirror(prices: tuple[float, ...]) -> tuple[float, ...]:
    return tuple(400.0 - p for p in prices)


def _flat(
    b_ratio: float, c_ratio: float, legs: tuple[S, S, S] = (ZZ, ZZ, IMP), *, up: bool = False
) -> tuple[WaveNode, dict[int, Pivot]]:
    """Flat with A = 64 so that the tested ratios stay exact enough around the limits."""
    a = 64.0
    prices = (200.0, 200.0 - a, 200.0 - a + b_ratio * a, 200.0 - a + (b_ratio - c_ratio) * a)
    return _node(_mirror(prices) if up else prices, S.FLAT, legs)


# --- G-ALT-1 / R-DEC-1: alternation belongs to the impulse only ---------------------------

FIVE = (100.0, 120.0, 108.0, 148.0, 138.0, 165.0)
SHARP = (S.ZIGZAG, S.DOUBLE_ZIGZAG, S.TRIPLE_ZIGZAG)
SIDEWAYS = (S.FLAT, S.TRIANGLE, S.DOUBLE_COMBO, S.TRIPLE_COMBO)


@pytest.mark.parametrize("sharp", SHARP)
@pytest.mark.parametrize("sideways", SIDEWAYS)
def test_g_alt_1_classes_in_an_impulse(sharp: S, sideways: S) -> None:
    for w2, w4 in ((sharp, sideways), (sideways, sharp)):
        node, by_bar = _node(FIVE, IMP, (IMP, w2, IMP, w4, IMP))
        assert _has_alternation(node)
        assert score_alternation(node, by_bar) == 1.0


@pytest.mark.parametrize(
    ("w2", "w4"), [(ZZ, ZZ), (ZZ, S.DOUBLE_ZIGZAG), (S.FLAT, S.DOUBLE_COMBO), (S.FLAT, S.TRIANGLE)]
)
def test_g_alt_1_same_class_is_no_alternation(w2: S, w4: S) -> None:
    node, by_bar = _node(FIVE, IMP, (IMP, w2, IMP, w4, IMP))
    assert not _has_alternation(node)
    assert score_alternation(node, by_bar) < 1.0


@pytest.mark.parametrize("structure", [S.DIAGONAL, S.TRIANGLE, S.TRIPLE_COMBO])
def test_alternation_is_not_applied_outside_the_impulse(structure: S) -> None:
    node, by_bar = _node(FIVE, structure, (ZZ, ZZ, ZZ, S.FLAT, ZZ))
    assert not _has_alternation(node)
    assert score_alternation(node, by_bar) == 0.5


# --- G-FIB-1 / G-FIB-2: impulse only -------------------------------------------------------


def test_fibonacci_targets_are_not_applied_to_a_diagonal() -> None:
    ideal = (100.0, 120.0, 107.64, 140.0, 127.64, 147.64)
    impulse, by_bar = _node(ideal, IMP, (IMP, ZZ, IMP, ZZ, IMP))
    diagonal, _ = _node(ideal, S.DIAGONAL, (ZZ, ZZ, ZZ, ZZ, ZZ))
    assert score_fibonacci(impulse, by_bar) > 0.95
    assert score_fibonacci(diagonal, by_bar) == 0.5


# --- G-DIA-2: diagonal shape ---------------------------------------------------------------

# Lengths 20/10/24/14/28: every same-side wave is longer than the one before.
EXPANDING = (100.0, 120.0, 110.0, 134.0, 120.0, 148.0)
CONTRACTING = (100.0, 130.0, 108.0, 134.0, 118.0, 136.0)  # 30/22/26/16/18
PARALLEL = (100.0, 120.0, 110.0, 130.0, 120.0, 140.0)  # 20/10/20/10/20
ONE_EQUAL = (100.0, 120.0, 110.0, 134.0, 124.0, 152.0)  # 20/10/24/10/28: 4 = 2
DIA_LEGS = (ZZ, ZZ, ZZ, ZZ, ZZ)


def test_g_dia_2_is_the_declared_guideline() -> None:
    assert DIAGONAL_GUIDELINES == (GuidelineId.G_DIA_2,)
    assert NO_DIAGONAL_SCORE == 1.0


@pytest.mark.parametrize("mirrored", [False, True])
@pytest.mark.parametrize(
    ("prices", "expanding"),
    [(EXPANDING, True), (CONTRACTING, False), (PARALLEL, False), (ONE_EQUAL, False)],
)
def test_g_dia_2_expanding_needs_all_three_comparisons(
    prices: tuple[float, ...], expanding: bool, mirrored: bool
) -> None:
    node, by_bar = _node(_mirror(prices) if mirrored else prices, S.DIAGONAL, DIA_LEGS)
    assert is_expanding_diagonal(node, by_bar) is expanding
    assert score_diagonal_shape(node, by_bar) == (0.0 if expanding else 1.0)


def test_g_dia_2_lowers_the_score_by_its_weight() -> None:
    expanding, by_bar = _node(EXPANDING, S.DIAGONAL, DIA_LEGS)
    impulse, _ = _node(EXPANDING, IMP, (IMP, ZZ, IMP, ZZ, IMP))
    assert score_diagonal_shape(impulse, by_bar) == NO_DIAGONAL_SCORE
    cfg = load_scoring_config()
    no_shape = replace(cfg, weights=replace(cfg.weights, diagonal_shape=0.0))
    b = score_count(expanding, by_bar, config=cfg)
    w = cfg.weights
    assert b.diagonal_shape == 0.0
    assert b.total == pytest.approx(
        w.fibonacci * 0.5 + w.alternation * 0.5 + w.time_ratio * b.time_ratio
    )
    assert b.total < score_count(expanding, by_bar, config=no_shape).total


def test_g_dia_2_applies_to_every_diagonal_in_the_tree() -> None:
    root, by_bar = _node(CONTRACTING, S.DIAGONAL, DIA_LEGS)
    # A nested expanding diagonal on later bars; the component reads each node's own pivots.
    inner_pivots = tuple(
        replace(p, index=p.index + 1000) for p in pivots_from_prices(EXPANDING)
    )
    inner, _ = _node(EXPANDING, S.DIAGONAL, DIA_LEGS)

    def shift(node: WaveNode) -> WaveNode:
        return replace(
            node,
            start_pivot_index=node.start_pivot_index + 1000,
            end_pivot_index=node.end_pivot_index + 1000,
            pivot_indices=tuple(i + 1000 for i in node.pivot_indices),
            children=tuple(shift(c) for c in node.children),
        )

    by_bar = {**by_bar, **{p.index: p for p in inner_pivots}}
    holder = WaveNode(
        structure=ZZ,
        degree=0,
        label="root",
        start_pivot_index=root.start_pivot_index,
        end_pivot_index=root.end_pivot_index,
        pivot_indices=root.pivot_indices,
        rules_used=(RuleId.R_ZZ_1,),
        children=(root, shift(inner)),
    )
    assert score_diagonal_shape(holder, by_bar) == 0.5


# --- G-FLT-1 / G-FLT-2 targets -------------------------------------------------------------


def test_scoring_yaml_holds_the_p31_start_values() -> None:
    cfg = load_scoring_config()
    fib = cfg.fibonacci
    assert fib.zigzag_b_vs_a.targets == (0.5, 0.618, 0.8)
    assert fib.wave_c_vs_a.targets == (1.0, 1.272, 1.618)
    assert fib.flat_expanded_b_vs_a.targets == (1.236, 1.382)
    assert fib.flat_c_vs_a.targets == (1.236, 1.382)
    assert fib.flat_expanded_c_vs_a.targets == (1.236, 1.382, 1.618)
    assert cfg.flat_b_over_max_factor == 0.8
    assert cfg.flat_triple_leg_factor == 0.95
    assert cfg.weights.diagonal_shape == pytest.approx(0.20 / 1.20)
    assert "Faz 21" in DEFAULT_SCORING_CONFIG_PATH.read_text(encoding="utf-8")


@pytest.mark.parametrize("b_ratio", [0.80, 0.90, 1.0, 1.1, 1.2])
def test_regular_and_running_flat_do_not_score_b(b_ratio: float) -> None:
    """G-FLT-2: B/A is not scored; only C counts."""
    node, by_bar = _flat(b_ratio, 1.3)
    c_spec = load_scoring_config().fibonacci.flat_c_vs_a
    assert score_fibonacci(node, by_bar) == pytest.approx(ratio_proximity(1.3, c_spec))


@pytest.mark.parametrize("up", [False, True])
@pytest.mark.parametrize("c_ratio", [0.3, 0.9, 1.0, 1.2])
def test_short_c_of_a_regular_flat_is_not_lowered(c_ratio: float, up: bool) -> None:
    node, by_bar = _flat(0.9, c_ratio, up=up)
    assert score_fibonacci(node, by_bar) == 1.0


def test_long_c_of_a_regular_flat_is_lowered() -> None:
    near, near_map = _flat(0.9, 1.382)
    far, far_map = _flat(0.9, 2.2)
    assert score_fibonacci(far, far_map) < 0.5 < score_fibonacci(near, near_map)


def test_expanded_flat_scores_b_and_c() -> None:
    fib = load_scoring_config().fibonacci
    node, by_bar = _flat(1.3, 1.0)
    expected = (
        ratio_proximity(1.3, fib.flat_expanded_b_vs_a)
        + ratio_proximity(1.0, fib.flat_expanded_c_vs_a)
    ) / 2.0
    assert score_fibonacci(node, by_bar) == pytest.approx(expected)
    # G-FLT-1: 1.618 is a target only for the expanded kind.
    expanded, e_map = _flat(1.3, 1.618)
    regular, r_map = _flat(0.9, 1.618)
    assert score_fibonacci(regular, r_map) < 0.9 < score_fibonacci(expanded, e_map)


def test_zigzag_targets_do_not_contain_flat_ratios() -> None:
    """The old shared list accepted B/A = 1.0 and 1.272, which no zigzag can have (R-ZZ-2)."""
    good, good_map = _node((200.0, 136.0, 168.0, 104.0), ZZ, (IMP, ZZ, IMP))  # B/A 0.5, C/A 1.0
    deep, deep_map = _node((200.0, 136.0, 199.0, 135.0), ZZ, (IMP, ZZ, IMP))  # B/A 0.98
    assert score_fibonacci(good, good_map) == 1.0
    assert score_fibonacci(deep, deep_map) < 0.95


# --- G-FLT-2 / G-FLT-3 penalties -----------------------------------------------------------


def test_flat_guidelines_are_declared() -> None:
    # P34 added G-FLT-4.
    assert FLAT_GUIDELINES == (GuidelineId.G_FLT_2, GuidelineId.G_FLT_3, GuidelineId.G_FLT_4)
    assert str(FLAT_B_USUAL_MAX) == "1.382"


@pytest.mark.parametrize(
    ("prices", "expected"),
    [
        ((2000.0, 1000.0, 2381.0, 900.0), 0),
        ((2000.0, 1000.0, 2382.0, 900.0), 0),  # B/A = 1.382 exactly: not above
        ((2000.0, 1000.0, 2383.0, 900.0), 1),
        ((1000.0, 2000.0, 617.0, 2100.0), 1),  # mirrored
    ],
)
def test_b_over_1382_penalty_boundary(prices: tuple[float, ...], expected: int) -> None:
    node, by_bar = _node(prices, S.FLAT, (ZZ, ZZ, IMP))
    assert count_flat_b_over_max(node, by_bar) == expected
    cfg = load_scoring_config()
    free = replace(cfg, flat_b_over_max_factor=1.0)
    total = score_count(node, by_bar, config=cfg).total
    assert total == pytest.approx(
        score_count(node, by_bar, config=free).total * 0.8**expected
    )


@pytest.mark.parametrize(
    ("legs", "expected"),
    [
        ((ZZ, ZZ, IMP), 0),
        ((S.DOUBLE_ZIGZAG, S.DOUBLE_COMBO, IMP), 0),
        ((S.TRIPLE_ZIGZAG, ZZ, IMP), 1),
        ((ZZ, S.TRIPLE_COMBO, IMP), 1),
        ((S.TRIPLE_COMBO, S.TRIPLE_ZIGZAG, IMP), 1),  # once per flat
    ],
)
def test_triple_structure_in_a_flats_a_or_b(legs: tuple[S, S, S], expected: int) -> None:
    node, by_bar = _flat(0.9, 1.0, legs)
    assert count_flat_triple_legs(node) == expected
    cfg = load_scoring_config()
    free = replace(cfg, flat_triple_leg_factor=1.0)
    assert score_count(node, by_bar, config=cfg).total == pytest.approx(
        score_count(node, by_bar, config=free).total * 0.95**expected
    )


def test_triple_structure_outside_a_flat_is_not_penalized() -> None:
    node, _ = _node(FIVE, IMP, (IMP, S.TRIPLE_ZIGZAG, IMP, S.TRIPLE_COMBO, IMP))
    assert count_flat_triple_legs(node) == 0


def test_penalties_count_nested_flats() -> None:
    flat, by_bar = _node((2000.0, 1000.0, 2500.0, 900.0), S.FLAT, (S.TRIPLE_COMBO, ZZ, IMP))
    holder = replace(flat, structure=S.DOUBLE_COMBO, children=(flat, *flat.children[1:]))
    assert count_flat_b_over_max(holder, by_bar) == 1
    assert count_flat_triple_legs(holder) == 1


@pytest.mark.parametrize(
    "key", ["flat_b_over_max_factor", "flat_triple_leg_factor", "flat_shallow_b_factor"]
)
def test_penalty_factors_are_read_and_checked(key: str, tmp_path: Path) -> None:
    text = DEFAULT_SCORING_CONFIG_PATH.read_text(encoding="utf-8")
    fib = text[text.index("\nfibonacci:") + 1 :]
    path = tmp_path / "scoring.yaml"
    path.write_text(f"penalties:\n  {key}: 0.5\n\n{fib}", encoding="utf-8")
    assert getattr(load_scoring_config(path), key) == 0.5
    path.write_text(f"penalties:\n  {key}: 1.5\n\n{fib}", encoding="utf-8")
    with pytest.raises(ValueError, match="G-FLT"):
        load_scoring_config(path)


@pytest.mark.parametrize("old", ["diagonal_overlap"])
def test_old_weight_name_is_refused(old: str, tmp_path: Path) -> None:
    """A silently ignored weight would switch the guideline off."""
    text = DEFAULT_SCORING_CONFIG_PATH.read_text(encoding="utf-8")
    path = tmp_path / "scoring.yaml"
    path.write_text(text.replace("diagonal_shape:", f"{old}:"), encoding="utf-8")
    with pytest.raises(ValueError, match=old):
        load_scoring_config(path)


# --- end to end ----------------------------------------------------------------------------


def test_a_non_overlapping_diagonal_is_no_count_any_more() -> None:
    """Until P30 the guideline only ranked it behind the impulse; R-DIA-7 removes it."""
    majors = (100.0, 120.0, 110.0, 150.0, 130.0, 165.0)  # wave 4 above wave 1 end
    pivots = pivots_from_prices(fractal_prices(majors, "53535"))
    outcome = analyze_pivots(pivots, max_depth=2)
    ranked = rank_counts(outcome, pivots, top_k=len(outcome.counts)).ranked_counts
    full = [rc for rc in ranked if rc.count.pivot_indices == ranked[0].count.pivot_indices]
    assert {rc.count.structure for rc in full} == {IMP}


def test_expanded_flat_above_1382_stays_valid_and_ranked() -> None:
    """G-FLT-2 is a guideline: the count is returned, only with a lower score."""
    majors = (200.0, 100.0, 260.0, 90.0)  # B/A = 1.6
    pivots = pivots_from_prices(fractal_prices(majors, "335"))
    outcome = analyze_pivots(pivots, max_depth=2)
    ranked = rank_counts(outcome, pivots, top_k=len(outcome.counts)).ranked_counts
    flats = [rc for rc in ranked if rc.count.structure is S.FLAT]
    assert flats
    assert all(rc.score_breakdown.flat_b_over_max_count >= 1 for rc in flats)
