"""P15.2: R-DEC-5/6 recent end (last or previous pivot) and the unlabeled ``in_progress`` tail.

R-DEC-5: in recent mode a count may end at the last pivot or at the one before it, provided
the end pivot's kind matches the count's last move (down -> L, up -> H). The swing after the
end is the ``in_progress`` tail: not labeled, not verified, not a count node. Price
invalidation is still checked with every candle up to the last one.
R-DEC-6: coverage = count start -> count end; equal coverage and score -> the count ending at
the last pivot comes first.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.api import create_app
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.data.schema import Candle
from elliottlens.parser import analyze_pivots
from elliottlens.parser.decision import ParseOutcome, coverage
from elliottlens.parser.recursive import WaveNode, end_matches_last_move
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring import ranking as ranking_module
from elliottlens.scoring.ranking import rank_counts
from elliottlens.validators.types import StructureKind

IMPULSE_MAJORS = (100.0, 120.0, 110.0, 150.0, 130.0, 165.0)


def _impulse_then_tail() -> tuple[Pivot, ...]:
    """Verified 5-3-5-3-5 impulse up (ends at H 165) plus one later swing down to L 140."""
    return pivots_from_prices(fractal_prices(IMPULSE_MAJORS, "53535") + (140.0,))


def _walk(node: WaveNode) -> list[WaveNode]:
    return [node, *(n for child in node.children for n in _walk(child))]


# --- parser: end at last or previous pivot ---------------------------------------------------


def test_recent_count_may_end_at_previous_pivot_when_kind_matches_last_move() -> None:
    pivots = _impulse_then_tail()
    out = analyze_pivots(pivots, max_depth=2, mode="recent")

    assert out.status == "counted"
    prev_bar = pivots[-2].index
    impulses = [
        c
        for c in out.counts
        if c.structure is StructureKind.IMPULSE and c.end_pivot_index == prev_bar
    ]
    assert impulses, "impulse ending at the previous pivot (H 165) must be a valid count"
    # The tail (165 -> 140) is not a count node anywhere in the tree.
    for count in out.counts:
        assert all(node.end_pivot_index <= count.end_pivot_index for node in _walk(count))
        assert pivots[-1].index not in count.pivot_indices or count.end_pivot_index == (
            pivots[-1].index
        )


def test_recent_counts_end_only_at_last_or_previous_pivot_with_matching_kind() -> None:
    pivots = _impulse_then_tail()
    by_bar = {p.index: p for p in pivots}
    out = analyze_pivots(pivots, max_depth=2, mode="recent")

    allowed = {pivots[-1].index, pivots[-2].index}
    for count in out.counts:
        assert count.end_pivot_index in allowed
        assert end_matches_last_move(count, by_bar)


def test_full_mode_still_ends_at_the_last_pivot() -> None:
    pivots = _impulse_then_tail()
    out = analyze_pivots(pivots, max_depth=2, mode="full")
    assert all(c.end_pivot_index == pivots[-1].index for c in out.counts)


def _node(bars: tuple[int, ...]) -> WaveNode:
    children = tuple(
        WaveNode(StructureKind.CORRECTIVE, 1, str(i), a, b, (a, b), ())
        for i, (a, b) in enumerate(pairwise(bars))
    )
    return WaveNode(StructureKind.ZIGZAG, 0, "root", bars[0], bars[-1], bars, (), children)


@pytest.mark.parametrize(
    ("prices", "kinds", "expected"),
    [
        # last move down ending at L: ok
        ((150.0, 120.0, 140.0, 100.0), "HLHL", True),
        # last move up ending at H: ok
        ((100.0, 130.0, 110.0, 150.0), "LHLH", True),
        # last move down (L 120 -> H 110) but ending at H: mismatch
        ((150.0, 120.0, 130.0, 110.0), "HLLH", False),
        # last move up ending at L: mismatch
        ((100.0, 130.0, 110.0, 120.0), "LHHL", False),
    ],
)
def test_end_matches_last_move(prices: tuple[float, ...], kinds: str, expected: bool) -> None:
    t0 = datetime(2025, 1, 1, tzinfo=UTC)
    bars = tuple(10 * i for i in range(len(prices)))
    by_bar = {
        b: Pivot(b, t0 + timedelta(minutes=5 * b), p, k, 5)  # type: ignore[arg-type]
        for b, p, k in zip(bars, prices, kinds, strict=True)
    }
    assert end_matches_last_move(_node(bars), by_bar) is expected


# --- ranking: coverage excludes the tail, tie -> last pivot first ----------------------------


def test_coverage_is_count_start_to_count_end_not_to_last_candle() -> None:
    pivots = _impulse_then_tail()
    out = analyze_pivots(pivots, max_depth=2, mode="recent")
    count = next(c for c in out.counts if c.end_pivot_index == pivots[-2].index)
    assert coverage(count) == count.end_pivot_index - count.start_pivot_index


def test_equal_coverage_and_score_rank_the_last_pivot_end_first(monkeypatch) -> None:
    pivots = pivots_from_prices((100.0, 120.0, 110.0, 130.0, 125.0, 140.0, 135.0))
    a = _node(tuple(p.index for p in pivots[0:4]))  # ends at bar 15
    b = _node(tuple(p.index for p in pivots[3:7]))  # ends at bar 30 (last pivot), same width

    fixed = ranking_module.score_count(a, {p.index: p for p in pivots})
    monkeypatch.setattr(ranking_module, "score_count", lambda *_a, **_k: fixed)
    monkeypatch.setattr(
        ranking_module, "compute_invalidation_level",
        lambda node, by_bar: ranking_module.InvalidationLevel(1.0, RuleId.R_ZZ_2, "x"),
    )
    outcome = ParseOutcome("counted", (a, b), None, False)
    ranked = rank_counts(
        outcome, pivots, top_k=2, last_pivot_bars=frozenset({pivots[-1].index})
    )
    assert coverage(a) == coverage(b)
    assert [rc.count for rc in ranked.ranked_counts] == [b, a]


# --- API: in_progress tail --------------------------------------------------------------------


def _payload(waypoints: list[tuple[int, float]]) -> list[dict[str, object]]:
    dataset = generate_synthetic_ohlcv(waypoints)
    return [
        {
            "timestamp": c.timestamp.isoformat(),
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        }
        for c in dataset.series
    ]


def _waypoints_with_tail() -> list[tuple[int, float]]:
    """Impulse up, then a full down swing and a partial up swing after its top."""
    prices = fractal_prices(IMPULSE_MAJORS, "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    last = body[-1][0]
    return [(0, 104.0), *body, (last + 12, 140.0), (last + 20, 150.0)]


def test_api_in_progress_tail_has_start_end_bar_and_direction() -> None:
    client = TestClient(create_app())
    body = client.post(
        "/analyze",
        json={"pivot_scale": 4, "max_depth": 2, "top_k": 10, "candles": _payload(
            _waypoints_with_tail()
        )},
    ).json()

    assert body["status"] == "counted"
    last_bar = len(body["candles"]) - 1
    for rc in body["ranked_counts"]:
        tail = rc["in_progress"]
        end = rc["tree"]["end_pivot_index"]
        if end == last_bar:
            assert tail is None
            continue
        assert tail["start_bar"] == end
        assert tail["end_bar"] == last_bar
        assert tail["rule_id"] == "R-DEC-5"
        assert "label" not in tail
        # The tail's net move: count-end price -> last close (P15.7 fix; the old expectation
        # "opposite of the last move" mislabels a tail that runs past the count end).
        assert tail["current_price"] == body["candles"][-1]["close"]
        assert tail["direction"] == ("up" if tail["current_price"] > tail["start_price"] else "down")


def test_tail_direction_is_the_net_price_move_even_past_the_count_end() -> None:
    from elliottlens.api.service import _in_progress_wave

    pivots = _impulse_then_tail()
    count = WaveNode(StructureKind.ZIGZAG, 0, "root", pivots[0].index, pivots[-2].index,
                     (pivots[0].index, pivots[-2].index), ())
    by_bar = {p.index: p for p in pivots}
    top = pivots[-2]  # H 165: the count's last move is up
    higher = _in_progress_wave(count, top.price + 5.0, pivots[-1].index + 3, by_bar)
    lower = _in_progress_wave(count, top.price - 5.0, pivots[-1].index + 3, by_bar)
    assert higher is not None and higher.direction == "up"
    assert lower is not None and lower.direction == "down"


def test_api_tail_is_reported_even_when_later_pivots_exist() -> None:
    """The swing after the count end is the tail, whatever pivots it contains (R-DEC-5)."""
    client = TestClient(create_app())
    body = client.post(
        "/analyze",
        json={"pivot_scale": 4, "max_depth": 2, "top_k": 10, "candles": _payload(
            _waypoints_with_tail()
        )},
    ).json()
    pivot_bars = {p["index"] for p in body["pivots"]}
    tails = [rc for rc in body["ranked_counts"] if rc["in_progress"] is not None]
    assert tails
    assert any(
        any(bar > rc["tree"]["end_pivot_index"] for bar in pivot_bars) for rc in tails
    )


def test_price_invalidation_uses_every_candle_up_to_the_last_after_an_earlier_end() -> None:
    """R-DEC-5: a count ending at the previous pivot is still checked against the tail."""
    pivots = _impulse_then_tail()
    by_bar = {p.index: p for p in pivots}
    out = analyze_pivots(pivots, max_depth=2, mode="recent")
    count = next(
        c for c in out.counts
        if c.end_pivot_index == pivots[-2].index and c.structure is StructureKind.IMPULSE
    )
    t0 = datetime(2025, 1, 1, tzinfo=UTC)
    last_bar = pivots[-1].index
    candles = [
        Candle(t0 + timedelta(minutes=5 * i), 120.0, 121.0, 119.0, 120.0, 1.0)
        for i in range(last_bar + 1)
    ]
    # The last candle breaks below the impulse start (R-IMP-1 level 100).
    candles[-1] = replace(candles[-1], low=90.0)
    ranked = rank_counts(
        ParseOutcome("counted", (count,), None, False), list(by_bar.values()), candles=candles
    )
    assert ranked.ranked_counts[0].invalidated_by_price is True
