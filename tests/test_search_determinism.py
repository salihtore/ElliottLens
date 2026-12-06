"""P15.5: deterministic search budgets (same input -> same output on every machine).

The near-miss search is bounded by a step budget (evaluated candidates), not by wall time.
The clock is only a safety ceiling; if it is hit the result is reported ``truncated`` with
``truncated_reason == "clock_ceiling"``. Under the ceiling, machine speed never changes the
output.
"""

from __future__ import annotations

import itertools

from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.api import create_app
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.parser.near_miss import (
    NEAR_MISS_CLOCK_CEILING_S,
    NEAR_MISS_STEP_BUDGET,
    search_near_misses,
)

KINDS = "53535"


def _pivots():  # type: ignore[no-untyped-def]
    return pivots_from_prices(fractal_prices((100.0, 120.0, 95.0, 140.0, 118.0, 160.0), KINDS))


def test_budget_constants() -> None:
    assert NEAR_MISS_STEP_BUDGET == 250_000
    assert NEAR_MISS_CLOCK_CEILING_S == 60.0


def _clock(step: float):  # type: ignore[no-untyped-def]
    counter = itertools.count()
    return lambda: next(counter) * step


def test_machine_speed_below_the_ceiling_never_changes_the_output() -> None:
    fast = search_near_misses({5: _pivots()}, max_depth=2, limit=None, clock=_clock(1e-6))
    slow = search_near_misses({5: _pivots()}, max_depth=2, limit=None, clock=_clock(0.05))
    assert fast == slow
    assert not fast.truncated
    assert fast.truncated_reason is None


def test_step_budget_truncates_deterministically() -> None:
    full = search_near_misses({5: _pivots()}, max_depth=2, limit=None)
    runs = [
        search_near_misses(
            {5: _pivots()}, max_depth=2, limit=None, step_budget=20, clock=_clock(step)
        )
        for step in (1e-6, 0.05, 0.5)
    ]
    assert runs[0] == runs[1] == runs[2]
    assert runs[0].truncated
    assert runs[0].truncated_reason == "step_budget"
    assert len(runs[0].candidates) < len(full.candidates)


def test_clock_ceiling_is_reported_as_truncated() -> None:
    result = search_near_misses(
        {5: _pivots()}, max_depth=2, limit=None, clock_ceiling_s=1.0, clock=_clock(1.0)
    )
    assert result.truncated
    assert result.truncated_reason == "clock_ceiling"


def _payload() -> list[dict[str, object]]:
    waypoints = [
        (0, 100.0), (10, 120.0), (20, 110.0), (30, 140.0), (40, 130.0), (50, 150.0), (60, 140.0)
    ]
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


def test_api_reports_truncation_reason_and_is_repeatable() -> None:
    client = TestClient(create_app())
    request = {"pivot_scale": 4, "candles": _payload()}
    first = client.post("/analyze", json=request).json()
    second = client.post("/analyze", json=request).json()
    assert first == second
    assert first["near_misses"]
    assert first["near_misses_truncated"] is False
    assert first["near_misses_truncated_reason"] is None
