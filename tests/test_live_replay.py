"""P20.5: candle-by-candle replay through a live session and its stability metrics.

``scripts/live_replay.py`` creates a session with the first ``start`` candles, then appends
the rest one at a time and reads the analysis after each. Per step: time, whether a new pivot
was confirmed (structure changed), whether the parser ran, the #1 count; optionally the
full analysis of the same prefix is compared (every step). The report
``docs/quality/P20_live_report.md`` is written by the script from ``data/xrpusdt_5m.csv``.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fractal_fixtures import fractal_prices
from script_loader import load_script

from elliottlens.api.models import CandleIn
from elliottlens.data import generate_synthetic_ohlcv


@pytest.fixture(scope="module")
def replay():  # type: ignore[no-untyped-def]
    return load_script("live_replay")


def _candles() -> list[CandleIn]:
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    last = body[-1][0]
    waypoints = [(0, 104.0), *body, (last + 6, 158.0), (last + 12, 170.0), (last + 32, 104.0)]
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in generate_synthetic_ohlcv(waypoints).series
    ]


def _ticks(step: float) -> Iterator[float]:
    t = 0.0
    while True:
        yield t
        t += step


def test_percentile_is_nearest_rank(replay) -> None:  # type: ignore[no-untyped-def]
    values = [5.0, 1.0, 3.0, 2.0, 4.0]
    assert replay.percentile(values, 50) == 3.0
    assert replay.percentile(values, 95) == 5.0
    assert replay.percentile([7.0], 95) == 7.0
    assert replay.percentile([], 50) is None


def test_top1_changes_list_each_switch(replay) -> None:  # type: ignore[no-untyped-def]
    ids = ["a", "a", None, "b", "b", "a"]
    assert replay.top1_changes(ids, first_end=10) == [(12, "a", None), (13, None, "b"), (15, "b", "a")]


def test_replay_equals_full_analysis_and_counts_steps(replay) -> None:  # type: ignore[no-untyped-def]
    candles = _candles()
    ticks = _ticks(0.01)
    result = replay.replay(
        candles, start=40, symbol="X", interval="5m", pivot_scale=4, check_full=True,
        clock=lambda: next(ticks),
    )
    steps = result.steps
    assert [s.end for s in steps] == list(range(40, len(candles) + 1))
    assert all(s.equal_to_full for s in steps)
    assert steps[0].new_pivot and steps[0].parsed  # the first analysis always parses
    summary = replay.summarize(result)
    assert summary.steps == len(steps)
    assert summary.full_analyses == sum(s.parsed for s in steps)
    assert summary.new_pivot_steps == sum(s.new_pivot for s in steps)
    assert summary.full_analyses <= summary.new_pivot_steps < summary.steps
    assert summary.equal_steps == summary.steps
    assert summary.top1_change_count == len(summary.top1_changes)
    # Fake clock: every timed step lasts one tick (10 ms).
    assert summary.no_pivot_ms.p50 == pytest.approx(10.0)
    assert summary.no_pivot_ms.p95 == pytest.approx(10.0)


def test_committed_report_checked_every_step_and_all_were_equal() -> None:
    """``docs/quality/P20_live_report.md`` (written with ``--check-full``; timings make it not
    byte-reproducible): the XRP replay compared every step and every step was equal."""
    import re
    from pathlib import Path

    text = (Path(__file__).resolve().parent.parent / "docs" / "quality" / "P20_live_report.md").read_text(
        encoding="utf-8"
    )
    assert "`data/xrpusdt_5m.csv`" in text
    assert "--check-full" in text
    steps = int(re.search(r"\| Adım \(analiz\) \| (\d+) \|", text).group(1))  # type: ignore[union-attr]
    assert steps == 701  # 300 -> 1000 candles
    assert f"{steps}/{steps} adım birebir aynı" in text
    assert "| Hedef: yeni pivotsuz adım < 200 ms (p95) | karşılandı |" in text


def test_report_lists_the_measurements(replay) -> None:  # type: ignore[no-untyped-def]
    candles = _candles()
    ticks = _ticks(0.01)
    result = replay.replay(
        candles, start=100, symbol="X", interval="5m", pivot_scale=4, check_full=True,
        clock=lambda: next(ticks),
    )
    text = replay.render_report(result, source="synthetic", command="x")
    for heading in (
        "# P20 — Canlı analiz tekrar oynatma raporu",
        "## Özet",
        "## Adım süresi",
        "## #1 sayım kararlılığı",
        "## Artımlı = tam eşitliği",
    ):
        assert heading in text, heading
    assert "yeni pivotsuz" in text and "yeni pivotlu" in text
    assert "p50" in text and "p95" in text
    assert f"{len(result.steps)}/{len(result.steps)}" in text
