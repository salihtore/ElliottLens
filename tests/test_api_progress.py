"""Tests for observable progress while analyzing an uploaded candle series."""

from __future__ import annotations

import time

from fastapi.testclient import TestClient

from elliottlens.api import create_app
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


def test_analysis_job_reports_candle_progress_and_final_result() -> None:
    client = TestClient(create_app())
    started = client.post(
        "/analysis-jobs",
        json={
            "symbol": "XRPUSDT",
            "timeframe": "5m",
            "pivot_scale": 4,
            "max_depth": 1,
            "candles": _candles_payload(),
        },
    )

    assert started.status_code == 202
    job_id = started.json()["job_id"]
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        response = client.get(f"/analysis-jobs/{job_id}")
        assert response.status_code == 200
        job = response.json()
        assert 0 <= job["progress_percent"] <= 100
        assert 0 <= job["processed_candles"] <= job["total_candles"]
        if job["status"] in {"completed", "failed"}:
            break
        time.sleep(0.01)

    assert job["status"] == "completed"
    assert job["progress_percent"] == 100
    assert job["processed_candles"] == job["total_candles"]
    assert job["result"]["candles"]
