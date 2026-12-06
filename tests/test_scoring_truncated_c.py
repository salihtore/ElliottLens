"""P11.8: a zigzag with a truncated c (R-ZZ-3) scores lower than an equivalent full zigzag."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from elliottlens.parser import WaveNode
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring import load_scoring_config, score_count
from elliottlens.scoring.composite import count_truncated_c
from elliottlens.validators import StructureKind


def _pivots(prices: tuple[float, ...]) -> tuple[Pivot, ...]:
    up = prices[1] > prices[0]
    t0 = datetime(2025, 1, 1, tzinfo=UTC)
    return tuple(
        Pivot(
            index=i * 10,
            timestamp=t0 + timedelta(minutes=50 * i),
            price=p,
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=5,
        )
        for i, p in enumerate(prices)
    )


def _zigzag(pivots: tuple[Pivot, ...]) -> WaveNode:
    structs = (StructureKind.IMPULSE, StructureKind.ZIGZAG, StructureKind.IMPULSE)
    children = tuple(
        WaveNode(
            structure=structs[i],
            degree=1,
            label="ABC"[i],
            start_pivot_index=pivots[i].index,
            end_pivot_index=pivots[i + 1].index,
            pivot_indices=(pivots[i].index, pivots[i + 1].index),
            rules_used=(RuleId.R_MEAS_1,),
        )
        for i in range(3)
    )
    return WaveNode(
        structure=StructureKind.ZIGZAG,
        degree=0,
        label="root",
        start_pivot_index=pivots[0].index,
        end_pivot_index=pivots[-1].index,
        pivot_indices=tuple(p.index for p in pivots),
        rules_used=(RuleId.R_ZZ_3,),
        children=children,
    )


def _score(prices: tuple[float, ...], factor: float | None = None) -> tuple[float, int]:
    pivots = _pivots(prices)
    cfg = load_scoring_config()
    if factor is not None:
        cfg = replace(cfg, truncated_c_factor=factor)
    node = _zigzag(pivots)
    by_bar = {p.index: p for p in pivots}
    return score_count(node, by_bar, config=cfg).total, count_truncated_c(node, by_bar)


# Down zigzag: A 100 -> 80, B -> 92. Truncated c stops at 81 (above A end 80).
TRUNCATED = (100.0, 80.0, 92.0, 81.0)
# Equivalent full zigzag: same A and B, c ends just beyond A end.
FULL = (100.0, 80.0, 92.0, 79.0)


def test_truncated_c_is_detected_only_when_c_falls_short() -> None:
    """R-ZZ-3: c that does not pass A's end is truncated; touching (equality) is not."""
    assert _score(TRUNCATED)[1] == 1
    assert _score(FULL)[1] == 0
    assert _score((100.0, 80.0, 92.0, 80.0))[1] == 0  # R-MEAS-1: equality reaches A end


def test_truncated_c_zigzag_scores_below_equivalent_full_zigzag() -> None:
    """P11.8 acceptance: truncated-c zigzag score < equivalent full zigzag score."""
    assert _score(TRUNCATED)[0] < _score(FULL)[0]


def test_truncated_c_penalty_lowers_the_guideline_score() -> None:
    """The R-ZZ-3 penalty itself lowers the score (not only worse Fibonacci ratios)."""
    unpenalized, _ = _score(TRUNCATED, factor=1.0)
    penalized, _ = _score(TRUNCATED)
    cfg = load_scoring_config()
    assert 0.0 < cfg.truncated_c_factor < 1.0
    assert penalized < unpenalized
    assert abs(penalized - unpenalized * cfg.truncated_c_factor) < 1e-12
    # A full zigzag is never penalized.
    assert _score(FULL, factor=1.0)[0] == _score(FULL)[0]
