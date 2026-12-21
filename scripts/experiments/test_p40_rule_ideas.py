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
    assert all("TODO(user)" in text for _, _, text in p.RULES_P41)
    assert p.P40_VARIANTS == ("V0", "PIV", "M1", "M2", "PIV+M1", "PIV+M2")
    assert p.VARIANTS == p.P41_VARIANTS == ("V0", "PIV", "PIV-K", "PIV-S", "MONO-O", "PIV-K+MONO-O")
    assert [p.piv_mode(v) for v in p.P41_VARIANTS] == [None, "full", "K", "S", None, "K"]
    assert [p.uses_mono(v) for v in p.P41_VARIANTS] == [False, False, False, False, True, True]


def candle(o: float, h: float, lo: float, c: float) -> Candle:
    return Candle(timestamp=T0, open=o, high=h, low=lo, close=c, volume=1.0)


def test_ohlc_order() -> None:
    assert p.ohlc_order(candle(10, 10, 5, 6)) == "HL"  # opened at the high
    assert p.ohlc_order(candle(7, 10, 5, 5)) == "HL"  # closed at the low
    assert p.ohlc_order(candle(5, 10, 5, 8)) == "LH"
    assert p.ohlc_order(candle(7, 10, 5, 10)) == "LH"
    assert p.ohlc_order(candle(7, 10, 5, 8)) is None
    assert p.ohlc_order(candle(10, 10, 5, 10)) is None  # high at both ends proves nothing


def test_lower_order() -> None:
    assert p.lower_order(series([(10, 9), (12, 8), (11, 7)]).candles) == "HL"
    assert p.lower_order(series([(10, 7), (12, 8)]).candles) == "LH"
    assert p.lower_order(series([(12, 7)]).candles) is None
    assert p.lower_order(()) is None


def test_piv_modes() -> None:
    s = series(ETH)
    raw = base(s, 2)
    keys = {(x.index, x.kind) for x in raw}
    # 17:28's left window is cut at 17:26 (open = high: high first, proven) -> K adds it like full PIV.
    assert (6, "H") in {(x.index, x.kind) for x in p.piv_extrema(s, 2, raw, "K", lambda j: p.ohlc_order(s.candles[j]))}
    # No proof anywhere: K is plain R-PIV-1.
    assert {(x.index, x.kind) for x in p.piv_extrema(s, 2, raw, "K", lambda j: None)} == keys
    # S cuts the left side only: 17:28 still qualifies (its blocker 17:26 is on the left).
    assert (6, "H") in {(x.index, x.kind) for x in p.piv_extrema(s, 2, raw, "S")}
    full = set(p.piv_extrema(s, 2, raw))
    assert set(p.piv_extrema(s, 2, raw, "S")) <= full
    assert set(p.piv_extrema(s, 2, raw, "K", lambda j: "HL")) <= full


def test_possible_motive_legs() -> None:
    from elliottlens.parser.recursive import WaveNode
    from elliottlens.rules import RuleId
    from elliottlens.validators.types import StructureKind

    def leaf(label: str, mono: bool) -> WaveNode:
        return WaveNode(structure=StructureKind.IMPULSE, degree=1, label=label, start_pivot_index=0,
                        end_pivot_index=1, pivot_indices=(0, 1), rules_used=(RuleId.R_FRC_4,),
                        lower_subwave_count=5 if mono else 0, verified_timeframe=None if mono else "1m")

    inner = WaveNode(structure=StructureKind.ZIGZAG, degree=1, label="C", start_pivot_index=0, end_pivot_index=1,
                     pivot_indices=(0, 1), rules_used=(), children=(leaf("A", True), leaf("B", False)))
    root = WaveNode(structure=StructureKind.ZIGZAG, degree=0, label="root", start_pivot_index=0, end_pivot_index=1,
                    pivot_indices=(0, 1), rules_used=(), children=(leaf("A", True), leaf("B", False), inner))
    assert p.possible_motive_legs(root) == ["A", "C/A"]
