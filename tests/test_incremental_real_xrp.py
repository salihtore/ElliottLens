"""P20.2 on real data: incremental = full analysis on XRP 5m (sampled steps).

Own file so ``--dist loadfile`` runs it on its own xdist worker. Candles 300..360 (verify time
budget): every step runs incrementally; the full analysis is compared on every step of the
first 20 and then every 5th step. The every-step comparison of the whole replay (300..1000)
is in ``scripts/live_replay.py`` (P20.5).

P24.4: at every step, every ``ranked_counts[].tree`` pivot bar is in ``pivots`` ∪
``verification_pivots`` (contract guarantee for clients without candles).

P24.5: a short live replay over HTTP (300..340): ``SessionOut.structure_changed`` of every
append equals the steps with a new pivot (the parser ran).

P22.4: marked ``slow`` (~20–27 s): left out of the default ``scripts/verify.py`` and run by
``scripts/verify.py --full``, which is required at every phase gate.
"""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from api_invariants import missing_tree_pivots, tree_bars
from session_replay import replay_flags, session_client

from elliottlens.api.incremental import IncrementalAnalyzer
from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.data.loader import load_ohlcv

ROOT = Path(__file__).resolve().parent.parent
XRP = ROOT / "data" / "xrpusdt_5m.csv"
TOP_K = 10

pytestmark = pytest.mark.slow


def test_real_xrp_incremental_equals_full_analysis_on_sampled_steps() -> None:
    if not XRP.is_file():
        pytest.skip("data/xrpusdt_5m.csv not present (data/ is git-ignored).")
    candles = [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in load_ohlcv(XRP)
    ]
    analyzer = IncrementalAnalyzer(symbol="X", interval="5m", pivot_scale=None, top_k=TOP_K)
    referenced = 0
    for end in range(300, 361):
        got = analyzer.analyze(candles[:end])
        # P24.4: every tree pivot bar is in pivots ∪ verification_pivots, at every step.
        assert missing_tree_pivots(got) == set(), f"step {end}"
        referenced += bool(tree_bars(got))
        if end < 320 or end % 5 == 0:
            want = run_analysis(
                AnalyzeRequest(candles=candles[:end], symbol="X", timeframe="5m", top_k=TOP_K)
            )
            assert got.model_dump(mode="json") == want.model_dump(mode="json"), f"step {end}"
    assert analyzer.stats.incremental_updates > analyzer.stats.full_analyses
    assert referenced >= 10


def _xrp_candles(count: int) -> list[CandleIn]:
    if not XRP.is_file():
        pytest.skip("data/xrpusdt_5m.csv not present (data/ is git-ignored).")
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in load_ohlcv(XRP)
    ][:count]


def test_real_xrp_structure_changed_matches_the_new_pivot_steps(tmp_path: Path) -> None:
    """P24.5: XRP 5m short live replay (300..340, N auto) over HTTP: ``structure_changed`` of
    every append equals "the next analysis ran the parser" of an independent analyzer."""
    candles = _xrp_candles(340)
    client = session_client(tmp_path, candles[-1].timestamp + timedelta(days=1))
    rows = replay_flags(client, candles, 300, "auto")
    assert [(end, flag) for end, flag, _ in rows] == [(end, parsed) for end, _, parsed in rows]
    assert any(flag for _, flag, _ in rows)
    assert not all(flag for _, flag, _ in rows)
