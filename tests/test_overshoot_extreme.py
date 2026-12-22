"""P22.1: ``in_progress.overshoot_extreme`` — the tail's extreme in the count's direction.

R-DEC-5 geçici bitiş: when price after the count's end passed its end pivot in the count's
direction (``end_provisional``), the last wave is open. ``overshoot_extreme`` reports how far it
went: the extreme of the same kind as the count's last pivot over the bars after it — the
highest high after a High, the lowest low after a Low; equal extremes -> the earliest bar. Set
only when ``end_provisional`` is true, otherwise null. Information only: not a pivot, never
labeled, no effect on the ranking. ``tentative_extreme`` keeps its P20.3 meaning (P20 gate).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app, service
from elliottlens.api.models import API_SCHEMA_VERSION, AnalyzeRequest, AnalyzeResponse, CandleIn
from elliottlens.api.service import overshoot_extreme, run_analysis
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.data.schema import Candle, OHLCVSeries

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _bar(i: int, high: float, low: float) -> Candle:
    mid = (high + low) / 2
    return Candle(T0 + timedelta(minutes=5 * i), mid, high, low, mid, 1.0)


BARS = (
    _bar(0, 10.0, 9.0),  # L start pivot (9.0) in the tests below
    _bar(1, 12.0, 11.0),  # H start pivot (12.0) in the tests below
    _bar(2, 13.0, 8.5),  # higher high and lower low than either start
    _bar(3, 11.0, 9.5),
    _bar(4, 13.0, 8.5),  # equal high 13.0 and equal low 8.5 (later bar)
    _bar(5, 11.0, 10.5),
)


def test_after_a_high_the_highest_high_earliest_bar() -> None:
    extreme = overshoot_extreme(BARS, start_bar=1, start_kind="H")
    assert extreme is not None
    assert (extreme.bar, extreme.price, extreme.kind) == (2, 13.0, "H")
    assert extreme.timestamp == BARS[2].timestamp
    assert extreme.rule_id == "R-DEC-5"


def test_after_a_low_the_lowest_low_earliest_bar() -> None:
    extreme = overshoot_extreme(BARS, start_bar=0, start_kind="L")
    assert extreme is not None
    assert (extreme.bar, extreme.price, extreme.kind) == (2, 8.5, "L")


def test_no_bar_after_the_start_has_no_extreme() -> None:
    assert overshoot_extreme(BARS, start_bar=5, start_kind="H") is None


def _candles(tail: list[tuple[int, float]]) -> list[CandleIn]:
    """Synthetic up impulse 100 -> 165 (end H at the top) followed by ``tail`` waypoints."""
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    last = body[-1][0]
    waypoints = [(0, 104.0), *body, *((last + dt, price) for dt, price in tail)]
    return _in(generate_synthetic_ohlcv(waypoints).series)


def _in(series: OHLCVSeries | list[Candle]) -> list[CandleIn]:
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in series
    ]


# Pullback that stays below the 165 end: no count is end_provisional.
NOT_PROVISIONAL = [(6, 150.0), (9, 158.0)]
# Pullback, then a break above the 165 end to 170 and a fall: the counts ending at 165 are
# end_provisional, the overshoot is the 170 high.
PROVISIONAL = [(6, 158.0), (12, 170.0), (18, 160.0)]


def _tree_bars(tree: dict[str, Any]) -> set[int]:
    bars = set(tree.get("pivot_indices", []))
    for child in tree.get("children", []):
        bars |= _tree_bars(child)
    return bars


def _analyze(candles: list[CandleIn]) -> AnalyzeResponse:
    return run_analysis(AnalyzeRequest(candles=candles, timeframe="5m", pivot_scale=4))


def test_not_provisional_counts_have_no_overshoot() -> None:
    result = _analyze(_candles(NOT_PROVISIONAL))
    tails = [rc for rc in result.ranked_counts if rc.in_progress is not None]
    assert tails
    for rc in tails:
        assert rc.end_provisional is False
        assert rc.in_progress is not None and rc.in_progress.overshoot_extreme is None
        # tentative_extreme keeps its P20.3 meaning, independent of the new field.
        assert rc.in_progress.tentative_extreme is not None


def test_provisional_counts_carry_the_overshoot_in_the_count_direction() -> None:
    candles = _candles(PROVISIONAL)
    result = _analyze(candles)
    provisional = [rc for rc in result.ranked_counts if rc.end_provisional]
    assert provisional
    for rc in result.ranked_counts:
        tail = rc.in_progress
        if not rc.end_provisional:
            assert tail is None or tail.overshoot_extreme is None
            continue
        assert tail is not None and tail.overshoot_extreme is not None
        extreme = tail.overshoot_extreme
        start_kind = "H" if tail.start_price >= candles[tail.start_bar].high else "L"
        after = range(tail.start_bar + 1, tail.end_bar + 1)
        if start_kind == "H":
            want = min(after, key=lambda i: (-candles[i].high, i))
            assert (extreme.kind, extreme.price) == ("H", candles[want].high)
            assert extreme.price > tail.start_price
        else:
            want = min(after, key=lambda i: (candles[i].low, i))
            assert (extreme.kind, extreme.price) == ("L", candles[want].low)
            assert extreme.price < tail.start_price
        assert extreme.bar == want
        assert extreme.timestamp == candles[want].timestamp
        assert extreme.rule_id == "R-DEC-5"
        # Not a count pivot: never in the labeled tree.
        assert extreme.bar not in _tree_bars(rc.tree)


def test_overshoot_does_not_change_the_ranking_or_labels(monkeypatch: pytest.MonkeyPatch) -> None:
    candles = _candles(PROVISIONAL)
    with_field = _analyze(candles).model_dump(mode="json")
    monkeypatch.setattr(service, "overshoot_extreme", lambda *a, **k: None)
    without_field = _analyze(candles).model_dump(mode="json")
    assert any(
        rc["in_progress"] and rc["in_progress"]["overshoot_extreme"]
        for rc in with_field["ranked_counts"]
    )
    for rc in with_field["ranked_counts"]:
        if rc["in_progress"]:
            rc["in_progress"]["overshoot_extreme"] = None
    assert with_field == without_field


def test_api_schema_version_and_openapi_list_the_overshoot_field() -> None:
    """P22.3: adding the field was a minor version step (1.3 -> 1.4); 1.5 (P24.6), 1.6
    (P25.3), 1.7 (P27.2), 1.8 (P31.1), 1.9 (P32.3), 1.10 (P33.4), 1.11 and 1.12 (P35),
    1.13 (P36) keep it."""
    assert API_SCHEMA_VERSION == "1.17"  # 1.17 (P48) keeps it
    spec = TestClient(create_app()).get("/openapi.json").json()
    assert spec["info"]["version"] == "1.17"
    props = spec["components"]["schemas"]["InProgressWaveOut"]["properties"]
    assert "overshoot_extreme" in props
    assert set(spec["components"]["schemas"]["OvershootExtremeOut"]["properties"]) == {
        "bar", "timestamp", "price", "kind", "rule_id",
    }


def test_real_xrp_n10_rank1_overshoot(real_xrp_series: OHLCVSeries) -> None:
    """XRP 5m, 1000 candles, N=10: the count ends at the L 0.761 (bar 960); price fell below it.

    P47: the double combo that was #1 breaks R-UC-5 in an inner five-wave leg; the best count
    with the same end is now #3."""
    candles = _in(real_xrp_series)
    assert len(candles) == 1000
    result = run_analysis(
        AnalyzeRequest(candles=candles, symbol="XRPUSDT", timeframe="5m", pivot_scale=10)
    )
    top = next(c for c in result.ranked_counts if c.tree["end_pivot_index"] == 960)
    assert (top.rank, top.tree["pivot_indices"]) == (3, [280, 360, 386, 418, 447, 960])
    assert top.end_provisional is True
    tail = top.in_progress
    assert tail is not None and (tail.start_bar, tail.start_price) == (960, 0.761)
    extreme = tail.overshoot_extreme
    assert extreme is not None
    assert (extreme.bar, extreme.price, extreme.kind) == (991, 0.6461, "L")
    assert extreme.timestamp == candles[991].timestamp
    # The P20.3 field is unchanged: the opposite kind's extreme (the next pivot candidate).
    assert tail.tentative_extreme is not None
    assert (tail.tentative_extreme.bar, tail.tentative_extreme.kind) == (967, "H")
