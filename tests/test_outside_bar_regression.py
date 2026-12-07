"""P18.1: outside bars (high and low pivot on one candle, R-PIV-6) never crash the analysis.

Regression data: SOL 1m label CSVs (1545Z, 1830Z) where ``/analyze`` returned 500 with
"Leg must have non-zero price movement" / "Leg end.index (..) must be > start.index (..)".
Cause: the bar -> pivot map of a count scale kept only one pivot of an outside bar (the kind
was lost), and the outside bar's high and low were used as count boundaries on that scale.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from elliottlens.api.app import create_app
from elliottlens.api.models import CandleIn
from elliottlens.api.store import InMemoryCountStore
from elliottlens.data.loader import load_csv
from elliottlens.labeling import SQLiteLabelStore
from elliottlens.parser import RecursiveParser, WaveNode, analyze_pivots, wave_node_to_wave
from elliottlens.parser.recursive import same_bar_high_low_bars
from elliottlens.pivots import Pivot
from elliottlens.validators import check_wave_fractal

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "outside_bars"
SOL_CSVS: tuple[Path, ...] = (
    FIXTURES / "SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv",
    FIXTURES / "SOLUSDT_1m_20261206T1830Z_20261206T1952Z.csv",
)
# The scales of the P17.4 comparison (oto, 10, 15, 20); N=10 hits both former errors
# ("non-zero price movement" on 1545Z, "end.index must be > start.index" on 1830Z).
SCALES: tuple[int | None, ...] = (None, 10, 15, 20)


def _candles(path: Path) -> list[CandleIn]:
    return [
        CandleIn(
            timestamp=c.timestamp,
            open=c.open,
            high=c.high,
            low=c.low,
            close=c.close,
            volume=c.volume,
        )
        for c in load_csv(path)
    ]


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _dict_nodes(data: dict[str, object]) -> Iterator[dict[str, object]]:
    yield data
    for child in data["children"]:  # type: ignore[union-attr]
        yield from _dict_nodes(child)  # type: ignore[arg-type]


def test_fixtures_contain_outside_bars_on_count_scale_10() -> None:
    """The regression CSVs really carry R-PIV-6 outside bars on the count scale N=10."""
    from elliottlens.pivots.multiscale import extract_multiscale_pivots

    for path in SOL_CSVS:
        hierarchy = extract_multiscale_pivots(load_csv(path), (10,))
        assert same_bar_high_low_bars(hierarchy.at_scale(10)), path.name


@pytest.fixture(scope="module")
def analyze_responses(
    tmp_path_factory: pytest.TempPathFactory,
) -> dict[tuple[str, int | None, str], tuple[int, dict[str, object] | str]]:
    """``POST /analyze`` for every regression CSV x N (oto/10/15/20) x mode, computed once."""
    app = create_app(
        store=InMemoryCountStore(),
        review_store=SQLiteLabelStore(tmp_path_factory.mktemp("p18_1") / "labels.sqlite3"),
    )
    client = TestClient(app, raise_server_exceptions=False)
    out: dict[tuple[str, int | None, str], tuple[int, dict[str, object] | str]] = {}
    for path in SOL_CSVS:
        candles = [c.model_dump(mode="json") for c in _candles(path)]
        for scale in SCALES:
            for mode in ("recent", "full"):
                response = client.post(
                    "/analyze",
                    json={"candles": candles, "analysis_mode": mode, "pivot_scale": scale},
                )
                body = response.json() if response.status_code == 200 else response.text[:300]
                out[(path.stem, scale, mode)] = (response.status_code, body)
    return out


def test_analyze_endpoint_returns_200_on_outside_bars(
    analyze_responses: dict[tuple[str, int | None, str], tuple[int, dict[str, object] | str]],
) -> None:
    """``POST /analyze`` answers with a valid response, never 500, for N=oto/10/15/20."""
    assert len(analyze_responses) == len(SOL_CSVS) * len(SCALES) * 2
    for key, (code, body) in analyze_responses.items():
        assert code == 200, (key, body)
        assert isinstance(body, dict)
        assert body["status"] in {"counted", "corrective_or_uncertain"}


def test_no_tree_node_starts_and_ends_on_one_bar(
    analyze_responses: dict[tuple[str, int | None, str], tuple[int, dict[str, object] | str]],
) -> None:
    """No Leg of zero bars: every node's boundary bars strictly increase (R-PIV-6)."""
    counted = 0
    for _, body in analyze_responses.values():
        assert isinstance(body, dict)
        trees = [rc["tree"] for rc in body["ranked_counts"]]  # type: ignore[union-attr]
        trees += list(body["verified_substructures"])  # type: ignore[arg-type]
        counted += len(trees)
        for tree in trees:
            for node in _dict_nodes(tree):
                bars = node["pivot_indices"]
                assert all(a < b for a, b in pairwise(bars)), bars  # type: ignore[arg-type]
    assert counted > 0


# --- Synthetic: the bar -> pivot map keeps kinds --------------------------------------------

T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _p(index: int, price: float, kind: str, scale: int = 10) -> Pivot:
    return Pivot(
        index=index,
        timestamp=T0 + timedelta(minutes=index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=scale,
    )


# Bar 40 is an outside bar on this scale: H 115 and L 104 on one candle (R-PIV-6).
OUTSIDE_SEQUENCE: tuple[Pivot, ...] = (
    _p(0, 100.0, "L"),
    _p(10, 110.0, "H"),
    _p(20, 105.0, "L"),
    _p(30, 112.0, "H"),
    _p(35, 106.0, "L"),
    _p(40, 115.0, "H"),
    _p(40, 104.0, "L"),
    _p(50, 120.0, "H"),
    _p(60, 108.0, "L"),
    _p(70, 125.0, "H"),
    _p(80, 111.0, "L"),
    _p(90, 130.0, "H"),
)


def test_pivots_by_bar_never_maps_an_outside_bar_to_one_kind() -> None:
    """R-PIV-6: an outside bar of the prepared scale is not in the bar -> pivot map."""
    parser = RecursiveParser(max_depth=2)
    parser.prepare(OUTSIDE_SEQUENCE)
    by_bar = parser.pivots_by_bar
    assert 40 not in by_bar
    for pivot in OUTSIDE_SEQUENCE:
        if pivot.index != 40:
            assert by_bar[pivot.index] == pivot


@pytest.mark.parametrize("mode", ["recent", "full"])
def test_parser_never_uses_outside_bar_as_boundary(mode: str) -> None:
    """No count or partial tree places a boundary on the outside bar; fractal check holds."""
    outcome = analyze_pivots(OUTSIDE_SEQUENCE, max_depth=2, mode=mode)  # type: ignore[arg-type]
    by_bar = {p.index: p for p in OUTSIDE_SEQUENCE if p.index != 40}
    for count in (*outcome.counts, *outcome.partial_counts):
        for node in _walk(count):
            assert 40 not in node.pivot_indices
            if node.children:
                assert check_wave_fractal(wave_node_to_wave(node, by_bar)).valid
