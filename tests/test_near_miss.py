"""P13.2: near-miss diagnostics (R-DEC-2): best rejected candidates with ALL their violations."""

from __future__ import annotations

from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices, major_positions, pivots_from_prices

from elliottlens.api import create_app
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.parser.near_miss import (
    _FAMILIES,
    MAX_NEAR_MISS_PIVOTS,
    MAX_NEAR_MISSES,
    NearMiss,
    _ScaleSearch,
    find_near_misses,
    search_near_misses,
)
from elliottlens.rules import RuleId
from elliottlens.validators import StructureKind


def _impulse(candidates: tuple[NearMiss, ...], bars: tuple[int, ...]) -> NearMiss:
    return next(
        c for c in candidates if c.structure is StructureKind.IMPULSE and c.pivot_indices == bars
    )


def _majors(pivots_len: int, kinds: str) -> tuple[int, ...]:
    """Bars of the major boundaries (``pivots_from_prices`` puts one pivot every 5 bars)."""
    assert pivots_len > max(major_positions(kinds))
    return tuple(i * 5 for i in major_positions(kinds))


def test_single_violation_is_reported_with_rule_and_leg() -> None:
    """Wave 4 overlaps wave 1 (R-IMP-3): the impulse candidate carries exactly that violation."""
    kinds = "53535"
    pivots = pivots_from_prices(fractal_prices((100.0, 120.0, 110.0, 140.0, 115.0, 160.0), kinds))
    bars = _majors(len(pivots), kinds)

    found = find_near_misses({5: pivots}, max_depth=2, limit=None)

    impulse = _impulse(found, bars)
    assert [(v.rule_id, v.leg) for v in impulse.violations] == [(RuleId.R_IMP_3, "4")]
    assert impulse.violation_count == 1


def test_all_violations_are_collected_not_only_the_first() -> None:
    """R-IMP-1 (wave 2) and R-IMP-3 (wave 4) are both reported for the same candidate."""
    kinds = "53535"
    prices = fractal_prices((100.0, 120.0, 95.0, 140.0, 118.0, 160.0), kinds)
    pivots = pivots_from_prices(prices)
    # P14.2 merges inner-pivot variants of one structure+range into the best one, so this
    # exact candidate (the majors) is evaluated directly.
    search = _ScaleSearch(5, pivots, (), 2)
    impulse = search._evaluate(_FAMILIES[0], major_positions(kinds))
    assert impulse.structure is StructureKind.IMPULSE
    assert impulse.pivot_indices == _majors(len(pivots), kinds)

    pairs = {(v.rule_id, v.leg) for v in impulse.violations}
    assert {(RuleId.R_IMP_1, "2"), (RuleId.R_IMP_3, "4")} <= pairs
    assert impulse.violation_count == len(impulse.violations) >= 2


def test_unverified_leg_is_one_violation_naming_the_leg() -> None:
    """Wave 3 has no interior pivots: one R-FRC-3 violation on leg 3, prices otherwise fine."""
    kinds = "53135"
    pivots = pivots_from_prices(fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 160.0), kinds))
    bars = _majors(len(pivots), kinds)

    impulse = _impulse(find_near_misses({5: pivots}, max_depth=2, limit=None), bars)

    assert [(v.rule_id, v.leg) for v in impulse.violations] == [(RuleId.R_FRC_3, "3")]
    assert [leg.verified for leg in impulse.legs] == [True, True, False, True, True]


def test_candidates_are_ranked_by_violations_then_coverage_and_limited() -> None:
    kinds = "53535"
    pivots = pivots_from_prices(fractal_prices((100.0, 120.0, 95.0, 140.0, 118.0, 160.0), kinds))
    found = find_near_misses({5: pivots}, max_depth=2)
    assert 0 < len(found) <= MAX_NEAR_MISSES == 3
    keys = [(c.violation_count, -(c.end_bar - c.start_bar)) for c in found]
    assert keys == sorted(keys)
    assert all(c.violation_count >= 1 for c in found)
    assert find_near_misses({5: pivots}, max_depth=2) == found  # deterministic


# --- API -------------------------------------------------------------------------------------


def _payload(waypoints: list[tuple[int, float]]) -> list[dict[str, object]]:
    return [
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


def test_analyze_returns_near_misses_when_no_valid_count() -> None:
    # Majors joined by straight legs: no leg can be verified (R-FRC-3/4) -> no count.
    # P15.4: the range L110 -> H150 has kind-matched endpoints (an H -> L up range would be
    # pruned), so it is a near-miss candidate.
    waypoints = [
        (0, 100.0), (10, 120.0), (20, 110.0), (30, 140.0), (40, 130.0), (50, 150.0), (60, 140.0)
    ]
    body = TestClient(create_app()).post(
        "/analyze", json={"pivot_scale": 4, "candles": _payload(waypoints)}
    ).json()
    assert body["status"] == "corrective_or_uncertain"
    near = body["near_misses"]
    assert 0 < len(near) <= MAX_NEAR_MISSES
    for item in near:
        assert item["violation_count"] == len(item["violations"]) >= 1
        assert all(v["rule_id"].startswith("R-") for v in item["violations"])
        assert {"structure", "scale", "start_bar", "end_bar", "pivot_indices", "legs"} <= set(item)
    assert any(v["leg"] is not None for item in near for v in item["violations"])


def test_analyze_returns_no_near_misses_when_counts_exist() -> None:
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body_waypoints = [(8 + 6 * i, p) for i, p in enumerate(prices)]
    waypoints = [(0, 104.0), *body_waypoints, (body_waypoints[-1][0] + 8, 158.0)]
    body = TestClient(create_app()).post(
        "/analyze", json={"pivot_scale": 4, "candles": _payload(waypoints)}
    ).json()
    assert body["ranked_counts"]
    assert body["near_misses"] == []


# --- P14.2: one candidate per structure + range, wider search, time budget -------------------


def test_search_constants_p14_2() -> None:
    assert MAX_NEAR_MISS_PIVOTS == 40
    # P15.5: the 15 s wall-clock budget became a deterministic step budget plus a clock
    # safety ceiling (tests/test_search_determinism.py).


def test_inner_pivot_variants_are_merged_into_one_candidate() -> None:
    """Same structure and bar range -> a single candidate (the best), variants counted."""
    kinds = "53535"
    pivots = pivots_from_prices(fractal_prices((100.0, 120.0, 95.0, 140.0, 118.0, 160.0), kinds))
    found = find_near_misses({5: pivots}, max_depth=2, limit=None)
    keys = [(c.structure, c.start_bar, c.end_bar) for c in found]
    assert len(keys) == len(set(keys))
    assert all(c.variant_count >= 1 for c in found)
    assert any(c.variant_count > 1 for c in found)
    # The kept candidate is the best variant of its structure + range (fewest violations).
    bars = _majors(len(pivots), kinds)
    impulse = next(
        c
        for c in found
        if c.structure is StructureKind.IMPULSE and (c.start_bar, c.end_bar) == (bars[0], bars[-1])
    )
    majors_variant = _ScaleSearch(5, pivots, (), 2)._evaluate(
        _FAMILIES[0], major_positions(kinds)
    )
    assert impulse.violation_count <= majors_variant.violation_count


def test_clock_ceiling_returns_partial_result_with_truncated_flag() -> None:
    kinds = "53535"
    pivots = pivots_from_prices(fractal_prices((100.0, 120.0, 95.0, 140.0, 118.0, 160.0), kinds))
    full = search_near_misses({5: pivots}, max_depth=2, limit=None, clock_ceiling_s=None)
    assert not full.truncated
    assert full.candidates == find_near_misses({5: pivots}, max_depth=2, limit=None)

    ticks = iter(range(10_000))
    partial = search_near_misses(
        {5: pivots},
        max_depth=2,
        limit=None,
        clock_ceiling_s=2.0,
        clock=lambda: float(next(ticks)),
    )
    assert partial.truncated
    assert partial.truncated_reason == "clock_ceiling"
    assert len(partial.candidates) < len(full.candidates)
    # Partial results are still ranked and each one is a real candidate of the full search.
    full_keys = {(c.structure, c.start_bar, c.end_bar) for c in full.candidates}
    assert {(c.structure, c.start_bar, c.end_bar) for c in partial.candidates} <= full_keys


def test_analyze_near_misses_show_pivots_variants_and_truncated_flag() -> None:
    waypoints = [(0, 100.0), (10, 120.0), (20, 110.0), (30, 140.0), (40, 130.0), (50, 150.0)]
    body = TestClient(create_app()).post(
        "/analyze", json={"pivot_scale": 4, "candles": _payload(waypoints)}
    ).json()
    assert body["near_misses_truncated"] is False
    for item in body["near_misses"]:
        assert item["variant_count"] >= 1
        assert item["pivot_indices"][0] == item["start_bar"]
        assert item["pivot_indices"][-1] == item["end_bar"]
    keys = [(i["structure"], i["start_bar"], i["end_bar"]) for i in body["near_misses"]]
    assert len(keys) == len(set(keys))
