"""P20.2: incremental analysis of a live candle stream.

A new closed candle that confirms no new pivot (the pivot levels of every count and
verification scale and the base scale N are unchanged) does not run the parser again: only the
price-dependent parts (R-DEC-5 invalidation by price, end_provisional, in_progress and their
ranking effect) are recomputed from the cached structure. A changed level runs a full analysis.

Invariant (required): at every step the incremental result equals the full analysis of the same
prefix (``run_analysis``) — the whole response, including the top 10, scores and tie_group.
"""

from __future__ import annotations

import pytest
from fractal_fixtures import fractal_prices

from elliottlens.api.incremental import IncrementalAnalyzer
from elliottlens.api.models import AnalyzeRequest, CandleIn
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


@pytest.mark.parametrize(("pivot_scale", "mode"), [(4, "recent"), (4, "full"), (None, "recent")])
def test_incremental_equals_full_analysis_at_every_step(pivot_scale: int | None, mode: str) -> None:
    candles = _synthetic()
    analyzer = _analyzer(pivot_scale, mode)
    start = 20
    statuses = set()
    overshoot_steps = 0
    for end in range(start, len(candles) + 1):
        prefix = candles[:end]
        got = analyzer.analyze(prefix)
        want = _full(prefix, pivot_scale, mode)
        assert got.model_dump(mode="json") == want.model_dump(mode="json"), f"step {end}"
        statuses.add(want.status)
        overshoot_steps += any(
            rc.in_progress is not None and rc.in_progress.overshoot_extreme is not None
            for rc in want.ranked_counts
        )
    steps = len(candles) + 1 - start
    # P22.1: the equality covers in_progress.overshoot_extreme (set on some steps).
    assert overshoot_steps > 0
    assert analyzer.stats.full_analyses + analyzer.stats.incremental_updates == steps
    # Most steps confirm no new pivot and skip the parser.
    assert analyzer.stats.incremental_updates > 0
    assert analyzer.stats.full_analyses >= 1
    assert "counted" in statuses


def test_price_only_steps_update_r_dec_5_fields() -> None:
    """The tail breaks the end (end_provisional) and the invalidation level between pivots."""
    candles = _synthetic()
    analyzer = _analyzer(4, "recent")
    seen: set[tuple[bool, bool]] = set()
    for end in range(20, len(candles) + 1):
        before = analyzer.stats.full_analyses
        result = analyzer.analyze(candles[:end])
        if analyzer.stats.full_analyses == before:  # an incremental step
            for rc in result.ranked_counts:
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
