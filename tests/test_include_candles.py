"""P22.2: optional ``include_candles`` query parameter (default true).

``POST /analyze?include_candles=false`` and ``GET /sessions/{id}/analysis?include_candles=false``
return ``candles: []``; every other field is byte-for-byte the response of ``include_candles``
true. The field stays in the schema (required list), so the response schema is unchanged and
a client that never sends the parameter sees no difference. The analysis itself and what is
stored for ``GET /counts/{id}`` do not depend on the parameter.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.api.store import InMemoryCountStore
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.labeling import SQLiteLabelStore

START = datetime(2026, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=5)


def _candles() -> list[dict[str, object]]:
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    waypoints = [(0, 104.0), *body, (body[-1][0] + 6, 158.0), (body[-1][0] + 12, 170.0)]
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


def _same_but_candles(with_candles: dict[str, Any], without: dict[str, Any]) -> None:
    assert without["candles"] == []
    assert with_candles["candles"]
    assert {k: v for k, v in without.items() if k != "candles"} == {
        k: v for k, v in with_candles.items() if k != "candles"
    }
    assert list(without) == list(with_candles)


def test_analyze_include_candles_false_drops_only_the_candles(tmp_path: Path) -> None:
    client = _client(tmp_path)
    body = {"candles": CANDLES, "symbol": "X", "timeframe": "5m", "pivot_scale": 4}
    default = client.post("/analyze", json=body)
    true = client.post("/analyze", params={"include_candles": "true"}, json=body)
    false = client.post("/analyze", params={"include_candles": "false"}, json=body)
    assert default.status_code == true.status_code == false.status_code == 200
    assert default.json() == true.json()
    assert len(true.json()["candles"]) == len(CANDLES)
    assert true.json()["ranked_counts"]
    _same_but_candles(true.json(), false.json())
    # The stored count keeps its candles (GET /counts/{id} is the full analysis).
    saved = client.get(f"/counts/{false.json()['count_id']}")
    assert saved.status_code == 200
    assert saved.json() == true.json()


def test_session_analysis_include_candles_false_drops_only_the_candles(tmp_path: Path) -> None:
    client = _client(tmp_path)
    created = client.post(
        "/sessions",
        json={"symbol": "X", "interval": "5m", "pivot_scale": 4, "candles": CANDLES[:-5]},
    )
    assert created.status_code == 201
    sid = created.json()["session_id"]
    url = f"/sessions/{sid}/analysis"
    for appended in ([], CANDLES[-5:]):
        if appended:
            resp = client.post(f"/sessions/{sid}/candles", json={"candles": appended})
            assert resp.status_code == 200
        false = client.get(url, params={"include_candles": "false"})
        default = client.get(url)
        true = client.get(url, params={"include_candles": "true"})
        assert default.status_code == true.status_code == false.status_code == 200
        assert default.json() == true.json()
        _same_but_candles(true.json(), false.json())
        # A false request must not strip the session's cached analysis.
        assert client.get(url, params={"include_candles": "false"}).json() == false.json()
        assert client.get(url).json() == true.json()
    assert true.json()["ranked_counts"]
    assert any(
        rc["in_progress"] and rc["in_progress"]["overshoot_extreme"]
        for rc in false.json()["ranked_counts"]
    )


def test_include_candles_rejects_a_non_boolean(tmp_path: Path) -> None:
    client = _client(tmp_path)
    resp = client.post(
        "/analyze", params={"include_candles": "maybe"}, json={"candles": CANDLES[:20]}
    )
    assert resp.status_code == 422


def test_openapi_lists_the_query_parameter_with_default_true(tmp_path: Path) -> None:
    spec = _client(tmp_path).get("/openapi.json").json()
    for path, method in (("/analyze", "post"), ("/sessions/{session_id}/analysis", "get")):
        params = {p["name"]: p for p in spec["paths"][path][method].get("parameters", [])}
        param = params["include_candles"]
        assert param["in"] == "query"
        assert param["required"] is False
        assert param["schema"]["type"] == "boolean"
        assert param["schema"]["default"] is True
    # The response schema is unchanged: candles stays a required list.
    response = spec["components"]["schemas"]["AnalyzeResponse"]
    assert "candles" in response["required"]
    assert response["properties"]["candles"]["type"] == "array"
