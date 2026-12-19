"""P34.2: G-FLT-4, a flat with 0.786 <= B/A < 0.80 keeps its validity and loses a tenth of its score.

The factor is in ``config/scoring.yaml`` (start value, tuned in Faz 21). Limits are exact on decimal
prices (``tests/test_ratio_boundaries.py``).
"""

from __future__ import annotations

from dataclasses import replace

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices
from test_scoring_p31 import _node

from elliottlens.parser import analyze_pivots
from elliottlens.scoring import load_scoring_config, score_count
from elliottlens.scoring.config import DEFAULT_FLAT_SHALLOW_B_FACTOR, DEFAULT_SCORING_CONFIG_PATH
from elliottlens.scoring.flat import count_flat_shallow_b
from elliottlens.scoring.ranking import _tie_key, rank_counts
from elliottlens.validators import StructureKind as S

LEGS = (S.ZIGZAG, S.ZIGZAG, S.IMPULSE)
# A = 10000, so every tested B/A is an exact price.
A_START, A_END, C_END = 20000.0, 10000.0, 9000.0


def _flat(b: float, *, up: bool = False):  # type: ignore[no-untyped-def]
    prices = (A_START, A_END, A_END + b, C_END)
    return _node(tuple(40000.0 - p for p in prices) if up else prices, S.FLAT, LEGS)


def test_yaml_holds_the_start_value() -> None:
    assert load_scoring_config().flat_shallow_b_factor == 0.9 == DEFAULT_FLAT_SHALLOW_B_FACTOR
    text = DEFAULT_SCORING_CONFIG_PATH.read_text(encoding="utf-8")
    assert "G-FLT-4" in text and "flat_shallow_b_factor: 0.9" in text


@pytest.mark.parametrize("up", [False, True])
@pytest.mark.parametrize(
    ("b", "count"), [(7860.0, 1), (7999.0, 1), (8000.0, 0), (10000.0, 0), (11000.0, 0)]
)
def test_the_score_is_multiplied_below_080(b: float, count: int, up: bool) -> None:
    node, by_bar = _flat(b, up=up)
    cfg = load_scoring_config()
    free = replace(cfg, flat_shallow_b_factor=1.0)
    scored, plain = (score_count(node, by_bar, config=c) for c in (cfg, free))
    assert scored.flat_shallow_b_count == count
    assert scored.total == pytest.approx(plain.total * 0.9**count)
    # Only the total moves.
    assert replace(scored, total=plain.total) == plain


def test_every_flat_of_the_tree_counts() -> None:
    flat, by_bar = _flat(7900.0)
    holder = replace(flat, structure=S.DOUBLE_COMBO, children=(flat, flat.children[1], flat))
    assert count_flat_shallow_b(holder, by_bar) == 2
    assert score_count(holder, by_bar).flat_shallow_b_count == 2


@pytest.mark.parametrize(("b_end", "count"), [(95.72, 1), (95.99, 1), (96.0, 0)])
def test_the_parser_still_returns_the_flat(b_end: float, count: int) -> None:
    """End to end: A is 20, so 95.72 is 0.786 and 96.0 is 0.80. A guideline rejects nothing."""
    pivots = pivots_from_prices(fractal_prices((100.0, 80.0, b_end, 78.0), "335"))
    outcome = analyze_pivots(pivots, max_depth=1)
    ranked = rank_counts(outcome, pivots, top_k=len(outcome.counts)).ranked_counts
    full = (pivots[0].index, pivots[-1].index)
    flats = [
        rc
        for rc in ranked
        if rc.count.structure is S.FLAT
        and (rc.count.start_pivot_index, rc.count.end_pivot_index) == full
    ]
    assert flats
    root = {rc.score_breakdown.flat_shallow_b_count for rc in flats}
    assert min(root) == count


def test_the_count_is_part_of_the_tie_key() -> None:
    """Counts are only tied when the same penalties led to the same score."""
    node, by_bar = _flat(7900.0)
    scored = score_count(node, by_bar)
    other = replace(scored, flat_shallow_b_count=0)
    assert _tie_key((node, scored, False)) != _tie_key((node, other, False))
