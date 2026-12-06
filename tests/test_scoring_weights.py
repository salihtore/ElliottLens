"""Tests for scoring weight configuration and ranking sensitivity (P5.4)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from elliottlens.parser import WaveNode
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring import (
    DEFAULT_SCORING_CONFIG_PATH,
    ScoreBreakdown,
    ScoringConfig,
    ScoringWeights,
    load_scoring_config,
    score_count,
)
from elliottlens.validators import StructureKind


def _pivots_from_spec(specs: tuple[tuple[int, float], ...]) -> tuple[Pivot, ...]:
    up = specs[1][1] > specs[0][1]
    return tuple(
        Pivot(
            index=bar_idx,
            timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * bar_idx),
            price=price,
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=5,
        )
        for i, (bar_idx, price) in enumerate(specs)
    )


def _impulse_node(
    pivots: tuple[Pivot, ...],
    w2_struct: StructureKind,
    w4_struct: StructureKind,
) -> WaveNode:
    structs = (
        StructureKind.IMPULSE,
        w2_struct,
        StructureKind.IMPULSE,
        w4_struct,
        StructureKind.IMPULSE,
    )
    children = tuple(
        WaveNode(
            structure=structs[i],
            degree=1,
            label=str(i + 1),
            start_pivot_index=pivots[i].index,
            end_pivot_index=pivots[i + 1].index,
            pivot_indices=(pivots[i].index, pivots[i + 1].index),
            rules_used=(RuleId.R_MEAS_1,),
        )
        for i in range(5)
    )
    return WaveNode(
        structure=StructureKind.IMPULSE,
        degree=0,
        label="root",
        start_pivot_index=pivots[0].index,
        end_pivot_index=pivots[-1].index,
        pivot_indices=tuple(p.index for p in pivots),
        rules_used=(RuleId.R_IMP_1,),
        children=children,
    )


def test_default_scoring_yaml_loads_weights_and_fibonacci() -> None:
    """config/scoring.yaml defines positive weights for every guideline (G-DIA-1 since P16.2)."""
    cfg = load_scoring_config(DEFAULT_SCORING_CONFIG_PATH)
    assert isinstance(cfg, ScoringConfig)
    assert isinstance(cfg.weights, ScoringWeights)
    assert cfg.weights.fibonacci > 0.0
    assert cfg.weights.alternation > 0.0
    assert cfg.weights.time_ratio > 0.0
    assert cfg.weights.diagonal_overlap > 0.0
    total = (
        cfg.weights.fibonacci
        + cfg.weights.alternation
        + cfg.weights.time_ratio
        + cfg.weights.diagonal_overlap
    )
    assert pytest.approx(1.0) == total


def test_changing_weights_in_yaml_flips_count_ranking(tmp_path: Path) -> None:
    """Changing weight configuration in scoring.yaml reverses which count ranks higher."""
    # Count A: textbook Fibonacci price ratios, but poor alternation (ZIGZAG+ZIGZAG) and skewed time.
    pivots_a = _pivots_from_spec(
        ((0, 100.0), (2, 120.0), (3, 107.64), (53, 140.0), (93, 127.64), (153, 147.64))
    )
    node_a = _impulse_node(pivots_a, StructureKind.ZIGZAG, StructureKind.ZIGZAG)
    map_a = {p.index: p for p in pivots_a}

    # Count B: poor Fibonacci price ratios, but perfect alternation (ZIGZAG+FLAT) and balanced time.
    pivots_b = _pivots_from_spec(
        ((0, 100.0), (10, 120.0), (16, 118.0), (32, 142.0), (42, 136.0), (52, 220.0))
    )
    node_b = _impulse_node(pivots_b, StructureKind.ZIGZAG, StructureKind.FLAT)
    map_b = {p.index: p for p in pivots_b}

    base_text = DEFAULT_SCORING_CONFIG_PATH.read_text(encoding="utf-8")
    fib_section = base_text[base_text.index("\nfibonacci:") + 1 :]

    fib_heavy_yaml = tmp_path / "fib_heavy.yaml"
    fib_heavy_yaml.write_text(
        "weights:\n  fibonacci: 0.90\n  alternation: 0.05\n  time_ratio: 0.05\n\n"
        + fib_section,
        encoding="utf-8",
    )

    alt_time_heavy_yaml = tmp_path / "alt_time_heavy.yaml"
    alt_time_heavy_yaml.write_text(
        "weights:\n  fibonacci: 0.05\n  alternation: 0.50\n  time_ratio: 0.45\n\n"
        + fib_section,
        encoding="utf-8",
    )

    cfg_fib = load_scoring_config(fib_heavy_yaml)
    cfg_alt = load_scoring_config(alt_time_heavy_yaml)

    score_a_fib = score_count(node_a, map_a, config=cfg_fib)
    score_b_fib = score_count(node_b, map_b, config=cfg_fib)
    assert isinstance(score_a_fib, ScoreBreakdown)
    assert score_a_fib.total > score_b_fib.total

    score_a_alt = score_count(node_a, map_a, config=cfg_alt)
    score_b_alt = score_count(node_b, map_b, config=cfg_alt)
    assert score_b_alt.total > score_a_alt.total


def test_invalid_weights_raise_value_error(tmp_path: Path) -> None:
    """Negative or all-zero weights in YAML are rejected."""
    base_text = DEFAULT_SCORING_CONFIG_PATH.read_text(encoding="utf-8")
    fib_section = base_text[base_text.index("\nfibonacci:") + 1 :]

    neg_yaml = tmp_path / "neg.yaml"
    neg_yaml.write_text(
        "weights:\n  fibonacci: -0.2\n  alternation: 0.6\n  time_ratio: 0.6\n\n" + fib_section,
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match=">= 0"):
        load_scoring_config(neg_yaml)

    zero_yaml = tmp_path / "zero.yaml"
    zero_yaml.write_text(
        "weights:\n  fibonacci: 0.0\n  alternation: 0.0\n  time_ratio: 0.0\n\n" + fib_section,
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="sum"):
        load_scoring_config(zero_yaml)
