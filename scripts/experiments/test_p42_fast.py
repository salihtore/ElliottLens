"""Tests of the P42 faster search: equal to the engine on every field. Not for main."""

from __future__ import annotations

import random
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p42_fast as fast

from elliottlens.api import service
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.parser import decision, lower_tf
from elliottlens.parser.candidates import limit_tie_variants
from elliottlens.parser.lower_tf import LowerTimeframeInput
from elliottlens.parser.recursive import without_outside_bars

T0 = datetime(2026, 12, 1, tzinfo=UTC)
STEP = 5
# Seeds whose series have valid counts on scales with equal-wick variants.
COUNTED = (12, 15, 45, 65, 77, 87, 103, 109, 119, 141)


def walk(seed: int, bars: int) -> tuple[OHLCVSeries, OHLCVSeries]:
    """A coarse random walk (many equal wicks): 5m candles and their 1m candles."""
    rng = random.Random(seed)
    price, lower = 100, []
    for i in range(bars * STEP):
        close = price + rng.choice((-2, -1, -1, 0, 1, 1, 2))
        lower.append(Candle(timestamp=T0 + timedelta(minutes=i), open=price,
                            high=max(price, close) + rng.choice((0, 0, 1)),
                            low=min(price, close) - rng.choice((0, 0, 1)), close=close, volume=1.0))
        price = close
    upper = []
    for i in range(bars):
        part = lower[i * STEP: (i + 1) * STEP]
        upper.append(Candle(timestamp=part[0].timestamp, open=part[0].open, high=max(c.high for c in part),
                            low=min(c.low for c in part), close=part[-1].close, volume=1.0))
    return (OHLCVSeries(candles=tuple(upper), symbol="X", timeframe="5m"),
            OHLCVSeries(candles=tuple(lower), symbol="X", timeframe="1m"))


def everything(structure: Any) -> tuple[Any, ...]:
    out = structure.outcome
    return (out, out.attempted_groupings, out.rejected_by_rule, out.partial_counts, out.variants_truncated,
            structure.near_misses, structure.unverified)


def variant_counts(levels: Any) -> list[int]:
    return [len(limit_tie_variants(without_outside_bars(levels.hierarchy.at_scale(s)), 1024)[0])
            for s in levels.count_scales]


@pytest.fixture
def engine(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Restores the engine functions ``install`` replaces."""
    monkeypatch.setattr(service, "analyze_pivots", decision.analyze_pivots)
    monkeypatch.setattr(lower_tf.LowerTimeframeVerifier, "_verify", lower_tf.LowerTimeframeVerifier._verify)
    return monkeypatch


@pytest.mark.parametrize("mode", ["recent", "full"])
@pytest.mark.parametrize("with_lower", [False, True])
@pytest.mark.parametrize("base", [2, 4])
@pytest.mark.parametrize("seed", (*range(6), *COUNTED))
def test_same_as_engine(engine: Any, seed: int, base: int, with_lower: bool, mode: Any) -> None:
    upper, lower = walk(seed, 60 if base == 2 else 90)
    given = LowerTimeframeInput(lower, "1m") if with_lower else None
    levels = service.analysis_levels(upper, base, lower=given)
    if max(variant_counts(levels)) > 200:
        levels = service.analysis_levels(
            OHLCVSeries(candles=upper.candles[:45], symbol="X", timeframe="5m"), base, lower=given)
    args: dict[str, Any] = {"mode": mode, "max_depth": 2, "include_unverified": True}
    plain = everything(service.structural_analysis(levels, **args))
    fast.install()
    assert service.analyze_pivots is not decision.analyze_pivots
    assert everything(service.structural_analysis(levels, **args)) == plain


def test_the_series_have_equal_wick_variants_and_counts() -> None:
    """The comparison above is not empty: ties, valid counts and partial counts all occur."""
    many = counted = partial = 0
    for seed in (*range(6), *COUNTED):
        levels = service.analysis_levels(walk(seed, 90)[0], 4)
        out = service.parse_levels(levels, mode="recent", max_depth=2)
        many += max(variant_counts(levels)) > 1
        counted += out.status == "counted"
        partial += bool(out.partial_counts)
    assert many >= 6 and counted >= 6 and partial >= 1


def test_planes_add_per_variant() -> None:
    a, b = [0b101, 0b011], [0b110, 0b001]  # variants 0..2: a = 3, 2, 1; b = 2, 1, 1
    both = fast.add_planes(a, b)
    assert [fast.total(both, 1 << v) for v in range(3)] == [5, 3, 2]
    assert fast.total(both, 0b111) == 10


def test_low_bit() -> None:
    assert [fast.low_bit(m) for m in (1, 0b100, 0b110)] == [0, 2, 1]


def test_variants_of_another_shape_are_left_to_the_engine() -> None:
    levels = service.analysis_levels(walk(1, 45)[0], 2)
    pivots = without_outside_bars(levels.hierarchy.at_scale(2))
    variants = limit_tie_variants(pivots, 1024)[0]
    assert fast.JointSearch.fits(variants)
    assert not fast.JointSearch.fits((variants[0], variants[0][:-1]))
