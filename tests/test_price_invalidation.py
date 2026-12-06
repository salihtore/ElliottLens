"""P11.9 / R-DEC-5: a count whose invalidation level was exceeded by later price is flagged
``invalidated_by_price`` and ranked last; wick comparisons, equality is no breach (R-MEAS-1).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from elliottlens.api import create_app
from elliottlens.data.schema import Candle
from elliottlens.parser import WaveNode
from elliottlens.parser.decision import ParseOutcome
from elliottlens.parser.invalidation import invalidated_by_price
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


def _zigzag(bars: tuple[int, ...], labels: str = "ABC") -> WaveNode:
    children = tuple(
        WaveNode(
            structure=(StructureKind.IMPULSE, StructureKind.ZIGZAG, StructureKind.IMPULSE)[i],
            degree=1,
            label=labels[i],
            start_pivot_index=bars[i],
            end_pivot_index=bars[i + 1],
            pivot_indices=(bars[i], bars[i + 1]),
            rules_used=(RuleId.R_MEAS_1,),
        )
        for i in range(3)
    )
    return WaveNode(
        structure=StructureKind.ZIGZAG,
        degree=0,
        label="root",
        start_pivot_index=bars[0],
        end_pivot_index=bars[-1],
        pivot_indices=bars,
        rules_used=(RuleId.R_ZZ_2,),
        children=children,
    )


def _candles(lows: dict[int, float], length: int = 12) -> tuple[Candle, ...]:
    """Flat candles around 105 with given low wicks at given bars."""
    return tuple(
        Candle(
            timestamp=T0 + timedelta(minutes=5 * i),
            open=105.0,
            high=106.0,
            low=lows.get(i, 104.0),
            close=105.0,
            volume=1.0,
        )
        for i in range(length)
    )


# Up zigzag on bars 0-2-4-6 from 100: invalidation level (R-ZZ-2) is 100.
PIVOTS = (
    _pivot(0, 100.0, "L"),
    _pivot(2, 110.0, "H"),
    _pivot(4, 104.0, "L"),
    _pivot(6, 115.0, "H"),
)
BY_BAR = {p.index: p for p in PIVOTS}
COUNT = _zigzag((0, 2, 4, 6))


def test_later_wick_beyond_level_flags_the_count() -> None:
    """R-DEC-5: a low wick below 100 after the count's end invalidates it."""
    assert invalidated_by_price(COUNT, BY_BAR, _candles({9: 99.5})) is True


def test_equality_and_bars_inside_the_count_do_not_flag() -> None:
    """R-MEAS-1: touching the level is not a breach; only bars after the count's end count."""
    assert invalidated_by_price(COUNT, BY_BAR, _candles({9: 100.0})) is False
    assert invalidated_by_price(COUNT, BY_BAR, _candles({})) is False
    # A wick below the level at/before the count's end bar is not "later price".
    assert invalidated_by_price(COUNT, BY_BAR, _candles({6: 99.0})) is False


def test_invalidated_count_is_ranked_last() -> None:
    """Ranking: an invalidated count goes after every non-invalidated one, regardless of score."""
    # Second count: up zigzag 104 -> 110 ... starts at bar 4 (level 104) - kept valid by lows
    # of 104.0 (equality) after its end. The first count (level 100) is breached at bar 7.
    pivots = (*PIVOTS, _pivot(8, 108.0, "L"), _pivot(10, 118.0, "H"))
    other = _zigzag((4, 6, 8, 10))
    outcome = ParseOutcome(
        status="counted", counts=(COUNT, other), fallback_label=None, tentative=False
    )
    candles = _candles({7: 99.0, 11: 104.0})

    ranked = rank_counts(outcome, pivots, top_k=2, candles=candles)

    flags = [(item.count.start_pivot_index, item.invalidated_by_price) for item in ranked.ranked_counts]
    assert flags == [(4, False), (0, True)]
    assert [item.rank for item in ranked.ranked_counts] == [1, 2]


def test_rank_counts_without_candles_never_flags() -> None:
    outcome = ParseOutcome(status="counted", counts=(COUNT,), fallback_label=None, tentative=False)
    ranked = rank_counts(outcome, PIVOTS)
    assert ranked.ranked_counts[0].invalidated_by_price is False


def test_api_response_carries_invalidated_by_price_flag() -> None:
    """API: every ranked count exposes a boolean ``invalidated_by_price``."""
    from fractal_fixtures import fractal_prices

    prices = fractal_prices((100.0, 80.0, 92.0, 72.0), "z3z")
    candles = []
    for i, price in enumerate(prices):
        candles.append(
            {
                "timestamp": (T0 + timedelta(minutes=5 * (2 * i))).isoformat(),
                "open": price,
                "high": price,
                "low": price,
                "close": price,
            }
        )
        if i + 1 < len(prices):
            mid = (price + prices[i + 1]) / 2
            candles.append(
                {
                    "timestamp": (T0 + timedelta(minutes=5 * (2 * i + 1))).isoformat(),
                    "open": mid,
                    "high": mid,
                    "low": mid,
                    "close": mid,
                }
            )
    client = TestClient(create_app())
    resp = client.post(
        "/analyze",
        json={"candles": candles, "pivot_scale": 1, "analysis_mode": "full"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    for item in body["ranked_counts"]:
        assert isinstance(item["invalidated_by_price"], bool)
