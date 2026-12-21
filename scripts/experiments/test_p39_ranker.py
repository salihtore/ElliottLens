"""Tests of the pure helpers of p39_ranker.py (exp branch only).

    .venv312/Scripts/python.exe -m pytest -q scripts/experiments/test_p39_ranker.py
"""

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p39_ranker as r


def test_inner_retracement_up_leg() -> None:
    # 100 -> 110, dips to 104 after 108: pullback 4 of a 10 leg.
    highs = [100, 105, 108, 106, 110]
    lows = [100, 101, 106, 104, 109]
    assert math.isclose(r.inner_retracement(highs, lows, 0, 4, 100, 110), 0.4)


def test_inner_retracement_down_leg_and_short_leg() -> None:
    highs = [110, 108, 107, 100]
    lows = [109, 102, 101, 100]
    # running low 102 then high 107: pullback 5 of 10.
    assert math.isclose(r.inner_retracement(highs, lows, 0, 3, 110, 100), 0.5)
    assert r.inner_retracement(highs, lows, 0, 1, 110, 100) == 0.0


def test_wave_features_five_legs() -> None:
    bars = [0, 2, 4, 8, 10, 12]
    prices = [100, 110, 105, 125, 120, 130]
    n = 13
    f = r.wave_features(bars, prices, [130.0] * n, [100.0] * n)
    assert math.isclose(f["r21"], math.log(5 / 10))
    assert math.isclose(f["r31"], math.log(20 / 10))
    assert math.isclose(f["t31"], math.log(4 / 2))
    assert f["rCA"] == 0.0


def test_wave_features_three_legs() -> None:
    f = r.wave_features([0, 3, 5, 9], [100, 90, 95, 80], [100.0] * 10, [80.0] * 10)
    assert math.isclose(f["rCA"], math.log(15 / 10))
    assert math.isclose(f["rBA"], math.log(5 / 10))
    assert f["r21"] == 0.0


def test_log_ratio_clip_and_zero() -> None:
    assert r.log_ratio(0, 1) == 0.0
    assert r.log_ratio(1e9, 1) == r.RATIO_CLIP


def test_first_hit() -> None:
    assert r.first_hit([3, 1, 2], {2}) == 3
    assert r.first_hit([3, 1], {2}) is None


def test_tf_minutes() -> None:
    assert r.tf_minutes("5m") == 5.0
    assert r.tf_minutes("1h") == 60.0
    assert math.isclose(r.tf_minutes("1s"), 1 / 60)


def test_solve() -> None:
    x = r.solve([[2.0, 1.0], [1.0, 3.0]], [3.0, 5.0])
    assert math.isclose(x[0], 0.8) and math.isclose(x[1], 1.4)


def test_logistic_learns_the_sign() -> None:
    rows = [[float(v)] for v in range(-5, 6) if v]
    ys = [int(v[0] > 0) for v in rows]
    beta = r.fit_logistic(rows, ys, [1.0] * len(rows), 1.0, intercept=True)
    assert beta[1] > 0
    assert abs(beta[0]) < 1e-6  # symmetric data: no bias


def test_logistic_deterministic() -> None:
    rows = [[1.0, 0.5], [0.2, -1.0], [-0.7, 0.3], [0.9, 0.9]]
    ys = [1, 0, 0, 1]
    a = r.fit_logistic(rows, ys, [1.0] * 4, 1.0, intercept=False)
    b = r.fit_logistic(rows, ys, [1.0] * 4, 1.0, intercept=False)
    assert a == b
