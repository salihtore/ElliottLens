"""Tests for Fibonacci guideline scoring and YAML configuration (P5.1, G-FIB-1..2)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from fractal_fixtures import fractal_prices

from elliottlens.parser import analyze_pivots
from elliottlens.pivots import Pivot
from elliottlens.scoring import (
    DEFAULT_SCORING_CONFIG_PATH,
    FibonacciConfig,
    load_fibonacci_config,
    score_fibonacci,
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


def test_default_yaml_config_loads_fibonacci_parameters() -> None:
    """config/scoring.yaml exists and loads G-FIB-1 and G-FIB-2 parameters."""
    assert DEFAULT_SCORING_CONFIG_PATH.is_file()
    cfg = load_fibonacci_config(DEFAULT_SCORING_CONFIG_PATH)
    assert isinstance(cfg, FibonacciConfig)
    assert 0.618 in cfg.wave2_retracement.targets
    assert 0.382 in cfg.wave4_retracement.targets
    assert 1.618 in cfg.wave3_vs_wave1.targets


def test_ideal_fibonacci_impulse_scores_higher_than_non_fibonacci_impulse() -> None:
    """An impulse hitting textbook Fib ratios scores closer to 1.0 than a skewed valid impulse.

    Waves carry 5-3-5-3-5 interiors (R-FRC-4); the score uses the major boundaries below.
    """
    # Textbook Fib impulse:
    # W1 = 100 -> 120 (len 20)
    # W2 = 120 -> 107.64 (len 12.36 = 0.618 * 20)
    # W3 = 107.64 -> 140.0 (len 32.36 = 1.618 * 20)
    # W4 = 140.0 -> 127.64 (len 12.36 = 0.382 * 32.36)
    # W5 = 127.64 -> 147.64 (len 20.0 = 1.0 * W1)
    ideal_pivots = _pivots_from_prices(fractal_prices((100.0, 120.0, 107.64, 140.0, 127.64, 147.64), "53535"))
    ideal_node = next(
        n for n in analyze_pivots(ideal_pivots, max_depth=1).counts
        if n.structure is StructureKind.IMPULSE
    )

    # Valid but far-from-Fib impulse:
    # W1 = 20, W2 = 2 (10% retrace), W3 = 22 (1.1x W1), W4 = 2 (9% retrace), W5 = 80 (4x W1)
    skewed_pivots = _pivots_from_prices(fractal_prices((100.0, 120.0, 118.0, 140.0, 138.0, 218.0), "53535"))
    skewed_node = next(
        n for n in analyze_pivots(skewed_pivots, max_depth=1).counts
        if n.structure is StructureKind.IMPULSE
    )

    ideal_score = score_fibonacci(ideal_node, {p.index: p for p in ideal_pivots})
    skewed_score = score_fibonacci(skewed_node, {p.index: p for p in skewed_pivots})

    assert 0.0 <= skewed_score < ideal_score <= 1.0
    assert ideal_score > 0.95


def test_custom_yaml_parameters_change_fibonacci_score(tmp_path: Path) -> None:
    """Changing targets in a custom YAML file changes the computed Fibonacci score."""
    custom_yaml = tmp_path / "custom_scoring.yaml"
    custom_yaml.write_text(
        """fibonacci:
  wave2_retracement:
    targets: [0.1]
    sigma: 0.1
  wave4_retracement:
    targets: [0.1]
    sigma: 0.1
  wave3_vs_wave1:
    targets: [1.1]
    sigma: 0.2
  wave5_vs_wave1:
    targets: [4.0]
    sigma: 0.2
  wave5_vs_wave1_to_3:
    targets: [2.0]
    sigma: 0.2
  wave_c_vs_a:
    targets: [1.0]
    sigma: 0.3
  zigzag_b_vs_a:
    targets: [0.5]
    sigma: 0.3
  flat_expanded_b_vs_a:
    targets: [1.3]
    sigma: 0.3
  flat_c_vs_a:
    targets: [1.3]
    sigma: 0.3
  flat_expanded_c_vs_a:
    targets: [1.3]
    sigma: 0.3
""",
        encoding="utf-8",
    )

    pivots = _pivots_from_prices(fractal_prices((100.0, 120.0, 118.0, 140.0, 138.0, 218.0), "53535"))
    node = next(
        n for n in analyze_pivots(pivots, max_depth=1).counts
        if n.structure is StructureKind.IMPULSE
    )
    pivots_by_bar = {p.index: p for p in pivots}

    default_score = score_fibonacci(node, pivots_by_bar)
    custom_score = score_fibonacci(node, pivots_by_bar, config=load_fibonacci_config(custom_yaml))

    assert custom_score > default_score
