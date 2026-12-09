"""R-FRC-5: lower timeframe verification of legs (P25.2).

Synthetic 1m paths aggregated into 5m candles (``tests/lower_tf_helpers.py``). The R-FRC-4
numbers for base N=4 are (2,): the lower candles are pivoted at N=2 (lower candle units).
"""

from __future__ import annotations

from dataclasses import replace
from datetime import timedelta

import pytest

from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.parser.lower_tf import (
    LOWER_CANDLES_INCONSISTENT,
    LOWER_CANDLES_MISALIGNED,
    LOWER_INTERVAL_INVALID,
    LOWER_INTERVAL_NOT_DIVISOR,
    LowerTimeframeError,
    LowerTimeframeVerifier,
    align_lower_timeframe,
)
from elliottlens.parser.recursive import RecursiveParser
from elliottlens.rules import RuleId
from elliottlens.validators.types import StructureKind
from tests.lower_tf_helpers import (
    aggregate,
    bar_pivot,
    lower_candles,
    path_points,
    series,
)

RATIO = 5
BASE_N = 4
# Up leg 100 -> 140 with five sub-waves (impulse: no 4-1 overlap, wave 3 longest), padded so
# both ends are lower N=2 pivots. Lower index 4 (100) is in upper bar 0, index 24 (140) in bar 4.
IMPULSE_TURNS = (120, 100, 112, 104, 128, 120, 140, 124, 130, 120)


def _lower(turns=IMPULSE_TURNS, per_segment=4):
    return lower_candles(path_points(turns, per_segment))


def _straight_points():
    # Same ends as IMPULSE_TURNS, no interior swing: 100 -> 140 in 20 steps, then padding.
    head = path_points((120, 100), 4)
    up = path_points((100, 140), 20)[1:]
    tail = path_points((140, 124, 130, 120), 4)[1:]
    return head + up + tail


def _align(lower, upper=None, lower_interval="1m"):
    upper = aggregate(lower, RATIO) if upper is None else upper
    return upper, align_lower_timeframe(
        series(upper, "5m"), series(lower, lower_interval), lower_interval, base_scale=BASE_N
    )


def _verifier(lower_tf, outside_bars=frozenset()):
    return LowerTimeframeVerifier(lower_tf, outside_bars=outside_bars, max_depth=2)


# --- alignment and consistency (codes) ----------------------------------------------------


def test_alignment_maps_every_upper_bar_to_its_lower_candles() -> None:
    lower = _lower()
    upper, lower_tf = _align(lower)
    assert lower_tf.interval == "1m"
    assert lower_tf.scales == (2,)
    assert lower_tf.bar_ranges[:3] == ((0, 5), (5, 10), (10, 15))
    assert len(lower_tf.bar_ranges) == len(upper)


def test_lower_interval_must_be_a_proper_divisor() -> None:
    lower = _lower()
    upper = aggregate(lower, RATIO)
    for bad in ("2m", "5m", "10m"):
        with pytest.raises(LowerTimeframeError) as err:
            align_lower_timeframe(series(upper, "5m"), series(lower, bad), bad, base_scale=BASE_N)
        assert err.value.code == LOWER_INTERVAL_NOT_DIVISOR
        assert "R-FRC-5" in str(err.value)


def test_unknown_intervals_are_coded_errors() -> None:
    lower = _lower()
    upper = aggregate(lower, RATIO)
    with pytest.raises(LowerTimeframeError) as err:
        align_lower_timeframe(series(upper, "5m"), series(lower, "1x"), "1x", base_scale=BASE_N)
    assert err.value.code == LOWER_INTERVAL_INVALID
    with pytest.raises(LowerTimeframeError) as err:
        align_lower_timeframe(series(upper, None), series(lower, "1m"), "1m", base_scale=BASE_N)
    assert err.value.code == LOWER_INTERVAL_INVALID


def test_inconsistent_lower_data_is_a_coded_error() -> None:
    lower = list(_lower())
    upper = aggregate(lower, RATIO)
    lower[8] = replace(lower[8], high=lower[8].high + 1.0)  # bar 1's high no longer matches
    with pytest.raises(LowerTimeframeError) as err:
        _align(tuple(lower), upper)
    assert err.value.code == LOWER_CANDLES_INCONSISTENT
    assert "bar 1" in str(err.value)


def test_lower_low_must_match_the_upper_low() -> None:
    lower = list(_lower())
    upper = aggregate(lower, RATIO)
    lower[12] = replace(lower[12], low=lower[12].low - 1.0)
    with pytest.raises(LowerTimeframeError) as err:
        _align(tuple(lower), upper)
    assert err.value.code == LOWER_CANDLES_INCONSISTENT


def test_misaligned_lower_candles_are_a_coded_error() -> None:
    lower = _lower()
    upper = aggregate(lower, RATIO)
    shifted = tuple(replace(c, timestamp=c.timestamp + timedelta(seconds=30)) for c in lower)
    with pytest.raises(LowerTimeframeError) as err:
        _align(shifted, upper)
    assert err.value.code == LOWER_CANDLES_MISALIGNED


# --- verification ---------------------------------------------------------------------------


def test_leg_unverifiable_above_is_verified_on_the_lower_timeframe() -> None:
    upper, lower_tf = _align(_lower())
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 4, "H", BASE_N)
    # Upper side: the leg is atomic on the finest upper scale (no finer scale) -> unverified.
    parser = RecursiveParser(max_depth=2)
    parser.prepare((start, end))
    assert parser.leg_options((start, end), start_pos=0, end_pos=1, remaining_depth=1,
                              position=None) == ()
    nodes, reason = _verifier(lower_tf).verify(start, end, 1, None)
    assert reason is None
    impulse = [n for n in nodes if n.structure is StructureKind.IMPULSE]
    assert len(impulse) == 1
    node = impulse[0]
    assert node.verified and node.verified_timeframe == "1m"
    assert node.verified_scale == 2
    assert node.lower_subwave_count == 5
    assert node.pivot_indices == (0, 4)
    assert node.children == ()
    assert RuleId.R_FRC_5 in node.rules_used


def test_parser_uses_the_lower_verifier_after_r_frc_4_fails() -> None:
    upper, lower_tf = _align(_lower())
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 4, "H", BASE_N)
    parser = RecursiveParser(max_depth=2, lower_verifier=_verifier(lower_tf))
    parser.prepare((start, end))
    nodes = parser.leg_options(
        (start, end), start_pos=0, end_pos=1, remaining_depth=1, position=None
    )
    assert StructureKind.IMPULSE in {n.structure for n in nodes}
    assert all(n.verified_timeframe == "1m" for n in nodes)


def test_leg_unverifiable_on_the_lower_timeframe_stays_unverified() -> None:
    upper, lower_tf = _align(lower_candles(_straight_points()))
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 4, "H", BASE_N)
    nodes, reason = _verifier(lower_tf).verify(start, end, 1, None)
    assert nodes == ()
    assert reason is not None and reason.rule_id is RuleId.R_FRC_3


def _blocked_parser(upper, verifier):
    """Upper parser whose only finer scale has an outside bar at bar 2 (R-PIV-6 block)."""
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 4, "H", BASE_N)
    finer = (
        bar_pivot(upper, 0, "L", 2),
        bar_pivot(upper, 2, "H", 2),
        bar_pivot(upper, 2, "L", 2),
        bar_pivot(upper, 4, "H", 2),
    )
    parser = RecursiveParser(max_depth=2, sub_scales=(finer,), lower_verifier=verifier)
    parser.prepare((start, end))
    return parser.leg_options(
        (start, end), start_pos=0, end_pos=1, remaining_depth=1, position=None
    )


def test_r_piv_6_block_is_lifted_when_the_lower_data_orders_the_bar() -> None:
    upper, lower_tf = _align(_lower())
    assert _blocked_parser(upper, None) == ()  # R-FRC-4 only: R-PIV-6 blocks the leg
    nodes = _blocked_parser(upper, _verifier(lower_tf, frozenset({2})))
    assert StructureKind.IMPULSE in {n.structure for n in nodes}
    assert all(n.verified_timeframe == "1m" for n in nodes)


def test_r_piv_6_block_stays_when_high_and_low_share_a_lower_candle() -> None:
    lower = list(_lower())
    # Lower candle 12 (bar 2) now holds both the bar's highest high and lowest low.
    lower[12] = replace(lower[12], high=118.0)
    upper, lower_tf = _align(tuple(lower))
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 4, "H", BASE_N)
    nodes, reason = _verifier(lower_tf, frozenset({2})).verify(start, end, 1, None)
    assert nodes == ()
    assert reason is not None and reason.rule_id is RuleId.R_PIV_6


def test_r_piv_6_reverse_order_leaves_the_leg_unverified() -> None:
    lower = list(_lower())
    # Bar 4 (lower 20..24): its low comes before its high and undercuts the leg's start.
    lower[21] = replace(lower[21], low=99.0)
    upper, lower_tf = _align(tuple(lower))
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 4, "H", BASE_N)
    nodes, reason = _verifier(lower_tf, frozenset({4})).verify(start, end, 1, None)
    assert nodes == ()
    assert reason is not None and reason.rule_id is RuleId.R_PIV_6


def test_leg_without_lower_candles_is_not_verified() -> None:
    lower = _lower()
    upper = aggregate(lower, RATIO)
    partial = lower[:10]  # lower data only for bars 0 and 1
    lower_tf = align_lower_timeframe(
        series(upper, "5m"), series(partial, "1m"), "1m", base_scale=BASE_N
    )
    start, end = bar_pivot(upper, 0, "L", BASE_N), bar_pivot(upper, 4, "H", BASE_N)
    nodes, reason = _verifier(lower_tf).verify(start, end, 1, None)
    assert nodes == ()
    assert reason is not None and reason.rule_id is RuleId.R_FRC_5


# --- run_analysis ---------------------------------------------------------------------------

# Zigzag 100 -> 140 -> 118 -> 156 on 5m: A (5 sub-waves) and C (5) are atomic on the finest
# 5m scale; only the 1m candles show their sub-waves. B has 3 sub-waves.
ZIGZAG_HEAD = path_points((130, 100), 20)
ZIGZAG_BODY = path_points(
    (100, 112, 104, 128, 120, 140, 128, 134, 118, 130, 124, 146, 140, 156), 4
)[1:]
ZIGZAG_TAIL = path_points((156, 126), 30)[1:]
ZIGZAG_LOWER = lower_candles(ZIGZAG_HEAD + ZIGZAG_BODY + ZIGZAG_TAIL)
ZIGZAG_UPPER = aggregate(ZIGZAG_LOWER, RATIO)
# N=3: the zigzag ends (5m bars 4, 8, 10, 14) are N=3 pivots; R-FRC-4 numbers are again (2,).
ZIGZAG_N = 3


def _candles_in(candles):
    return [
        CandleIn(timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
                 volume=c.volume)
        for c in candles
    ]


def _request(**extra):
    return AnalyzeRequest(
        symbol="SYN",
        timeframe="5m",
        candles=_candles_in(ZIGZAG_UPPER),
        pivot_scale=ZIGZAG_N,
        **extra,
    )


def _zigzag_roots(response):
    return [
        rc for rc in response.ranked_counts
        if rc.tree["structure"] == "zigzag" and rc.tree["pivot_indices"] == [4, 8, 10, 14]
    ]


def test_run_analysis_without_lower_data_is_unchanged() -> None:
    base = run_analysis(_request())
    again = run_analysis(_request(), lower_candles=None, lower_interval=None)
    assert base.model_dump_json() == again.model_dump_json()
    assert _zigzag_roots(base) == []
    assert "verified_timeframe" not in base.model_dump_json()


def test_run_analysis_verifies_legs_with_lower_candles() -> None:
    response = run_analysis(
        _request(), lower_candles=_candles_in(ZIGZAG_LOWER), lower_interval="1m"
    )
    roots = _zigzag_roots(response)
    assert roots, [rc.tree["structure"] for rc in response.ranked_counts]
    legs = roots[0].tree["children"]
    assert [leg["label"] for leg in legs] == ["A", "B", "C"]
    assert all(leg["verified_timeframe"] == "1m" for leg in legs)
    assert legs[0]["structure"] == "impulse" and legs[2]["structure"] == "impulse"
    assert all(leg["verified_scale"] == 2 for leg in legs)


def test_run_analysis_rejects_inconsistent_lower_candles() -> None:
    lower = list(ZIGZAG_LOWER)
    lower[30] = replace(lower[30], high=lower[30].high + 50.0)
    with pytest.raises(LowerTimeframeError) as err:
        run_analysis(_request(), lower_candles=_candles_in(lower), lower_interval="1m")
    assert err.value.code == LOWER_CANDLES_INCONSISTENT
