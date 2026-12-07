"""P20.4: LRU cache of structural analyses shared by the live sessions.

Key: (symbol, interval, N, analysis options, sha256 of the candle content up to the last
confirmed count pivot) plus the structural ``levels_signature`` (a pivot before the last one
can depend on later candles, so the content digest alone is not exact). The memory limit is
configurable (size estimated from the pickled entry); least recently used entries go first.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app
from elliottlens.api.cache import StructureCache, content_digest
from elliottlens.api.incremental import (
    IncrementalAnalyzer,
    new_structure_cache,
    structure_size,
)
from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.api.store import InMemoryCountStore
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.labeling import SQLiteLabelStore


def _candles() -> list[CandleIn]:
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    body = [(8 + 6 * i, price) for i, price in enumerate(prices)]
    waypoints = [(0, 104.0), *body, (body[-1][0] + 8, 158.0)]
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in generate_synthetic_ohlcv(waypoints).series
    ]


CANDLES = _candles()


def _analyzer(cache: StructureCache, symbol: str = "X", pivot_scale: int = 4) -> IncrementalAnalyzer:
    return IncrementalAnalyzer(
        symbol=symbol, interval="5m", pivot_scale=pivot_scale, top_k=10, cache=cache
    )


def test_lru_evicts_least_recently_used_within_the_byte_limit() -> None:
    cache: StructureCache[str] = StructureCache(max_bytes=250, size_of=lambda value: len(value))
    cache.put("a", "x" * 100)
    cache.put("b", "y" * 100)
    assert cache.get("a") == "x" * 100  # "a" is now the most recent
    cache.put("c", "z" * 100)  # over 250 bytes: "b" (least recent) goes
    assert cache.get("b") is None
    assert cache.get("a") is not None and cache.get("c") is not None
    assert cache.bytes_used == 200
    assert (cache.hits, cache.misses) == (3, 1)


def test_entry_larger_than_the_limit_is_not_stored() -> None:
    cache: StructureCache[str] = StructureCache(max_bytes=50, size_of=lambda value: len(value))
    cache.put("big", "x" * 51)
    assert cache.get("big") is None
    assert len(cache) == 0


def test_content_digest_covers_only_candles_up_to_the_bar() -> None:
    changed = [*CANDLES[:40], CANDLES[40].model_copy(update={"close": CANDLES[40].close + 0.5})]
    assert content_digest(CANDLES, 39) == content_digest(changed, 39)
    assert content_digest(CANDLES, 40) != content_digest(changed, 40)


def test_second_analyzer_reuses_the_cached_structure() -> None:
    cache = new_structure_cache(64 * 1024 * 1024)
    first, second = _analyzer(cache), _analyzer(cache)
    for end in range(40, len(CANDLES) + 1, 7):
        first.analyze(CANDLES[:end])
    computed = first.stats.full_analyses
    assert computed >= 2
    for end in range(40, len(CANDLES) + 1, 7):
        got = second.analyze(CANDLES[:end])
        want = run_analysis(
            AnalyzeRequest(candles=CANDLES[:end], symbol="X", timeframe="5m", pivot_scale=4, top_k=10)
        )
        assert got == want
    assert second.stats.full_analyses == 0
    assert second.stats.cache_hits == computed


def test_key_separates_symbol_scale_and_content() -> None:
    cache = new_structure_cache(64 * 1024 * 1024)
    _analyzer(cache).analyze(CANDLES)
    other_symbol = _analyzer(cache, symbol="Y")
    other_symbol.analyze(CANDLES)
    assert other_symbol.stats.cache_hits == 0
    other_scale = _analyzer(cache, pivot_scale=5)
    other_scale.analyze(CANDLES)
    assert other_scale.stats.cache_hits == 0
    shifted = [c.model_copy(update={"high": c.high + 1, "low": c.low + 1, "open": c.open + 1,
                                    "close": c.close + 1}) for c in CANDLES]
    other_content = _analyzer(cache)
    other_content.analyze(shifted)
    assert other_content.stats.cache_hits == 0


def test_sessions_share_the_cache(tmp_path: Path) -> None:
    cache = new_structure_cache(64 * 1024 * 1024)
    sessions = SessionStore(SessionConfig(), cache=cache)
    client = TestClient(
        create_app(
            store=InMemoryCountStore(),
            review_store=SQLiteLabelStore(tmp_path / "labels.sqlite3"),
            sessions=sessions,
        )
    )
    payload = {
        "symbol": "XRPUSDT",
        "interval": "5m",
        "pivot_scale": 4,
        "candles": [c.model_dump(mode="json") for c in CANDLES],
    }
    a = client.post("/sessions", json=payload).json()["session_id"]
    b = client.post("/sessions", json=payload).json()["session_id"]
    first = client.get(f"/sessions/{a}/analysis").json()
    hits = cache.hits
    second = client.get(f"/sessions/{b}/analysis").json()
    assert first == second
    assert cache.hits == hits + 1


def test_cache_limit_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ELLIOTTLENS_CACHE_MAX_MB", "12")
    assert StructureCache.from_env().max_bytes == 12 * 1024 * 1024
    assert new_structure_cache().max_bytes == 12 * 1024 * 1024
    assert SessionStore(SessionConfig()).cache.max_bytes == 12 * 1024 * 1024
    monkeypatch.delenv("ELLIOTTLENS_CACHE_MAX_MB")
    assert StructureCache.from_env().max_bytes == StructureCache().max_bytes


def test_structure_size_is_a_positive_estimate() -> None:
    cache = new_structure_cache(64 * 1024 * 1024)
    _analyzer(cache).analyze(CANDLES)
    assert len(cache) == 1
    assert cache.bytes_used > 0
    (structure,) = (value for value, _ in cache._entries.values())
    assert cache.bytes_used == structure_size(structure)
