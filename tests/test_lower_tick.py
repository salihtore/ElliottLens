"""P27.2: lower timeframe consistency with a one-tick data tolerance.

The consistency check of the lower candles (an analyzed bar's high/low against its lower
candles' extremes, R-FRC-5 input) allows a difference of at most one price tick. This is a
data consistency check, not an Elliott rule (``docs/elliott_rules.md`` is unchanged; pivot
prices are still measured on the analyzed wicks, R-MEAS-1). The tick comes from the prices'
decimal places (trailing zeros dropped: ``5.41000000`` has 2). A one-tick difference is a
warning (engine/API ``LOWER_CANDLES_TICK``, label files ``LBL-LOWER-TICK``); more is still the
``LOWER_CANDLES_INCONSISTENT`` error. Engine, import and ``/labels/check`` share the check.
"""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from elliottlens.api.app import create_app
from elliottlens.api.models import API_SCHEMA_VERSION, AnalyzeRequest
from elliottlens.api.service import run_analysis
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.api.store import InMemoryCountStore
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.labeling import SQLiteLabelStore
from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.check import check_label_file
from elliottlens.parser.lower_tf import (
    LOWER_CANDLES_INCONSISTENT,
    LOWER_CANDLES_TICK,
    LOWER_TICK_TOLERANCE,
    LowerTimeframeError,
    align_candles,
    check_lower_candles,
    price_tick,
)
from tests.test_lower_tf_verification import ZIGZAG_LOWER, ZIGZAG_N, ZIGZAG_UPPER

ROOT = Path(__file__).resolve().parent.parent
T0 = datetime(2026, 1, 1, tzinfo=UTC)
BAR = 6  # an analyzed 5m bar of the zigzag; its 1m candles are 30..34
TICK = 0.01  # the zigzag prices have at most 2 decimals


def _candle(minute: int, high: float, low: float) -> Candle:
    from datetime import timedelta

    return Candle(T0 + timedelta(minutes=minute), low, high, low, low, 1.0)


def _series(candles: tuple[Candle, ...], timeframe: str) -> OHLCVSeries:
    return OHLCVSeries(candles=candles, symbol="SYN", timeframe=timeframe)


def _top(lower: tuple[Candle, ...], bar: int) -> int:
    """Index of the lower candle holding bar ``bar``'s high."""
    chunk = range(bar * 5, bar * 5 + 5)
    return max(chunk, key=lambda i: (lower[i].high, -i))


def _shifted_lower(ticks: int, side: str = "high") -> tuple[Candle, ...]:
    lower = list(ZIGZAG_LOWER[: len(ZIGZAG_UPPER) * 5])
    if side == "high":
        i = _top(tuple(lower), BAR)
        lower[i] = replace(lower[i], high=round(lower[i].high + ticks * TICK, 2))
    else:
        chunk = range(BAR * 5, BAR * 5 + 5)
        i = min(chunk, key=lambda j: (lower[j].low, j))
        lower[i] = replace(lower[i], low=round(lower[i].low - ticks * TICK, 2))
    return tuple(lower)


# --- tick -----------------------------------------------------------------------------------


def test_tolerance_is_one_tick() -> None:
    assert LOWER_TICK_TOLERANCE == 1


@pytest.mark.parametrize(
    ("prices", "tick"),
    [
        ((5.41, 5.456, 5.358), Decimal("0.001")),  # CSV "5.45600000": trailing zeros dropped
        ((62.89, 63.0, 62.88), Decimal("0.01")),
        ((63.0, 64.0), Decimal(1)),
        ((0.00001234, 1.5), Decimal("0.00000001")),  # repr "1.234e-05"
    ],
)
def test_price_tick_from_decimal_places(prices: tuple[float, ...], tick: Decimal) -> None:
    candles = tuple(_candle(i, p, p) for i, p in enumerate(prices))
    assert price_tick(_series(candles, "1m")) == tick


def test_price_tick_is_the_finest_of_both_series() -> None:
    upper = _series((_candle(0, 10.5, 10.0),), "5m")
    lower = _series((_candle(0, 10.5, 10.25),), "1m")
    assert price_tick(upper, lower) == Decimal("0.01")


# --- the shared check -----------------------------------------------------------------------


def test_exact_lower_data_has_no_tick_findings() -> None:
    result = check_lower_candles(_series(ZIGZAG_UPPER, "5m"), _series(_shifted_lower(0), "1m"))
    assert result.tick == Decimal("0.01")
    assert result.tick_mismatches == ()


@pytest.mark.parametrize("side", ["high", "low"])
def test_one_tick_is_a_warning(side: str) -> None:
    upper = _series(ZIGZAG_UPPER, "5m")
    result = check_lower_candles(upper, _series(_shifted_lower(1, side), "1m"))
    (m,) = result.tick_mismatches
    assert (m.bar, m.side, m.code) == (BAR, side, LOWER_CANDLES_TICK)
    assert m.timestamp == ZIGZAG_UPPER[BAR].timestamp
    assert m.price == getattr(ZIGZAG_UPPER[BAR], side)
    assert abs(m.lower_price - m.price) == pytest.approx(TICK)
    assert m.tick == Decimal("0.01")
    assert "1 tick" in m.message and "R-FRC-5" in m.message
    # The alignment (each bar's lower candle range) is the same as for exact data.
    exact = check_lower_candles(upper, _series(_shifted_lower(0), "1m"))
    assert result.bar_ranges == exact.bar_ranges


@pytest.mark.parametrize("side", ["high", "low"])
def test_more_than_one_tick_is_still_an_error(side: str) -> None:
    with pytest.raises(LowerTimeframeError) as info:
        check_lower_candles(_series(ZIGZAG_UPPER, "5m"), _series(_shifted_lower(2, side), "1m"))
    assert info.value.code == LOWER_CANDLES_INCONSISTENT
    assert "tick" in info.value.message


def test_align_candles_applies_the_same_tolerance() -> None:
    upper = _series(ZIGZAG_UPPER, "5m")
    kept, ranges = align_candles(upper, _series(_shifted_lower(1), "1m"), "1m")
    assert len(kept) == len(ZIGZAG_UPPER) * 5 and ranges[BAR] == (30, 35)
    with pytest.raises(LowerTimeframeError):
        align_candles(upper, _series(_shifted_lower(2), "1m"), "1m")


# --- engine and API -------------------------------------------------------------------------


def _json(candles: tuple[Candle, ...]) -> list[dict[str, object]]:
    return [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in candles
    ]


def _body(lower: tuple[Candle, ...] | None, upper: tuple[Candle, ...] = ZIGZAG_UPPER):
    body: dict[str, object] = {
        "symbol": "SYN", "timeframe": "5m", "candles": _json(upper), "pivot_scale": ZIGZAG_N
    }
    if lower is not None:
        body.update(lower_candles=_json(lower), lower_interval="1m")
    return body


def _client(tmp_path: Path) -> TestClient:
    return TestClient(
        create_app(
            store=InMemoryCountStore(),
            review_store=SQLiteLabelStore(tmp_path / "labels.sqlite3"),
            sessions=SessionStore(SessionConfig(), clock=lambda: datetime(2027, 1, 1, tzinfo=UTC)),
        )
    )


def test_schema_version_is_1_7_or_later() -> None:
    # 1.7 (P27.2) introduced lower_warnings; 1.8 (P31.1), 1.9 (P32.3), 1.10 (P33.4) and
    # 1.11, 1.12 (P35), 1.13 (P36) keep it.
    assert API_SCHEMA_VERSION == "1.14"  # 1.14 (P37.1) keeps it


def test_run_analysis_reports_one_tick_as_lower_warning() -> None:
    response = run_analysis(AnalyzeRequest.model_validate(_body(_shifted_lower(1))))
    (warning,) = response.lower_warnings
    assert (warning.code, warning.bar, warning.side) == (LOWER_CANDLES_TICK, BAR, "high")
    assert warning.tick == pytest.approx(TICK)
    exact = run_analysis(AnalyzeRequest.model_validate(_body(_shifted_lower(0))))
    assert exact.lower_warnings == []
    # The analyzed candles and their pivots are untouched (R-MEAS-1 on the analyzed wicks).
    # The lower candles are used as given, so R-FRC-5 may read them differently (here one
    # more count is verified): the tolerance only decides that they are accepted.
    assert response.pivots == exact.pivots
    assert response.candles == exact.candles


def test_without_lower_candles_there_are_no_lower_warnings() -> None:
    assert run_analysis(AnalyzeRequest.model_validate(_body(None))).lower_warnings == []


def test_analyze_endpoint_one_tick_200_two_ticks_422(tmp_path: Path) -> None:
    client = _client(tmp_path)
    ok = client.post("/analyze", json=_body(_shifted_lower(1)))
    assert ok.status_code == 200, ok.text
    assert [w["code"] for w in ok.json()["lower_warnings"]] == [LOWER_CANDLES_TICK]
    bad = client.post("/analyze", json=_body(_shifted_lower(2)))
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == LOWER_CANDLES_INCONSISTENT


def test_session_accepts_one_tick_and_incremental_equals_full(tmp_path: Path) -> None:
    client = _client(tmp_path)
    lower = _shifted_lower(1)
    start = 4
    created = client.post(
        "/sessions",
        json={"symbol": "SYN", "interval": "5m", "pivot_scale": ZIGZAG_N,
              "candles": _json(ZIGZAG_UPPER[:start]), "lower_interval": "1m",
              "lower_candles": _json(lower[: start * 5])},
    )
    assert created.status_code == 201, created.text
    sid = created.json()["session_id"]
    for n in range(start + 1, len(ZIGZAG_UPPER) + 1):
        res = client.post(
            f"/sessions/{sid}/candles",
            json={"candles": _json(ZIGZAG_UPPER[n - 1 : n]),
                  "lower_candles": _json(lower[(n - 1) * 5 : n * 5])},
        )
        assert res.status_code == 200, res.text
        live = client.get(f"/sessions/{sid}/analysis").json()
        full = run_analysis(
            AnalyzeRequest.model_validate(_body(lower[: n * 5], ZIGZAG_UPPER[:n]))
        ).model_dump(mode="json")
        live.pop("count_id")
        full.pop("count_id")
        assert live == full, n
        assert bool(live["lower_warnings"]) == (n > BAR), n


# --- contracts -------------------------------------------------------------------------------


def test_label_contract_describes_the_tick_tolerance() -> None:
    text = (ROOT / "docs" / "contracts" / "label_format.md").read_text(encoding="utf-8")
    for term in ("`LBL-LOWER-TICK`", "1 tick", "sondaki sıfırlar", "Elliott kuralı değil"):
        assert term in text, term
    assert "tolerans yok" not in text


def test_tick_tolerance_is_no_rule_id() -> None:
    rules = (ROOT / "docs" / "elliott_rules.md").read_text(encoding="utf-8")
    for code in ("LBL-LOWER-TICK", LOWER_CANDLES_TICK):
        assert code not in rules


# --- label files and /labels/check ----------------------------------------------------------


def _write_label(tmp_path: Path, ticks: int) -> Path:
    """The P25.4 synthetic v2.1 label (1h + 15m) with bar 8's 15m high moved by ``ticks``.

    The fixture's 1h prices use 8 decimals (``103.83333333``), so its tick is 1e-8.
    """
    from tests.test_label_lower_tf import GOOD_POSITIONS, LOWER_NAME, write_label

    path = write_label(tmp_path, GOOD_POSITIONS)
    lines = (tmp_path / LOWER_NAME).read_text(encoding="utf-8").splitlines()
    header, rows = lines[0], [row.split(",") for row in lines[1:]]
    tick = Decimal("0.00000001")
    chunk = rows[8 * 4 : 8 * 4 + 4]  # bar 8's four 15m candles
    top = max(chunk, key=lambda r: Decimal(r[2]))
    top[2] = f"{Decimal(top[2]) + ticks * tick:.8f}"
    text = "\n".join([header, *(",".join(r) for r in rows)]) + "\n"
    (tmp_path / LOWER_NAME).write_text(text, encoding="utf-8", newline="")
    return path


def test_label_one_tick_imports_with_a_warning(tmp_path: Path) -> None:
    path = _write_label(tmp_path, 1)
    label_file = load_label_file(path)
    assert label_file.lower_series is not None
    (warning,) = [w for w in label_file.warnings if w.code == "LBL-LOWER-TICK"]
    assert LOWER_CANDLES_TICK in warning.message
    assert validate_label_file(path) == ()


def test_label_two_ticks_is_an_import_error(tmp_path: Path) -> None:
    issues = validate_label_file(_write_label(tmp_path, 2))
    assert [i.code for i in issues] == ["LBL-LOWER"]
    assert LOWER_CANDLES_INCONSISTENT in issues[0].message


def test_label_check_lists_the_tick_warning(tmp_path: Path) -> None:
    result = check_label_file(_write_label(tmp_path, 1))
    ticks = [i for i in result.items if i.code == "LBL-LOWER-TICK"]
    assert [i.severity for i in ticks] == ["warning"]
    assert "LBL-LOWER-TICK" not in [i.code for i in result.items if i.severity == "error"]


def test_labels_check_endpoint_lists_the_tick_warning(tmp_path: Path) -> None:
    from tests.test_label_lower_tf import LOWER_NAME, STEM

    path = _write_label(tmp_path, 1)
    body = {
        "label_file": json.loads(path.read_text(encoding="utf-8")),
        "candles_csv": (tmp_path / f"{STEM}.csv").read_text(encoding="utf-8"),
        "lower_candles_csv": (tmp_path / LOWER_NAME).read_text(encoding="utf-8"),
    }
    res = _client(tmp_path).post("/labels/check", json=body)
    assert res.status_code == 200, res.text
    ticks = [i for i in res.json()["issues"] if i["code"] == "LBL-LOWER-TICK"]
    assert [i["severity"] for i in ticks] == ["warning"]
