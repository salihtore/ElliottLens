"""P11.3: significance filter (R-PIV-4) and automatic scale selection (R-PIV-5)."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest

from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.data.loader import load_csv
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.pivots import extract_multiscale_pivots, extract_pivots
from elliottlens.pivots.scale_selection import (
    AUTO_SCALE_CANDIDATES,
    TARGET_PIVOTS_PER_1000_MAX,
    TARGET_PIVOTS_PER_1000_MIN,
    pivots_per_1000_candles,
    select_pivot_scale,
)
from elliottlens.pivots.significance import (
    ATR_PERIOD,
    SWING_ATR_MULTIPLIER,
    filter_significant_swings,
    wilder_atr,
)
from elliottlens.pivots.types import Pivot

T0 = datetime(2026, 1, 1, tzinfo=UTC)
ROOT = Path(__file__).resolve().parent.parent


def _candle(i: int, low: float, high: float) -> Candle:
    mid = (low + high) / 2
    return Candle(
        timestamp=T0 + timedelta(minutes=5 * i), open=mid, high=high, low=low, close=mid,
        volume=1.0,
    )


def _pivot(index: int, price: float, kind: str, tie_group: int | None = None) -> Pivot:
    return Pivot(
        index=index, timestamp=T0 + timedelta(minutes=5 * index), price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=2, tie_group=tie_group,
    )


# --- ATR(14), Wilder ---------------------------------------------------------------------------


def test_constants_match_rule_r_piv_4() -> None:
    assert ATR_PERIOD == 14
    assert SWING_ATR_MULTIPLIER == 2.0


def test_wilder_atr_constant_range_is_that_range_and_undefined_before_period() -> None:
    series = OHLCVSeries(candles=tuple(_candle(i, 10.0, 11.0) for i in range(30)))
    atr = wilder_atr(series)
    assert len(atr) == 30
    assert all(v is None for v in atr[: ATR_PERIOD - 1])
    assert all(v == pytest.approx(1.0) for v in atr[ATR_PERIOD - 1 :])


def test_wilder_atr_uses_true_range_and_wilder_smoothing() -> None:
    candles = [_candle(i, 10.0, 11.0) for i in range(14)]
    # Gap bar: prev close 10.5, high 14, low 13 -> TR = max(1, 3.5, 2.5) = 3.5
    candles.append(_candle(14, 13.0, 14.0))
    atr = wilder_atr(OHLCVSeries(candles=tuple(candles)))
    assert atr[13] == pytest.approx(1.0)
    assert atr[14] == pytest.approx((1.0 * 13 + 3.5) / 14)


# --- swing filter --------------------------------------------------------------------------------


def test_small_swing_drops_both_end_pivots_and_keeps_alternation() -> None:
    """R-PIV-4: swing < 2*ATR at its end pivot's bar -> both pivots leave the degree."""
    pivots = (
        _pivot(20, 10.0, "L"),
        _pivot(30, 20.0, "H"),
        _pivot(40, 19.0, "L"),  # swing 1.0 < 2*1.0 -> H30 and L40 drop
        _pivot(50, 25.0, "H"),
        _pivot(60, 12.0, "L"),
    )
    atr: list[float | None] = [1.0] * 100
    kept = filter_significant_swings(pivots, atr)
    assert [(p.index, p.kind) for p in kept] == [(20, "L"), (50, "H"), (60, "L")]
    assert all(a.kind != b.kind for a, b in pairwise(kept))


def test_swing_measured_at_end_pivot_bar() -> None:
    pivots = (_pivot(20, 10.0, "L"), _pivot(30, 13.0, "H"))
    atr: list[float | None] = [1.0] * 100
    atr[30] = 2.0  # 2*ATR = 4 > swing 3 -> dropped
    assert filter_significant_swings(pivots, atr) == ()
    atr[30] = 1.5  # 2*ATR = 3 == swing 3 -> not smaller, kept (R-MEAS-1)
    assert len(filter_significant_swings(pivots, atr)) == 2


def test_swing_without_defined_atr_is_kept() -> None:
    pivots = (_pivot(2, 10.0, "L"), _pivot(5, 10.1, "H"))
    atr: list[float | None] = [None] * 13 + [1.0] * 10
    assert filter_significant_swings(pivots, atr) == pivots


def test_trailing_tie_block_drops_together() -> None:
    pivots = (
        _pivot(10, 10.0, "L"),
        _pivot(20, 20.0, "H", tie_group=1),
        _pivot(25, 20.0, "H", tie_group=1),
        _pivot(30, 19.5, "L"),
        _pivot(40, 30.0, "H"),
    )
    atr: list[float | None] = [1.0] * 100
    kept = filter_significant_swings(pivots, atr)
    assert [(p.index, p.kind) for p in kept] == [(10, "L"), (40, "H")]


def test_filter_is_deterministic_and_pure() -> None:
    pivots = (_pivot(20, 10.0, "L"), _pivot(30, 10.5, "H"), _pivot(40, 30.0, "L"))
    atr: list[float | None] = [1.0] * 100
    assert filter_significant_swings(pivots, atr) == filter_significant_swings(pivots, atr)


# --- multiscale wiring -----------------------------------------------------------------------


def _zigzag_series() -> OHLCVSeries:
    """Large swings every 40 bars with a tiny wiggle (noise) inside each leg."""
    candles: list[Candle] = []
    price = 100.0
    for i in range(400):
        leg, pos = divmod(i, 40)
        direction = 1.0 if leg % 2 == 0 else -1.0
        step = 0.5 * direction
        if pos in (18, 19, 20):
            step = -0.2 * direction  # small counter-swing
        price += step
        candles.append(_candle(i, price - 0.1, price + 0.1))
    return OHLCVSeries(candles=tuple(candles))


def test_base_scale_is_unfiltered_and_upper_scales_are_filtered_subsets() -> None:
    series = _zigzag_series()
    plain = extract_multiscale_pivots(series, (2, 4, 8))
    filtered = extract_multiscale_pivots(series, (2, 4, 8), significance_filter=True)
    assert filtered.at_scale(2) == plain.at_scale(2)
    atr = wilder_atr(series)
    for scale in (4, 8):
        assert len(filtered.at_scale(scale)) <= len(plain.at_scale(scale))
        level = filtered.at_scale(scale)
        for a, b in pairwise(level):
            assert a.kind != b.kind or a.tie_group is not None
            end_atr = atr[b.index]
            if end_atr is not None and a.kind != b.kind:
                assert abs(b.price - a.price) >= SWING_ATR_MULTIPLIER * end_atr
    keys = {s: {(p.index, p.kind) for p in filtered.at_scale(s)} for s in (2, 4, 8)}
    assert keys[8] <= keys[4] <= keys[2]


# --- automatic scale selection (R-PIV-5) ----------------------------------------------------------


def test_auto_scale_constants_match_rule_r_piv_5() -> None:
    # R-PIV-5: candidates are every integer from 5 to 30 (inclusive).
    assert AUTO_SCALE_CANDIDATES == tuple(range(5, 31))
    assert (TARGET_PIVOTS_PER_1000_MIN, TARGET_PIVOTS_PER_1000_MAX) == (20, 60)


def test_select_pivot_scale_fallback_is_nearest_density_then_smaller_n() -> None:
    """R-PIV-5: no candidate in 20-60/1000 -> nearest density wins; ties -> smaller N."""
    # Monotonic rise: no candidate N reaches 20 pivots per 1000 candles, so the fallback
    # applies; the expected N is recomputed from the rule text.
    series = OHLCVSeries(
        candles=tuple(_candle(i, 100.0 + i * 0.01, 101.0 + i * 0.01) for i in range(300))
    )
    densities = {
        n: pivots_per_1000_candles(len(extract_pivots(series, n)), len(series))
        for n in AUTO_SCALE_CANDIDATES
    }
    assert not any(
        TARGET_PIVOTS_PER_1000_MIN <= d <= TARGET_PIVOTS_PER_1000_MAX for d in densities.values()
    )

    def distance(d: float) -> float:
        return max(TARGET_PIVOTS_PER_1000_MIN - d, d - TARGET_PIVOTS_PER_1000_MAX, 0.0)

    expected = min(AUTO_SCALE_CANDIDATES, key=lambda n: (distance(densities[n]), n))
    assert select_pivot_scale(series) == expected


def test_density_is_normalized_per_1000_candles() -> None:
    assert pivots_per_1000_candles(30, 500) == pytest.approx(60.0)
    assert pivots_per_1000_candles(54, 1000) == pytest.approx(54.0)


def test_select_pivot_scale_picks_smallest_candidate_in_target_density() -> None:
    series = _zigzag_series()  # 400 candles
    chosen = select_pivot_scale(series)
    density = pivots_per_1000_candles(len(extract_pivots(series, chosen)), len(series))
    assert TARGET_PIVOTS_PER_1000_MIN <= density <= TARGET_PIVOTS_PER_1000_MAX
    for smaller in (n for n in AUTO_SCALE_CANDIDATES if n < chosen):
        d = pivots_per_1000_candles(len(extract_pivots(series, smaller)), len(series))
        assert not (TARGET_PIVOTS_PER_1000_MIN <= d <= TARGET_PIVOTS_PER_1000_MAX)


def _candles_in(series: OHLCVSeries) -> list[CandleIn]:
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in series
    ]


def test_api_selects_scale_only_when_user_gives_none() -> None:
    series = _zigzag_series()
    auto = run_analysis(AnalyzeRequest(candles=_candles_in(series), check_gaps=False))
    assert auto.pivot_scale == select_pivot_scale(series)
    assert auto.pivot_scale_auto is True
    manual = run_analysis(
        AnalyzeRequest(candles=_candles_in(series), pivot_scale=7, check_gaps=False)
    )
    assert manual.pivot_scale == 7
    assert manual.pivot_scale_auto is False
    assert set(manual.diagnostics.pivot_counts_by_scale) == {7, 14, 28}


# --- real XRP 5m acceptance -------------------------------------------------------------------------


def _real_xrp_csv() -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    candidates = (
        (Path(env),) if env else (ROOT / "data" / "xrpusdt_5m.csv", ROOT / "data" / "xrp_c_5m.csv")
    )
    return next((p for p in candidates if p.is_file()), None)


def _small_swings(levels: tuple[Pivot, ...], atr: tuple[float | None, ...]) -> int:
    return sum(
        1
        for a, b in pairwise(levels)
        if a.kind != b.kind
        and atr[b.index] is not None
        and abs(b.price - a.price) < SWING_ATR_MULTIPLIER * atr[b.index]  # type: ignore[operator]
    )


def test_real_xrp_noise_pivots_reduced_and_density_in_range() -> None:
    """Acceptance on real XRP 5m (skipped when the git-ignored CSV is absent).

    * Auto-selected base N (R-PIV-5) lands in 20-60 pivots per 1000 candles.
    * No swing < 2 x ATR(14) survives at 2N/4N for the auto N or the UI default N=15.
    * At N=15 the unfiltered 4N level does carry such a noise swing and R-PIV-4 removes it.
    """
    csv_path = _real_xrp_csv()
    if csv_path is None:
        pytest.skip("Real XRP 5m CSV not found (set ELLIOTTLENS_XRP_CSV or add data/).")
    series = load_csv(csv_path)
    atr = wilder_atr(series)
    auto_n = select_pivot_scale(series)
    for n in (auto_n, 15):
        scales = (n, 2 * n, 4 * n)
        plain = extract_multiscale_pivots(series, scales)
        filtered = extract_multiscale_pivots(series, scales, significance_filter=True)
        assert filtered.at_scale(n) == plain.at_scale(n)
        assert all(_small_swings(filtered.at_scale(s), atr) == 0 for s in scales[1:])
        if n == 15:
            assert _small_swings(plain.at_scale(60), atr) > 0
            assert len(filtered.at_scale(60)) < len(plain.at_scale(60))
    density = pivots_per_1000_candles(len(extract_pivots(series, auto_n)), len(series))
    assert TARGET_PIVOTS_PER_1000_MIN <= density <= TARGET_PIVOTS_PER_1000_MAX
