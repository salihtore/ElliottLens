"""P11.1 / R-DEC-6: valid counts are ranked by coverage first (widest valid structure), then
score; shorter sub-ranges remain as alternatives.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.data.loader import load_csv
from elliottlens.parser import analyze_pivots
from elliottlens.scoring import rank_counts

ROOT = Path(__file__).resolve().parent.parent
REAL_XRP_CANDIDATES: tuple[Path, ...] = (
    ROOT / "data" / "xrpusdt_5m.csv",
    ROOT / "data" / "xrp_c_5m.csv",
)

# Impulse 100 -> 150 whose legs carry 5-3-5-3-5 internal structure.
IMPULSE = pivots_from_prices(
    fractal_prices((100.0, 120.0, 110.0, 140.0, 130.0, 150.0), "53535")
)


def _coverage(start: int, end: int) -> int:
    return end - start


def test_recent_mode_keeps_short_suffixes_as_alternatives() -> None:
    """R-DEC-6: recent mode returns every valid suffix ending at the last pivot, not only the
    shortest one."""
    outcome = analyze_pivots(IMPULSE, mode="recent", max_depth=2)
    starts = {c.start_pivot_index for c in outcome.counts}
    assert IMPULSE[0].index in starts  # the full impulse
    assert len(starts) > 1  # and shorter sub-ranges as alternatives
    assert all(c.end_pivot_index == IMPULSE[-1].index for c in outcome.counts)


def test_rank_one_is_the_widest_valid_structure() -> None:
    """R-DEC-6: #1 covers the widest range; ties broken by score."""
    outcome = analyze_pivots(IMPULSE, mode="recent", max_depth=2)
    ranked = rank_counts(outcome, IMPULSE, top_k=10)
    coverages = [
        _coverage(r.count.start_pivot_index, r.count.end_pivot_index) for r in ranked.ranked_counts
    ]
    assert coverages[0] == max(
        _coverage(c.start_pivot_index, c.end_pivot_index) for c in outcome.counts
    )
    assert coverages == sorted(coverages, reverse=True)
    for prev, cur in zip(ranked.ranked_counts, ranked.ranked_counts[1:], strict=False):
        prev_cov = _coverage(prev.count.start_pivot_index, prev.count.end_pivot_index)
        cur_cov = _coverage(cur.count.start_pivot_index, cur.count.end_pivot_index)
        if prev_cov == cur_cov:
            assert prev.confidence >= cur.confidence


def _real_xrp_csv() -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    candidates = (Path(env),) if env else REAL_XRP_CANDIDATES
    return next((p for p in candidates if p.is_file()), None)


@pytest.mark.parametrize("pivot_scale", [10, 15])
@pytest.mark.parametrize("mode", ["recent", "full"])
def test_real_xrp_rank_one_is_the_widest_valid_count(pivot_scale: int, mode: str) -> None:
    """Acceptance on real XRP 5m data (git-ignored ``data/``; skipped when absent)."""
    csv_path = _real_xrp_csv()
    if csv_path is None:
        pytest.skip("Real XRP 5m CSV not found (set ELLIOTTLENS_XRP_CSV or add data/).")
    series = load_csv(csv_path)
    candles = [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in series
    ]
    resp = run_analysis(
        AnalyzeRequest(
            candles=candles,
            pivot_scale=pivot_scale,
            analysis_mode=mode,  # type: ignore[arg-type]
            check_gaps=False,
            top_k=10,
        )
    )
    if not resp.ranked_counts:
        assert resp.total_valid_counts == 0
        return
    coverages = [
        (rc.invalidated_by_price, -(rc.tree["end_pivot_index"] - rc.tree["start_pivot_index"]))
        for rc in resp.ranked_counts
    ]
    assert coverages == sorted(coverages)
    assert resp.ranked_counts[0].rank == 1
