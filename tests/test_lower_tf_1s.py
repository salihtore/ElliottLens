"""P26.1: 1s lower timeframe under 1m (R-FRC-5) in the engine, the API, the label format and
the lower timeframe needs list.

The 5m/1m zigzag of ``test_lower_tf_verification`` scaled by 12: 48 one-second candles per
segment, 60 per 1m bar (same shape as 4 per segment, 5 per bar). The 1m bars alone verify no
leg; the 1s candles verify A, B and C (R-FRC-5).
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient
from lower_tf_helpers import aggregate, lower_candles, path_points

from elliottlens.api.app import create_app
from elliottlens.api.models import AnalyzeRequest
from elliottlens.api.service import run_analysis
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labels import load_label_file
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.lower_needs import (
    LOWER_INTERVAL_FOR,
    lower_tf_needs,
    margin_lower_candles,
)
from elliottlens.labels.short_leg import short_legs
from elliottlens.parser.lower_tf import check_intervals

SCALE = 12
PER_BAR = 60
LOWER_1S = lower_candles(
    path_points((130, 100), 20 * SCALE)
    + path_points(
        (100, 112, 104, 128, 120, 140, 128, 134, 118, 130, 124, 146, 140, 156), 4 * SCALE
    )[1:]
    + path_points((156, 126), 30 * SCALE)[1:],
    seconds=1,
)
UPPER_1M = aggregate(LOWER_1S, PER_BAR)
LOWER_IN_BARS = LOWER_1S[: len(UPPER_1M) * PER_BAR]
ZIGZAG_BARS = [4, 8, 10, 14]
N = 3


def _json(candles: Any) -> list[dict[str, Any]]:
    return [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in candles
    ]


def _body(**extra: Any) -> dict[str, Any]:
    return {"symbol": "SYN", "timeframe": "1m", "candles": _json(UPPER_1M), "pivot_scale": N,
            **extra}


def _zigzag_timeframes(response: dict[str, Any]) -> list[list[str | None]]:
    return [
        [leg.get("verified_timeframe") for leg in rc["tree"]["children"]]
        for rc in response["ranked_counts"]
        if rc["tree"]["structure"] == "zigzag" and rc["tree"]["pivot_indices"] == ZIGZAG_BARS
    ]


def _client(tmp_path: Path) -> TestClient:
    def clock() -> datetime:
        return datetime(2027, 1, 1, tzinfo=UTC)  # every candle is closed by then

    return TestClient(
        create_app(
            store=InMemoryCountStore(), sessions=SessionStore(SessionConfig(), clock=clock)
        )
    )


def test_one_second_divides_one_minute() -> None:
    upper, lower = check_intervals("1m", "1s")
    assert (upper.total_seconds(), lower.total_seconds()) == (60, 1)


def test_engine_verifies_the_zigzag_with_one_second_candles() -> None:
    request = AnalyzeRequest.model_validate(_body())
    plain = run_analysis(request).model_dump(mode="json")
    assert _zigzag_timeframes(plain) == []
    lower = run_analysis(
        AnalyzeRequest.model_validate(_body(lower_candles=_json(LOWER_IN_BARS),
                                            lower_interval="1s"))
    ).model_dump(mode="json")
    assert _zigzag_timeframes(lower) == [["1s", "1s", "1s"]]


def test_api_analyze_and_session_accept_one_second(tmp_path: Path) -> None:
    client = _client(tmp_path)
    lower = _json(LOWER_IN_BARS)
    res = client.post("/analyze", json=_body(lower_candles=lower, lower_interval="1s"))
    assert res.status_code == 200, res.text
    assert _zigzag_timeframes(res.json()) == [["1s", "1s", "1s"]]
    created = client.post(
        "/sessions",
        json={"symbol": "SYN", "interval": "1m", "pivot_scale": N, "candles": _json(UPPER_1M),
              "lower_interval": "1s", "lower_candles": lower},
    )
    assert created.status_code == 201, created.text
    session = client.get(f"/sessions/{created.json()['session_id']}/analysis").json()
    assert _zigzag_timeframes(session) == [["1s", "1s", "1s"]]
    assert session["ranked_counts"] == res.json()["ranked_counts"]


# --- label format and needs -----------------------------------------------------------------

STAMP = "%Y%m%dT%H%MZ"


def _csv(candles: Any) -> str:
    rows = ["timestamp,open,high,low,close,volume"]
    rows.extend(
        f"{c.timestamp:%Y-%m-%dT%H:%M:%SZ},{c.open:.8f},{c.high:.8f},{c.low:.8f},"
        f"{c.close:.8f},{c.volume:.8f}"
        for c in candles
    )
    return "\n".join(rows) + "\n"


def _name(interval: str, candles: Any) -> str:
    return f"SYNUSDT_{interval}_{candles[0].timestamp:{STAMP}}_{candles[-1].timestamp:{STAMP}}.csv"


def write_1m_label(tmp_path: Path, *, with_lower: bool) -> Path:
    """A v2.1 label: the zigzag 0 A B C on 1m bars 4, 8, 10, 14 (optionally with 1s CSV)."""
    upper_name = _name("1m", UPPER_1M)
    (tmp_path / upper_name).write_text(_csv(UPPER_1M), encoding="utf-8", newline="")
    pivots = []
    for bar, kind, label in zip(ZIGZAG_BARS, "LHLH", "0ABC", strict=True):
        c = UPPER_1M[bar]
        pivots.append({"time": f"{c.timestamp:%Y-%m-%dT%H:%M:%SZ}",
                       "price": c.high if kind == "H" else c.low, "kind": kind, "label": label})
    doc: dict[str, Any] = {
        "schema_version": 2, "symbol": "SYNUSDT", "interval": "1m", "candles_file": upper_name,
        "labeler": "synthetic", "created_at": "2027-01-01T00:00:00Z",
        "counts": [{"id": "c1", "root_structure": "zigzag", "degree": "minute",
                    "confidence": "mid", "is_primary": True, "parent_id": None,
                    "parent_label": None, "pivots": pivots, "note": ""}],
    }
    if with_lower:
        lower_name = _name("1s", LOWER_IN_BARS)
        (tmp_path / lower_name).write_text(_csv(LOWER_IN_BARS), encoding="utf-8", newline="")
        doc.update(lower_interval="1s", lower_candles_file=lower_name)
    path = tmp_path / upper_name.replace(".csv", ".json")
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_one_minute_label_with_one_second_csv(tmp_path: Path) -> None:
    label_file = load_label_file(write_1m_label(tmp_path, with_lower=True))
    assert label_file.lower is not None and label_file.lower.interval == "1s"
    assert short_legs(label_file, label_file.counts[0]) == ()


def test_one_minute_label_without_lower_csv_has_short_legs(tmp_path: Path) -> None:
    label_file = load_label_file(write_1m_label(tmp_path, with_lower=False))
    legs = short_legs(label_file, label_file.counts[0])
    assert [(leg.label, leg.candles) for leg in legs] == [("A", 5), ("B", 3), ("C", 5)]


def test_needs_map_one_minute_to_one_second(tmp_path: Path) -> None:
    assert LOWER_INTERVAL_FOR["1m"] == "1s"
    label_path = write_1m_label(tmp_path, with_lower=False)
    (label,) = lower_tf_needs(discover_label_set(tmp_path))["labels"]
    assert (label["interval"], label["lower_interval"], label["reason"]) == ("1m", "1s", None)
    # P28.6 (human decision): N/2 lower candles of margin on both sides (auto N of the label).
    pad = label["margin_lower_candles"]
    assert pad == margin_lower_candles(load_label_file(label_path))
    assert 2 <= pad <= PER_BAR
    # P29.4 (human decision): rounded outwards to whole 1m candles, here one on each side.
    first = UPPER_1M[3].timestamp
    last_open = UPPER_1M[15].timestamp + timedelta(seconds=59)
    assert label["start"] == f"{first:%Y-%m-%dT%H:%M:%SZ}"
    assert label["lower_candles"] == (15 - 3 + 1) * PER_BAR
    # File names carry minutes only (contract naming).
    assert label["lower_candles_file"] == f"SYNUSDT_1s_{first:{STAMP}}_{last_open:{STAMP}}.csv"
