"""P43: one search for all equal-wick variants gives exactly what one parse per variant gives.

Compared with ``variant_reference`` on every field: counts (trees, order), partial counts, every
statistic, ``variants_truncated``, near misses and the P37 list of unverified counts.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from variant_reference import analyze_each_variant

from elliottlens.api import service
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.parser import decision, recursive
from elliottlens.parser.candidates import limit_tie_variants
from elliottlens.parser.lower_tf import LowerTimeframeInput
from elliottlens.parser.recursive import without_outside_bars
from elliottlens.parser.variant_search import add_planes, low_bit, planes_total
from elliottlens.pivots.types import Pivot

T0 = datetime(2026, 12, 1, tzinfo=UTC)
STEP = 5
MAX_DEPTH = 2
# Seeds whose series have valid counts on scales with equal-wick variants.
COUNTED = (12, 15, 65, 77, 119, 146, 162, 174)
PARTIAL = 87  # the series that has partial counts
UC5_REJECTED = (45, 103, 141)  # had counts until R-UC-5 (P47); replaced in COUNTED, still compared
SEEDS = (*range(4), PARTIAL, *UC5_REJECTED, *COUNTED)


def walk(seed: int, bars: int) -> tuple[OHLCVSeries, OHLCVSeries]:
    """A coarse random walk (many equal wicks): 5m candles and their 1m candles."""
    rng = random.Random(seed)
    price, lower = 100, []
    for i in range(bars * STEP):
        close = price + rng.choice((-2, -1, -1, 0, 1, 1, 2))
        lower.append(Candle(
            timestamp=T0 + timedelta(minutes=i), open=price,
            high=max(price, close) + rng.choice((0, 0, 1)),
            low=min(price, close) - rng.choice((0, 0, 1)), close=close, volume=1.0,
        ))
        price = close
    upper = []
    for i in range(bars):
        part = lower[i * STEP : (i + 1) * STEP]
        upper.append(Candle(
            timestamp=part[0].timestamp, open=part[0].open, high=max(c.high for c in part),
            low=min(c.low for c in part), close=part[-1].close, volume=1.0,
        ))
    return (OHLCVSeries(candles=tuple(upper), symbol="X", timeframe="5m"),
            OHLCVSeries(candles=tuple(lower), symbol="X", timeframe="1m"))


def variants_of(levels: Any) -> list[tuple[Any, ...]]:
    return [limit_tie_variants(without_outside_bars(levels.hierarchy.at_scale(s)), 1024)[0]
            for s in levels.count_scales]


def levels_of(seed: int, base: int, with_lower: bool) -> Any:
    upper, lower = walk(seed, 60 if base == 2 else 90)
    given = LowerTimeframeInput(lower, "1m") if with_lower else None
    levels = service.analysis_levels(upper, base, lower=given)
    if max(map(len, variants_of(levels))) > 200:  # keeps the plain reference fast
        short = OHLCVSeries(candles=upper.candles[:45], symbol="X", timeframe="5m")
        levels = service.analysis_levels(short, base, lower=given)
    return levels


def everything(levels: Any, monkeypatch: pytest.MonkeyPatch, **options: Any) -> list[tuple[Any, ...]]:
    """The analysis with the reference and with the product's search."""
    found = []
    for analyze in (analyze_each_variant, decision.analyze_pivots):
        scales: list[Any] = []

        def spy(*args: Any, _analyze: Any = analyze, _scales: Any = scales, **kwargs: Any) -> Any:
            _scales.append(_analyze(*args, **kwargs))
            return _scales[-1]

        monkeypatch.setattr(service, "analyze_pivots", spy)
        structure = service.structural_analysis(
            levels, max_depth=MAX_DEPTH, include_unverified=True, **options
        )
        # ``ParseOutcome`` leaves its statistics out of ``==``: listed explicitly.
        found.append((
            [(o, o.attempted_groupings, o.rejected_by_rule, o.partial_counts, o.variants_truncated)
             for o in scales],
            structure.near_misses, structure.unverified,
        ))
    return found


@pytest.mark.parametrize("mode", ["recent", "full"])
@pytest.mark.parametrize("with_lower", [False, True])
@pytest.mark.parametrize("base", [2, 4])
@pytest.mark.parametrize("seed", SEEDS)
def test_same_as_one_parse_per_variant(
    seed: int, base: int, with_lower: bool, mode: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    plain, joint = everything(levels_of(seed, base, with_lower), monkeypatch, mode=mode)
    assert joint == plain


def test_the_series_have_equal_wick_variants_and_counts() -> None:
    """The comparison above is not empty: ties, valid counts and partial counts all occur."""
    many = counted = partial = 0
    for seed in SEEDS:
        levels = service.analysis_levels(walk(seed, 90)[0], 4)
        out = service.parse_levels(levels, mode="recent", max_depth=MAX_DEPTH)
        many += max(map(len, variants_of(levels))) > 1
        counted += out.status == "counted"
        partial += bool(out.partial_counts)
    assert many >= 6 and counted >= 6 and partial >= 1


@pytest.mark.parametrize("flag", ["KIND_MISMATCH_PRUNING", "FINER_SCALE_DESCENT"])
@pytest.mark.parametrize("seed", [1, 12, 45, 103])
def test_the_report_switches_mean_the_same(
    flag: str, seed: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The switches reports use to rebuild an older search are followed, not ignored."""
    monkeypatch.setattr(recursive, flag, False)
    plain, joint = everything(levels_of(seed, 2, True), monkeypatch, mode="recent")
    assert joint == plain


def test_a_truncated_start_and_the_range_exception_are_kept(monkeypatch: pytest.MonkeyPatch) -> None:
    from dataclasses import replace

    levels = replace(levels_of(12, 4, False), range_analysis=True)
    plain, joint = everything(levels, monkeypatch, mode="recent", truncated_start=True)
    assert joint == plain


@pytest.mark.parametrize("mode", ["recent", "full"])
@pytest.mark.parametrize("seed", range(6))
def test_variants_may_differ_in_price_too(seed: int, mode: Any) -> None:
    """Dropping an outside bar (R-PIV-6) leaves two neighbours of one kind at any two prices."""
    rng = random.Random(seed)
    pivots: list[Pivot] = []
    differing = 0
    for i in range(12):
        high = i % 2 == 1
        for _ in range(rng.choice((1, 1, 2))):
            price = float(rng.randint(108, 120) if high else rng.randint(98, 110))
            differing += bool(
                pivots and pivots[-1].kind == ("H" if high else "L") and pivots[-1].price != price
            )
            bar = 3 * len(pivots)
            pivots.append(Pivot(bar, T0 + timedelta(minutes=bar), price, "H" if high else "L", 4))
    assert differing
    plain = analyze_each_variant(pivots, mode=mode)
    joint = decision.analyze_pivots(pivots, mode=mode)
    assert joint == plain
    assert joint.attempted_groupings == plain.attempted_groupings
    assert joint.rejected_by_rule == plain.rejected_by_rule
    # "full" has one range only, which may hold no grouping; "recent" always tries some.
    assert mode == "full" or joint.attempted_groupings > 0


@pytest.mark.parametrize("mode", ["recent", "full"])
@pytest.mark.parametrize("size", range(6))
def test_very_short_pivot_sequences(size: int, mode: Any) -> None:
    pivots = without_outside_bars(levels_of(1, 2, False).hierarchy.at_scale(2))[:size]
    assert decision.analyze_pivots(pivots, mode=mode) == analyze_each_variant(pivots, mode=mode)


# --- P37: the unverified search reads the legs of the variant parsed last ----------------------


def _parsed(analyze: Any, pivots: Any, sub_scales: Any) -> tuple[Any, tuple[Any, ...]]:
    kept: list[tuple[Any, tuple[Any, ...]]] = []
    analyze(pivots, mode="recent", max_depth=MAX_DEPTH, sub_scales=sub_scales,
            on_parsed=lambda parser, variant: kept.append((parser, variant)))
    assert len(kept) == 1
    return kept[0]


@pytest.mark.parametrize("seed", [1, 12, 45, 103])
def test_the_unverified_search_gets_the_last_variant(seed: int) -> None:
    levels = levels_of(seed, 2, False)
    pivots = levels.hierarchy.at_scale(2)
    fine = tuple(levels.fine_levels.values())
    variants = limit_tie_variants(without_outside_bars(pivots), decision.VARIANT_LIMIT)[0]
    assert len(variants) > 1

    parser, last = _parsed(decision.analyze_pivots, pivots, fine)
    reference, reference_last = _parsed(analyze_each_variant, pivots, fine)
    assert last == variants[-1] == reference_last
    assert last != variants[0]
    assert parser.pivots_by_bar == reference.pivots_by_bar

    found = other = 0
    alone = recursive.RecursiveParser(max_depth=MAX_DEPTH, sub_scales=fine)
    alone.prepare(variants[0])
    for start in range(len(last) - 1):
        for end in range(start + 1, min(start + 6, len(last)), 2):
            for position in (*recursive.IMPULSE_POSITIONS, *recursive.ABC_POSITIONS):
                leg = {"start_pos": start, "end_pos": end, "remaining_depth": MAX_DEPTH - 1,
                       "position": position}
                options = parser.leg_options(last, **leg)
                assert options == reference.leg_options(last, **leg)
                found += bool(options)
                other += options != alone.leg_options(variants[0], **leg)
    assert found  # verified legs were compared
    assert other  # and another variant would have given other ones


# --- the sets of variants ----------------------------------------------------------------------


def test_planes_add_per_variant() -> None:
    a, b = [0b101, 0b011], [0b110, 0b001]  # variants 0..2: a = 3, 2, 1; b = 2, 1, 1
    both = add_planes(a, b)
    assert [planes_total(both, 1 << v) for v in range(3)] == [5, 3, 2]
    assert planes_total(both, 0b111) == 10


def test_low_bit() -> None:
    assert [low_bit(m) for m in (1, 0b100, 0b110)] == [0, 2, 1]
