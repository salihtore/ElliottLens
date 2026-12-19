"""P15.6: counts with the same pivots and every score component equal share a ``tie_group``.

They are not merged (R-DEC-1: every valid count is returned). The id is the rank of the
group's first member; a count without an equal partner has ``tie_group = None``.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.api import create_app
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.parser import analyze_pivots
from elliottlens.scoring.ranking import rank_counts

# P18.2: leading/ending diagonal twins no longer exist (R-DIA-2), so the P16.2 fixture has no
# tie. P31.2: an impulse and a diagonal share pivots only when wave 4 touches wave 1's end
# (R-DIA-7), so the fixture is now two zigzags on the same pivots whose A is an impulse or a
# diagonal: every score component is equal. P31.3: the diagonal must not expand, G-DIA-2 would
# break the tie.
MAJORS = (100.0, 130.0, 115.0, 150.0, 130.0, 160.0)
INNER = "5155z"


def _key(rc) -> tuple[object, ...]:  # type: ignore[no-untyped-def]
    b = rc.score_breakdown
    return (
        rc.count.pivot_indices,
        round(b.total, 12),
        round(b.fibonacci, 12),
        round(b.alternation, 12),
        round(b.time_ratio, 12),
        b.truncated_c_count,
        round(b.diagonal_shape, 12),
        b.flat_b_over_max_count,
        b.flat_triple_leg_count,
        b.flat_shallow_b_count,
        rc.invalidated_by_price,
    )


def test_tie_groups_mark_equal_pivots_and_scores_without_merging() -> None:
    pivots = pivots_from_prices(fractal_prices(MAJORS, INNER))
    outcome = analyze_pivots(pivots, max_depth=2)
    ranked = rank_counts(outcome, pivots, top_k=len(outcome.counts))
    items = ranked.ranked_counts
    assert len(items) == len(outcome.counts)  # nothing merged

    groups: dict[tuple[object, ...], list[int]] = {}
    for rc in items:
        groups.setdefault(_key(rc), []).append(rc.rank)
    assert any(len(ranks) > 1 for ranks in groups.values()), "fixture must contain a tie"
    for rc in items:
        ranks = groups[_key(rc)]
        if len(ranks) > 1:
            assert rc.tie_group == min(ranks)
        else:
            assert rc.tie_group is None


def test_tie_group_ids_are_deterministic() -> None:
    pivots = pivots_from_prices(fractal_prices(MAJORS, INNER))
    outcome = analyze_pivots(pivots, max_depth=2)
    a = rank_counts(outcome, pivots, top_k=10)
    b = rank_counts(outcome, pivots, top_k=10)
    assert [rc.tie_group for rc in a.ranked_counts] == [rc.tie_group for rc in b.ranked_counts]


def test_api_exposes_tie_group() -> None:
    prices = fractal_prices(MAJORS, INNER)
    body_waypoints = [(8 + 6 * i, p) for i, p in enumerate(prices)]
    waypoints = [(0, 104.0), *body_waypoints, (body_waypoints[-1][0] + 8, 158.0)]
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
    counts = body["ranked_counts"]
    assert counts
    assert all("tie_group" in rc for rc in counts)
    for rc in counts:
        if rc["tie_group"] is not None:
            mates = [o for o in counts if o["tie_group"] == rc["tie_group"]]
            assert all(o["tree"]["pivot_indices"] == rc["tree"]["pivot_indices"] for o in mates)
            assert all(
                o["score_breakdown"] == rc["score_breakdown"] for o in mates
            )
