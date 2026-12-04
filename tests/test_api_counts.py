"""Tests for FastAPI GET /counts/{id} endpoint and count persistence (P6.2)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from elliottlens.api import JsonFileCountStore, create_app
from elliottlens.data import generate_synthetic_ohlcv


def _candles_payload() -> list[dict[str, object]]:
    dataset = generate_synthetic_ohlcv(
        [
            (0, 115.0),
            (6, 100.0),
            (16, 120.0),
            (26, 107.64),
            (38, 140.0),
            (48, 127.64),
            (60, 147.64),
            (70, 130.0),
        ]
    )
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


def test_get_count_by_id_returns_previously_analyzed_count() -> None:
    """POST /analyze saves the result and GET /counts/{id} returns the exact payload."""
    client = TestClient(create_app())
    analyze_resp = client.post(
        "/analyze",
        json={
            "symbol": "XRPUSDT",
            "timeframe": "5m",
            "pivot_scale": 4,
            "max_depth": 1,
            "candles": _candles_payload(),
        },
    )
    assert analyze_resp.status_code == 200
    saved = analyze_resp.json()
    count_id = saved["count_id"]

    get_resp = client.get(f"/counts/{count_id}")
    assert get_resp.status_code == 200
    assert get_resp.json() == saved


def test_get_count_by_id_persists_across_app_instances(tmp_path: Path) -> None:
    """JsonFileCountStore persists counts on disk across separate FastAPI app instances."""
    app1 = create_app(store=JsonFileCountStore(tmp_path))
    client1 = TestClient(app1)
    saved = client1.post(
        "/analyze",
        json={"symbol": "SOLUSDT", "timeframe": "5m", "pivot_scale": 4, "candles": _candles_payload()},
    ).json()

    # Recreate a brand new app pointing at the same directory
    app2 = create_app(store=JsonFileCountStore(tmp_path))
    client2 = TestClient(app2)
    restored = client2.get(f"/counts/{saved['count_id']}")
    assert restored.status_code == 200
    assert restored.json() == saved


def test_get_unknown_count_id_returns_404() -> None:
    """Requesting a non-existent count ID returns HTTP 404."""
    client = TestClient(create_app())
    resp = client.get("/counts/nonexistent-id-0000")
    assert resp.status_code == 404
    assert "not found" in resp.json()["detail"].lower()
