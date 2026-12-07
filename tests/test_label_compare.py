"""P17.4: where does the tool rank each gold count (Oto N, N=10/15/20)?"""

from __future__ import annotations

from pathlib import Path

from label_helpers import ZIGZAG_POINTS, ZIGZAG_VERTICES, make_count, series_from_vertices

from elliottlens.labels.compare import (
    BAR_TOLERANCE,
    COMPARE_SCALES,
    Comparison,
    compare_count,
    compare_gold_set,
)
from elliottlens.labels.goldset import discover_label_set

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
SERIES = series_from_vertices(ZIGZAG_VERTICES)


def test_constants_follow_the_task() -> None:
    assert COMPARE_SCALES == (None, 10, 15, 20)
    assert BAR_TOLERANCE == 2


def test_exact_match_rank_tie_group_and_end_provisional() -> None:
    result = compare_count(
        SERIES, make_count(SERIES, "zigzag", ZIGZAG_POINTS), key="zz", pivot_scale=8
    )
    assert isinstance(result, Comparison)
    assert (result.base_scale, result.base_scale_auto) == (8, False)
    assert result.total_valid_counts == 1
    assert result.exact is not None and result.tolerant is not None
    assert result.exact.rank == 1
    assert result.exact.structure == "zigzag"
    assert result.exact.bars == (10, 20, 26, 36)
    assert result.exact.tie_group is None
    assert result.exact.end_provisional is False
    assert result.tolerant.rank == 1
    assert result.nearest is None


def test_exact_match_reports_tie_group() -> None:
    result = compare_count(
        SERIES, make_count(SERIES, "zigzag", ZIGZAG_POINTS), key="zz", pivot_scale=4
    )
    assert result.exact is not None
    assert result.exact.rank == 1
    assert result.exact.tie_group == 1


def test_tolerant_match_within_two_bars() -> None:
    points = [("0", 10, "L"), ("A", 19, "H"), ("B", 27, "L"), ("C", 36, "H")]
    result = compare_count(SERIES, make_count(SERIES, "zigzag", points), key="zz", pivot_scale=8)
    assert result.exact is None
    assert result.tolerant is not None
    assert result.tolerant.rank == 1
    assert result.tolerant.bar_diffs == (("0", 0), ("A", 1), ("B", -1), ("C", 0))
    assert result.nearest is None


def test_three_bars_off_is_not_a_tolerant_match() -> None:
    points = [("0", 10, "L"), ("A", 17, "H"), ("B", 26, "L"), ("C", 36, "H")]
    result = compare_count(SERIES, make_count(SERIES, "zigzag", points), key="zz", pivot_scale=8)
    assert result.exact is None and result.tolerant is None
    assert result.nearest is not None
    assert result.nearest.rank == 1
    assert result.nearest.same_structure is True
    assert result.nearest.bar_diffs == (("0", 0), ("A", 3), ("B", 0), ("C", 0))


def test_other_structure_never_matches_but_is_nearest() -> None:
    result = compare_count(
        SERIES, make_count(SERIES, "flat", ZIGZAG_POINTS), key="f", pivot_scale=8
    )
    assert result.exact is None and result.tolerant is None
    assert result.nearest is not None
    assert result.nearest.structure == "zigzag"
    assert result.nearest.same_structure is False
    assert result.nearest.bar_diffs == (("0", 0), ("A", 0), ("B", 0), ("C", 0))


def test_no_valid_count_has_no_nearest() -> None:
    short = series_from_vertices([(0, 100), (3, 104), (6, 101)])
    count = make_count(short, "zigzag", [("0", 0, "L"), ("A", 3, "H"), ("B", 6, "L")])
    result = compare_count(short, count, key="s", pivot_scale=10)
    assert result.total_valid_counts == 0
    assert result.exact is None and result.tolerant is None and result.nearest is None


def test_auto_scale_is_flagged() -> None:
    result = compare_count(
        SERIES, make_count(SERIES, "zigzag", ZIGZAG_POINTS), key="zz", pivot_scale=None
    )
    assert result.base_scale_auto is True
    assert result.pivot_scale is None


def test_gold_set_rows_per_count_and_scale() -> None:
    rows = compare_gold_set(discover_label_set(FIXTURES))
    assert [(r.key, r.pivot_scale) for r in rows] == [
        (f"{STEM}#{cid}", n) for cid in ("c1", "c2") for n in COMPARE_SCALES
    ]


def test_full_ranking_starts_with_the_api_ranking() -> None:
    from elliottlens.api.models import AnalyzeRequest, CandleIn
    from elliottlens.api.service import analysis_levels, rank_levels, run_analysis

    request = AnalyzeRequest(
        candles=[
            CandleIn(timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close)
            for c in SERIES.candles
        ],
        pivot_scale=4,
        top_k=10,
        check_gaps=False,
    )
    api = run_analysis(request).ranked_counts
    _, ranking = rank_levels(
        SERIES, analysis_levels(SERIES, 4), mode="recent", max_depth=2, top_k=None
    )
    assert api
    assert [
        (
            r.rank,
            r.tree["structure"],
            tuple(r.tree["pivot_indices"]),
            r.tie_group,
            r.end_provisional,
        )
        for r in api
    ] == [
        (r.rank, r.count.structure.value, r.count.pivot_indices, r.tie_group, r.end_provisional)
        for r in ranking.ranked_counts[: len(api)]
    ]


def test_analysis_error_is_recorded_not_hidden(monkeypatch) -> None:
    from elliottlens.labels import compare

    def boom(*args, **kwargs):
        raise ValueError("Leg must have non-zero price movement (both 61.45)")

    monkeypatch.setattr(compare, "rank_levels", boom)
    result = compare.compare_count(
        SERIES, make_count(SERIES, "zigzag", ZIGZAG_POINTS), key="zz", pivot_scale=10
    )
    assert result.error == "ValueError: Leg must have non-zero price movement (both 61.45)"
    assert result.exact is None and result.tolerant is None and result.nearest is None
    assert result.base_scale == 10


def test_without_valid_counts_the_nearest_rejected_candidate_is_reported() -> None:
    # Wave 4 enters wave 1 territory (R-IMP-3): no valid impulse, a near miss instead.
    series = series_from_vertices(
        [(0, 110), (5, 100), (8, 106), (11, 102), (16, 115), (21, 104), (25, 118), (35, 108)]
    )
    points = [
        ("0", 5, "L"),
        ("1", 8, "H"),
        ("2", 11, "L"),
        ("3", 16, "H"),
        ("4", 21, "L"),
        ("5", 25, "H"),
    ]
    result = compare_count(series, make_count(series, "impulse", points), key="i", pivot_scale=2)
    assert result.total_valid_counts == 0
    assert result.nearest is None
    rejected = result.nearest_rejected
    assert rejected is not None
    assert rejected.structure == "impulse" and rejected.same_structure
    assert rejected.bars == (5, 8, 11, 16, 21, 25)
    assert "R-IMP-3 (4)" in rejected.violations


def test_with_valid_counts_no_rejected_candidate_is_searched() -> None:
    result = compare_count(
        SERIES, make_count(SERIES, "zigzag", ZIGZAG_POINTS), key="zz", pivot_scale=8
    )
    assert result.nearest_rejected is None
