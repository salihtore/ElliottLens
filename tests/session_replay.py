"""Live session replay over HTTP (TestClient) shared by the P24.5 tests."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient

from elliottlens.api import create_app
from elliottlens.api.incremental import IncrementalAnalyzer
from elliottlens.api.models import CandleIn
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labeling import SQLiteLabelStore


def candles_json(candles: list[CandleIn]) -> list[dict[str, object]]:
    """``candles`` as request JSON."""
    return [c.model_dump(mode="json") for c in candles]


def session_client(tmp_path: Path, now: datetime) -> TestClient:
    """A test client whose session clock is fixed at ``now``."""
    app = create_app(
        store=InMemoryCountStore(),
        review_store=SQLiteLabelStore(tmp_path / "labels.sqlite3"),
        sessions=SessionStore(SessionConfig(max_candles=5000), clock=lambda: now),
    )
    return TestClient(app)


def replay_flags(
    client: TestClient,
    candles: list[CandleIn],
    start: int,
    pivot_scale: int | str,
) -> list[tuple[int, bool, bool]]:
    """Live replay: create with ``candles[:start]``, then append and analyze one by one.

    Returns ``(prefix length, structure_changed of the append, independent analyzer parsed)``;
    the independent ``IncrementalAnalyzer`` has no shared cache, so it parses exactly when the
    structure changed.
    """
    reference = IncrementalAnalyzer(
        symbol="X",
        interval="5m",
        pivot_scale=None if pivot_scale == "auto" else int(pivot_scale),
    )
    created = client.post(
        "/sessions",
        json={
            "symbol": "X", "interval": "5m", "pivot_scale": pivot_scale,
            "candles": candles_json(candles[:start]),
        },
    )
    assert created.status_code == 201
    sid = created.json()["session_id"]
    reference.analyze(candles[:start])
    assert created.json()["structure_changed"] is True  # nothing analyzed yet
    client.get(f"/sessions/{sid}/analysis?include_candles=false")
    rows = []
    for end in range(start + 1, len(candles) + 1):
        resp = client.post(
            f"/sessions/{sid}/candles", json={"candles": candles_json(candles[end - 1 : end])}
        )
        assert resp.status_code == 200
        before = reference.stats.full_analyses
        reference.analyze(candles[:end])
        rows.append((end, resp.json()["structure_changed"], reference.stats.full_analyses != before))
        assert client.get(f"/sessions/{sid}/analysis?include_candles=false").status_code == 200
    return rows
