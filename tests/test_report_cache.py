"""P16.4: ``levels_for`` / ``rank_all_counts`` memoization in scripts/diagnosis_report.py.

Both are pure functions of the series, N and the parser switches that change the search
(``KIND_MISMATCH_PRUNING``, ``FINER_SCALE_DESCENT``); the cache key holds all of them, so a
switched run is never served from a run with the other setting.
"""

from __future__ import annotations

import json

from fractal_fixtures import fractal_prices
from script_loader import load_script

from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.parser.schema import wave_node_to_dict

dr = load_script("diagnosis_report")


def _series():  # type: ignore[no-untyped-def]
    prices = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")
    waypoints = [(0, 104.0), *((8 + 6 * i, p) for i, p in enumerate(prices))]
    return generate_synthetic_ohlcv(waypoints).series


def _keys(ranking) -> list[str]:  # type: ignore[no-untyped-def]
    return [json.dumps(wave_node_to_dict(rc.count), sort_keys=True) for rc in ranking.ranked_counts]


def test_load_script_returns_one_instance() -> None:
    assert load_script("diagnosis_report") is dr


def test_levels_and_rankings_are_memoized_per_series_and_n() -> None:
    dr.clear_caches()
    series = _series()
    assert dr.levels_for(series, 4) is dr.levels_for(series, 4)
    assert dr.rank_all_counts(series, 4) is dr.rank_all_counts(series, 4)
    assert dr.rank_all_counts(series, 4) is not dr.rank_all_counts(series, 5)


def test_cached_ranking_equals_a_fresh_computation() -> None:
    series = _series()
    cached = dr.rank_all_counts(series, 4)
    dr.clear_caches()
    fresh = dr.rank_all_counts(series, 4)
    assert cached is not fresh
    assert _keys(cached) == _keys(fresh)
    assert [rc.confidence for rc in cached.ranked_counts] == [
        rc.confidence for rc in fresh.ranked_counts
    ]


def test_parser_switches_are_part_of_the_key() -> None:
    dr.clear_caches()
    series = _series()
    on = dr.rank_all_counts(series, 4)
    with dr.kind_mismatch_pruning(False):
        unpruned = dr.rank_all_counts(series, 4)
    with dr.finer_scale_descent(False):
        no_descent = dr.rank_all_counts(series, 4)
    assert unpruned is not on
    assert no_descent is not on
    assert dr.rank_all_counts(series, 4) is on
