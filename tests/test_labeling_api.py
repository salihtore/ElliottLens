"""Tests for recording human review decisions against analyzed counts."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from elliottlens.api import create_app
from elliottlens.api.models import ReviewDecisionRequest
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.labeling import SQLiteLabelStore


def _candles_payload() -> list[dict[str, object]]:
    dataset = generate_synthetic_ohlcv(
        [(0, 115.0), (6, 100.0), (16, 120.0), (26, 107.64), (38, 140.0), (48, 127.64)]
    )
    return [
        {
            "timestamp": candle.timestamp.isoformat(),
            "open": candle.open,
            "high": candle.high,
            "low": candle.low,
            "close": candle.close,
            "volume": candle.volume,
        }
        for candle in dataset.series
    ]


@pytest.mark.parametrize("decision", ["approve", "reject", "correct"])
def test_review_decision_is_saved_for_analyzed_count(
    tmp_path: Path, decision: str
) -> None:
    database_path = tmp_path / "labels.sqlite3"
    client = TestClient(create_app(review_store=SQLiteLabelStore(database_path)))
    analysis = client.post(
        "/analyze",
        json={"symbol": "XRPUSDT", "timeframe": "5m", "pivot_scale": 4, "candles": _candles_payload()},
    )
    assert analysis.status_code == 200
    count_id = analysis.json()["count_id"]
    reason = "fractal_violation" if decision == "reject" else "Reviewed by analyst"

    response = client.post(
        f"/counts/{count_id}/decision",
        json={"decision": decision, "reason": reason},
    )

    assert response.status_code == 201
    saved = response.json()
    assert saved["count_id"] == count_id
    assert saved["decision"] == decision
    assert saved["reason"] == reason
    assert saved["created_at"]
    with sqlite3.connect(database_path) as connection:
        count = connection.execute(
            "SELECT payload_json FROM counts WHERE count_id = ?", (count_id,)
        ).fetchone()
        decision_row = connection.execute(
            "SELECT decision, reason FROM decisions WHERE count_id = ?", (count_id,)
        ).fetchone()
    assert count is not None and count_id in count[0]
    assert decision_row == (decision, reason)


def test_review_decision_returns_404_for_unknown_count(tmp_path: Path) -> None:
    client = TestClient(create_app(review_store=SQLiteLabelStore(tmp_path / "labels.sqlite3")))

    response = client.post(
        "/counts/missing-count/decision",
        json={"decision": "approve", "reason": None},
    )

    assert response.status_code == 404


def test_rejection_reason_must_be_selected_from_the_reason_tags() -> None:
    with pytest.raises(ValidationError):
        ReviewDecisionRequest(decision="reject", reason="This is a free-form reason")

    with pytest.raises(ValidationError):
        ReviewDecisionRequest(decision="reject")
