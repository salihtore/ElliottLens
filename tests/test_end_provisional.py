"""P16.3 / R-DEC-5 geçici bitiş: price after the count end beyond the end pivot, in the count's
direction, leaves the last wave open: ``end_provisional: true``. The count stays valid, it is
not an invalidation, and the ranking is unaffected (R-DEC-6). Wicks, no tolerance; equality
does not exceed (R-MEAS-1).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app
from elliottlens.api.models import API_SCHEMA_VERSION, AnalyzeResponse
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.data.schema import Candle
from elliottlens.parser import WaveNode
from elliottlens.parser.decision import ParseOutcome
from elliottlens.parser.invalidation import end_exceeded_after, invalidated_by_price
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring import rank_counts
from elliottlens.validators import StructureKind

T0 = datetime(2025, 1, 1, tzinfo=UTC)


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=T0 + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=1,
    )


def _zigzag(pivots: tuple[Pivot, ...], structure: StructureKind = StructureKind.ZIGZAG) -> WaveNode:
    bars = tuple(p.index for p in pivots)
    children = tuple(
        WaveNode(
            structure=(StructureKind.IMPULSE, StructureKind.ZIGZAG, StructureKind.IMPULSE)[i],
            degree=1,
            label="ABC"[i],
            start_pivot_index=bars[i],
            end_pivot_index=bars[i + 1],
            pivot_indices=(bars[i], bars[i + 1]),
            rules_used=(RuleId.R_MEAS_1,),
        )
        for i in range(3)
    )
    return WaveNode(
        structure=structure,
        degree=0,
        label="root",
        start_pivot_index=bars[0],
        end_pivot_index=bars[-1],
        pivot_indices=bars,
        rules_used=(RuleId.R_ZZ_2,),
        children=children,
    )


def _candles(*, highs: dict[int, float] | None = None, lows: dict[int, float] | None = None,
             length: int = 12) -> tuple[Candle, ...]:
    highs, lows = highs or {}, lows or {}
    return tuple(
        Candle(
            timestamp=T0 + timedelta(minutes=5 * i),
            open=105.0,
            high=highs.get(i, 106.0),
            low=lows.get(i, 104.0),
            close=105.0,
            volume=1.0,
        )
        for i in range(length)
    )


# Up zigzag on bars 0-2-4-6: end pivot H at 115 (bar 6); invalidation level 100 (R-ZZ-2).
UP = (_pivot(0, 100.0, "L"), _pivot(2, 110.0, "H"), _pivot(4, 104.0, "L"), _pivot(6, 115.0, "H"))
UP_MAP = {p.index: p for p in UP}
# Down zigzag mirrored: end pivot L at 95 (bar 6).
DOWN = (_pivot(0, 120.0, "H"), _pivot(2, 110.0, "L"), _pivot(4, 116.0, "H"), _pivot(6, 95.0, "L"))
DOWN_MAP = {p.index: p for p in DOWN}


@pytest.mark.parametrize(
    ("highs", "expected"),
    [
        ({8: 115.5}, True),  # higher high after the end: last wave open
        ({8: 115.0}, False),  # equality does not exceed (R-MEAS-1)
        ({}, False),
        ({5: 120.0}, False),  # before the end pivot: not "after"
        ({6: 120.0}, False),  # the end bar itself is the pivot, not after it
    ],
)
def test_up_count_end_exceeded_by_a_later_higher_high(
    highs: dict[int, float], expected: bool
) -> None:
    assert end_exceeded_after(_zigzag(UP), UP_MAP, _candles(highs=highs)) is expected


@pytest.mark.parametrize(
    ("lows", "expected"),
    [({9: 94.0}, True), ({9: 95.0}, False), ({}, False)],
)
def test_down_count_end_exceeded_by_a_later_lower_low(
    lows: dict[int, float], expected: bool
) -> None:
    candles = tuple(
        Candle(
            timestamp=c.timestamp, open=100.0, high=101.0, low=lows.get(i, 99.0), close=100.0,
            volume=1.0,
        )
        for i, c in enumerate(_candles())
    )
    assert end_exceeded_after(_zigzag(DOWN), DOWN_MAP, candles) is expected


def test_opposite_direction_move_is_not_provisional() -> None:
    # Up count: a lower low after the end is the opposite direction (not "sayım yönünde").
    assert end_exceeded_after(_zigzag(UP), UP_MAP, _candles(lows={9: 101.0})) is False


def test_provisional_end_is_not_an_invalidation() -> None:
    candles = _candles(highs={8: 130.0})
    node = _zigzag(UP)
    assert end_exceeded_after(node, UP_MAP, candles) is True
    assert invalidated_by_price(node, UP_MAP, candles) is False


def test_rank_counts_flags_end_provisional_without_changing_the_ranking() -> None:
    a = _zigzag(UP)
    b = _zigzag(UP, StructureKind.FLAT)
    outcome = ParseOutcome("counted", (a, b), None, False)
    plain = rank_counts(outcome, UP, top_k=2, candles=_candles())
    exceeded = rank_counts(outcome, UP, top_k=2, candles=_candles(highs={9: 116.0}))
    assert [rc.end_provisional for rc in plain.ranked_counts] == [False, False]
    assert [rc.end_provisional for rc in exceeded.ranked_counts] == [True, True]
    assert [(rc.count, rc.confidence, rc.tie_group) for rc in plain.ranked_counts] == [
        (rc.count, rc.confidence, rc.tie_group) for rc in exceeded.ranked_counts
    ]
    assert not any(rc.invalidated_by_price for rc in exceeded.ranked_counts)


def test_without_candles_end_provisional_is_false() -> None:
    outcome = ParseOutcome("counted", (_zigzag(UP),), None, False)
    assert rank_counts(outcome, UP).ranked_counts[0].end_provisional is False


def test_api_schema_version_is_bumped_and_exposed() -> None:
    # 1.1 (P16.3); 1.2 (P18.2, single diagonal + wxyxz), 1.3 (P20.3, tentative_extreme) and
    # 1.4 (P22.3, overshoot_extreme + include_candles) and 1.5 (P24.6, candle range,
    # structure_changed, close endpoint) and 1.6 (P25.3, lower candles + verified_timeframe,
    # /health version, /labels/check) and 1.7 (P27.2, one-tick lower_warnings) and
    # 1.8 (P31.1, possible_role + the four complex structures) and 1.9 (P32.3, leg sources of
    # /labels/check), 1.10 (P33.4, its counts[]), 1.11 and 1.12 (P35), 1.13 (P36)
    # keep end_provisional.
    assert API_SCHEMA_VERSION == "1.14"  # 1.14 (P37.1) keeps it
    assert AnalyzeResponse.model_fields["api_schema_version"].default == API_SCHEMA_VERSION
    client = TestClient(create_app())
    assert client.get("/openapi.json").json()["info"]["version"] == API_SCHEMA_VERSION


MAJORS = (100.0, 120.0, 110.0, 150.0, 130.0, 165.0)


@pytest.mark.parametrize(
    ("tail", "expected"),
    [
        (((8, 158.0),), False),  # pullback only: the end (165) is not exceeded
        (((8, 158.0), (16, 170.0)), True),  # later high 170 > 165: last wave open
    ],
)
def test_api_returns_end_provisional(tail: tuple[tuple[int, float], ...], expected: bool) -> None:
    body_waypoints = [(8 + 6 * i, p) for i, p in enumerate(fractal_prices(MAJORS, "53535"))]
    end = body_waypoints[-1][0]
    waypoints = [(0, 104.0), *body_waypoints, *((end + dx, price) for dx, price in tail)]
    candles = [
        {
            "timestamp": c.timestamp.isoformat(),
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        }
        for c in generate_synthetic_ohlcv(waypoints).series
    ]
    body = TestClient(create_app()).post(
        "/analyze", json={"pivot_scale": 4, "top_k": 10, "candles": candles}
    ).json()
    assert body["api_schema_version"] == API_SCHEMA_VERSION
    counts = body["ranked_counts"]
    assert counts
    assert {rc["end_provisional"] for rc in counts} == {expected}
    prices = {p["index"]: p["price"] for p in (*body["pivots"], *body["verification_pivots"])}
    for rc in counts:
        start_bar, end_bar = rc["tree"]["start_pivot_index"], rc["tree"]["end_pivot_index"]
        end_price = prices[end_bar]
        after = candles[end_bar + 1 :]
        if end_price > prices[start_bar]:
            assert any(c["high"] > end_price for c in after) is expected
        else:
            assert any(c["low"] < end_price for c in after) is expected
        assert rc["invalidated_by_price"] is False
