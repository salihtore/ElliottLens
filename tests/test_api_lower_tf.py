"""P25.3: lower timeframe candles in the API (R-FRC-5), /health version, POST /labels/check.

Synthetic zigzag of ``tests/test_lower_tf_verification.py``: on 5m its legs are atomic, the 1m
candles verify them. Sessions accept closed lower candles only; the incremental result equals
``run_analysis`` on the same prefixes (upper and lower) at every step.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import elliottlens
from elliottlens.api.app import create_app
from elliottlens.api.models import API_SCHEMA_VERSION, AnalyzeRequest
from elliottlens.api.service import run_analysis
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labeling import SQLiteLabelStore
from tests.test_lower_tf_verification import (
    ZIGZAG_LOWER,
    ZIGZAG_N,
    ZIGZAG_UPPER,
)

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "tests" / "fixtures" / "labels"
LABEL_NAME = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"


def _json(candles):
    return [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in candles
    ]


UPPER = _json(ZIGZAG_UPPER)
# Lower candles inside the analyzed 5m bars only (the trailing remainder has no 5m bar).
LOWER = _json(ZIGZAG_LOWER[: len(ZIGZAG_UPPER) * 5])


class FakeClock:
    def __init__(self, now: datetime) -> None:
        self.now = now

    def __call__(self) -> datetime:
        return self.now


def _client(tmp_path: Path, now: datetime | None = None) -> TestClient:
    clock = FakeClock(now or datetime(2027, 1, 1, tzinfo=UTC))
    app = create_app(
        store=InMemoryCountStore(),
        review_store=SQLiteLabelStore(tmp_path / "labels.sqlite3"),
        sessions=SessionStore(SessionConfig(), clock=clock),
    )
    return TestClient(app)


def _analyze_body(**extra):
    return {"symbol": "SYN", "timeframe": "5m", "candles": UPPER, "pivot_scale": ZIGZAG_N,
            **extra}


def _leg_timeframes(response_json):
    return [
        [leg.get("verified_timeframe") for leg in rc["tree"]["children"]]
        for rc in response_json["ranked_counts"]
    ]


# --- schema and /health ---------------------------------------------------------------------


def test_schema_version_is_1_6_or_later() -> None:
    # 1.6 (P25.3) introduced these fields; 1.7 (P27.2, one-tick lower_warnings) and
    # 1.8 (P31.1, possible_role + the four complex structures) and 1.9 (P32.3, leg sources of
    # /labels/check), 1.10 (P33.4, its counts[]), 1.11 and 1.12 (P35), 1.13 (P36) keep them.
    assert API_SCHEMA_VERSION == "1.14"  # 1.14 (P37.1) keeps it


def test_health_reports_version_and_schema(tmp_path: Path) -> None:
    body = _client(tmp_path).get("/health").json()
    assert body == {
        "status": "ok",
        "version": elliottlens.__version__,
        "api_schema_version": API_SCHEMA_VERSION,
    }


# --- POST /analyze --------------------------------------------------------------------------


def test_analyze_with_lower_candles_marks_verified_timeframe(tmp_path: Path) -> None:
    res = _client(tmp_path).post(
        "/analyze", json=_analyze_body(lower_candles=LOWER, lower_interval="1m")
    )
    assert res.status_code == 200, res.text
    assert ["1m", "1m", "1m"] in _leg_timeframes(res.json())


def test_analyze_without_lower_candles_has_no_verified_timeframe(tmp_path: Path) -> None:
    res = _client(tmp_path).post("/analyze", json=_analyze_body())
    assert res.status_code == 200
    assert "verified_timeframe" not in res.text


@pytest.mark.parametrize(
    ("extra", "code"),
    [
        ({"lower_candles": LOWER}, "LOWER_INTERVAL_INVALID"),
        ({"lower_candles": LOWER, "lower_interval": "2m"}, "LOWER_INTERVAL_NOT_DIVISOR"),
    ],
)
def test_analyze_lower_errors_are_coded(tmp_path: Path, extra, code: str) -> None:
    res = _client(tmp_path).post("/analyze", json=_analyze_body(**extra))
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == code
    assert "R-FRC-5" in res.json()["detail"]["message"]


def test_analyze_inconsistent_lower_candles_is_422(tmp_path: Path) -> None:
    lower = [dict(c) for c in LOWER]
    lower[30]["high"] = lower[30]["high"] + 50.0
    res = _client(tmp_path).post(
        "/analyze", json=_analyze_body(lower_candles=lower, lower_interval="1m")
    )
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "LOWER_CANDLES_INCONSISTENT"


def test_lower_candles_change_the_count_id() -> None:
    plain = AnalyzeRequest.model_validate(_analyze_body())
    with_lower = AnalyzeRequest.model_validate(
        _analyze_body(lower_candles=LOWER, lower_interval="1m")
    )
    assert run_analysis(plain).count_id != run_analysis(with_lower).count_id


# --- sessions -------------------------------------------------------------------------------


def _session(client: TestClient, upper, lower, **extra):
    return client.post(
        "/sessions",
        json={"symbol": "SYN", "interval": "5m", "pivot_scale": ZIGZAG_N, "candles": upper,
              "lower_interval": "1m", "lower_candles": lower, **extra},
    )


def test_session_refuses_unclosed_lower_candles(tmp_path: Path) -> None:
    last_open = datetime.fromisoformat(LOWER[-1]["timestamp"])
    client = _client(tmp_path, now=last_open + timedelta(seconds=30))
    upper = UPPER[: len(UPPER) - 1]  # the last 5m bar is not closed at that time either
    res = _session(client, upper, LOWER)
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "CANDLE_NOT_CLOSED"


def test_session_refuses_lower_candles_with_closed_false(tmp_path: Path) -> None:
    lower = [dict(c) for c in LOWER]
    lower[3]["closed"] = False
    res = _session(_client(tmp_path), UPPER, lower)
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "CANDLE_NOT_CLOSED"


def test_session_lower_interval_must_divide(tmp_path: Path) -> None:
    res = _session(_client(tmp_path), UPPER, LOWER, lower_interval="2m")
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "LOWER_INTERVAL_NOT_DIVISOR"


def test_session_append_of_inconsistent_lower_candles_changes_nothing(tmp_path: Path) -> None:
    client = _client(tmp_path)
    sid = _session(client, UPPER[:8], LOWER[:40]).json()["session_id"]
    bad = [dict(c) for c in LOWER[40:50]]
    bad[2]["low"] = bad[2]["low"] - 30.0
    res = client.post(f"/sessions/{sid}/candles",
                      json={"candles": UPPER[8:10], "lower_candles": bad})
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "LOWER_CANDLES_INCONSISTENT"
    assert client.get(f"/sessions/{sid}/analysis").json()["candle_count"] == 8


def test_session_lower_candles_need_a_lower_interval(tmp_path: Path) -> None:
    client = _client(tmp_path)
    created = client.post(
        "/sessions",
        json={"symbol": "SYN", "interval": "5m", "pivot_scale": ZIGZAG_N, "candles": UPPER[:8]},
    )
    sid = created.json()["session_id"]
    res = client.post(f"/sessions/{sid}/candles",
                      json={"candles": UPPER[8:9], "lower_candles": LOWER[40:45]})
    assert res.status_code == 422
    assert res.json()["detail"]["code"] == "LOWER_INTERVAL_INVALID"


def test_incremental_equals_full_with_lower_candles(tmp_path: Path) -> None:
    """Every step: session analysis == run_analysis on the same upper and lower prefixes."""
    client = _client(tmp_path)
    start = 8
    sid = _session(client, UPPER[:start], LOWER[: start * 5]).json()["session_id"]
    verified_seen = False
    for n in range(start, len(UPPER) + 1):
        if n > start:
            res = client.post(
                f"/sessions/{sid}/candles",
                json={"candles": UPPER[n - 1 : n], "lower_candles": LOWER[(n - 1) * 5 : n * 5]},
            )
            assert res.status_code == 200, res.text
        live = client.get(f"/sessions/{sid}/analysis").json()
        full = run_analysis(
            AnalyzeRequest.model_validate(
                _analyze_body(candles=UPPER[:n], lower_candles=LOWER[: n * 5],
                              lower_interval="1m")
            )
        ).model_dump(mode="json")
        assert {k: v for k, v in live.items() if k != "count_id"} == {
            k: v for k, v in full.items() if k != "count_id"
        }, n
        verified_seen |= ["1m", "1m", "1m"] in _leg_timeframes(live)
    assert verified_seen


def test_session_lower_replay_is_idempotent(tmp_path: Path) -> None:
    client = _client(tmp_path)
    sid = _session(client, UPPER[:8], LOWER[:40]).json()["session_id"]
    body = {"candles": UPPER[8:9], "lower_candles": LOWER[40:45]}
    assert client.post(f"/sessions/{sid}/candles", json=body).status_code == 200
    assert client.post(f"/sessions/{sid}/candles", json=body).status_code == 200
    assert client.get(f"/sessions/{sid}/analysis").json()["candle_count"] == 9


# --- POST /labels/check ---------------------------------------------------------------------


def _label_body(folder: Path) -> dict[str, object]:
    return {
        "label_file": json.loads((folder / f"{LABEL_NAME}.json").read_text(encoding="utf-8")),
        "candles_csv": (folder / f"{LABEL_NAME}.csv").read_text(encoding="utf-8"),
    }


def test_labels_check_reports_import_errors_with_leg_index(tmp_path: Path) -> None:
    res = _client(tmp_path).post("/labels/check", json=_label_body(LABELS / "invalid"))
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["api_schema_version"] == API_SCHEMA_VERSION
    assert body["ok"] is False
    errors = [i for i in body["issues"] if i["severity"] == "error"]
    assert [(i["count_id"], i["label"], i["leg_index"], i["code"]) for i in errors] == [
        ("c1", "1", 0, "LBL-KIND"),
        ("c1", "3", 2, "LBL-TIME"),
    ]
    assert all(i["message"] for i in errors)


def test_labels_check_lists_rule_and_short_leg_warnings(tmp_path: Path) -> None:
    # P35: the R-FRC-3 warnings are the engine's (strict).
    res = _client(tmp_path).post("/labels/check", json={**_label_body(LABELS), "strict": True})
    assert res.status_code == 200, res.text
    body = res.json()
    # P25.4: every leg of the fixture is under 8 candles and the file has no lower CSV, so
    # each leg is an LBL-SHORT-LEG finding; the threshold travels in the response. P35 gate
    # (human decision): a warning, no longer an error.
    assert body["short_leg_min_candles"] == 8
    assert body["ok"] is True
    assert [i for i in body["issues"] if i["severity"] == "error"] == []
    warnings = [i for i in body["issues"] if i["severity"] == "warning"]
    short = [i for i in warnings if i["code"] == "LBL-SHORT-LEG"]
    assert [(i["count_id"], i["label"], i["leg_index"], i["code"]) for i in short] == [
        *(("c1", label, index, "LBL-SHORT-LEG") for index, label in enumerate("12345")),
        *(("c2", label, index, "LBL-SHORT-LEG") for index, label in enumerate("ABC")),
    ]
    # c1 legs 1, 3, 4, 5 are not verified (R-FRC-3): leg indexes 0, 2, 3, 4.
    c1 = {(i["leg_index"], i["code"]) for i in warnings if i["count_id"] == "c1"}
    assert {(0, "R-FRC-3"), (2, "R-FRC-3"), (3, "R-FRC-3"), (4, "R-FRC-3")} <= c1


def test_labels_check_is_deterministic(tmp_path: Path) -> None:
    client = _client(tmp_path)
    a = client.post("/labels/check", json=_label_body(LABELS)).json()
    b = client.post("/labels/check", json=_label_body(LABELS)).json()
    assert a == b


def test_labels_check_rejects_unsafe_candles_file_names(tmp_path: Path) -> None:
    body = _label_body(LABELS)
    body["label_file"]["candles_file"] = "../../etc/passwd"  # type: ignore[index]
    res = _client(tmp_path).post("/labels/check", json=body)
    assert res.status_code == 200
    assert res.json()["ok"] is False
    assert {i["code"] for i in res.json()["issues"]} <= {"LBL-SCHEMA", "LBL-CANDLES"}
