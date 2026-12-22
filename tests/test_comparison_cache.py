"""P19.6: analyses of the gold comparison come from one process-wide cache keyed by candle
content, N, mode and depth — a re-loaded gold set or a second caller (report, baseline,
regression test) does not run an analysis again. Results are identical to a fresh cache.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from elliottlens.labels import compare
from elliottlens.labels.compare import (
    ComparisonCache,
    compare_gold_set,
    compare_gold_set_at_label_scale,
    shared_comparison_cache,
)
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.label_scale import label_scales
from elliottlens.labels.regression import baseline_comparisons

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"


@pytest.fixture()
def counted(monkeypatch):  # type: ignore[no-untyped-def]
    calls: list[tuple[int | None, str]] = []
    real = compare._analyze

    # P25.4: ``_analyze`` also takes the R-FRC-5 lower candles (None for these fixtures); P47:
    # and whether R-UC-5 is applied.
    def spy(series, pivot_scale, mode, max_depth, lower=None, wave_ends=True):  # type: ignore[no-untyped-def]
        calls.append((pivot_scale, mode))
        return real(series, pivot_scale, mode, max_depth, lower, wave_ends)

    monkeypatch.setattr(compare, "_analyze", spy)
    return calls


def test_cache_is_keyed_by_candle_content(counted) -> None:  # type: ignore[no-untyped-def]
    cache = ComparisonCache()
    first = compare_gold_set(discover_label_set(FIXTURES), scales=(4,), cache=cache)
    runs = len(counted)
    assert runs == 2  # one file, one N, two modes
    again = compare_gold_set(discover_label_set(FIXTURES), scales=(4,), cache=cache)
    assert len(counted) == runs  # re-loaded set: same candles, no new analysis
    assert again == first


def test_label_scale_rows_reuse_the_per_n_analyses(counted) -> None:  # type: ignore[no-untyped-def]
    gold = discover_label_set(FIXTURES)
    scales = label_scales(gold)
    cache = ComparisonCache()
    compare_gold_set(gold, scales=tuple(sorted({s.n for s in scales.values() if s.n})), cache=cache)
    runs = len(counted)
    compare_gold_set_at_label_scale(discover_label_set(FIXTURES), scales, cache=cache)
    assert len(counted) == runs


def test_default_cache_is_shared_and_gives_fresh_results(counted) -> None:  # type: ignore[no-untyped-def]
    assert shared_comparison_cache() is shared_comparison_cache()
    fresh = baseline_comparisons(discover_label_set(FIXTURES), cache=ComparisonCache())
    baseline_comparisons(discover_label_set(FIXTURES))  # fills the shared cache
    runs = len(counted)
    shared = baseline_comparisons(discover_label_set(FIXTURES))
    assert len(counted) == runs
    assert shared.rows == fresh.rows
    assert shared.label_rows == fresh.label_rows
