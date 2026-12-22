"""P13.1: fine verification scales below the base N (R-FRC-4).

Fine scales (N/2, N/4, at least 2) only verify legs. They never add pivots to the count
levels (N, 2N, 4N), never change the base pivots and never change the root structure's
boundaries (upper degree). Every returned tree still passes the end-to-end invariants.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from pathlib import Path

import pytest
from fractal_fixtures import fractal_prices, major_positions, pivots_from_prices

from elliottlens.api import service
from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCVSeries
from elliottlens.parser import (
    WaveNode,
    analyze_pivots,
    wave_node_from_dict,
    wave_node_to_wave,
)
from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.pivots import Pivot
from elliottlens.pivots.multiscale import (
    FINE_SCALE_DIVISORS,
    MIN_FINE_SCALE,
    fine_verification_scales,
)
from elliottlens.quality.report import verification_summary
from elliottlens.validators import StructureKind, check_wave_fractal
from elliottlens.validators.types import MOTIVE_STRUCTURES

ROOT = Path(__file__).resolve().parent.parent
# P11.4 report: real XRP N=10 #1 verified_ratio before fine verification (8 of 33 legs).
P11_XRP_N10_VERIFIED_LEGS = 8
P11_XRP_N10_TOTAL_LEGS = 33


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


# --- scale selection -------------------------------------------------------------------------


def test_fine_scale_constants_match_rule_r_frc_4() -> None:
    assert FINE_SCALE_DIVISORS == (2, 4)
    assert MIN_FINE_SCALE == 2


@pytest.mark.parametrize(
    ("base", "expected"),
    [(10, (2, 5)), (15, (3, 7)), (20, (5, 10)), (5, (2,)), (4, (2,)), (3, (2,)), (2, ()), (1, ())],
)
def test_fine_verification_scales_are_n_over_2_and_4_at_least_2(
    base: int, expected: tuple[int, ...]
) -> None:
    assert fine_verification_scales(base) == expected


# --- parser: verification cascades down to the lowest scale ----------------------------------


def _impulse_levels() -> tuple[tuple[Pivot, ...], tuple[Pivot, ...], tuple[Pivot, ...]]:
    """Coarse and mid scales hold only the 6 majors; only the fine scale has sub-legs."""
    kinds = "53535"
    fine = pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 140.0, 130.0, 150.0), kinds), scale=2
    )
    majors = [fine[i] for i in major_positions(kinds)]
    mid = tuple(replace(p, scale=5) for p in majors)
    coarse = tuple(replace(p, scale=10) for p in majors)
    return coarse, mid, fine


def test_leg_atomic_on_next_finer_scale_is_verified_on_a_lower_scale() -> None:
    """R-FRC-4: 'en alt ölçekte iç pivot yoksa' -> the check descends to the lowest scale."""
    coarse, mid, fine = _impulse_levels()
    assert not any(
        c.structure is StructureKind.IMPULSE
        for c in analyze_pivots(coarse, max_depth=2, sub_scales=(mid,)).counts
    )
    outcome = analyze_pivots(coarse, max_depth=2, sub_scales=(mid, fine))
    impulses = [c for c in outcome.counts if c.structure is StructureKind.IMPULSE]
    assert impulses
    top = impulses[0]
    assert top.pivot_indices == tuple(p.index for p in coarse)
    assert all(child.verified and child.verification_scale == 2 for child in top.children)
    by_bar = {p.index: p for p in fine}
    for node in _walk(top):
        if node.children:
            assert check_wave_fractal(wave_node_to_wave(node, by_bar)).valid


def test_leg_touching_a_same_bar_high_and_low_is_not_verified_on_that_scale() -> None:
    """Intra-bar order of a bar that is both a high and a low pivot is unknown (R-MEAS-1).

    Such a bar on a verification scale makes the legs through it unverifiable there
    (R-FRC-3); the pivots themselves are not changed (R-DEC-3).
    """
    coarse, mid, fine = _impulse_levels()
    # Insert an outside bar (H then L on the same bar) inside wave 1's second sub-leg.
    pos = 2  # wave 1: 100 -> 106 (H) -> 103 (L) ...; insert between L103 and H114.
    low, high = fine[pos], fine[pos + 1]
    bar = low.index + 2
    outside_h = replace(high, index=bar, price=low.price + 4.0, timestamp=low.timestamp)
    outside_l = replace(low, index=bar, price=low.price + 1.0, timestamp=low.timestamp)
    fine_with_outside = (*fine[: pos + 1], outside_h, outside_l, *fine[pos + 1 :])

    outcome = analyze_pivots(coarse, max_depth=2, sub_scales=(mid, fine_with_outside))

    for count in (*outcome.counts, *outcome.partial_counts):
        assert all(bar not in node.pivot_indices for node in _walk(count))
    assert not any(
        c.structure is StructureKind.IMPULSE and c.pivot_indices[0] == coarse[0].index
        for c in outcome.counts
    )


# --- service: fine scales only verify ------------------------------------------------------


def _synthetic_request(pivot_scale: int) -> AnalyzeRequest:
    kinds = "53535"
    prices = fractal_prices((100.0, 120.0, 110.0, 140.0, 130.0, 150.0), kinds)
    waypoints = [(i * 4, p) for i, p in enumerate(prices)]
    dataset = generate_synthetic_ohlcv(waypoints, interval=timedelta(minutes=5))
    return _request(dataset.series, pivot_scale)


def _request(series: OHLCVSeries, pivot_scale: int | None) -> AnalyzeRequest:
    return AnalyzeRequest(
        candles=[
            CandleIn(
                timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
                volume=c.volume,
            )
            for c in series
        ],
        pivot_scale=pivot_scale,
        check_gaps=False,
    )


def _assert_fine_scales_only_verify(before: AnalyzeResponse, after: AnalyzeResponse) -> None:
    # Count levels (N, 2N, 4N) and their pivots are untouched.
    assert after.pivots == before.pivots
    assert after.diagnostics.pivot_counts_by_scale == before.diagnostics.pivot_counts_by_scale
    base_bars = {p.index for p in after.pivots}
    fine_bars = {p.index for p in after.verification_pivots}
    assert not base_bars & fine_bars
    for item in after.ranked_counts:
        root = wave_node_from_dict(item.tree)
        # Upper degree (root and its legs' boundaries) only uses count-level pivots.
        assert set(root.pivot_indices) <= base_bars
        # Every bar drawn by the tree resolves to a returned pivot.
        assert {i for node in _walk(root) for i in node.pivot_indices} <= base_bars | fine_bars


def _assert_tree_invariants(response: AnalyzeResponse) -> None:
    by_bar = {p.index: p for p in response.verification_pivots}
    by_bar.update({p.index: p for p in response.pivots})
    pivots_by_bar = {
        i: Pivot(i, p.timestamp, p.price, p.kind, p.scale) for i, p in by_bar.items()
    }
    for item in response.ranked_counts:
        root = wave_node_from_dict(item.tree)
        assert all(child.verified for child in root.children)
        for node in _walk(root):
            if not node.children:
                continue
            # Invariant 2: every node is fractally consistent.
            assert check_wave_fractal(wave_node_to_wave(node, pivots_by_bar)).valid
            if node.structure in MOTIVE_STRUCTURES:
                assert len(node.children) == 5
            # Invariant 5: zigzag A/C legs that are labeled motive have 5 sub-legs.
            if node.structure is StructureKind.ZIGZAG:
                for leg in (node.children[0], node.children[2]):
                    if leg.structure in MOTIVE_STRUCTURES and leg.children:
                        assert len(leg.children) == 5
            # Invariant 4: own legs never break the node's invalidation level.
            if node.structure is not StructureKind.CORRECTIVE:
                assert invalidation_breached_by_own_legs(node, pivots_by_bar) is None


def test_service_fine_verification_keeps_count_levels_and_passes_invariants() -> None:
    request = _synthetic_request(pivot_scale=8)
    before = run_analysis(request, fine_verification=False)
    after = run_analysis(request)
    _assert_fine_scales_only_verify(before, after)
    _assert_tree_invariants(after)
    assert after.diagnostics.verification_scales == [2, 4]
    assert before.diagnostics.verification_scales == []


def test_service_is_deterministic_with_fine_verification() -> None:
    request = _synthetic_request(pivot_scale=8)
    assert run_analysis(request) == run_analysis(request)


# --- real XRP 5m acceptance ------------------------------------------------------------------


def _real_xrp_csv() -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    candidates = (Path(env),) if env else (ROOT / "data" / "xrpusdt_5m.csv",)
    return next((p for p in candidates if p.is_file()), None)


@pytest.fixture(scope="module")
def real_xrp() -> OHLCVSeries:
    path = _real_xrp_csv()
    if path is None:
        pytest.skip("Real XRP 5m CSV not found (set ELLIOTTLENS_XRP_CSV or add data/).")
    return load_csv(path)


@pytest.mark.parametrize("n", [10, 15])
def test_real_xrp_fine_verification_only_verifies_and_keeps_invariants(
    real_xrp: OHLCVSeries, n: int
) -> None:
    request = _request(real_xrp, n)
    before = run_analysis(request, fine_verification=False)
    after = run_analysis(request)
    _assert_fine_scales_only_verify(before, after)
    _assert_tree_invariants(after)


def test_real_xrp_n10_top_count_verified_ratio_increases(
    real_xrp: OHLCVSeries, monkeypatch: pytest.MonkeyPatch
) -> None:
    """P13.1 acceptance: #1 verified_ratio rises above the P11.4 report value (8/33).

    P47: R-UC-5 rejects that #1 (a double combo), so the comparison with the P11.4 value keeps
    the engine before the rule; today's #1 is compared with itself without the fine scales."""
    request = _request(real_xrp, 10)
    today, coarse = run_analysis(request), run_analysis(request, fine_verification=False)
    new, old = today.ranked_counts[0], coarse.ranked_counts[0]
    assert new.tree["pivot_indices"] == old.tree["pivot_indices"] == [99, 572, 682, 846]
    assert new.verified_ratio > old.verified_ratio
    levels_of = service.analysis_levels
    monkeypatch.setattr(
        service, "analysis_levels", lambda *a, **k: levels_of(*a, **(k | {"wave_ends": False}))
    )
    after = run_analysis(request)
    assert after.ranked_counts
    top = after.ranked_counts[0]
    # P11.4 definition (every leg in the denominator) for the P13.1 acceptance comparison.
    summary = verification_summary(wave_node_from_dict(top.tree))
    assert summary.ratio > P11_XRP_N10_VERIFIED_LEGS / P11_XRP_N10_TOTAL_LEGS
    # P14.3: the API ratio leaves out-of-budget legs out of the denominator.
    attempted = summary.total_legs - top.out_of_budget
    assert top.verified_ratio == pytest.approx(summary.verified_legs / attempted)
    assert top.verified_ratio >= summary.ratio
