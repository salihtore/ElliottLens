"""P54: a range analysis stays inside the selection (R-PIV-5) and lists no leg that hides a
farther price (R-UC-5 for three-wave legs, R-DEC-8).

The candles are synthetic, on the prices of the SOL 1h example (05.12 - 22.12).
"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest

from elliottlens.api.models import AnalyzeRequest
from elliottlens.api.selection import find_range_ends
from elliottlens.api.service import NO_RANGE_ENDS, run_analysis
from elliottlens.data.schema import Candle
from elliottlens.parser.recursive import WaveNode, wave_end_violations
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import CORRECTIVE_STRUCTURES, StructureKind
from elliottlens.validators.wave_ends import Wicks, wave_end_breaches

S = StructureKind
T0 = datetime(2026, 1, 1, tzinfo=UTC)
RULES = Path(__file__).resolve().parent.parent / "docs" / "elliott_rules.md"
R_UC_5_RANGE = (
    "  - Aralık analizinde bu şart 3 dalgalı bacaklarda da aranır. İstisna yalnızca iç yapısı "
    "görülen bacaktadır: flat'in B dalgası bacağın başlangıcını, üçgenin iç dalgaları bacağın "
    "bitişini aşabilir."
)


def test_the_rule_text_is_the_decided_one() -> None:
    assert R_UC_5_RANGE in RULES.read_text(encoding="utf-8").splitlines()


# --- candles -------------------------------------------------------------------------------------


def _line(points: Sequence[tuple[int, float]]) -> list[Candle]:
    """High = low candles on the lines between ``(bar, price)`` points."""
    prices = [points[0][1]]
    for (a, p), (b, q) in pairwise(points):
        prices += [p + (q - p) * i / (b - a) for i in range(1, b - a + 1)]
    return [
        Candle(T0 + i * timedelta(hours=1), p, p, p, p, 1.0) for i, p in enumerate(prices)
    ]


# The top of 04.12, the selected flat 52.00 - 63.27 - 52.97 - 61.58 with its inner turns, and the
# fall after it. Bars of the four points: 90, 201, 373, 464.
START, TOP, LOW, END = 90, 201, 373, 464
SOL = (
    (0, 60.0), (66, 70.9), (START, 52.0), (130, 62.97), (160, 58.58), (TOP, 63.27), (250, 55.96),
    (288, 58.71), (LOW, 52.97), (396, 58.65), (416, 54.66), (442, 60.5), (454, 57.4), (END, 61.58),
    (520, 56.0), (560, 57.0),
)  # fmt: skip


def _request(
    points: Sequence[tuple[int, float]], first: int, last: int, **extra: Any
) -> AnalyzeRequest:
    candles = _line(points)
    return AnalyzeRequest.model_validate(
        {
            "symbol": "SYN",
            "timeframe": "1h",
            "top_k": 10,
            "include_unverified": True,
            "candles": [
                {"timestamp": c.timestamp, "open": c.open, "high": c.high, "low": c.low,
                 "close": c.close, "volume": 1.0}
                for c in candles
            ],
            "selection": {"start": candles[first].timestamp, "end": candles[last].timestamp},
            **extra,
        }
    )  # fmt: skip


def _run(*args: Any, **extra: Any) -> dict[str, Any]:
    return run_analysis(_request(*args, **extra)).model_dump(mode="json")


# --- the ends (R-PIV-5) --------------------------------------------------------------------------


def _ends(first: int, last: int, points: Sequence[tuple[int, float]] = SOL) -> Any:
    found = find_range_ends(_line(points), first, last)
    return None if found is None else (found.rising, found.starts, found.ends)


def test_a_wide_selection_starts_at_its_first_turn_and_ends_near_its_end() -> None:
    """Two candles early and 54 late: nothing turns in the last tenth, so the last quarter is
    read; the 70.90 before the selection is not used."""
    assert _ends(START - 2, END + 54) == (True, (START,), (END,))
    assert _ends(START, END) == (True, (START,), (END,))


def test_the_ends_never_leave_the_selection() -> None:
    """The real low and high are just outside: they are not taken."""
    for first, last in ((START + 1, END - 1), (START + 5, END + 30), (START - 20, END - 5)):
        found = find_range_ends(_line(SOL), first, last)
        assert found is not None
        assert first <= min(found.starts) < max(found.ends) <= last


def test_the_first_turn_gives_the_direction() -> None:
    assert _ends(60, 400)[:2] == (False, (66,))  # the top of 70.90 is selected: down
    assert _ends(70, 470)[:2] == (True, (START,))


def test_a_start_without_an_end_on_its_side_is_passed_over() -> None:
    """A small top before the low: every later low near the end is above it."""
    points = ((0, 75.0), (40, 73.0), (55, 74.8), (70, 72.3), (200, 90.0), (240, 85.0), (300, 110.0),
              (360, 95.0), (420, 100.0))  # fmt: skip
    assert _ends(50, 330, points) == (True, (70,), (300,))
    # The same top with a lower low at the end is a start.
    down = (*points[:4], (200, 90.0), (300, 60.0), (420, 80.0))
    assert _ends(50, 310, down) == (False, (55,), (300,))


def test_outside_candles_only_refute_a_turn() -> None:
    """The first selected candle is the lowest selected one, but the fall began before it goes on
    until the real low only when that is selected."""
    candles = _line(SOL)
    found = find_range_ends(candles, START + 3, END)
    assert found is not None and START not in found.starts
    # Without the candles before it, bar START + 3 is refuted by none and counts as a turn.
    cut = find_range_ends(candles[START + 3 :], 0, END - START - 3)
    assert cut is not None and cut.starts == (0,)


def test_a_selection_without_two_turns_says_so() -> None:
    answer = _run(((0, 10.0), (200, 60.0)), 80, 140)
    assert answer["range_ends"] is None and answer["range_message"] == NO_RANGE_ENDS
    lists = ("ranked_counts", "early_counts", "unverified_counts", "near_misses")
    assert [answer[name] for name in lists] == [[], [], [], []]
    assert answer["fallback_count"] is None


# --- the measure ---------------------------------------------------------------------------------


def test_exempt_start_bars_are_free_beyond_the_start_only() -> None:
    lows, highs = (5.0, 5.0, 3.0, 7.0), (6.0, 12.0, 7.0, 9.0)
    wicks = Wicks(lows, highs)
    legs = ((0, 5.0), (3, 9.0))
    assert [b.end for b in wave_end_breaches(wicks, *legs, exempt_start=(1, 3))] == [True]
    assert [b.end for b in wave_end_breaches(wicks, *legs, exempt_start=(0, 1))] == [False, True]


# --- three-wave legs (R-UC-5) --------------------------------------------------------------------


def _tree(prices: Sequence[float], kind: StructureKind) -> tuple[WaveNode, dict[int, Pivot], Wicks]:
    """One structure whose legs are unseen, with candles straight between its points."""
    step = 4
    candles = _line([(i * step, p) for i, p in enumerate(prices)])
    bars = tuple(range(0, step * len(prices), step))
    up = prices[1] > prices[0]
    by_bar = {
        bar: Pivot(bar, T0, price, "L" if (i % 2 == 0) == up else "H", 2)
        for i, (bar, price) in enumerate(zip(bars, prices, strict=True))
    }
    legs = tuple(
        WaveNode(S.UNKNOWN, 1, "x", a, b, (a, b), (), verified=False) for a, b in pairwise(bars)
    )
    node = WaveNode(kind, 0, "x", bars[0], bars[-1], bars, (), legs)
    return node, by_bar, Wicks.of(candles, every_leg=True)


@pytest.mark.parametrize(
    ("prices", "kind", "holds"),
    [
        ((10, 15, 12, 18), S.ZIGZAG, True),
        ((10, 18, 12, 16), S.ZIGZAG, False),  # A is the real end
        ((10, 15, 8, 18), S.FLAT, True),  # exception: B beyond the start
        ((10, 15, 8, 18), S.CORRECTIVE, True),  # the same three waves without a name
        ((10, 18, 8, 16), S.FLAT, False),  # but not beyond the end
        ((20, 10, 18, 12, 16, 14), S.TRIANGLE, True),  # exception: every inner wave
        ((20, 10, 22, 12, 16, 14), S.TRIANGLE, False),  # but not beyond the start
    ],
)
def test_a_seen_three_wave_leg(
    prices: tuple[float, ...], kind: StructureKind, holds: bool
) -> None:
    node, by_bar, wicks = _tree(prices, kind)
    found = wave_end_violations(node, by_bar, wicks, leg=True)
    assert (found == ()) is holds
    assert all(v.rule_id is RuleId.R_UC_5 for v in found)
    # The count itself is no leg, and outside a range analysis three-wave legs are free.
    assert wave_end_violations(node, by_bar, wicks) == ()
    assert wave_end_violations(node, by_bar, Wicks(wicks.lows, wicks.highs), leg=True) == ()


def test_the_exceptions_hold_at_the_edge_of_a_wider_leg() -> None:
    """A combo that opens with a flat and closes with a triangle shares its ends with them."""
    prices = (10, 15, 8, 16, 11, 30, 20, 28, 22, 26)
    _, by_bar, wicks = _tree(prices, S.TRIANGLE)
    bars = tuple(by_bar)

    def part(kind: StructureKind, a: int, b: int) -> WaveNode:
        inner = bars[a : b + 1]
        return WaveNode(kind, 1, "x", inner[0], inner[-1], inner, ())

    legs = (part(S.FLAT, 0, 3), part(S.ZIGZAG, 3, 4), part(S.TRIANGLE, 4, 9))
    ends = (bars[0], bars[3], bars[4], bars[9])
    combo = WaveNode(S.DOUBLE_COMBO, 0, "x", ends[0], ends[-1], ends, (), legs)
    assert wave_end_violations(combo, by_bar, wicks, leg=True) == ()
    zigzags = tuple(
        WaveNode(S.ZIGZAG, 1, "x", x.start_pivot_index, x.end_pivot_index, x.pivot_indices, ())
        for x in legs
    )
    plain = WaveNode(S.DOUBLE_ZIGZAG, 0, "x", ends[0], ends[-1], ends, (), zigzags)
    assert len(wave_end_violations(plain, by_bar, wicks, leg=True)) == 2


def test_an_unseen_leg_has_no_exception() -> None:
    """Its real extreme lies inside: the structure around it does not hold."""
    node, by_bar, wicks = _tree((10, 15, 12, 18), S.ZIGZAG)
    lows = list(wicks.lows)
    lows[6] = 11.0  # inside wave B (15 -> 12), below its end
    spiked = Wicks(tuple(lows), wicks.highs, every_leg=True)
    (found,) = wave_end_violations(node, by_bar, spiked)
    assert "leg 2" in found.message and "11.0" in found.message
    assert wave_end_violations(node, by_bar, Wicks(tuple(lows), wicks.highs)) == ()


def test_the_fallback_search_forgives_seen_fives_only() -> None:
    node, by_bar, wicks = _tree((10, 13, 11, 18, 14, 16), S.IMPULSE)
    assert wave_end_violations(node, by_bar, wicks)
    fallback = wicks.for_fallback()
    assert fallback is not None
    assert wave_end_violations(node, by_bar, fallback) == ()
    short, by_bar, wicks = _tree((10, 18, 12, 16), S.ZIGZAG)
    fallback = wicks.for_fallback()
    assert fallback is not None and wave_end_violations(short, by_bar, fallback, leg=True)
    assert Wicks(wicks.lows, wicks.highs).for_fallback() is None  # live: nothing is judged


# --- the example ---------------------------------------------------------------------------------


Leg = tuple[str, dict[str, Any], int, int, bool]


def _legs(answer: dict[str, Any]) -> Iterator[Leg]:
    """Every leg of every list: list name, the leg, first and last bar, does it rise.

    A count goes the way of the range; its waves alternate and the first goes with it.
    """
    if answer["range_ends"] is None:
        return
    rising = answer["range_ends"]["direction"] == "up"

    def walk(name: str, node: dict[str, Any], up: bool) -> Iterator[Leg]:
        for i, child in enumerate(node["children"]):
            goes_up = up == (i % 2 == 0)
            yield name, child, child["start_pivot_index"], child["end_pivot_index"], goes_up
            yield from walk(name, child, goes_up)

    for name in ("ranked_counts", "early_counts"):
        for item in answer[name]:
            yield from walk(name, item["tree"], rising)
    if answer["fallback_count"]:
        yield from walk("fallback_count", answer["fallback_count"]["count"]["tree"], rising)
    for item in answer["unverified_counts"]:
        for i, leg in enumerate(item["legs"]):
            up = rising == (i % 2 == 0)
            yield "unverified_counts", leg, leg["start_bar"], leg["end_bar"], up


def _check_no_unseen_leg_hides_a_price(answer: dict[str, Any]) -> int:
    lows = [c["low"] for c in answer["candles"]]
    highs = [c["high"] for c in answer["candles"]]
    checked = 0
    for name, leg, a, b, up in _legs(answer):
        if leg["structure"] not in (None, "unknown") or b - a < 2:
            continue
        ends = (lows[a], highs[b]) if up else (lows[b], highs[a])
        inside = min(lows[a + 1 : b]), max(highs[a + 1 : b])
        assert ends[0] <= inside[0] and inside[1] <= ends[1], (name, leg)
        checked += 1
    return checked


@pytest.mark.parametrize(("early", "late"), [(0, 0), (2, 54), (20, 20)])
def test_the_selected_flat_is_listed_and_nothing_starts_elsewhere(early: int, late: int) -> None:
    answer = _run(SOL, START - early, END + late)
    ends = answer["range_ends"]
    assert (ends["direction"], ends["start"]["price"], ends["end"]["price"]) == ("up", 52.0, 61.58)
    assert (ends["start"]["shift"], ends["end"]["shift"]) == (early, -late)
    assert _check_no_unseen_leg_hides_a_price(answer) > 0
    assert not any(c["high"] > 63.27 for c in answer["candles"])  # 70.90 is not even read
    wanted = [0, TOP - START, LOW - START, END - START]
    found = [
        (item.get("tree") or item)["structure"]
        for name in ("ranked_counts", "unverified_counts")
        for item in answer[name]
        if (item.get("tree") or item)["pivot_indices"] == wanted
    ]
    assert "flat" in found


def test_the_absurd_counts_are_gone() -> None:
    """No A that ends below the top it saw, no E that dips to 53, no zigzag with an A at 58."""
    answer = _run(SOL, START, END)
    candles = answer["candles"]
    for name in ("ranked_counts", "unverified_counts"):
        for item in answer[name]:
            bars = (item.get("tree") or item)["pivot_indices"]
            first = candles[bars[1]]["high"]
            if (item.get("tree") or item)["structure"] in ("flat", "zigzag"):
                assert first == max(c["high"] for c in candles[: bars[1] + 1])
            if (item.get("tree") or item)["structure"] == "triangle":
                assert min(c["low"] for c in candles[bars[4] : bars[5]]) >= candles[bars[4]]["low"]


@pytest.mark.parametrize("seed", [6, 125, 190, 221, 2171])  # with every list and the fallback
def test_every_list_of_a_random_range_holds_the_rule(seed: int) -> None:
    from tests.test_fallback_count import _range

    request, _ = _range(seed)
    answer = run_analysis(
        request.model_copy(update={"include_unverified": True})
    ).model_dump(mode="json")
    _check_no_unseen_leg_hides_a_price(answer)
    selected = answer["range_ends"]
    if selected is not None:
        assert selected["start"]["shift"] >= 0 >= selected["end"]["shift"]
    # Seen three-wave legs, in every list, end at their extreme unless they are triangles.
    three = {s.value for s in CORRECTIVE_STRUCTURES} - {"triangle"}
    highs = [c["high"] for c in answer["candles"]]
    lows = [c["low"] for c in answer["candles"]]
    for name, leg, a, b, up in _legs(answer):
        if name == "unverified_counts" or leg["structure"] not in three or b - a < 2:
            continue
        last = leg["children"][-1]["structure"] if leg["children"] else None
        if last == "triangle":
            continue
        if up:
            assert max(highs[a + 1 : b]) <= highs[b], (name, leg["structure"], a, b)
        else:
            assert min(lows[a + 1 : b]) >= lows[b], (name, leg["structure"], a, b)
