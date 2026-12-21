"""Tests of the P40 measurement script (pure parts and the V0 identity). Not for main."""

from __future__ import annotations

import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p40_rule_ideas as p

from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.pivots import detector
from elliottlens.pivots.detector import iter_extrema_pivot_scan
from elliottlens.pivots.types import Pivot

T0 = datetime(2026, 12, 19, 17, 20, tzinfo=UTC)


def series(bars: list[tuple[float, float]]) -> OHLCVSeries:
    return OHLCVSeries(candles=tuple(
        Candle(timestamp=T0 + timedelta(minutes=i), open=h, high=h, low=lo, close=lo, volume=1.0)
        for i, (h, lo) in enumerate(bars)))


# ETH 1m 17:22-17:32 shape: 17:26 is the wave-3 low (its high 1544.40 belongs to the fall before),
# 17:28 (1542.34) the wave-4 high, 17:30 the wave-5 low. Two more candles after it.
ETH = [(1556.66, 1555.07), (1555.78, 1553.21), (1555.01, 1553.10), (1553.41, 1541.01), (1544.40, 1533.29),
       (1541.13, 1536.09), (1542.34, 1536.01), (1541.80, 1538.53), (1538.56, 1531.21), (1539.0, 1534.0),
       (1540.0, 1535.0)]


def base(s: OHLCVSeries, n: int) -> tuple[Pivot, ...]:
    return tuple(pv for _, batch in iter_extrema_pivot_scan(s, n) for pv in batch)


def test_piv_adds_the_high_between_two_lows() -> None:
    s = series(ETH)
    raw = base(s, 2)
    assert (6, "H") not in {(x.index, x.kind) for x in raw}  # R-PIV-1: 1544.40 is in its window
    got = {(x.index, x.kind) for x in p.piv_extrema(s, 2, raw)}
    assert {(4, "L"), (6, "H"), (8, "L")} <= got


def test_piv_keeps_every_r_piv_1_pivot_and_is_deterministic() -> None:
    prices = [(100 + (i * 37) % 11, 95 + (i * 53) % 9) for i in range(60)]
    s = series([(max(h, lo + 1), lo) for h, lo in prices])
    raw = base(s, 3)
    once = p.piv_extrema(s, 3, raw)
    assert set(raw) <= set(once)
    assert once == p.piv_extrema(s, 3, raw)
    assert [x.index for x in once] == sorted(x.index for x in once)


def test_piv_flat_plateau_has_no_pivot() -> None:
    s = series([(10.0, 9.0)] * 9)
    assert p.piv_extrema(s, 2, base(s, 2)) == ()


def test_monotone() -> None:
    down = series([(10, 8), (9, 7), (8, 6), (7, 5)]).candles
    assert p.monotone(down, 0, 3, up=False)
    assert not p.monotone(down, 0, 3, up=True)
    broken = series([(10, 8), (9, 7), (9, 6), (7, 5)]).candles  # equal high breaks it
    assert not p.monotone(broken, 0, 3, up=False)


def pv(i: int, kind: str) -> Pivot:
    return Pivot(index=i, timestamp=T0 + timedelta(minutes=i), price=float(i), kind=kind, scale=2)


def test_no_inner_pivot() -> None:
    assert p.no_inner_pivot([[pv(0, "H"), pv(7, "L")]], 0, 7)
    assert not p.no_inner_pivot([[pv(0, "H"), pv(3, "L"), pv(7, "L")]], 0, 7)
    assert not p.no_inner_pivot([[pv(0, "H"), pv(0, "L"), pv(7, "L")]], 0, 7)  # outside bar
    assert p.no_inner_pivot([[pv(0, "H"), pv(9, "L")]], 0, 7)  # outside the leg


def test_v0_install_changes_nothing() -> None:
    p.install("V0")
    s = series(ETH)
    assert detector.detect_extrema_pivots(s, 2) == base(s, 2)
    p.install("PIV")
    assert set(base(s, 2)) < set(detector.detect_extrema_pivots(s, 2))
    p.install("V0")


def test_lists() -> None:
    assert len(set(p.EQ49)) == len(p.EQ49) == 49
    assert all("TODO(user)" in text for name, _, text in p.RULES if name != "M2")
    assert p.VARIANTS == ("V0", "PIV", "M1", "M2", "PIV+M1", "PIV+M2")
