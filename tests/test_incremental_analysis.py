"""P20.2: incremental analysis of a live candle stream.

A new closed candle that confirms no new pivot (the pivot levels of every count and
verification scale and the base scale N are unchanged) does not run the parser again: only the
price-dependent parts (R-DEC-5 invalidation by price, end_provisional, in_progress and their
ranking effect) are recomputed from the cached structure. A changed level runs a full analysis.

Invariant (required): at every step the incremental result equals the full analysis of the same
prefix (``run_analysis``) — the whole response, including the top 10, scores and tie_group.

P22.4 (verify time): the incremental replay of each configuration runs once per worker
(``_replay``, shared by the tests below). The default verify compares it with the full analysis
on the risky steps (``_risky_steps``); the every-step comparison is unchanged and marked
``slow`` (``scripts/verify.py --full``, required at every phase gate).

P24.4 (contract guarantee): at every step of every replay, each ``ranked_counts[].tree``
``pivot_indices`` bar is in ``pivots`` ∪ ``verification_pivots``.
"""

from __future__ import annotations

import functools
from typing import NamedTuple

import pytest
from api_invariants import missing_tree_pivots, tree_bars
from fractal_fixtures import fractal_prices

from elliottlens.api.incremental import IncrementalAnalyzer
from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.data import generate_synthetic_ohlcv

TOP_K = 10


def _candles_in(series) -> list[CandleIn]:  # type: ignore[no-untyped-def]
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in series
    ]


def _synthetic() -> list[CandleIn]:
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    # Tail: a pullback, then a break above the end (end_provisional) and a slow fall below
    # 110 (an invalidation level), so the R-DEC-5 price checks change between pivot
    # confirmations.
    last = body[-1][0]
    waypoints = [(0, 104.0), *body, (last + 6, 158.0), (last + 12, 170.0), (last + 32, 104.0)]
    return _candles_in(generate_synthetic_ohlcv(waypoints).series)


def _full(candles: list[CandleIn], pivot_scale: int | None, mode: str):  # type: ignore[no-untyped-def]
    return run_analysis(
        AnalyzeRequest(
            candles=candles, symbol="X", timeframe="5m", pivot_scale=pivot_scale,
            analysis_mode=mode, top_k=TOP_K,  # type: ignore[arg-type]
        )
    )


def _analyzer(pivot_scale: int | None, mode: str) -> IncrementalAnalyzer:
    return IncrementalAnalyzer(
        symbol="X", interval="5m", pivot_scale=pivot_scale, analysis_mode=mode,  # type: ignore[arg-type]
        top_k=TOP_K,
    )


START = 20
CONFIGS = [(4, "recent"), (4, "full"), (None, "recent")]


class Step(NamedTuple):
    """One step of an incremental replay: prefix length, response, parser ran or not."""

    end: int
    result: AnalyzeResponse
    full_analysis: bool


@functools.cache
def _replay(pivot_scale: int | None, mode: str) -> tuple[Step, ...]:
    """Incremental analysis of every prefix ``START..len`` (one analyzer, run once per worker)."""
    candles = _synthetic()
    analyzer = _analyzer(pivot_scale, mode)
    steps = []
    for end in range(START, len(candles) + 1):
        before = analyzer.stats.full_analyses
        result = analyzer.analyze(candles[:end])
        steps.append(Step(end, result, analyzer.stats.full_analyses != before))
    assert analyzer.stats.full_analyses + analyzer.stats.incremental_updates == len(steps)
    return tuple(steps)


def _price_state(result: AnalyzeResponse) -> tuple[object, ...]:
    """What a price-only step can change: order, R-DEC-5 flags, overshoot presence, ties."""
    return (
        result.status,
        tuple(
            (
                tuple(rc.tree["pivot_indices"]),
                rc.end_provisional,
                rc.invalidated_by_price,
                rc.in_progress is not None and rc.in_progress.overshoot_extreme is not None,
                rc.tie_group,
            )
            for rc in result.ranked_counts
        ),
    )


def _risky_steps(steps: tuple[Step, ...]) -> list[Step]:
    """Incremental steps most likely to differ from a full analysis, plus the last step.

    The first and the last reuse of every cached structure, and every step whose order,
    R-DEC-5 flags (end_provisional, invalidated_by_price), overshoot presence or tie groups
    differ from the step before. Full-analysis steps run the parser like ``run_analysis``.
    """
    picked: list[Step] = []
    for i, step in enumerate(steps):
        prev = steps[i - 1] if i else None
        nxt = steps[i + 1] if i + 1 < len(steps) else None
        risky = not step.full_analysis and (
            prev is None
            or prev.full_analysis
            or nxt is None
            or nxt.full_analysis
            or _price_state(prev.result) != _price_state(step.result)
        )
        if risky or nxt is None:
            picked.append(step)
    return picked


def _has_overshoot(result: AnalyzeResponse) -> bool:
    return any(
        rc.in_progress is not None and rc.in_progress.overshoot_extreme is not None
        for rc in result.ranked_counts
    )


@functools.cache
def _full_json(end: int, pivot_scale: int | None, mode: str) -> object:
    """``run_analysis`` of the prefix ``[:end]`` as JSON (computed once per worker and step)."""
    return _full(_synthetic()[:end], pivot_scale, mode).model_dump(mode="json")


def _assert_equal_to_full(steps: list[Step], pivot_scale: int | None, mode: str) -> None:
    for step in steps:
        want = _full_json(step.end, pivot_scale, mode)
        assert step.result.model_dump(mode="json") == want, f"step {step.end}"


@pytest.mark.parametrize(("pivot_scale", "mode"), CONFIGS)
def test_incremental_equals_full_analysis_at_risky_steps(
    pivot_scale: int | None, mode: str
) -> None:
    steps = _replay(pivot_scale, mode)
    picked = _risky_steps(steps)
    _assert_equal_to_full(picked, pivot_scale, mode)
    # Most steps confirm no new pivot and skip the parser; the sample is mostly such steps.
    assert any(step.full_analysis for step in steps)
    assert sum(not step.full_analysis for step in picked) >= len(picked) - 1
    assert len(picked) < len(steps)
    assert "counted" in {step.result.status for step in picked}
    # P22.1: the equality covers in_progress.overshoot_extreme (set on some compared steps).
    assert any(_has_overshoot(step.result) for step in picked)


@pytest.mark.slow
@pytest.mark.parametrize(("pivot_scale", "mode"), CONFIGS)
def test_incremental_equals_full_analysis_at_every_step(pivot_scale: int | None, mode: str) -> None:
    steps = _replay(pivot_scale, mode)
    _assert_equal_to_full(list(steps), pivot_scale, mode)
    # P22.1: the equality covers in_progress.overshoot_extreme (set on some steps).
    assert any(_has_overshoot(step.result) for step in steps)
    # Most steps confirm no new pivot and skip the parser.
    assert any(not step.full_analysis for step in steps)
    assert any(step.full_analysis for step in steps)
    assert "counted" in {step.result.status for step in steps}


@pytest.mark.parametrize(("pivot_scale", "mode"), CONFIGS)
def test_every_tree_pivot_is_in_the_response_at_every_step(
    pivot_scale: int | None, mode: str
) -> None:
    """P24.4: each tree ``pivot_indices`` bar is in ``pivots`` ∪ ``verification_pivots``."""
    steps = _replay(pivot_scale, mode)
    for step in steps:
        assert missing_tree_pivots(step.result) == set(), f"step {step.end}"
    # Not vacuous: counted steps (13–65 of 148 per configuration) reference tree bars.
    assert sum(bool(tree_bars(step.result)) for step in steps) >= 10


def test_some_tree_pivots_come_from_verification_pivots_only() -> None:
    """P24.4: the guarantee also covers fine-scale bars (only in ``verification_pivots``)."""
    fine_only = [
        step.end
        for pivot_scale, mode in CONFIGS
        for step in _replay(pivot_scale, mode)
        if tree_bars(step.result) - {p.index for p in step.result.pivots}
    ]
    assert fine_only


def test_price_only_steps_update_r_dec_5_fields() -> None:
    """The tail breaks the end (end_provisional) and the invalidation level between pivots."""
    seen: set[tuple[bool, bool]] = set()
    for step in _replay(4, "recent"):
        if not step.full_analysis:  # an incremental step
            for rc in step.result.ranked_counts:
                seen.add((rc.end_provisional, rc.invalidated_by_price))
    assert any(provisional for provisional, _ in seen)
    assert any(invalidated for _, invalidated in seen)


def test_full_analysis_when_a_pivot_is_confirmed() -> None:
    candles = _synthetic()
    analyzer = _analyzer(4, "recent")
    analyzer.analyze(candles[:30])
    assert analyzer.stats.full_analyses == 1
    # Repeating the same prefix is an incremental step (no new pivot).
    analyzer.analyze(candles[:30])
    assert (analyzer.stats.full_analyses, analyzer.stats.incremental_updates) == (1, 1)
    # Bar 8 + scale 4: once bars up to 12 exist the wave-1 start pivot is confirmed at scale 4.
    for end in range(31, len(candles) + 1):
        analyzer.analyze(candles[:end])
    assert analyzer.stats.full_analyses > 1


def test_options_change_forces_a_full_analysis() -> None:
    candles = _synthetic()
    analyzer = _analyzer(4, "recent")
    analyzer.analyze(candles[:40])
    other = _analyzer(5, "recent")
    assert other.analyze(candles[:40]) == _full(candles[:40], 5, "recent")


# The real-XRP sampled check is in ``tests/test_incremental_real_xrp.py`` (own xdist worker).


def test_fine_pivots_after_the_last_count_pivot_are_not_structural() -> None:
    """``AnalysisLevels.structural`` drops only fine pivots after the last count pivot."""
    from elliottlens.api.service import analysis_levels, prepare_series

    candles = _synthetic()
    dropped_somewhere = False
    for end in range(40, len(candles) + 1):
        series = prepare_series(AnalyzeRequest(candles=candles[:end], timeframe="5m"))
        levels = analysis_levels(series, 4)
        structural = levels.structural()
        last = levels.last_count_pivot_bar
        assert last >= 0
        assert structural.count_scales == levels.count_scales
        assert structural.hierarchy is levels.hierarchy
        for scale in levels.fine_scales:
            kept = structural.fine_levels[scale]
            assert kept == tuple(p for p in levels.fine_levels[scale] if p.index <= last)
            dropped_somewhere |= len(kept) < len(levels.fine_levels[scale])
    assert dropped_somewhere  # some prefix has fine pivots after the last count pivot
