"""P53: a range analysis counts from the range's real start to its real end (R-PIV-5), schema 1.18.

The ends are looked for inside the selection (P54), every count starts at the found start, and a
count that stops before the end is listed on its own (``early_counts``).
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fractal_fixtures import fractal_prices

from elliottlens.api.models import AnalyzeRequest, RangeEndOut, RangeEndsOut
from elliottlens.api.selection import MAX_TURN_REACH, find_range_ends
from elliottlens.api.service import EARLY_LIST_SIZE, NO_COUNT_FROM_START, run_analysis
from elliottlens.data.loader import load_csv
from elliottlens.data.schema import Candle
from elliottlens.parser.variant_search import select_tied_end
from elliottlens.pivots.types import Pivot
from tests.test_fallback_count import MARGIN, SELECTED, _range
from tests.test_range_analysis import PAD, STEP, _candles
from tests.test_variant_limit import _Verifier

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
T0 = datetime(2026, 1, 1, tzinfo=UTC)

RISE = fractal_prices((10.0, 14.0, 12.0, 18.0, 15.5, 20.0), "53535")
FALL = tuple(30.0 - p for p in RISE)  # 20 -> 10
LAST = STEP * (len(RISE) - 1)  # bar of the last price, the selection starting at the first one


def _body(prices: tuple[float, ...], first: int = 0, last: int = 0, **extra: Any) -> dict[str, Any]:
    """The pattern with margins; the selection is moved by ``first`` and ``last`` candles."""
    candles = _candles(prices)
    return {
        "symbol": "SYN",
        "timeframe": "1h",
        "candles": candles,
        "selection": {
            "start": candles[PAD + first]["timestamp"],
            "end": candles[PAD + STEP * (len(prices) - 1) + last]["timestamp"],
        },
        "top_k": 10,
        "include_unverified": True,
        **extra,
    }


def _run(body: dict[str, Any]) -> dict[str, Any]:
    return run_analysis(AnalyzeRequest.model_validate(body)).model_dump(mode="json")


def _starts(answer: dict[str, Any]) -> set[int]:
    """The first bar of everything the answer lists."""
    trees = [c["tree"] for c in (*answer["ranked_counts"], *answer["early_counts"])]
    trees += answer["verified_substructures"]
    if answer["fallback_count"]:
        trees.append(answer["fallback_count"]["count"]["tree"])
    bars = {tree["start_pivot_index"] for tree in trees}
    bars |= {c["pivot_indices"][0] for c in answer["unverified_counts"] or ()}
    return bars | {m["start_bar"] for m in answer["near_misses"]}


# --- every count starts at the found start -------------------------------------------------------


@pytest.mark.parametrize(
    ("prices", "direction", "kinds"), [(RISE, "up", ("L", "H")), (FALL, "down", ("H", "L"))]
)
def test_every_count_starts_at_the_end_the_price_left(
    prices: tuple[float, ...], direction: str, kinds: tuple[str, str]
) -> None:
    """10 -> 20: every count starts at the low of 10; 20 -> 10: at the high of 20."""
    answer = _run(_body(prices))
    ends = answer["range_ends"]
    assert ends["direction"] == direction
    assert [(ends[k]["price"], ends[k]["kind"], ends[k]["shift"]) for k in ("start", "end")] == [
        (prices[0], kinds[0], 0), (prices[-1], kinds[1], 0),
    ]
    assert answer["ranked_counts"] and answer["early_counts"]
    assert _starts(answer) == {0}
    first = answer["ranked_counts"][0]["tree"]
    assert (first["structure"], first["end_pivot_index"]) == ("impulse", LAST)
    assert answer["candles"][0]["low" if direction == "up" else "high"] == prices[0]


@pytest.mark.parametrize(("prices"), [RISE, FALL])
def test_the_real_ends_are_found_inside_a_wider_selection(prices: tuple[float, ...]) -> None:
    """Selected 5 candles too early and 3 too late, and 3 and 5: the same analysis (P54: a
    selection that leaves a real end out is counted from another one)."""
    exact = _run(_body(prices))
    for first, last in ((-5, 3), (-3, 5)):
        body = _body(prices, first, last)
        answer = _run(body)
        start, end = answer["range_ends"]["start"], answer["range_ends"]["end"]
        assert (start["shift"], end["shift"]) == (-first, -last)
        assert (start["price"], end["price"]) == (prices[0], prices[-1])
        assert _stamp(start["selected_timestamp"]) == _stamp(body["selection"]["start"])
        assert _stamp(end["selected_timestamp"]) == _stamp(body["selection"]["end"])
        assert start["timestamp"] == answer["first_timestamp"] == answer["selection"]["start"]
        assert end["timestamp"] == answer["last_timestamp"] == answer["selection"]["end"]
        assert answer["ranked_counts"] == exact["ranked_counts"]


def _stamp(text: str) -> datetime:
    return datetime.fromisoformat(text)


def _line(count: int, dips: dict[int, float], peaks: dict[int, float]) -> list[Candle]:
    """A rising line of ``count`` candles from 100, with single lows and highs."""
    return [
        Candle(T0 + i * timedelta(hours=1), p, peaks.get(i, p), dips.get(i, p), p, 1.0)
        for i, p in ((i, 100.0 + i) for i in range(count))
    ]


@pytest.mark.parametrize(
    ("selected", "tenth", "quarter"), [(100, 10, 25), (109, 10, 27), (500, 50, 125), (20, 2, 5)]
)
def test_the_end_is_in_the_last_tenth_else_in_the_last_quarter(
    selected: int, tenth: int, quarter: int
) -> None:
    """P54: a turn of the last tenth wins over a farther one before it."""
    first, last = 100, 100 + selected - 1

    def ends_with(peaks: dict[int, float]) -> tuple[int, ...] | None:
        found = find_range_ends(_line(last + 100, {first: 1.0}, peaks), first, last)
        assert found is None or (found.rising, found.starts) == (True, (first,))
        return None if found is None else found.ends

    in_tenth, before_it = last - tenth + 1, last - tenth
    assert ends_with({in_tenth: 5000.0}) == (in_tenth,)
    assert ends_with({before_it: 5000.0}) == (before_it,)
    assert ends_with({last - quarter + 1: 5000.0}) == (last - quarter + 1,)
    # Nothing in the last quarter, and nothing outside the selection is an end.
    assert ends_with({last - quarter: 5000.0}) is None
    assert ends_with({last + 1: 5000.0}) is None
    if selected == 500:  # here the reach of a turn (36) is less than a tenth
        assert ends_with({before_it: 6000.0, last: 5000.0}) == (last,)


@pytest.mark.parametrize(("selected", "reach"), [(100, 10), (500, MAX_TURN_REACH)])
def test_a_turn_is_judged_on_the_candles_within_reach(selected: int, reach: int) -> None:
    """A tenth of the selection on both sides, at most 36 candles; also outside the selection."""
    assert MAX_TURN_REACH == 36
    first, last = 100, 100 + selected - 1

    def starts_with(outside: int) -> tuple[int, ...] | None:
        dips = {first: 50.0, first - outside: 40.0}
        found = find_range_ends(_line(last + 100, dips, {last: 5000.0}), first, last)
        return None if found is None else found.starts

    assert starts_with(reach + 1) == (first,)  # the lower low is out of reach
    assert starts_with(reach) is None  # refuted, and no other candle of the line is a turn


def test_the_moves_around_the_selection_do_not_set_the_direction() -> None:
    """The selection starts and ends in the moves before and after the rise: its first price is
    above its last one, but only the low and the high are turning points."""
    body = _body(RISE, -10, 10)
    candles = body["candles"]
    steep = {i: 10.0 + 3.0 * (PAD - i) for i in range(PAD)}  # a fall of 3 per candle into the low
    for i, price in steep.items():
        candles[i] |= dict.fromkeys(("open", "high", "low", "close"), price)
    assert candles[PAD - 10]["open"] > candles[PAD + LAST + 10]["close"]
    ends = _run(body)["range_ends"]
    assert (ends["direction"], ends["start"]["price"], ends["end"]["price"]) == ("up", 10.0, 20.0)


@pytest.mark.parametrize(
    ("legs", "taken"), [(set(), 0), ({(8, 20)}, 8), ({(0, 20), (8, 20)}, 0), ({(0, 20)}, 0)]
)
def test_of_two_equal_ends_the_one_with_a_verified_leg_is_taken(
    legs: set[tuple[int, int]], taken: int
) -> None:
    """R-PIV-2: the leg the end opens inside the range decides; the first candle when equal."""

    def pivot(bar: int, price: float, kind: Any) -> Pivot:
        return Pivot(bar, T0 + timedelta(hours=bar), price, kind, 2)

    lows = [pivot(0, 10.0, "L"), pivot(8, 10.0, "L")]
    found = select_tied_end(lows, pivot(20, 14.0, "H"), max_depth=2, lower_verifier=_Verifier(legs))
    assert found.index == taken


# --- the lists -----------------------------------------------------------------------------------


def test_a_count_from_the_middle_is_in_no_list() -> None:
    """The same candles without a selection do have counts that start later."""
    body = _body(RISE)
    plain = _run({k: v for k, v in body.items() if k != "selection"} | {"pivot_scale": 2})
    assert _starts(plain) - {PAD}
    assert _starts(_run(body)) == {0}


def test_the_fallback_starts_and_ends_at_the_found_ends() -> None:
    for seed in (190, 221, 282):  # P54: other seeds, fewer candidates are left
        request, _ = _range(seed)
        answer = run_analysis(request).model_dump(mode="json")
        assert _starts(answer) == {0}
        assert answer["fallback_count"] is not None
        assert not answer["ranked_counts"] and not answer["early_counts"]
        tree = answer["fallback_count"]["count"]["tree"]
        assert (tree["start_pivot_index"], tree["end_pivot_index"]) == (
            0, answer["candle_count"] - 1,
        )


def test_a_count_that_stops_before_the_end_is_only_in_its_own_list() -> None:
    answer = _run(_body(RISE))
    end = answer["candle_count"] - 1
    assert {c["tree"]["end_pivot_index"] for c in answer["ranked_counts"]} == {end}
    assert {c["pivot_indices"][-1] for c in answer["unverified_counts"]} <= {end}
    assert {m["end_bar"] for m in answer["near_misses"]} <= {end}
    early = answer["early_counts"]
    assert 0 < len(early) <= EARLY_LIST_SIZE == 10
    assert answer["total_early_counts"] >= len(early)
    assert [c["rank"] for c in early] == list(range(1, len(early) + 1))
    assert all(c["tree"]["end_pivot_index"] < end for c in early)
    # Every pivot an early count names can be drawn.
    known = {p["index"] for p in (*answer["pivots"], *answer["verification_pivots"])}
    assert {bar for c in early for bar in c["tree"]["pivot_indices"]} <= known
    assert answer["total_valid_counts"] == len(answer["ranked_counts"])


def test_without_a_count_the_answer_is_empty_and_says_so() -> None:
    """A plain rise has no pivot inside: nothing to count, and no other start is tried."""
    answer = _run(_body(tuple(10.0 + i for i in range(11))))
    assert (answer["range_ends"]["start"]["price"], answer["candle_count"]) == (10.0, 41)
    assert answer["ranked_counts"] == answer["early_counts"] == answer["unverified_counts"] == []
    assert answer["fallback_count"] is None and answer["total_early_counts"] == 0
    assert (answer["status"], answer["range_message"]) == (
        "corrective_or_uncertain", NO_COUNT_FROM_START,
    )
    assert NO_COUNT_FROM_START == "bu başlangıçtan sayım bulunamadı"
    assert _run(_body(RISE))["range_message"] is None


# --- live analysis -------------------------------------------------------------------------------

NEW_FIELDS = {"early_counts": [], "total_early_counts": 0, "range_ends": None, "range_message": None}
# sha256 of the answers of the engine before P53 (18e32b1..933fa4f), version and new fields left out.
LIVE = [
    ("outside_bars/SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv", 140,
     {"timeframe": "1m", "pivot_scale": 4, "include_unverified": True},
     "068f3182432401205eb3f1d92b283ea2daf3b06c150d7061097f1a4c3919209f"),
    ("non_alternating/SOLUSDT_15m_20261203T1330Z_20261207T0115Z.csv", 200,
     {"timeframe": "15m", "pivot_scale": 2},
     "3ecc8df03202af63dd7a793c90a0ad0209a6099d47f289b876cc63f3fef3642a"),
    ("outside_bars/SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv", 248, {"timeframe": "1m"},
     "6dc071fd138b5a9a02d721843391e3be4901b86fcd2c7e61d4f51fe14e70ec6c"),
]  # fmt: skip


@pytest.mark.parametrize(("name", "count", "options", "digest"), LIVE)
def test_the_live_analysis_is_unchanged(
    name: str, count: int, options: dict[str, Any], digest: str
) -> None:
    rows = [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in load_csv(FIXTURES / name).candles[:count]
    ]
    answer = _run({"symbol": "X", "top_k": 10, "candles": rows, **options})
    answer.pop("api_schema_version")
    assert {field: answer.pop(field) for field in NEW_FIELDS} == NEW_FIELDS
    text = json.dumps(answer, sort_keys=True, separators=(",", ":"))
    assert hashlib.sha256(text.encode()).hexdigest() == digest


# --- contract ------------------------------------------------------------------------------------


def test_the_contract_describes_1_18() -> None:
    text = (ROOT / "docs/contracts/analysis_api.md").read_text("utf-8")
    assert "1.17 → 1.18" in text
    section = text.split("### Aralığın uçları (1.18)", 1)[1].split("\n### ", 1)[0]
    for term in (*NEW_FIELDS, *RangeEndsOut.model_fields, *RangeEndOut.model_fields):
        assert f"`{term}`" in section, term
    assert NO_COUNT_FROM_START in section
    assert SELECTED + 2 * MARGIN == 222  # the random walks above have full margins
