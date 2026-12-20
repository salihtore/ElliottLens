"""P20.3: ``in_progress.tentative_extreme`` — the unconfirmed extreme since the tail's start.

R-DEC-5: the tail after the count end is never labeled; its unconfirmed extreme is information
only (not a pivot, not in any count, no effect on the ranking). Definition (agent, to be
confirmed at the P20 gate): the extreme of the kind opposite to the start pivot over the bars
after it — the lowest low after a High start, the highest high after a Low start (the
candidate for the next pivot); equal extremes -> the earliest bar.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app
from elliottlens.api.models import API_SCHEMA_VERSION, AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis, tentative_extreme
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.data.schema import Candle

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _bar(i: int, high: float, low: float) -> Candle:
    mid = (high + low) / 2
    return Candle(T0 + timedelta(minutes=5 * i), mid, high, low, mid, 1.0)


BARS = (
    _bar(0, 10.0, 9.0),
    _bar(1, 12.0, 11.0),  # start pivot (H 12) in the tests below
    _bar(2, 11.5, 10.0),
    _bar(3, 11.0, 9.5),
    _bar(4, 13.0, 9.5),  # equal low 9.5 (later bar), and a higher high than the start
    _bar(5, 11.0, 10.5),
)


def test_after_a_high_the_lowest_low_earliest_bar() -> None:
    extreme = tentative_extreme(BARS, start_bar=1, start_kind="H")
    assert extreme is not None
    assert (extreme.bar, extreme.price, extreme.kind) == (3, 9.5, "L")
    assert extreme.timestamp == BARS[3].timestamp


def test_after_a_low_the_highest_high() -> None:
    extreme = tentative_extreme(BARS, start_bar=0, start_kind="L")
    assert extreme is not None
    assert (extreme.bar, extreme.price, extreme.kind) == (4, 13.0, "H")


def test_no_bar_after_the_start_has_no_extreme() -> None:
    assert tentative_extreme(BARS, start_bar=5, start_kind="H") is None


def _candles() -> list[CandleIn]:
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    last = body[-1][0]
    waypoints = [(0, 104.0), *body, (last + 6, 150.0), (last + 9, 158.0)]
    series = generate_synthetic_ohlcv(waypoints).series
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in series
    ]


def test_api_in_progress_carries_the_tentative_extreme() -> None:
    candles = _candles()
    result = run_analysis(AnalyzeRequest(candles=candles, timeframe="5m", pivot_scale=4))
    tails = [rc for rc in result.ranked_counts if rc.in_progress is not None]
    assert tails
    for rc in tails:
        tail = rc.in_progress
        assert tail is not None and tail.tentative_extreme is not None
        extreme = tail.tentative_extreme
        start_kind = "H" if tail.start_price >= candles[tail.start_bar].high else "L"
        after = candles[tail.start_bar + 1 : tail.end_bar + 1]
        if start_kind == "H":
            assert extreme.kind == "L"
            assert extreme.price == min(c.low for c in after)
        else:
            assert extreme.kind == "H"
            assert extreme.price == max(c.high for c in after)
        assert tail.start_bar < extreme.bar <= tail.end_bar
        # Not a count pivot: never in the labeled tree.
        assert extreme.bar not in _tree_bars(rc.tree)
        assert extreme.rule_id == "R-DEC-5"


def _tree_bars(tree: dict) -> set[int]:
    bars = set(tree.get("pivot_indices", []))
    for child in tree.get("children", []):
        bars |= _tree_bars(child)
    return bars


def test_api_schema_version_and_openapi_list_the_field() -> None:
    # The field came with 1.3 (P20.3); 1.4 (P22.3, overshoot_extreme + include_candles) and
    # 1.5 (P24.6, candle range, structure_changed, close endpoint) and 1.6 (P25.3, lower
    # candles, /health version, /labels/check) and 1.7 (P27.2, one-tick lower_warnings) and
    # 1.8 (P31.1, possible_role), 1.9 (P32.3, leg sources of /labels/check), 1.10 (P33.4,
    # its counts[]), 1.11 and 1.12 (P35), 1.13 (P36) keep it unchanged (P20 gate decision).
    assert API_SCHEMA_VERSION == "1.14"  # 1.14 (P37.1) keeps it
    spec = TestClient(create_app()).get("/openapi.json").json()
    assert spec["info"]["version"] == "1.14"
    props = spec["components"]["schemas"]["InProgressWaveOut"]["properties"]
    assert "tentative_extreme" in props
