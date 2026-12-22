"""P47: range analysis also runs with N = 9 (R-PIV-5); the harmony ratio is information (G-HRM-1).

The human decided the rule texts (2026-12-22); they are pinned so a silent edit is caught.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from test_wave_ends import _impulse_path, _request, _zig

from elliottlens.api.models import AnalyzeRequest
from elliottlens.api.service import run_analysis
from elliottlens.data.schema import Candle
from elliottlens.pivots.scale_selection import RANGE_EXTRA_N
from elliottlens.scoring.harmony import HarmonyChart

ROOT = Path(__file__).resolve().parent.parent
RULES = (ROOT / "docs" / "elliott_rules.md").read_text(encoding="utf-8").splitlines()

# --- rule texts ----------------------------------------------------------------------------------

R_UC_5 = (
    "- **R-UC-5** [KURAL] 5 dalgalı bir bacak (itki, diyagonal ya da 5 dalga gereken yerdeki "
    "doğrulanmamış bacak) uçta başlar ve uçta biter. 5 dalgalı kök de buna uyar. 3 dalgalı "
    "bacaklarda bu şart yoktur. Bir bacak, iki uç mumu arasındaki hiçbir mumun fitili başlangıç ya "
    "da bitiş fiyatını geçmiyorsa uçta başlar ve biter; eşitlik geçme sayılmaz."
)
R_UC_5_SCOPE = (
    "  - Kapsam: Bacak bittikten sonraki hareket bu kurala girmez; 5. dalgadan sonraki flat'in B "
    "dalgası 5'in ucunu aşabilir."
)
R_UC_5_EXCEPTION = (
    "  - İstisna: İtkide 4. dalga flat ise, bu flat'in B dalgası 5. dalganın ucunu aşabilir; "
    "5. dalganın 3. dalganın ucunu geçmesi şarttır. İstisna yalnızca iç yapısı görülen itkide "
    "uygulanır."
)
G_HRM_1 = (
    "- **G-HRM-1** Geometrik uyum oranı sayımın yanında bilgi olarak gösterilir; sıraya, puana ve "
    "elemeye girmez."
)


def test_the_rule_texts_are_the_decided_ones() -> None:
    index = RULES.index(R_UC_5)
    assert RULES[index + 1 : index + 3] == [R_UC_5_SCOPE, R_UC_5_EXCEPTION]
    assert G_HRM_1 in RULES


# --- N = 9 ---------------------------------------------------------------------------------------

SOL_1H = ROOT / "data" / "iyi_sayim" / "SOLUSDT_1h.json"  # git-ignored (raw data)
SOL_1H_SHA256 = "82e58d997d0bab3d4fcca891db01c2e63cd5a01d3298ed1439b71acab3e2b486"
FLAT = (  # the human's count: L 52,00 / H 63,27 / L 52,97 / H 61,58
    ("2026-12-04T23:00:00+00:00", "low", 52.00),
    ("2026-12-09T14:00:00+00:00", "high", 63.27),
    ("2026-12-16T18:00:00+00:00", "low", 52.97),
    ("2026-12-20T13:00:00+00:00", "high", 61.58),
)
MARGIN = 4 * RANGE_EXTRA_N


def test_nine_finds_the_sol_1h_flat_as_the_first_count() -> None:
    if not SOL_1H.exists():
        pytest.skip("data/iyi_sayim not present (raw data is git-ignored)")
    raw = SOL_1H.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == SOL_1H_SHA256
    rows: list[dict[str, Any]] = [
        {
            "timestamp": datetime.fromtimestamp(r[0] / 1000, UTC).isoformat(),
            **dict(zip(("open", "high", "low", "close", "volume"), r[1:6], strict=True)),
        }
        for r in json.loads(raw)
    ]
    at = {row["timestamp"]: i for i, row in enumerate(rows)}
    bars = [at[when] for when, _, _ in FLAT]
    assert [rows[b][side] for b, (_, side, _) in zip(bars, FLAT, strict=True)] == [
        price for _, _, price in FLAT
    ]
    body = {
        "symbol": "SOLUSDT",
        "timeframe": "1h",
        "candles": rows[bars[0] - MARGIN : bars[-1] + MARGIN + 1],
        "selection": {"start": FLAT[0][0], "end": FLAT[-1][0]},
    }
    drawn = [b - bars[0] for b in bars]
    answer = run_analysis(AnalyzeRequest.model_validate(body))
    first = answer.ranked_counts[0]
    assert (first.tree["structure"], first.tree["pivot_indices"]) == ("flat", drawn)
    assert answer.pivot_scale == 5  # the automatic N of the selection is still the reported one
    keys = [(str(c.tree["structure"]), tuple(c.tree["pivot_indices"])) for c in answer.ranked_counts]
    assert len(keys) == len(set(keys))  # both scales, every count once
    # With an N of the user there is no second run: the flat is missing.
    alone = run_analysis(AnalyzeRequest.model_validate(body | {"pivot_scale": 5}))
    assert drawn not in [c.tree["pivot_indices"] for c in alone.ranked_counts]


# --- harmony -------------------------------------------------------------------------------------

START = datetime(2026, 1, 1, tzinfo=UTC)


def _chart(*path: tuple[int, float], minutes: int = 5) -> HarmonyChart:
    """Candles on straight lines through ``(bar, price)``."""
    prices: list[float] = []
    for (a, low), (b, high) in pairwise(path):
        prices += [low + (high - low) * (i - a) / (b - a) for i in range(a, b)]
    prices.append(path[-1][1])
    step = timedelta(minutes=minutes)
    candles = [Candle(START + i * step, p, p, p, p, 1.0) for i, p in enumerate(prices)]
    return HarmonyChart(candles, step)


def test_equal_corrections_score_higher_than_uneven_ones() -> None:
    even = _chart((0, 0.0), (24, 10.0), (36, 6.0), (60, 20.0), (72, 16.0), (96, 26.0))
    uneven = _chart((0, 0.0), (24, 10.0), (26, 9.9), (60, 20.0), (108, 10.5), (132, 30.0))
    assert even.ratio((0, 24, 36, 60, 72, 96)) == 1.0
    ratio = uneven.ratio((0, 24, 26, 60, 108, 132))
    assert ratio is not None and 0 < ratio < 0.5


def test_no_ratio_without_two_corrections_or_a_known_interval() -> None:
    chart = _chart((0, 0.0), (24, 10.0), (36, 6.0), (60, 20.0))
    assert chart.ratio((0, 24, 36, 60)) is None  # three legs: one correction
    candles = [Candle(START, 1.0, 1.0, 1.0, 1.0, 1.0)] * 6
    assert HarmonyChart(candles, None).ratio((0, 1, 2, 3, 4, 5)) is None


def test_the_ratio_does_not_change_the_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    request = _request(_impulse_path(_zig(110.0, 105.0), 113.0), top_k=10)
    found = run_analysis(request).model_dump()
    assert len(found["ranked_counts"]) > 1
    assert any(count["harmony_ratio"] is not None for count in found["ranked_counts"])
    values = iter(range(1000))
    monkeypatch.setattr(HarmonyChart, "ratio", lambda self, bars: float(next(values)))
    other = run_analysis(request).model_dump()
    assert [count.pop("harmony_ratio") for count in other["ranked_counts"]] != [
        count.pop("harmony_ratio") for count in found["ranked_counts"]
    ]
    for answer in (found, other):
        answer["diagnostics"].pop("elapsed_ms", None)
    assert other == found
