"""Tests for strict High/Low pivot alternation enforcement (P2.2, R-PIV-3)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise

from elliottlens.data import Candle, OHLCVSeries
from elliottlens.pivots import Pivot, enforce_alternation, extract_pivots


def _pivot(index: int, price: float, kind: str, scale: int = 2) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=scale,
    )


def _candle(idx: int, open_: float, high: float, low: float, close: float) -> Candle:
    return Candle(
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=5 * idx),
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=100.0,
    )


def test_enforce_alternation_keeps_highest_of_consecutive_highs() -> None:
    """Consecutive H pivots collapse to the single highest H (R-PIV-3)."""
    raw = (
        _pivot(2, 100.0, "L"),
        _pivot(6, 120.0, "H"),
        _pivot(10, 135.0, "H"),
        _pivot(14, 128.0, "H"),
        _pivot(18, 105.0, "L"),
    )

    result = enforce_alternation(raw)

    assert [(p.index, p.price, p.kind) for p in result] == [
        (2, 100.0, "L"),
        (10, 135.0, "H"),
        (18, 105.0, "L"),
    ]


def test_enforce_alternation_keeps_lowest_of_consecutive_lows() -> None:
    """Consecutive L pivots collapse to the single lowest L (R-PIV-3)."""
    raw = (
        _pivot(2, 140.0, "H"),
        _pivot(6, 110.0, "L"),
        _pivot(10, 98.0, "L"),
        _pivot(14, 104.0, "L"),
        _pivot(18, 130.0, "H"),
    )

    result = enforce_alternation(raw)

    assert [(p.index, p.price, p.kind) for p in result] == [
        (2, 140.0, "H"),
        (10, 98.0, "L"),
        (18, 130.0, "H"),
    ]


def test_enforce_alternation_preserves_already_alternating_sequence() -> None:
    """Already alternating sequence is returned unchanged."""
    raw = (
        _pivot(1, 50.0, "L"),
        _pivot(4, 70.0, "H"),
        _pivot(7, 55.0, "L"),
        _pivot(10, 80.0, "H"),
    )
    assert enforce_alternation(raw) == raw


def test_enforce_alternation_handles_empty_and_single_pivot() -> None:
    """Empty and single-element pivot sequences are returned cleanly."""
    assert enforce_alternation(()) == ()
    single = (_pivot(3, 100.0, "H"),)
    assert enforce_alternation(single) == single


def test_enforce_alternation_deterministic_on_equal_consecutive_pivots() -> None:
    """Equal consecutive same-kind pivots produce no adjacent duplicates deterministically."""
    raw = (
        _pivot(1, 90.0, "L"),
        _pivot(4, 110.0, "H"),
        _pivot(7, 110.0, "H"),
        _pivot(10, 95.0, "L"),
    )
    first = enforce_alternation(raw)
    second = enforce_alternation(raw)
    assert first == second
    assert [p.kind for p in first] == ["L", "H", "L"]
    assert first[1].price == 110.0


def test_extract_pivots_returns_strictly_alternating_pivots_from_ohlcv() -> None:
    """extract_pivots detects N-bar extrema and guarantees no consecutive same-kind pivots."""
    # Construct two highs with no qualifying N=2 low between them (rising lows across middle).
    candles = (
        _candle(0, 90.0, 92.0, 88.0, 91.0),
        _candle(1, 91.0, 95.0, 90.0, 94.0),
        _candle(2, 94.0, 110.0, 92.0, 96.0),  # H=110
        _candle(3, 95.0, 100.0, 94.0, 98.0),
        _candle(4, 98.0, 105.0, 96.0, 102.0),
        _candle(5, 102.0, 120.0, 98.0, 106.0),  # H=120 (strictly higher)
        _candle(6, 105.0, 108.0, 100.0, 103.0),
        _candle(7, 103.0, 104.0, 99.0, 101.0),
    )
    series = OHLCVSeries(candles=candles)

    pivots = extract_pivots(series, n=2)

    for prev, curr in pairwise(pivots):
        assert prev.kind != curr.kind
    highs = [p for p in pivots if p.kind == "H"]
    assert len(highs) == 1
    assert highs[0].index == 5
    assert highs[0].price == 120.0
