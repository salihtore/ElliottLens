"""P47 (R-UC-5): a five-wave leg starts and ends at its extremes; the flat wave 4 exception."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest

from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.data.schema import Candle
from elliottlens.parser.recursive import WaveNode, wave_end_violations
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import StructureKind
from elliottlens.validators.wave_ends import Wicks, wave_end_breaches

START = datetime(2026, 1, 1, tzinfo=UTC)
S = StructureKind


def _candle(bar: int, low: float, high: float) -> Candle:
    return Candle(START + timedelta(minutes=5 * bar), low, high, low, high, 1.0)


def _wicks(*pairs: tuple[float, float]) -> Wicks:
    return Wicks.of([_candle(i, low, high) for i, (low, high) in enumerate(pairs)])


def _line(prices: Sequence[float], step: int = 4) -> list[Candle]:
    """Candles through ``prices``, one turning point every ``step`` candles."""
    path = [prices[0]]
    for a, b in pairwise(prices):
        path += [a + (b - a) * k / step for k in range(1, step + 1)]
    return [
        _candle(i, min(path[max(i - 1, 0)], p), max(path[max(i - 1, 0)], p))
        for i, p in enumerate(path)
    ]


# --- the measure ---------------------------------------------------------------------------------


def test_a_leg_in_order_has_no_breach() -> None:
    wicks = _wicks((9, 10), (4, 9), (5, 6), (4, 5))
    assert wave_end_breaches(wicks, (0, 10), (3, 4)) == ()  # equal wick at bar 1 is allowed


def test_the_real_extreme_is_named() -> None:
    fall = _wicks((9, 10), (3, 9), (2, 6), (4, 5))
    (breach,) = wave_end_breaches(fall, (0, 10), (3, 4))
    assert (breach.end, breach.bar, breach.price) == (True, 2, 2)
    rise = _wicks((5, 6), (4, 7), (7, 9))
    (breach,) = wave_end_breaches(rise, (0, 5), (2, 9))
    assert (breach.end, breach.bar, breach.price) == (False, 1, 4)


def test_the_end_candles_and_later_candles_are_not_read() -> None:
    wicks = _wicks((5, 99), (6, 8), (1, 9), (0, 50))
    assert wave_end_breaches(wicks, (0, 5), (2, 9)) == ()


def test_exempt_bars_are_free_beyond_the_end_only() -> None:
    wicks = _wicks((5, 6), (5, 12), (3, 7), (7, 9))
    assert [b.end for b in wave_end_breaches(wicks, (0, 5), (3, 9))] == [False, True]
    assert [b.end for b in wave_end_breaches(wicks, (0, 5), (3, 9), exempt=(1, 2))] == [False]


# --- the count tree ------------------------------------------------------------------------------

# 0=100, 1=104, 2=102, 3=110, flat wave 4: A=106, B=112, C=105, then 5.
IMPULSE = (100.0, 104.0, 102.0, 110.0, 106.0, 112.0, 105.0)


def _impulse(fifth: float, fourth: StructureKind = S.FLAT) -> tuple[WaveNode, dict[int, Pivot], Wicks]:
    prices = (*IMPULSE, fifth)
    candles = _line(prices)
    bars = [4 * i for i in range(len(prices))]
    by_bar = {
        bar: Pivot(bar, candles[bar].timestamp, price, "L" if i % 2 == 0 else "H", 2)
        for i, (bar, price) in enumerate(zip(bars, prices, strict=True))
    }

    def leg(kind: StructureKind, *at: int) -> WaveNode:
        inner = tuple(bars[i] for i in at)
        children = tuple(leg(S.CORRECTIVE, a, b) for a, b in pairwise(at)) if len(at) > 2 else ()
        return WaveNode(kind, 1, "x", inner[0], inner[-1], inner, (), children)

    ends = (bars[0], bars[1], bars[2], bars[3], bars[6], bars[7])
    children = (
        leg(S.IMPULSE, 0, 1),
        leg(S.ZIGZAG, 1, 2),
        leg(S.IMPULSE, 2, 3),
        leg(fourth, 3, 4, 5, 6) if fourth is S.FLAT else leg(fourth, 3, 6),
        leg(S.IMPULSE, 6, 7),
    )
    node = WaveNode(S.IMPULSE, 0, "root", ends[0], ends[-1], ends, (), children)
    return node, by_bar, Wicks.of(candles)


def test_the_b_wave_of_a_flat_fourth_may_pass_the_end_of_the_fifth() -> None:
    assert wave_end_violations(*_impulse(111.0)) == ()


@pytest.mark.parametrize("fifth", [109.0, 110.0])
def test_the_exception_needs_a_fifth_beyond_the_third(fifth: float) -> None:
    (found,) = wave_end_violations(*_impulse(fifth))
    assert found.rule_id is RuleId.R_UC_5 and "112" in found.message


def test_without_a_flat_fourth_there_is_no_exception() -> None:
    assert wave_end_violations(*_impulse(111.0, S.ZIGZAG))
    assert wave_end_violations(*_impulse(112.0, S.ZIGZAG)) == ()  # equal wick


def test_a_short_fifth_wave_is_invalid() -> None:
    candles = _line((100.0, 104.0, 102.0, 110.0, 106.0, 109.0))
    bars = tuple(range(0, 24, 4))
    by_bar = {
        b: Pivot(b, candles[b].timestamp, candles[b].high if i % 2 else candles[b].low,
                 "H" if i % 2 else "L", 2)
        for i, b in enumerate(bars)
    }
    node = WaveNode(S.IMPULSE, 0, "root", 0, 20, bars, ())
    (found,) = wave_end_violations(node, by_bar, Wicks.of(candles))
    assert found.rule_id is RuleId.R_UC_5 and "110" in found.message
    corrective = WaveNode(S.CORRECTIVE, 0, "root", 0, 20, bars, ())
    assert wave_end_violations(corrective, by_bar, Wicks.of(candles)) == ()


# --- the analysis --------------------------------------------------------------------------------


def _request(prices: Sequence[float], **more: object) -> AnalyzeRequest:
    candles = [
        CandleIn(timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close, volume=1)
        for c in _line(prices, 3)
    ]
    return AnalyzeRequest(candles=candles, symbol="X", timeframe="5m", pivot_scale=2, **more)


def _five(a: float, b: float) -> list[float]:
    """Turning points after ``a`` of a clean impulse ``a -> b``."""
    return [a + (b - a) * x for x in (0.25, 0.12, 0.7, 0.5, 1.0)]


def _zig(a: float, b: float) -> list[float]:
    """Turning points after ``a`` of a clean three ``a -> b``."""
    return [a + (b - a) * x for x in (0.6, 0.3, 1.0)]


def _found(prices: Sequence[float], ends: Sequence[float], kind: str) -> list[list[int]]:
    """Listed counts ``kind`` whose boundary prices are ``ends``."""
    request = _request(prices, top_k=10)
    answer = run_analysis(request)
    out = []
    for count in answer.ranked_counts:
        bars = count.tree["pivot_indices"]
        up = ends[1] > ends[0]
        got = [
            request.candles[b].low if (i % 2 == 0) == up else request.candles[b].high
            for i, b in enumerate(bars)
        ]
        if count.tree["structure"] == kind and got == pytest.approx(list(ends)):
            out.append(bars)
    return out


TAIL = 3.0


def _impulse_path(fourth: Sequence[float], fifth: float) -> list[float]:
    path = [101.0, 98.0, 100.0 - 4.0]
    path += _five(96.0, 104.0) + _zig(104.0, 100.0) + _five(100.0, 110.0) + list(fourth)
    return path + _five(105.0, fifth) + [fifth - TAIL, fifth - TAIL / 2]


FLAT_FOURTH = [*_zig(110.0, 105.5), *_zig(105.5, 112.0), *_five(112.0, 105.0)]
ENDS = (96.0, 104.0, 100.0, 110.0, 105.0)


def test_the_analysis_keeps_an_impulse_with_a_flat_fourth() -> None:
    assert _found(_impulse_path(FLAT_FOURTH, 111.0), (*ENDS, 111.0), "impulse")


def test_the_analysis_drops_it_when_the_fifth_is_short() -> None:
    assert not _found(_impulse_path(FLAT_FOURTH, 109.0), (*ENDS, 109.0), "impulse")
    fourth = _zig(110.0, 105.0)
    assert not _found(_impulse_path(fourth, 109.0), (*ENDS, 109.0), "impulse")
    assert _found(_impulse_path(fourth, 113.0), (*ENDS, 113.0), "impulse")


def test_a_flat_after_the_fifth_may_pass_its_end() -> None:
    """The impulse is wave A of a zigzag; wave B is a flat whose own B goes beyond A's end."""
    path = [101.0, 98.0, 96.0]
    path += _five(96.0, 110.0)
    path += _zig(110.0, 104.0) + _zig(104.0, 112.0) + _five(112.0, 103.0)
    path += _five(103.0, 118.0) + [114.0, 116.0]
    assert _found(path, (96.0, 110.0, 103.0, 118.0), "zigzag")


def test_no_returned_count_breaks_the_rule_and_rejections_are_named() -> None:
    answer = run_analysis(_request(_impulse_path(FLAT_FOURTH, 109.0), top_k=10))
    assert any(r.rule_id == "R-UC-5" for r in answer.diagnostics.rejected_by_rule)
