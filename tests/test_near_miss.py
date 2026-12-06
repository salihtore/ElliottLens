"""P13.2: near-miss diagnostics (R-DEC-2): best rejected candidates with ALL their violations."""

from __future__ import annotations

from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices, major_positions, pivots_from_prices

from elliottlens.api import create_app
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.parser.near_miss import (
    MAX_NEAR_MISSES,
    NearMiss,
    find_near_misses,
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
    bars = _majors(len(pivots), kinds)

    impulse = _impulse(find_near_misses({5: pivots}, max_depth=2, limit=None), bars)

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
    # Six majors joined by straight legs: no leg can be verified (R-FRC-3/4) -> no count.
    waypoints = [(0, 100.0), (10, 120.0), (20, 110.0), (30, 140.0), (40, 130.0), (50, 150.0)]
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
