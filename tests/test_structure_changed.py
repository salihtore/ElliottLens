"""P24.5: ``SessionOut.structure_changed`` (crypto-chart request 5).

True when the session's structural signature (``levels_signature`` + options) differs from the
one of its last analysis, i.e. the next ``GET /sessions/{id}/analysis`` rebuilds the structure
(a full analysis, or the shared cache); false when it only updates the price-dependent part.
Create answers true (nothing analyzed yet). The flag must match, step for step, an independent
``IncrementalAnalyzer`` (no shared cache) replay: true exactly on the steps that ran the parser.

The real-XRP short replay is in ``tests/test_incremental_real_xrp.py`` (``slow``, ``--full``).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fractal_fixtures import fractal_prices
from session_replay import candles_json, replay_flags, session_client

from elliottlens.api.models import CandleIn
from elliottlens.data import generate_synthetic_ohlcv

START = datetime(2026, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=5)


def _synthetic() -> list[CandleIn]:
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    last = body[-1][0]
    waypoints = [(0, 104.0), *body, (last + 6, 158.0), (last + 12, 170.0), (last + 32, 104.0)]
    series = generate_synthetic_ohlcv(waypoints, start=START, interval=STEP).series
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in series
    ]


def _now(candles: list[CandleIn]) -> datetime:
    return START + STEP * (len(candles) + 10)


@pytest.mark.parametrize("pivot_scale", [4, "auto"])
def test_structure_changed_matches_the_steps_with_a_new_pivot(
    tmp_path: Path, pivot_scale: int | str
) -> None:
    candles = _synthetic()
    rows = replay_flags(session_client(tmp_path, _now(candles)), candles, 20, pivot_scale)
    assert [(end, flag) for end, flag, _ in rows] == [(end, parsed) for end, _, parsed in rows]
    assert any(flag for _, flag, _ in rows)
    assert not all(flag for _, flag, _ in rows)


def test_flag_compares_with_the_last_analysis_not_the_last_append(tmp_path: Path) -> None:
    """Without an analysis in between, a changed structure stays pending (true) until analyzed."""
    candles = _synthetic()
    client = session_client(tmp_path, _now(candles))
    rows = replay_flags(client, candles[:60], 20, 4)
    first_change = next(end for end, flag, _ in rows if flag)
    sid = client.post(
        "/sessions",
        json={
            "symbol": "X", "interval": "5m", "pivot_scale": 4,
            "candles": candles_json(candles[:20]),
        },
    ).json()["session_id"]
    client.get(f"/sessions/{sid}/analysis")
    flags = [
        client.post(f"/sessions/{sid}/candles", json={"candles": candles_json([c])}).json()[
            "structure_changed"
        ]
        for c in candles[20 : first_change + 3]
    ]
    assert flags[: first_change - 21] == [False] * (first_change - 21)
    assert flags[first_change - 21 :] == [True] * 4
    # After an analysis the flag again equals the analyze-every-step replay.
    client.get(f"/sessions/{sid}/analysis")
    nxt = client.post(
        f"/sessions/{sid}/candles", json={"candles": candles_json([candles[first_change + 3]])}
    )
    expected = {end: flag for end, flag, _ in rows}[first_change + 4]
    assert nxt.json()["structure_changed"] is expected


def test_identical_replay_reports_the_current_state(tmp_path: Path) -> None:
    """P24.1 + P24.5: an idempotent re-send appends nothing; analyzed -> false."""
    candles = _synthetic()
    client = session_client(tmp_path, _now(candles))
    sid = client.post(
        "/sessions",
        json={
            "symbol": "X", "interval": "5m", "pivot_scale": 4,
            "candles": candles_json(candles[:40]),
        },
    ).json()["session_id"]
    client.get(f"/sessions/{sid}/analysis")
    again = client.post(f"/sessions/{sid}/candles", json={"candles": candles_json(candles[38:40])})
    assert (again.status_code, again.json()["structure_changed"]) == (200, False)
