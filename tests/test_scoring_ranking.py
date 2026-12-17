"""Tests for top-3 deterministic ranking, confidence score, and invalidation level (P5.5)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fractal_fixtures import fractal_prices

from elliottlens.parser import analyze_pivots
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring import (
    InvalidationLevel,
    RankedCount,
    RankingOutcome,
    compute_invalidation_level,
    rank_counts,
)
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


def test_rank_counts_returns_at_most_top_3_deterministically() -> None:
    """Repeated calls produce identical top-3 ordering with descending confidence."""
    # Internally structured sequence with > 3 valid zigzag and double zigzag readings. (P31.2: a
    # diagonal without 4 -> 1 overlap is no count any more, R-DIA-7, so the old fixture had one.)
    pivots = _pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 150.0, 120.0, 165.0), "5155z")
    )
    outcome = analyze_pivots(pivots, max_depth=2)
    assert len(outcome.counts) > 3

    first = rank_counts(outcome, pivots)
    second = rank_counts(outcome, pivots)

    assert first == second
    assert isinstance(first, RankingOutcome)
    assert first.status == "counted"
    assert first.total_valid_counts == len(outcome.counts)
    assert len(first.ranked_counts) == 3
    assert [rc.rank for rc in first.ranked_counts] == [1, 2, 3]

    confidences = [rc.confidence for rc in first.ranked_counts]
    assert all(0.0 <= c <= 1.0 for c in confidences)
    assert confidences == sorted(confidences, reverse=True)
    assert all(isinstance(rc, RankedCount) for rc in first.ranked_counts)


def test_invalidation_levels_match_wave_rules() -> None:
    """Every ranked count provides an exact wick invalidation level with RuleId."""
    # Bullish impulse: W1 start = 100.0 (R-IMP-1)
    imp_pivots = _pivots_from_prices(
        fractal_prices((100.0, 120.0, 107.64, 140.0, 127.64, 147.64), "53535")
    )
    imp_outcome = analyze_pivots(imp_pivots, max_depth=1)
    imp_ranked = rank_counts(imp_outcome, imp_pivots)

    imp_rc = next(
        rc for rc in imp_ranked.ranked_counts if rc.count.structure is StructureKind.IMPULSE
    )
    assert isinstance(imp_rc.invalidation, InvalidationLevel)
    assert imp_rc.invalidation.price == 100.0
    assert imp_rc.invalidation.rule_id is RuleId.R_IMP_1

    # Bearish expanded flat: A = 100 -> 80, B ends at 106, beyond A's start (R-FLT-4)
    flat_pivots = _pivots_from_prices(fractal_prices((100.0, 80.0, 106.0, 72.0), "335"))
    flat_outcome = analyze_pivots(flat_pivots, max_depth=1)
    flat_node = next(
        n for n in flat_outcome.counts if n.structure is StructureKind.FLAT
    )
    flat_inv = compute_invalidation_level(flat_node, {p.index: p for p in flat_pivots})
    assert flat_inv.price == 106.0
    assert flat_inv.rule_id is RuleId.R_FLT_4


def test_rank_counts_preserves_uncertain_fallback_and_validates_top_k() -> None:
    """Uncertain ParseOutcome yields empty ranked_counts; invalid top_k raises ValueError."""
    short_pivots = _pivots_from_prices((100.0, 120.0))
    uncertain = analyze_pivots(short_pivots, max_depth=1)

    ranked = rank_counts(uncertain, short_pivots)
    assert ranked.status == "corrective_or_uncertain"
    assert ranked.ranked_counts == ()
    assert ranked.total_valid_counts == 0
    assert ranked.fallback_label == "düzeltici/belirsiz"

    with pytest.raises(ValueError, match="top_k"):
        rank_counts(uncertain, short_pivots, top_k=0)
