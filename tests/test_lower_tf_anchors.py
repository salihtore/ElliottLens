"""R-FRC-5 leg ends are pivots of the lower sequence (P28.2; human decision 2026-12-10).

Rule text: "Bacağın uçları, ilgili mumun içinde alt verideki uç fiyatın bulunduğu mumdur. …
İç yapı bu iki uç arasında doğrulanır." Recorded interpretation (``PROGRESS.md`` > "Kural
soruları", the rule document is unchanged):

- the two end candles are pivots of every lower scale by definition, even when they are not
  N-candle extremes there (e.g. at the edge of the lower data, R-PIV-1);
- an interior pivot of the end's kind next to it (no opposite pivot between) that is not more
  extreme than the end is dropped (R-PIV-3: the extreme one is kept);
- such a pivot more extreme than the end leaves the leg unverified on that scale (R-PIV-3).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from elliottlens.parser.lower_tf import align_lower_timeframe, anchored_level
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import StructureKind
from tests.lower_tf_helpers import (
    WICK,
    aggregate,
    bar_pivot,
    lower_candles,
    path_points,
    series,
)
from tests.test_lower_tf_verification import BASE_N, RATIO, _verifier

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _p(index: int, kind: str, price: float) -> Pivot:
    return Pivot(index, T0 + timedelta(minutes=index), price, kind, 2)  # type: ignore[arg-type]


def _candles(lows_highs: list[tuple[float, float]]):
    points = [(lo + hi) / 2 for lo, hi in lows_highs]
    candles = list(lower_candles(points))
    return tuple(
        c.__class__(
            timestamp=c.timestamp, open=c.open, high=hi, low=lo, close=c.close, volume=1.0
        )
        for c, (lo, hi) in zip(candles, lows_highs, strict=True)
    )


# 12 lower candles; index 1 is the leg's L end (99), index 10 its H end (130).
CANDLES = _candles(
    [(101, 102), (99, 100), (100, 101), (110, 112), (104, 105), (115, 117), (111, 112),
     (120, 122), (118, 119), (125, 127), (128, 130), (126, 127)]
)


def test_ends_are_inserted_when_they_are_not_lower_pivots() -> None:
    level = (_p(3, "H", 112), _p(4, "L", 104), _p(7, "H", 122), _p(8, "L", 118))
    got = anchored_level(level, CANDLES, start=(1, "L"), end=(10, "H"), scale=2)
    assert got is not None
    assert [(p.index, p.kind, p.price) for p in got] == [
        (1, "L", 99), (3, "H", 112), (4, "L", 104), (7, "H", 122), (8, "L", 118), (10, "H", 130)
    ]
    assert {p.scale for p in got} == {2}


def test_pivots_outside_the_leg_are_not_in_the_sequence() -> None:
    level = (_p(0, "H", 102), _p(1, "L", 99), _p(3, "H", 112), _p(4, "L", 104),
             _p(10, "H", 130), _p(11, "L", 126))
    got = anchored_level(level, CANDLES, start=(1, "L"), end=(10, "H"), scale=2)
    assert got is not None
    assert [(p.index, p.kind) for p in got] == [(1, "L"), (3, "H"), (4, "L"), (10, "H")]


def test_same_kind_neighbour_not_beyond_the_end_is_dropped() -> None:
    # L end 99 at 1; interior L 100 at 2 (not lower) before the first H: dropped (R-PIV-3).
    # H 127 at 9 before the H end 130 at 10: dropped too.
    level = (_p(2, "L", 100), _p(3, "H", 112), _p(4, "L", 104), _p(9, "H", 127))
    got = anchored_level(level, CANDLES, start=(1, "L"), end=(10, "H"), scale=2)
    assert [(p.index, p.kind) for p in got] == [(1, "L"), (3, "H"), (4, "L"), (10, "H")]


def test_equal_neighbour_is_not_beyond_the_end() -> None:
    level = (_p(2, "L", 99), _p(3, "H", 112), _p(4, "L", 104))
    got = anchored_level(level, CANDLES, start=(1, "L"), end=(10, "H"), scale=2)
    assert got is not None
    assert [(p.index, p.kind) for p in got] == [(1, "L"), (3, "H"), (4, "L"), (10, "H")]


def test_same_kind_neighbour_beyond_the_end_blocks_the_scale() -> None:
    level = (_p(2, "L", 98.5), _p(3, "H", 112))
    got = anchored_level(level, CANDLES, start=(1, "L"), end=(10, "H"), scale=2)
    assert got is None
    level = (_p(3, "H", 112), _p(4, "L", 104), _p(9, "H", 131))
    assert anchored_level(level, CANDLES, start=(1, "L"), end=(10, "H"), scale=2) is None


def test_opposite_pivot_on_an_end_candle_stays_for_r_piv_6() -> None:
    # The L end candle is also an H pivot of the scale: both stay (outside candle, R-PIV-6).
    level = (_p(1, "H", 100), _p(3, "H", 112), _p(4, "L", 104))
    got = anchored_level(level, CANDLES, start=(1, "L"), end=(10, "H"), scale=2)
    assert [(p.index, p.kind) for p in got][:2] == [(1, "L"), (1, "H")]


# --- verification ----------------------------------------------------------------------------

# The impulse of tests/test_lower_tf_verification.py without the padding before the start:
# lower index 0 (100) is the leg's start and the first lower candle, never an N=2 pivot.
EDGE_TURNS = (100, 112, 104, 128, 120, 140, 124, 130, 120)


def test_leg_starting_at_the_first_lower_candle_is_verified() -> None:
    lower = lower_candles(path_points(EDGE_TURNS, 4))
    upper = aggregate(lower, RATIO)
    lower_tf = align_lower_timeframe(
        series(upper, "5m"), series(lower, "1m"), "1m", base_scale=BASE_N
    )
    assert all(p.index != 0 for p in lower_tf.levels[0])  # the end is no lower pivot
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 4, "H", BASE_N)
    assert start.price == 100 - WICK
    nodes, reason = _verifier(lower_tf).verify(start, end, 1, None)
    assert reason is None
    assert StructureKind.IMPULSE in {n.structure for n in nodes}
    assert all(n.verified_timeframe == "1m" for n in nodes)


def test_lower_low_next_to_the_start_leaves_the_leg_unverified() -> None:
    # Bar 0 falls to its low 100 at lower 4; bar 1 falls on to 97 (lower 8), no high between:
    # the lower L pivot at 8 is next to the start and beyond it.
    turns = (102, 100, 97, 112, 104, 128, 120, 140, 124, 130, 120)
    lower = lower_candles(path_points(turns, 4))
    upper = aggregate(lower, RATIO)
    lower_tf = align_lower_timeframe(
        series(upper, "5m"), series(lower, "1m"), "1m", base_scale=BASE_N
    )
    assert any(p.index == 8 and p.kind == "L" for p in lower_tf.levels[0])
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 5, "H", BASE_N)
    assert end.price == 140 + WICK
    nodes, reason = _verifier(lower_tf).verify(start, end, 1, None)
    assert nodes == ()
    assert reason is not None and reason.rule_id is RuleId.R_PIV_3
    assert "R-FRC-5" in reason.message
