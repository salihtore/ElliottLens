"""P20.1: session-based live API for crypto-chart (closed candles only, state in memory).

POST /sessions {symbol, interval, pivot_scale|"auto", candles} -> 201 session
POST /sessions/{id}/candles {candles}                          -> 200 session (appended)
GET  /sessions/{id}/analysis                                   -> 200 AnalyzeResponse
DELETE /sessions/{id}                                          -> 204

Unclosed candles (``closed: false`` or open time + interval after the server clock) and broken
order (out of order, duplicate, gap) are refused with an explicit error code; a refused batch
leaves the session unchanged. Sessions expire after a TTL without access and their number is
capped.

P24.1: re-sent candles identical to the session's (same timestamp and OHLCV) are accepted
with 200 and not appended; a mixed batch appends only its new candles; same timestamp with
other values is still 409 DUPLICATE_TIMESTAMP; the batch stays atomic.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app
from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.api.store import InMemoryCountStore
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.labeling import SQLiteLabelStore

START = datetime(2026, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=5)


class FakeClock:
    """Server clock under test control (UTC)."""

    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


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


def _client(
    tmp_path: Path, clock: FakeClock | None = None, **config: int
) -> tuple[TestClient, FakeClock]:
    clock = clock or FakeClock(START + STEP * (len(CANDLES) + 10))
    sessions = SessionStore(SessionConfig(**config), clock=clock)
    app = create_app(
        store=InMemoryCountStore(),
        review_store=SQLiteLabelStore(tmp_path / "labels.sqlite3"),
        sessions=sessions,
    )
    return TestClient(app), clock


def _create(client: TestClient, candles: list[dict[str, object]], **extra: object):  # type: ignore[no-untyped-def]
    body = {"symbol": "XRPUSDT", "interval": "5m", "candles": candles, **extra}
    return client.post("/sessions", json=body)


def _code(resp) -> str:  # type: ignore[no-untyped-def]
    return resp.json()["detail"]["code"]


def test_create_session_returns_its_state(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    resp = _create(client, CANDLES[:40])
    assert resp.status_code == 201
    body = resp.json()
    assert body["session_id"]
    assert body["symbol"] == "XRPUSDT"
    assert body["interval"] == "5m"
    assert body["pivot_scale"] == "auto"
    assert body["candle_count"] == 40
    assert body["last_timestamp"] == CANDLES[39]["timestamp"].replace("+00:00", "Z")
    assert body["api_schema_version"]


def test_append_closed_candles_and_analysis_equals_full_analysis(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:40], pivot_scale=4, top_k=3).json()["session_id"]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": CANDLES[40:]})
    assert resp.status_code == 200
    assert resp.json()["candle_count"] == len(CANDLES)

    analysis = client.get(f"/sessions/{sid}/analysis")
    assert analysis.status_code == 200
    full = run_analysis(
        AnalyzeRequest(
            candles=[CandleIn.model_validate(c) for c in CANDLES],
            symbol="XRPUSDT",
            timeframe="5m",
            pivot_scale=4,
            top_k=3,
        )
    )
    assert analysis.json() == full.model_dump(mode="json")
    assert analysis.json()["status"] == "counted"


def test_auto_pivot_scale_is_selected_per_analysis(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES, pivot_scale="auto").json()["session_id"]
    body = client.get(f"/sessions/{sid}/analysis").json()
    assert body["pivot_scale_auto"] is True


@pytest.mark.parametrize("pivot_scale", [0, "five", 1.5])
def test_bad_pivot_scale_is_refused(tmp_path: Path, pivot_scale: object) -> None:
    client, _ = _client(tmp_path)
    assert _create(client, CANDLES[:5], pivot_scale=pivot_scale).status_code == 422


def test_candle_flagged_open_is_refused(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:40]).json()["session_id"]
    batch = [CANDLES[40], {**CANDLES[41], "closed": False}]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": batch})
    assert resp.status_code == 422
    assert _code(resp) == "CANDLE_NOT_CLOSED"
    assert resp.json()["detail"]["issues"][0]["index"] == 1
    # The whole batch is refused: the session is unchanged.
    state = client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40]]})
    assert state.json()["candle_count"] == 41


def test_candle_whose_interval_has_not_ended_is_refused(tmp_path: Path) -> None:
    last_open = datetime.fromisoformat(str(CANDLES[40]["timestamp"]))
    clock = FakeClock(last_open + STEP - timedelta(seconds=1))
    client, clock = _client(tmp_path, clock)
    sid = _create(client, CANDLES[:40]).json()["session_id"]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40]]})
    assert resp.status_code == 422
    assert _code(resp) == "CANDLE_NOT_CLOSED"
    clock.advance(1)  # open time + interval == now: closed
    ok = client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40]]})
    assert ok.status_code == 200


def test_open_candle_is_refused_at_creation(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    resp = _create(client, [*CANDLES[:3], {**CANDLES[3], "closed": False}])
    assert resp.status_code == 422
    assert _code(resp) == "CANDLE_NOT_CLOSED"


def _changed(candle: dict[str, object], **values: float) -> dict[str, object]:
    """``candle`` with the same timestamp and other OHLCV values."""
    return {**candle, **values}


@pytest.mark.parametrize(
    ("batch", "code"),
    [
        # P24.1: a candle before the session's first candle is still out of order.
        ([CANDLES[2]], "OUT_OF_ORDER"),
        # P24.1: same timestamp, different values (an identical candle is accepted, 200).
        ([_changed(CANDLES[39], close=float(CANDLES[39]["close"]) + 0.001)], "DUPLICATE_TIMESTAMP"),
        ([_changed(CANDLES[38], volume=float(CANDLES[38]["volume"]) + 1.0)], "DUPLICATE_TIMESTAMP"),
        ([CANDLES[41]], "MISSING_CANDLE"),
        ([CANDLES[41], CANDLES[40]], "OUT_OF_ORDER"),
        # P24.1: replayed candles must still be in order.
        ([CANDLES[39], CANDLES[38]], "OUT_OF_ORDER"),
    ],
)
def test_broken_order_is_refused(tmp_path: Path, batch: list[dict[str, object]], code: str) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[5:40]).json()["session_id"]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": batch})
    assert resp.status_code == 409
    assert _code(resp) == code
    assert any(issue["code"] == code for issue in resp.json()["detail"]["issues"])
    # Nothing changed: the session still continues with candle 40.
    state = client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40]]})
    assert (state.status_code, state.json()["candle_count"]) == (200, 36)


# --- P24.1: re-sending an identical candle is idempotent ---------------------------------


def _analysis_equals_full(client: TestClient, sid: str, end: int) -> None:
    full = run_analysis(
        AnalyzeRequest(
            candles=[CandleIn.model_validate(c) for c in CANDLES[:end]],
            symbol="XRPUSDT",
            timeframe="5m",
            pivot_scale=4,
        )
    )
    assert client.get(f"/sessions/{sid}/analysis").json() == full.model_dump(mode="json")


@pytest.mark.parametrize("batch", [CANDLES[39:40], CANDLES[30:40], CANDLES[0:40]])
def test_identical_candles_are_accepted_and_nothing_is_appended(
    tmp_path: Path, batch: list[dict[str, object]]
) -> None:
    client, _ = _client(tmp_path)
    created = _create(client, CANDLES[:40], pivot_scale=4).json()
    sid = created["session_id"]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": batch})
    assert resp.status_code == 200
    assert resp.json()["candle_count"] == 40
    assert resp.json()["last_timestamp"] == created["last_timestamp"]
    _analysis_equals_full(client, sid, 40)
    # The session continues normally.
    nxt = client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40]]})
    assert (nxt.status_code, nxt.json()["candle_count"]) == (200, 41)


def test_retry_after_a_lost_response_is_idempotent(tmp_path: Path) -> None:
    """The request succeeded but its response was lost: the client sends the same batch again."""
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:40], pivot_scale=4).json()["session_id"]
    first = client.post(f"/sessions/{sid}/candles", json={"candles": CANDLES[40:43]})
    again = client.post(f"/sessions/{sid}/candles", json={"candles": CANDLES[40:43]})
    assert first.status_code == again.status_code == 200
    assert first.json()["candle_count"] == again.json()["candle_count"] == 43
    _analysis_equals_full(client, sid, 43)


def test_mixed_batch_skips_the_identical_candles_and_appends_the_new_ones(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:40], pivot_scale=4).json()["session_id"]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": CANDLES[36:45]})
    assert resp.status_code == 200
    assert resp.json()["candle_count"] == 45
    assert resp.json()["last_timestamp"] == CANDLES[44]["timestamp"].replace("+00:00", "Z")
    _analysis_equals_full(client, sid, 45)


@pytest.mark.parametrize(
    ("batch", "status", "code", "index"),
    [
        # A replayed candle differs: nothing is appended, not even the new ones.
        (
            [CANDLES[38], _changed(CANDLES[39], high=float(CANDLES[39]["high"]) + 1.0), CANDLES[40]],
            409, "DUPLICATE_TIMESTAMP", 1,
        ),
        # A new candle is invalid: the identical ones are not a reason to accept the rest.
        (
            [CANDLES[39], CANDLES[40], _changed(CANDLES[41], high=float(CANDLES[41]["low"]) - 1.0)],
            422, "INVALID_CANDLE", 2,
        ),
        # A gap after the replayed part.
        ([CANDLES[38], CANDLES[39], CANDLES[41]], 409, "MISSING_CANDLE", 2),
        # A new candle is not closed.
        ([CANDLES[39], {**CANDLES[40], "closed": False}], 422, "CANDLE_NOT_CLOSED", 1),
    ],
)
def test_mixed_batch_stays_atomic(
    tmp_path: Path, batch: list[dict[str, object]], status: int, code: str, index: int
) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:40], pivot_scale=4).json()["session_id"]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": batch})
    assert resp.status_code == status
    assert _code(resp) == code
    # Issue indexes are positions in the sent batch (INVALID_CANDLE issues carry OHLC codes).
    assert index in {i["index"] for i in resp.json()["detail"]["issues"]}
    _analysis_equals_full(client, sid, 40)
    nxt = client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40]]})
    assert (nxt.status_code, nxt.json()["candle_count"]) == (200, 41)


def test_identical_replay_respects_the_candle_limit_only_for_new_candles(tmp_path: Path) -> None:
    client, _ = _client(tmp_path, max_candles=41)
    sid = _create(client, CANDLES[:40]).json()["session_id"]
    # 2 replayed + 1 new = 41 candles in the session: within the limit.
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": CANDLES[38:41]})
    assert (resp.status_code, resp.json()["candle_count"]) == (200, 41)
    over = client.post(f"/sessions/{sid}/candles", json={"candles": CANDLES[40:42]})
    assert over.status_code == 422
    assert _code(over) == "SESSION_CANDLE_LIMIT"


def test_duplicates_within_a_new_session_are_still_refused(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    resp = _create(client, [CANDLES[0], CANDLES[1], CANDLES[1]])
    assert resp.status_code == 409
    assert _code(resp) == "DUPLICATE_TIMESTAMP"


def test_duplicates_within_an_appended_batch_are_still_refused(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:40]).json()["session_id"]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40], CANDLES[40]]})
    assert resp.status_code == 409
    assert _code(resp) == "DUPLICATE_TIMESTAMP"


def test_broken_order_is_refused_at_creation(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    resp = _create(client, [CANDLES[0], CANDLES[2], CANDLES[1]])
    assert resp.status_code == 409


def test_invalid_ohlc_is_refused(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:40]).json()["session_id"]
    bad = {**CANDLES[40], "high": float(CANDLES[40]["low"]) - 1.0}
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": [bad]})
    assert resp.status_code == 422
    assert _code(resp) == "INVALID_CANDLE"


@pytest.mark.parametrize("interval", ["5x", "", "0m", "1M"])
def test_invalid_interval_is_refused(tmp_path: Path, interval: str) -> None:
    client, _ = _client(tmp_path)
    resp = _create(client, CANDLES[:5], interval=interval)
    assert resp.status_code == 422
    assert _code(resp) == "INVALID_INTERVAL"


def test_empty_candle_lists_are_refused(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    assert _create(client, []).status_code == 422
    sid = _create(client, CANDLES[:5]).json()["session_id"]
    assert client.post(f"/sessions/{sid}/candles", json={"candles": []}).status_code == 422


def test_unknown_session_is_404(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    for resp in (
        client.get("/sessions/nope/analysis"),
        client.post("/sessions/nope/candles", json={"candles": [CANDLES[0]]}),
        client.delete("/sessions/nope"),
    ):
        assert resp.status_code == 404
        assert _code(resp) == "SESSION_NOT_FOUND"


def test_delete_session(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:5]).json()["session_id"]
    assert client.delete(f"/sessions/{sid}").status_code == 204
    assert client.get(f"/sessions/{sid}/analysis").status_code == 404


def test_close_session_with_post(tmp_path: Path) -> None:
    """P24.2: ``POST /sessions/{id}/close`` (navigator.sendBeacon can only POST): 204, no body."""
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:5]).json()["session_id"]
    resp = client.post(f"/sessions/{sid}/close")
    assert resp.status_code == 204
    assert resp.content == b""
    assert client.get(f"/sessions/{sid}/analysis").status_code == 404
    assert client.delete(f"/sessions/{sid}").status_code == 404


def test_close_is_idempotent_and_ignores_unknown_sessions(tmp_path: Path) -> None:
    client, clock = _client(tmp_path, ttl_seconds=60)
    assert client.post("/sessions/nope/close").status_code == 204
    sid = _create(client, CANDLES[:5]).json()["session_id"]
    assert client.post(f"/sessions/{sid}/close").status_code == 204
    assert client.post(f"/sessions/{sid}/close").status_code == 204
    expired = _create(client, CANDLES[:5]).json()["session_id"]
    clock.advance(61)
    assert client.post(f"/sessions/{expired}/close").status_code == 204


def test_close_ignores_a_beacon_body(tmp_path: Path) -> None:
    """sendBeacon may send a text/plain or JSON body; it is ignored."""
    client, _ = _client(tmp_path)
    sid = _create(client, CANDLES[:5]).json()["session_id"]
    resp = client.post(
        f"/sessions/{sid}/close", content=b"bye", headers={"Content-Type": "text/plain"}
    )
    assert resp.status_code == 204
    assert client.get(f"/sessions/{sid}/analysis").status_code == 404


def test_close_frees_the_session_slot(tmp_path: Path) -> None:
    client, _ = _client(tmp_path, max_sessions=1)
    sid = _create(client, CANDLES[:5]).json()["session_id"]
    assert _create(client, CANDLES[:5]).status_code == 429
    client.post(f"/sessions/{sid}/close")
    assert _create(client, CANDLES[:5]).status_code == 201


def test_session_expires_after_ttl_without_access(tmp_path: Path) -> None:
    client, clock = _client(tmp_path, ttl_seconds=60)
    sid = _create(client, CANDLES[:40]).json()["session_id"]
    clock.advance(50)
    assert client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40]]}).status_code == 200
    clock.advance(50)  # 100 s after creation, 50 s after the last access: alive
    assert client.get(f"/sessions/{sid}/analysis").status_code == 200
    clock.advance(61)
    resp = client.get(f"/sessions/{sid}/analysis")
    assert resp.status_code == 404
    assert _code(resp) == "SESSION_NOT_FOUND"


def test_session_count_is_capped(tmp_path: Path) -> None:
    client, clock = _client(tmp_path, max_sessions=2, ttl_seconds=60)
    first = _create(client, CANDLES[:5]).json()["session_id"]
    _create(client, CANDLES[:5])
    resp = _create(client, CANDLES[:5])
    assert resp.status_code == 429
    assert _code(resp) == "SESSION_LIMIT_REACHED"
    client.delete(f"/sessions/{first}")
    assert _create(client, CANDLES[:5]).status_code == 201
    clock.advance(61)  # expired sessions free their slots
    assert _create(client, CANDLES[:5]).status_code == 201


def test_session_candle_count_is_capped(tmp_path: Path) -> None:
    client, _ = _client(tmp_path, max_candles=41)
    assert _create(client, CANDLES[:42]).status_code == 422
    sid = _create(client, CANDLES[:40]).json()["session_id"]
    resp = client.post(f"/sessions/{sid}/candles", json={"candles": CANDLES[40:42]})
    assert resp.status_code == 422
    assert _code(resp) == "SESSION_CANDLE_LIMIT"
    assert client.post(f"/sessions/{sid}/candles", json={"candles": [CANDLES[40]]}).status_code == 200


def test_session_config_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ELLIOTTLENS_SESSION_TTL_SECONDS", "120")
    monkeypatch.setenv("ELLIOTTLENS_MAX_SESSIONS", "3")
    monkeypatch.setenv("ELLIOTTLENS_SESSION_MAX_CANDLES", "500")
    assert SessionConfig.from_env() == SessionConfig(ttl_seconds=120, max_sessions=3, max_candles=500)
    monkeypatch.delenv("ELLIOTTLENS_SESSION_TTL_SECONDS")
    assert SessionConfig.from_env().ttl_seconds == SessionConfig().ttl_seconds
