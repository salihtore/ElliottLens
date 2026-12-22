"""P36.2: range analysis (``POST /analyze`` with ``selection``), schema 1.13.

The margin candles confirm pivots at the selection's edges (R-PIV-1) and are read nowhere else;
the scale is N1 (R-PIV-5); a root triangle is valid and marked ``triangle_4bx`` (R-TRI-2).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.api.app import create_app
from elliottlens.api.models import API_SCHEMA_VERSION, AnalyzeRequest, SelectionOut
from elliottlens.api.selection import MIN_SELECTION_CANDLES
from elliottlens.api.service import run_analysis
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labeling import SQLiteLabelStore
from elliottlens.parser.near_miss import search_near_misses
from elliottlens.pivots import extract_multiscale_pivots
from tests.test_lower_tf_verification import aggregate, lower_candles, path_points

T0 = datetime(2026, 1, 1, tzinfo=UTC)
STEP = 4  # candles per sub-leg
PAD = 40
TRIANGLE = fractal_prices((100.0, 80.0, 96.0, 84.0, 92.0, 86.0), "33333")
IMPULSE = fractal_prices((100.0, 120.0, 110.0, 150.0, 135.0, 160.0), "53535")


def _candles(prices: tuple[float, ...], pad: int = PAD) -> list[dict[str, Any]]:
    """High = low candles on the lines between ``prices``; ``pad`` candles lead in and out."""
    away = 0.3 * (max(prices) - min(prices))
    path = [
        prices[0] + (away if prices[1] > prices[0] else -away),
        *prices,
        prices[-1] + (-away if prices[-1] > prices[-2] else away),
    ]
    steps = [pad, *[STEP] * (len(prices) - 1), pad]
    mids = [path[0]]
    for (a, b), n in zip(pairwise(path), steps, strict=True):
        mids += [a + (b - a) * i / n for i in range(1, n)] + [b]
    return [
        {
            "timestamp": (T0 + timedelta(hours=i)).isoformat(),
            "open": m, "high": m, "low": m, "close": m, "volume": 1.0,
        }
        for i, m in enumerate(mids)
    ]


def _body(
    prices: tuple[float, ...], *, before: int = PAD, after: int = PAD, **extra: Any
) -> dict[str, Any]:
    """The pattern is the selection; ``before``/``after`` margin candles are sent with it."""
    candles = _candles(prices)
    last = PAD + STEP * (len(prices) - 1)
    return {
        "symbol": "SYN",
        "timeframe": "1h",
        "candles": candles[PAD - before : last + after + 1],
        "selection": {
            "start": candles[PAD]["timestamp"], "end": candles[last]["timestamp"],
        },
        "top_k": 10,
        **extra,
    }


def _client(tmp_path: Path) -> TestClient:
    return TestClient(
        create_app(
            store=InMemoryCountStore(), review_store=SQLiteLabelStore(tmp_path / "l.sqlite3")
        )
    )


def _run(body: dict[str, Any]) -> dict[str, Any]:
    return run_analysis(AnalyzeRequest.model_validate(body)).model_dump(mode="json")


def test_counts_live_inside_the_selection_and_bars_start_at_it() -> None:
    body = _body(IMPULSE)
    result = _run(body)
    length = STEP * (len(IMPULSE) - 1) + 1
    assert result["candle_count"] == len(result["candles"]) == length
    assert result["first_timestamp"] == result["candles"][0]["timestamp"]
    assert (result["pivot_scale"], result["pivot_scale_auto"]) == (length // 25, True)
    top = result["ranked_counts"][0]
    assert top["tree"]["structure"] == "impulse"
    # Both ends are the selection's first and last candle.
    assert (top["tree"]["start_pivot_index"], top["tree"]["end_pivot_index"]) == (0, length - 1)
    assert top["in_progress"] is None
    for count in result["ranked_counts"]:
        assert 0 <= count["tree"]["start_pivot_index"] < count["tree"]["end_pivot_index"] < length
    n = result["pivot_scale"]
    assert result["selection"] == {
        "start": result["first_timestamp"],
        "end": result["last_timestamp"],
        "margin_before": PAD,
        "margin_after": PAD,
        "margin_full": 4 * n,
    }


def test_without_a_margin_the_edges_are_no_pivots() -> None:
    """R-PIV-1: this is why the client sends margin candles."""
    length = STEP * (len(IMPULSE) - 1) + 1
    result = _run(_body(IMPULSE, before=0, after=0))
    assert all(p["index"] not in (0, length - 1) for p in result["pivots"])


def test_margin_beyond_4n_and_later_prices_change_nothing() -> None:
    full = _run(_body(IMPULSE))
    n = full["pivot_scale"]
    short = _run(_body(IMPULSE, before=4 * n, after=4 * n))
    for result in (full, short):
        result.pop("count_id")
        result.pop("selection")
    assert full == short


def test_margin_prices_never_invalidate_a_count() -> None:
    """R-DEC-5 reads the selection's candles only: the tail ends at the selection."""
    body = _body(IMPULSE)
    body["candles"][-1] |= {"low": 1.0}  # far below the impulse's start, after the selection
    top = _run(body)["ranked_counts"][0]
    assert top["tree"]["structure"] == "impulse"
    assert (top["invalidated_by_price"], top["end_provisional"]) == (False, False)


def test_an_outer_extreme_does_not_replace_the_selections_end_pivot() -> None:
    """R-PIV-3 runs on the selection's pivots: a higher high outside keeps the inner one."""
    series = [float(p) for p in (5, 4, 3, 2, 3, 4, 5, 4, 3, 2, 3, 4, 5, 6, 5, 4, 3, 2)]
    from elliottlens.data.schema import Candle, OHLCVSeries
    from elliottlens.pivots.multiscale import PivotMargin

    candles = tuple(Candle(T0 + timedelta(hours=i), p, p, p, p, 1.0) for i, p in enumerate(series))
    inner = OHLCVSeries(candles=candles[2:8])
    margin = PivotMargin(before=candles[:2], after=candles[8:])
    level = extract_multiscale_pivots(inner, (2,), margin=margin).at_scale(2)
    assert [(p.index, p.kind) for p in level] == [(1, "L"), (4, "H")]


def test_root_triangle_is_valid_and_marked_only_in_a_range_analysis() -> None:
    """R-TRI-2 exception (P36): ``triangle_4bx``; the same candles without selection give none."""
    body = _body(TRIANGLE)
    ranged = _run(body)
    triangles = [c for c in ranged["ranked_counts"] if c["tree"]["structure"] == "triangle"]
    assert triangles and all(c["possible_role"] == "triangle_4bx" for c in triangles)
    others = [c for c in ranged["ranked_counts"] if c["tree"]["structure"] != "triangle"]
    assert all(c["possible_role"] != "triangle_4bx" for c in others)

    plain = _run({k: v for k, v in body.items() if k != "selection"} | {"pivot_scale": 2})
    assert plain["selection"] is None
    assert all(c["tree"]["structure"] != "triangle" for c in plain["ranked_counts"])


def test_root_triangle_is_no_near_miss_violation_in_a_range_analysis() -> None:
    """A rejected root triangle is not reported with R-TRI-2 (its position is allowed there)."""
    expanding = fractal_prices((100.0, 80.0, 96.0, 76.0, 100.0, 72.0), "33333")
    pivots = {1: pivots_from_prices(expanding)}

    def rules(allow: bool) -> set[str]:
        found = search_near_misses(pivots, max_depth=2, limit=None, allow_root_triangle=allow)
        triangles = [m for m in found.candidates if m.structure.value == "triangle"]
        assert triangles
        return {v.rule_id.value for m in triangles for v in m.violations}

    assert "R-TRI-2" in rules(False)
    assert "R-TRI-2" not in rules(True)


def test_an_explicit_scale_is_kept() -> None:
    result = _run(_body(IMPULSE, pivot_scale=2))
    assert (result["pivot_scale"], result["pivot_scale_auto"]) == (2, False)


# Zigzag 100 -> 140 -> 118 -> 156 over 25 5m candles (P53: the selection is the pattern itself). The
# pullbacks of A and C last 2 minutes, so only the 1m candles show their five sub-waves.
LONG_ZIGZAG = (
    (160, 0), (100, 50),
    (112, 14), (108, 2), (130, 20), (126, 2), (140, 12),
    (126, 10), (133, 5), (118, 10),
    (128, 14), (125, 2), (146, 20), (143, 2), (156, 12),
    (120, 50),
)  # fmt: skip


def _lower_body(**extra: Any) -> dict[str, Any]:
    def rows(candles: Any) -> list[dict[str, Any]]:
        return [
            {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high,
             "low": c.low, "close": c.close, "volume": c.volume}
            for c in candles
        ]

    path = [float(LONG_ZIGZAG[0][0])]
    for (a, _), (b, minutes) in pairwise(LONG_ZIGZAG):
        path += path_points((a, b), minutes)[1:]
    lower = lower_candles(path)
    upper = rows(aggregate(lower, 5))
    return {
        "symbol": "SYN", "timeframe": "5m", "candles": upper, "top_k": 10,
        # P54: the top of 156 is in candle 35, and no end is taken outside the selection.
        "selection": {"start": upper[10]["timestamp"], "end": upper[35]["timestamp"]},
        "lower_interval": "1m", "lower_candles": rows(lower[: len(upper) * 5]),
        **extra,
    }


def test_lower_candles_verify_legs_at_the_smallest_scale() -> None:
    """R-FRC-5: "N/2, N/4, at least 2" gives lower scale 2 for N = 2 as well."""
    body = _lower_body(pivot_scale=2)
    found = _run(body)
    legs = [leg for c in found["ranked_counts"] for leg in c["tree"]["children"]]
    assert any(leg.get("verified_timeframe") == "1m" for leg in legs)
    without = {k: v for k, v in body.items() if not k.startswith("lower")}
    assert all(
        "verified_timeframe" not in leg
        for c in _run(without)["ranked_counts"]
        for leg in c["tree"]["children"]
    )


def test_selection_errors_are_coded(tmp_path: Path) -> None:
    client = _client(tmp_path)
    body = _body(IMPULSE)
    stamps = [c["timestamp"] for c in body["candles"]]

    def code(start: str, end: str) -> tuple[int, Any]:
        response = client.post("/analyze", json=body | {"selection": {"start": start, "end": end}})
        detail = response.json().get("detail")
        return response.status_code, detail["code"] if isinstance(detail, dict) else None

    assert code("2026-01-01T00:30:00Z", stamps[50]) == (422, "SELECTION_INVALID")
    assert code(stamps[50], "2030-01-01T00:00:00Z") == (422, "SELECTION_INVALID")
    assert code(stamps[50], stamps[40]) == (422, "SELECTION_INVALID")
    short = stamps[40 + MIN_SELECTION_CANDLES - 2]
    assert code(stamps[40], short) == (422, "SELECTION_TOO_SHORT")
    assert code(stamps[40], stamps[40 + MIN_SELECTION_CANDLES - 1])[0] == 200


def test_the_smallest_selection_can_hold_a_five_leg_count() -> None:
    """20 candles (human decision P36) are enough: 6 pivots on N = 2 already fit in 8."""
    highs, lows = [0, 3, 6], [1, 4, 7]
    assert max(lows) + 1 == 8 <= MIN_SELECTION_CANDLES == 20
    from elliottlens.data.schema import Candle, OHLCVSeries

    rows = [
        Candle(T0 + timedelta(hours=i), 10.0, 12.0 if i - 2 in highs else 11.0,
               8.0 if i - 2 in lows else 9.0, 10.0, 1.0)
        for i in range(12)
    ]
    level = extract_multiscale_pivots(OHLCVSeries(candles=tuple(rows)), (2,)).at_scale(2)
    assert [(p.index - 2, p.kind) for p in level] == [
        (0, "H"), (1, "L"), (3, "H"), (4, "L"), (6, "H"), (7, "L"),
    ]


def test_count_id_covers_the_selection() -> None:
    body = _body(IMPULSE)
    moved = body | {"selection": body["selection"] | {"end": body["candles"][100]["timestamp"]}}
    ids = {_run(b)["count_id"] for b in (body, moved)}
    assert len(ids) == 2


def test_the_contract_describes_1_13() -> None:
    text = (Path(__file__).parent.parent / "docs/contracts/analysis_api.md").read_text("utf-8")
    assert API_SCHEMA_VERSION == "1.18" and "1.12 → 1.13" in text  # 1.18 (P53) keeps it
    section = text.split("### Aralık analizi (1.13)", 1)[1].split("\n### ", 1)[0]
    terms = ["selection", "SELECTION_INVALID", "SELECTION_TOO_SHORT", "triangle_4bx"]
    for term in (*terms, *SelectionOut.model_fields):
        assert f"`{term}`" in section, term
    assert f"**{MIN_SELECTION_CANDLES} mum**" in section


@pytest.mark.parametrize("job", [False, True])
def test_endpoints_accept_a_selection(tmp_path: Path, job: bool) -> None:
    client = _client(tmp_path)
    if not job:
        response = client.post("/analyze?include_candles=false", json=_body(IMPULSE))
        assert response.status_code == 200
        assert response.json()["candles"] == []
        assert response.json()["selection"]["margin_before"] == PAD
        return
    started = client.post("/analysis-jobs", json=_body(IMPULSE))
    assert started.status_code == 202
