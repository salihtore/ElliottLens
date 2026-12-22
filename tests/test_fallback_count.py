"""P48 (R-DEC-8): without a valid count, the best count dropped only for R-UC-5 is given apart."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from elliottlens.api import service
from elliottlens.api.incremental import IncrementalAnalyzer
from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, CandleIn, SelectionIn
from elliottlens.api.service import run_analysis
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.parser.lower_tf import LowerTimeframeVerifier, align_lower_timeframe
from elliottlens.parser.recursive import WaveNode
from elliottlens.parser.wave_end_report import wave_end_warnings
from elliottlens.pivots.types import Pivot
from elliottlens.validators.types import MOTIVE_STRUCTURES, StructureKind, WavePosition
from elliottlens.validators.wave_ends import Wicks

RULES = Path(__file__).resolve().parent.parent / "docs" / "elliott_rules.md"
START = datetime(2026, 1, 1, tzinfo=UTC)
STEP = timedelta(minutes=5)
WICK = 0.01

R_DEC_8 = (
    "- **R-DEC-8** Kurallara uyan hiç sayım yoksa, yalnızca R-UC-5 yüzünden elenen sayımların en "
    "iyisi yedek sayım olarak ayrıca verilir. En iyisi R-DEC-6 sırasıyla seçilir. Yedek sayım "
    "geçerli sayılmaz ve R-UC-5 uyarısıyla gösterilir. Canlı analizde ve aralık analizinde "
    "uygulanır. Fiyatla geçersizleşmiş bir sayım yedek olamaz. Aralık analizinde baştan sona uyan "
    "sayım yoksa, bitişe varmayan geçerli sayımlar olsa bile yedek sayım verilir. Aralık "
    "analizinde yedek sayımın 3 dalgalı bacakları R-UC-5'e uymak zorundadır."
)


def _candles(prices: Sequence[float], step: int = 3) -> list[CandleIn]:
    """Candles on straight lines through ``prices``, one turning point every ``step`` candles."""
    path = [prices[0]]
    for a, b in pairwise(prices):
        path += [a + (b - a) * k / step for k in range(1, step + 1)]
    return [
        CandleIn(timestamp=START + i * STEP, open=p, high=p + WICK, low=p - WICK, close=p, volume=1)
        for i, p in enumerate(path)
    ]


def _live(candles: Sequence[CandleIn]) -> AnalyzeRequest:
    return AnalyzeRequest(
        candles=list(candles), symbol="X", timeframe="5m", pivot_scale=2, top_k=10
    )


def _five(a: float, b: float) -> list[float]:
    return [a + (b - a) * x for x in (0.25, 0.12, 0.7, 0.5, 1.0)]


def _short_five(a: float, b: float) -> list[float]:
    """A five whose third wave, not its fifth, is the extreme."""
    return [a + (b - a) * x for x in (0.25, 0.12, 1.1, 0.8, 1.0)]


def _three(a: float, b: float) -> list[float]:
    return [a + (b - a) * x for x in (0.6, 0.3, 1.0)]


HEAD = [103.0, 101.5, 100.0]
ZIGZAG = [*HEAD, *_five(100, 110), *_three(110, 105), *_five(105, 118), 114.0, 115.0]
SHORT_C = [*HEAD, *_five(100, 110), *_three(110, 105), *_short_five(105, 118), 114.0, 115.0]
SHORT_A_C = [
    *HEAD, *_short_five(100, 110), *_three(110, 105), *_short_five(105, 118), 114.0, 115.0,
]  # fmt: skip
IMPULSE = [
    *HEAD, *_five(100, 104), *_three(104, 102), *_five(102, 110), *_three(110, 105),
    *_short_five(105, 114), 111.0, 112.0,
]  # fmt: skip
# Wave B passes the start of wave A (R-ZZ-2) and wave C is short: two different rules.
B_BEYOND = [*HEAD, *_five(100, 110), *_three(110, 99), *_short_five(99, 112), 108.0, 109.0]


def _check_warnings(answer: AnalyzeResponse, candles: Sequence[CandleIn]) -> None:
    """Every named extreme is the wick of its candle, inside the leg and beyond the point."""
    fallback = answer.fallback_count
    assert fallback is not None and fallback.violations
    kinds = {p.index: p.kind for p in fallback.pivots}
    for item in fallback.violations:
        point, extreme = candles[item.bar], candles[item.extreme_bar]
        high = kinds[item.bar] == "H"
        assert item.rule_id == "R-UC-5" and item.message.startswith("R-UC-5: ")
        assert (item.timestamp, item.extreme_timestamp) == (point.timestamp, extreme.timestamp)
        assert item.price == (point.high if high else point.low)
        assert item.extreme_price == (extreme.high if high else extreme.low)
        assert item.extreme_price > item.price if high else item.extreme_price < item.price
        assert (item.extreme_bar < item.bar) == (item.side == "end")


def test_the_rule_text_is_the_decided_one() -> None:
    assert R_DEC_8 in RULES.read_text(encoding="utf-8").splitlines()


# --- a valid count exists ------------------------------------------------------------------------


def test_with_a_valid_count_there_is_no_fallback_and_no_extra_search(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    request = _live(_candles(ZIGZAG))
    answer = run_analysis(request)
    assert answer.ranked_counts and answer.fallback_count is None

    def fail(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("the fallback was searched")

    parse = service.parse_levels
    monkeypatch.setattr(
        service, "parse_levels", lambda *a, **k: parse(*a, **k) if k.get("wave_ends", True) else fail()
    )
    monkeypatch.setattr(service, "_fallback_count", fail)
    assert run_analysis(request) == answer


def test_the_rest_of_an_empty_answer_is_unchanged(monkeypatch: pytest.MonkeyPatch) -> None:
    request = _live(_candles(SHORT_C))
    answer = run_analysis(request)
    assert answer.fallback_count is not None
    assert (answer.status, answer.total_valid_counts) == ("corrective_or_uncertain", 0)
    assert answer.ranked_counts == []
    monkeypatch.setattr(service, "with_fallback", lambda structure: structure)
    before = run_analysis(request)
    assert before == answer.model_copy(update={"fallback_count": None})


# --- the fallback and its warning ----------------------------------------------------------------


def test_the_fallback_names_the_candle_and_the_price_of_the_real_extreme() -> None:
    candles = _candles(SHORT_C)
    answer = run_analysis(_live(candles))
    fallback = answer.fallback_count
    assert fallback is not None
    tree = fallback.count.tree
    assert (tree["structure"], tree["pivot_indices"]) == ("zigzag", [6, 21, 30, 45])
    assert (fallback.count.rank, fallback.count.tie_group) == (1, None)
    (found,) = fallback.violations
    assert (found.leg, found.side, found.point) == (["C"], "end", "C")
    assert (found.bar, found.timestamp, found.price) == (45, START + 45 * STEP, 118 + WICK)
    assert (found.extreme_bar, found.extreme_timestamp) == (39, START + 39 * STEP)
    assert found.extreme_price == pytest.approx(119.3 + WICK) and found.interval is None
    assert "UTC+3 01.01.2026 06:15:00" in found.message
    _check_warnings(answer, candles)


def test_every_breach_is_listed() -> None:
    candles = _candles(SHORT_A_C)
    answer = run_analysis(_live(candles))
    assert answer.fallback_count is not None
    found = answer.fallback_count.violations
    assert [(v.leg, v.bar, v.extreme_bar) for v in found] == [(["A"], 21, 15), (["C"], 45, 39)]
    _check_warnings(answer, candles)


def test_a_breach_on_the_lower_candles_is_named_there() -> None:
    """A wave C verified only on the 1m candles: their candle, the bar of the 5m one."""
    lower = [
        Candle(START + i * timedelta(minutes=1), c.open, c.high, c.low, c.close, 1.0)
        for i, c in enumerate(_candles(SHORT_C, step=10)[:-1])
    ]
    upper = [
        Candle(
            part[0].timestamp, part[0].open, max(c.high for c in part), min(c.low for c in part),
            part[-1].close, 1.0,
        )
        for part in (lower[i : i + 5] for i in range(0, len(lower), 5))
    ]  # fmt: skip
    # Turning points 2, 7, 10, 13 (of wave C) and 15 of SHORT_C, 10 lower candles apart.
    bars = [2 * turn for turn in (2, 7, 10, 15)]
    kinds = ("L", "H", "L", "H")
    pivots = {
        b: Pivot(b, upper[b].timestamp, upper[b].high if k == "H" else upper[b].low, k, 4)
        for b, k in zip(bars, kinds, strict=True)
    }
    aligned = align_lower_timeframe(
        OHLCVSeries(tuple(upper), "X", "5m"), OHLCVSeries(tuple(lower), "X", "1m"), "1m", base_scale=8
    )

    def wave_c(**mode: bool) -> tuple[WaveNode, ...]:
        verifier = LowerTimeframeVerifier(aligned, **mode)
        return verifier.verify(pivots[bars[2]], pivots[bars[3]], 2, WavePosition.WAVE_C)[0]

    fives = [n for n in wave_c(note_wave_ends=True) if n.structure in MOTIVE_STRUCTURES]
    assert fives and not [n for n in wave_c(wave_ends=True) if n.structure in MOTIVE_STRUCTURES]
    three = WaveNode(StructureKind.CORRECTIVE, 1, "x", bars[0], bars[1], tuple(bars[:2]), ())
    legs = (three, replace(three, start_pivot_index=bars[1], end_pivot_index=bars[2]), fives[0])
    zigzag = WaveNode(StructureKind.ZIGZAG, 0, "root", bars[0], bars[3], tuple(bars), (), legs)
    (found,) = wave_end_warnings(zigzag, pivots, upper, Wicks.of(upper))
    assert (found.path, found.end, found.point, found.interval) == (("C",), True, "C", "1m")
    assert (found.time, found.extreme_time) == (lower[150].timestamp, lower[130].timestamp)
    assert (found.price, found.extreme_price) == (lower[150].high, lower[130].high)
    assert (found.bar, found.extreme_bar) == (30, 26)


# --- which count ---------------------------------------------------------------------------------


def test_a_count_that_breaks_another_rule_too_is_no_fallback() -> None:
    answer = run_analysis(_live(_candles(B_BEYOND)))
    assert not answer.ranked_counts
    fallback = answer.fallback_count
    assert fallback is None or fallback.count.tree["pivot_indices"][0] != 6
    # Wave 2 passes the start of wave 1 (R-IMP-1) and wave 5 is short: nothing is left.
    broken = [103.0, 100.0, 104.0, 98.0, 110.0, 106.0, 109.0, 107.0, 108.0]
    answer = run_analysis(_live(_candles(broken)))
    assert not answer.ranked_counts and answer.fallback_count is None


def test_a_count_invalidated_by_price_is_no_fallback() -> None:
    """Human decision (2026-12-22): R-DEC-5 counts as a rule the fallback has to obey."""
    before = run_analysis(_live(_candles([*SHORT_C[:-2], 107.0]))).fallback_count
    assert before is not None and before.count.invalidated_by_price is False
    level = before.count.invalidation.price
    assert level < 107
    candles = _candles([*SHORT_C[:-2], level - 1])
    request = _live(candles)
    series = service.prepare_series(request)
    levels = service.analysis_levels(series, 2, wave_ends=False)
    _, ranking = service.rank_levels(series, levels, mode="recent", max_depth=2, top_k=None)
    assert ranking.ranked_counts and all(rc.invalidated_by_price for rc in ranking.ranked_counts)
    answer = run_analysis(request)
    assert not answer.ranked_counts and answer.fallback_count is None


def test_the_wider_of_two_candidates_wins_over_the_better_score() -> None:
    request = _live(_candles(IMPULSE))
    series = service.prepare_series(request)
    levels = service.analysis_levels(series, 2, wave_ends=False)
    _, ranking = service.rank_levels(series, levels, mode="recent", max_depth=2, top_k=None)
    wide, narrow = ranking.ranked_counts
    assert wide.score_breakdown.total < narrow.score_breakdown.total
    fallback = run_analysis(request).fallback_count
    assert fallback is not None
    assert fallback.count.tree["pivot_indices"] == list(wide.count.pivot_indices)
    assert fallback.count.tree["structure"] == "impulse"


# --- live and range ------------------------------------------------------------------------------


def test_every_live_step_equals_the_full_analysis() -> None:
    candles = _candles(SHORT_C)
    live = IncrementalAnalyzer(symbol="X", interval="5m", pivot_scale=2, top_k=10)
    seen = []
    for stop in range(len(candles) - 6, len(candles) + 1):
        answer = live.analyze(candles[:stop])
        assert answer == run_analysis(live.request(candles[:stop]))
        seen.append(answer.fallback_count is not None)
    assert seen[-1] and live.stats.incremental_updates  # also on a reused structure


SELECTED, MARGIN = 150, 36


def _range(seed: int, **more: Any) -> tuple[AnalyzeRequest, list[CandleIn]]:
    """A selection of a seeded random walk, and its candles."""
    rng = random.Random(seed)
    path = [100.0]
    for _ in range(SELECTED + 2 * MARGIN):
        path.append(round(path[-1] + rng.gauss(0, 1), 2))
    candles = [
        CandleIn(
            timestamp=START + i * STEP,
            open=a,
            close=b,
            high=round(max(a, b) + rng.random() * 0.5, 2),
            low=round(min(a, b) - rng.random() * 0.5, 2),
            volume=1,
        )
        for i, (a, b) in enumerate(pairwise(path), start=1)
    ]
    chosen = candles[MARGIN : MARGIN + SELECTED]
    selection = SelectionIn(start=chosen[0].timestamp, end=chosen[-1].timestamp)
    request = AnalyzeRequest(
        candles=candles, symbol="X", timeframe="5m", top_k=10, selection=selection, **more
    )
    return request, chosen


def test_a_range_without_a_count_on_both_scales_has_a_fallback() -> None:
    # P54: other seeds than before, the ends stay inside the selection and three-wave legs hold
    # R-UC-5; the bars are those of the answer's candles (from the real start to the real end).
    request, _ = _range(190)
    answer = run_analysis(request)
    assert answer.pivot_scale == 5 and not answer.ranked_counts
    _check_warnings(answer, answer.candles)


def test_a_count_found_with_nine_leaves_no_fallback() -> None:
    alone, _ = _range(2171, pivot_scale=5)  # the automatic N by itself
    assert run_analysis(alone).fallback_count is not None
    both, _ = _range(2171)
    answer = run_analysis(both)
    assert answer.ranked_counts and answer.fallback_count is None


def test_a_count_that_stops_before_the_end_does_not_replace_the_fallback() -> None:
    """R-DEC-8 (P53, human decision): without a count to the end the fallback is given, and the
    valid counts that stop before it stay in their own list."""
    request, _ = _range(125)
    answer = run_analysis(request)
    last = len(answer.candles) - 1
    assert not answer.ranked_counts and answer.early_counts
    assert all(c.tree["end_pivot_index"] < last for c in answer.early_counts)
    _check_warnings(answer, answer.candles)
    assert answer.fallback_count is not None
    count = answer.fallback_count.count
    assert (count.tree["start_pivot_index"], count.tree["end_pivot_index"]) == (0, last)
    assert not count.invalidated_by_price
    assert answer.range_message is None and answer.near_misses == []


def test_the_fallback_may_come_from_nine() -> None:
    alone, _ = _range(221, pivot_scale=5)
    assert run_analysis(alone).fallback_count is None
    both, _ = _range(221)
    answer = run_analysis(both)
    assert not answer.ranked_counts
    _check_warnings(answer, answer.candles)
