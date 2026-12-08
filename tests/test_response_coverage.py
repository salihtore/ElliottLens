"""P24.3: ``AnalyzeResponse`` says which candles it covers (crypto-chart request 2).

``candle_count``, ``first_timestamp`` and ``last_timestamp`` describe the analyzed candle
sequence (bar n = the n-th candle). They are the same for ``POST /analyze`` and the session
analysis, do not depend on ``include_candles`` and follow the session as candles are appended.
A response stored before 1.5 (``GET /counts/{id}``) reads them from its ``candles``.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app
from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.api.store import InMemoryCountStore
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.labeling import SQLiteLabelStore

START = datetime(2026, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=5)


def _candles() -> list[dict[str, object]]:
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    waypoints = [(0, 104.0), *body, (body[-1][0] + 8, 158.0)]
    series = generate_synthetic_ohlcv(waypoints, start=START, interval=STEP).series
    return [
        {
            "timestamp": c.timestamp.isoformat(),
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        }
        for c in series
    ]


CANDLES = _candles()


def _client(tmp_path: Path) -> TestClient:
    now = START + STEP * (len(CANDLES) + 10)
    app = create_app(
        store=InMemoryCountStore(),
        review_store=SQLiteLabelStore(tmp_path / "labels.sqlite3"),
        sessions=SessionStore(SessionConfig(), clock=lambda: now),
    )
    return TestClient(app)


def _z(candle: dict[str, object]) -> str:
    return str(candle["timestamp"]).replace("+00:00", "Z")


def _coverage(body: dict[str, object]) -> tuple[object, object, object]:
    return body["candle_count"], body["first_timestamp"], body["last_timestamp"]


@pytest.mark.parametrize("include_candles", ["true", "false"])
def test_analyze_response_carries_its_candle_range(tmp_path: Path, include_candles: str) -> None:
    client = _client(tmp_path)
    body = client.post(
        f"/analyze?include_candles={include_candles}",
        json={"candles": CANDLES[:50], "symbol": "X", "timeframe": "5m", "pivot_scale": 4},
    ).json()
    assert _coverage(body) == (50, _z(CANDLES[0]), _z(CANDLES[49]))


def test_session_analysis_has_the_same_range_as_analyze(tmp_path: Path) -> None:
    client = _client(tmp_path)
    created = client.post(
        "/sessions",
        json={"symbol": "X", "interval": "5m", "pivot_scale": 4, "candles": CANDLES[:40]},
    ).json()
    sid = created["session_id"]
    for end in (40, 45, len(CANDLES)):
        if end > 40:
            prev = 40 if end == 45 else 45
            client.post(f"/sessions/{sid}/candles", json={"candles": CANDLES[prev:end]})
        live = client.get(f"/sessions/{sid}/analysis?include_candles=false").json()
        full = client.post(
            "/analyze?include_candles=false",
            json={"candles": CANDLES[:end], "symbol": "X", "timeframe": "5m", "pivot_scale": 4},
        ).json()
        assert _coverage(live) == _coverage(full) == (end, _z(CANDLES[0]), _z(CANDLES[end - 1]))


def test_range_matches_the_session_state(tmp_path: Path) -> None:
    """The client compares the analysis range with its own copy and with ``SessionOut``."""
    client = _client(tmp_path)
    state = client.post(
        "/sessions", json={"symbol": "X", "interval": "5m", "candles": CANDLES[:40]}
    ).json()
    state = client.post(
        f"/sessions/{state['session_id']}/candles", json={"candles": CANDLES[40:42]}
    ).json()
    body = client.get(f"/sessions/{state['session_id']}/analysis").json()
    assert body["candle_count"] == state["candle_count"] == len(body["candles"]) == 42
    assert body["last_timestamp"] == state["last_timestamp"]
    assert body["first_timestamp"] == body["candles"][0]["timestamp"]


def test_run_analysis_sets_the_range_in_utc() -> None:
    naive = [{**c, "timestamp": str(c["timestamp"]).replace("+00:00", "")} for c in CANDLES[:30]]
    result = run_analysis(
        AnalyzeRequest(candles=[CandleIn.model_validate(c) for c in naive], pivot_scale=4)
    )
    assert result.candle_count == 30
    assert result.first_timestamp == START
    assert result.last_timestamp == START + STEP * 29
    assert result.first_timestamp.tzinfo is not None


def test_response_stored_before_1_5_reads_the_range_from_its_candles(tmp_path: Path) -> None:
    result = run_analysis(
        AnalyzeRequest(candles=[CandleIn.model_validate(c) for c in CANDLES[:30]], pivot_scale=4)
    )
    old = result.model_dump(mode="json")
    for key in ("candle_count", "first_timestamp", "last_timestamp"):
        del old[key]
    read = AnalyzeResponse.model_validate(old)
    assert (read.candle_count, read.first_timestamp, read.last_timestamp) == (
        result.candle_count,
        result.first_timestamp,
        result.last_timestamp,
    )
