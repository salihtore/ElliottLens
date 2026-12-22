"""Tests for FastAPI POST /analyze endpoint (P6.1)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.pivots import Pivot, PivotHierarchy


def _candles_payload(waypoints: list[tuple[int, float]]) -> list[dict[str, object]]:
    dataset = generate_synthetic_ohlcv(waypoints)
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


def _fractal_waypoints() -> list[tuple[int, float]]:
    """5-3-5-3-5 impulse waypoints (R-FRC-4: every wave has interior pivots) plus a tail."""
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    return [(0, 104.0), *body, (body[-1][0] + 8, 158.0)]


def test_post_analyze_returns_ranked_impulse_count_json() -> None:
    """POST /analyze accepts OHLCV candles and returns deterministic ranked count JSON."""
    client = TestClient(create_app())
    candles = _candles_payload(_fractal_waypoints())

    resp = client.post(
        "/analyze",
        json={
            "symbol": "XRPUSDT",
            "timeframe": "5m",
            "pivot_scale": 4,
            "max_depth": 2,
            "top_k": 3,
            "candles": candles,
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["symbol"] == "XRPUSDT"
    assert body["timeframe"] == "5m"
    assert body["pivot_scale"] == 4
    assert body["analysis_mode"] == "recent"
    assert body["status"] == "counted"
    assert body["fallback_label"] is None
    assert body["total_valid_counts"] >= 1
    assert 1 <= len(body["ranked_counts"]) <= 3
    assert len(body["pivots"]) == 22
    diagnostics = body["diagnostics"]
    assert diagnostics["pivot_counts_by_scale"] == {"4": 22, "8": 10, "16": 4}
    assert set(diagnostics["pivot_counts_by_scale"]) == {"4", "8", "16"}
    assert diagnostics["attempted_groupings"] > 0
    assert isinstance(diagnostics["rejected_by_rule"], list)
    if diagnostics["rejected_by_rule"]:
        assert {"rule_id", "count", "message"} <= diagnostics["rejected_by_rule"][0].keys()
    ranked_end_indices = [count["tree"]["end_pivot_index"] for count in body["ranked_counts"]]
    assert ranked_end_indices == sorted(ranked_end_indices, reverse=True)

    top = body["ranked_counts"][0]
    assert top["rank"] == 1
    assert 0.0 <= top["confidence"] <= 1.0
    assert "invalidation" in top
    assert top["invalidation"]["rule_id"].startswith("R-")
    assert top["tree"]["degree"] == 0
    assert top["tree"]["label"] == "root"
    assert len(top["tree"]["children"]) in {3, 5}
    assert top["tree"]["verified"] is True
    assert all(child["verified"] for child in top["tree"]["children"])
    # R-DEC-5 (P15.2): the tail after the count end is unlabeled.
    assert top["in_progress"] == {
        "start_bar": top["tree"]["end_pivot_index"],
        "end_bar": len(body["candles"]) - 1,
        "direction": "down",
        "start_price": next(
            pivot["price"]
            for pivot in body["pivots"]
            if pivot["index"] == top["tree"]["end_pivot_index"]
        ),
        "current_price": body["candles"][-1]["close"],
        "rule_id": "R-DEC-5",
        # P20.3: lowest low after the High end (the tail runs down to the last bar).
        "tentative_extreme": {
            "bar": len(body["candles"]) - 1,
            "timestamp": body["candles"][-1]["timestamp"],
            "price": min(c["low"] for c in body["candles"][top["tree"]["end_pivot_index"] + 1 :]),
            "kind": "L",
            "rule_id": "R-DEC-5",
        },
        # P22.1: null, the count is not end_provisional (no higher high after its High end).
        "overshoot_extreme": None,
    }
    assert top["end_provisional"] is False


def test_post_analyze_returns_uncertain_fallback_when_no_valid_count() -> None:
    """POST /analyze returns corrective_or_uncertain when pivots are insufficient."""
    client = TestClient(create_app())
    candles = _candles_payload([(0, 100.0), (10, 120.0), (20, 110.0)])

    resp = client.post(
        "/analyze",
        json={
            "pivot_scale": 4,
            "candles": candles,
        },
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "corrective_or_uncertain"
    assert body["fallback_label"] == "düzeltici/belirsiz"
    assert body["ranked_counts"] == []
    assert body["total_valid_counts"] == 0
    assert body["verified_substructures"] == []
    assert body["diagnostics"] == {
        "pivot_counts_by_scale": {"4": 1, "8": 1, "16": 0},
        "attempted_groupings": 0,
        "rejected_by_rule": [],
        # R-FRC-4 (P13.1): verification-only scales below N=4 are N/2 = N/4 -> 2.
        "verification_scales": [2],
    }
    assert body["verification_pivots"] == []


def test_post_analyze_returns_valid_substructures_without_labeling_the_tail(
    monkeypatch,
) -> None:
    """P10.4: a validated internal pattern is returned when the latest suffix has no count."""
    # 5-3-5 zigzag down, then two atomic (base-degree, unverified) legs.
    prices = fractal_prices((157.0, 138.0, 148.0, 128.0), "535") + (150.0, 140.0)
    timestamps = [
        datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=5 * i)
        for i in range(5 * len(prices) + 1)
    ]
    pivots = tuple(
        Pivot(i * 5, timestamps[i * 5], price, "H" if i % 2 == 0 else "L", 1)
        for i, price in enumerate(prices)
    )
    hierarchy = PivotHierarchy(
        scales=(1, 2, 4),
        levels={scale: pivots for scale in (1, 2, 4)},
    )
    monkeypatch.setattr(
        "elliottlens.api.service.extract_multiscale_pivots",
        lambda _series, _scales, **_kwargs: hierarchy,
    )
    client = TestClient(create_app())
    # The candles lie on the lines between the pivots: R-UC-5 reads their wicks (P47).
    path = [
        a + (b - a) * step / 5
        for a, b in zip(prices, (*prices[1:], prices[-1]), strict=True)
        for step in range(5)
    ]
    candles = [
        {
            "timestamp": timestamp.isoformat(),
            "open": price,
            "high": price,
            "low": price,
            "close": price,
            "volume": 0.0,
        }
        for timestamp, price in zip(timestamps, (*path, prices[-1]), strict=True)
    ]

    response = client.post(
        "/analyze",
        json={"pivot_scale": 1, "max_depth": 2, "candles": candles},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["ranked_counts"] == []
    assert body["verified_substructures"]
    assert all(
        node["end_pivot_index"] < len(body["candles"]) - 1
        and len(node["pivot_indices"]) >= 4
        and all(child["verified"] for child in node["children"])
        for node in body["verified_substructures"]
    )


def test_post_analyze_full_mode_is_available() -> None:
    client = TestClient(create_app())
    resp = client.post(
        "/analyze",
        json={
            "analysis_mode": "full",
            "pivot_scale": 4,
            "max_depth": 1,
            "candles": _candles_payload(
                [(0, 115.0), (6, 100.0), (16, 120.0), (26, 107.64), (38, 140.0), (48, 127.64), (60, 147.64), (70, 130.0)]
            ),
        },
    )

    assert resp.status_code == 200
    assert resp.json()["analysis_mode"] == "full"


def test_post_analyze_rejects_corrupted_ohlcv_with_422() -> None:
    """POST /analyze rejects invalid OHLCV (high < close or out-of-order) with HTTP 422."""
    client = TestClient(create_app())
    resp = client.post(
        "/analyze",
        json={
            "candles": [
                {
                    "timestamp": "2025-01-01T00:00:00Z",
                    "open": 100.0,
                    "high": 99.0,  # invalid: high < open
                    "low": 95.0,
                    "close": 100.0,
                    "volume": 10.0,
                }
            ]
        },
    )
    assert resp.status_code == 422
    assert "detail" in resp.json()


def test_post_analyze_is_deterministic() -> None:
    """Identical OHLCV input yields identical ranked_counts across repeated calls."""
    client = TestClient(create_app())
    payload = {
        "symbol": "SOLUSDT",
        "timeframe": "5m",
        "pivot_scale": 4,
        "candles": _candles_payload(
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
        ),
    }

    r1 = client.post("/analyze", json=payload).json()
    r2 = client.post("/analyze", json=payload).json()
    assert r1["ranked_counts"] == r2["ranked_counts"]
    assert r1["pivots"] == r2["pivots"]
