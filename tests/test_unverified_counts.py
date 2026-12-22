"""P37.1: opt-in list of candidates whose only obstacle is R-FRC-3 (inner structure not verified)."""

from __future__ import annotations

import time
from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices, major_positions, pivots_from_prices
from labels_snapshot import label_snapshot

from elliottlens.api import create_app, service
from elliottlens.api.models import API_SCHEMA_VERSION, AnalyzeRequest
from elliottlens.api.service import UNVERIFIED_LIST_SIZE
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.data.loader import load_csv
from elliottlens.data.schema import Candle
from elliottlens.parser.decision import ParseOutcome
from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.parser.near_miss import _groupings, _ScaleSearch
from elliottlens.parser.recursive import RecursiveParser, WaveNode
from elliottlens.parser.unverified import (
    MIN_INNER_COUNT_CANDLES,
    UNVERIFIED_EVALUATION_STEPS,
    UNVERIFIED_STEP_BUDGET,
    ParsedScale,
    _reason,
    _Scale,
    _Spend,
    search_unverified,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.scoring.ranking import rank_counts
from elliottlens.validators.types import StructureKind

MAX_DEPTH = 2
T0 = datetime(2026, 1, 1, tzinfo=UTC)
SOL_1M = Path(__file__).parent / "fixtures/outside_bars/SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv"

FIXTURES: dict[str, tuple[tuple[float, ...], str]] = {
    "impulse_with_straight_third": ((100.0, 120.0, 110.0, 150.0, 130.0, 160.0), "53135"),
    "impulse_straight": ((100.0, 120.0, 110.0, 150.0, 130.0, 160.0), "11111"),
    "zigzag_straight_c": ((100.0, 130.0, 115.0, 150.0), "531"),
    "overlapping_fourth": ((100.0, 120.0, 110.0, 140.0, 115.0, 160.0), "13131"),
    "triangle_like": ((100.0, 140.0, 110.0, 132.0, 116.0, 126.0), "11111"),
}


def _parsed(pivots: tuple[Pivot, ...]) -> ParsedScale:
    parser = RecursiveParser(max_depth=MAX_DEPTH)
    parser.parse_recent(pivots)
    return ParsedScale(5, pivots, parser)


def _brute_force(parsed: ParsedScale) -> set[tuple[object, tuple[int, ...]]]:
    """Every boundary set of every family, judged by the near-miss evaluator alone."""
    search = _ScaleSearch(5, parsed.pivots, (), MAX_DEPTH, parser=parsed.parser)
    ranges = _Scale(parsed, MAX_DEPTH, False, _Spend(None)).ranges("recent")
    found: set[tuple[object, tuple[int, ...]]] = set()
    for start, end in ranges:
        for family in search.families:
            for bounds in _groupings(parsed.pivots, start, end, len(family.labels)):
                item, children = search.evaluate(family, bounds)
                rules = {v.rule_id for v in item.violations}
                if rules != {RuleId.R_FRC_3}:
                    continue
                # An unverified slot must have no verified parse at all: a leg verified only
                # as the other kind contradicts the pattern.
                if any(
                    not leg.verified
                    and search.parser.leg_options(
                        parsed.pivots,
                        start_pos=a,
                        end_pos=b,
                        remaining_depth=MAX_DEPTH - 1,
                        position=position,
                    )
                    for leg, (a, b), position in zip(
                        item.legs, pairwise(bounds), family.positions,
                        strict=True,
                    )
                ):
                    continue
                node = WaveNode(
                    structure=family.structure,
                    degree=0,
                    label="unverified",
                    start_pivot_index=item.pivot_indices[0],
                    end_pivot_index=item.pivot_indices[-1],
                    pivot_indices=item.pivot_indices,
                    rules_used=(),
                    children=children,
                    verified=False,
                )
                if invalidation_breached_by_own_legs(node, search.by_bar) is None:
                    found.add((family.structure, item.pivot_indices))
    return found


@pytest.mark.parametrize("name", sorted(FIXTURES))
def test_price_prefilter_drops_nothing_the_validators_accept(name: str) -> None:
    """The boundary walk equals evaluating every grouping (no candidate lost, none invented)."""
    majors, kinds = FIXTURES[name]
    parsed = _parsed(pivots_from_prices(fractal_prices(majors, kinds)))

    result = search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH, step_budget=None)

    keys = {(c.node.structure, c.node.pivot_indices) for c in result.candidates}
    assert not result.truncated
    assert keys == _brute_force(parsed)
    assert len(keys) == len(result.candidates)  # one entry per structure + pivots


def test_only_r_frc_3_candidates_with_unverified_legs_are_listed() -> None:
    majors, kinds = FIXTURES["impulse_with_straight_third"]
    parsed = _parsed(pivots_from_prices(fractal_prices(majors, kinds)))
    search = _ScaleSearch(5, parsed.pivots, (), MAX_DEPTH, parser=parsed.parser)

    result = search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH)

    assert result.candidates
    for item in result.candidates:
        assert item.unverified_legs >= 1
        assert item.node.verified is False
        assert {v.rule_id for v in item.candidate.violations} == {RuleId.R_FRC_3}
        assert item.unverified_legs == len(item.candidate.violations)
        assert item.candidate.pivot_indices[0] in search.by_bar
    # The impulse whose third wave is straight is the expected candidate.
    bars = tuple(i * 5 for i in major_positions(kinds))
    impulse = [c for c in result.candidates if c.node.pivot_indices == bars]
    assert [leg.verified for leg in impulse[0].candidate.legs] == [True, True, False, True, True]


@pytest.mark.parametrize(("kinds", "listed"), [("53531", True), ("53331", False)])
def test_a_leg_verified_as_the_other_kind_keeps_the_candidate_out(kinds: str, listed: bool) -> None:
    """R-DEC-2a: wave 5 is straight (unverified) in both; wave 3 is a verified 5 or a verified 3
    (zigzag). Same prices, so the price rules pass in both. A verified 3 where a 5 is needed is
    no missing verification but a contradiction (R-IMP-4), so that impulse is not listed."""
    majors = (100.0, 120.0, 110.0, 150.0, 130.0, 160.0)
    parsed = _parsed(pivots_from_prices(fractal_prices(majors, kinds)))
    positions = major_positions(kinds)
    bars = tuple(i * 5 for i in positions)
    search = _ScaleSearch(5, parsed.pivots, (), MAX_DEPTH, parser=parsed.parser)
    family = next(f for f in search.families if f.structure is StructureKind.IMPULSE)
    item, nodes = search.evaluate(family, positions)
    expected = {RuleId.R_FRC_3} if listed else {RuleId.R_FRC_3, RuleId.R_IMP_4}
    assert {v.rule_id for v in item.violations} == expected
    assert [node.verified for node in nodes] == [True] * 4 + [False]

    result = search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH)

    impulses = [
        c for c in result.candidates
        if c.node.structure is StructureKind.IMPULSE and c.node.pivot_indices == bars
    ]
    assert bool(impulses) is listed
    if listed:
        assert [leg.verified for leg in impulses[0].candidate.legs] == [True] * 4 + [False]


def test_known_counts_are_not_listed_again_and_search_is_deterministic() -> None:
    majors, kinds = FIXTURES["impulse_straight"]
    parsed = _parsed(pivots_from_prices(fractal_prices(majors, kinds)))
    first = search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH)
    assert first == search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH)

    known = (first.candidates[0].node,)
    again = search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH, known=known)
    keys = {(c.node.structure, c.node.pivot_indices) for c in again.candidates}
    assert (known[0].structure, known[0].pivot_indices) not in keys
    assert len(again.candidates) == len(first.candidates) - 1


def test_step_budget_truncates_deterministically() -> None:
    majors, kinds = FIXTURES["impulse_straight"]
    parsed = _parsed(pivots_from_prices(fractal_prices(majors, kinds)))
    full = search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH, step_budget=None)
    # Search bounds, not rules: at most 20 000 validator evaluations per analysis.
    assert UNVERIFIED_STEP_BUDGET // UNVERIFIED_EVALUATION_STEPS == 20_000
    cut = search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH, step_budget=1)
    assert cut.truncated and not full.truncated
    assert set(cut.candidates) <= set(full.candidates)
    assert cut == search_unverified([parsed], mode="recent", max_depth=MAX_DEPTH, step_budget=1)


# --- Reasons ------------------------------------------------------------------------------------


def _level(*spec: tuple[int, str]) -> tuple[Pivot, ...]:
    pivots = pivots_from_prices([100.0 + (5.0 if k == "H" else 0.0) for _, k in spec])
    return tuple(
        Pivot(index=bar, timestamp=p.timestamp, price=p.price, kind=kind, scale=p.scale)
        for p, (bar, kind) in zip(pivots, spec, strict=True)
    )


def test_reason_codes() -> None:
    ends = _level((0, "L"), (9, "H"))
    inner = _level((0, "L"), (3, "H"), (5, "L"), (9, "H"))
    outside = _level((0, "L"), (4, "H"), (4, "L"), (9, "H"))
    assert MIN_INNER_COUNT_CANDLES == 4

    assert _reason([ends], 3, None, None)[:2] == ("LEG_TOO_SHORT", RuleId.R_FRC_4)
    assert _reason([ends], 10, None, None)[:2] == ("NO_INNER_PIVOT", RuleId.R_FRC_4)
    assert _reason([ends, inner], 10, None, None)[:2] == (
        "INNER_COUNT_NOT_VERIFIED",
        RuleId.R_FRC_3,
    )
    assert _reason([outside], 10, None, None)[:2] == ("OUTSIDE_BAR", RuleId.R_PIV_6)
    blocked = Violation(RuleId.R_PIV_6, "R-PIV-6: outside bar")
    assert _reason([ends], 2, "1m", blocked)[:2] == ("OUTSIDE_BAR", RuleId.R_PIV_6)
    beyond = Violation(RuleId.R_PIV_3, "R-PIV-3: lower pivot beyond the leg")
    assert _reason([ends], 10, "1m", beyond)[:2] == ("INNER_COUNT_NOT_VERIFIED", RuleId.R_PIV_3)
    assert "1m" in _reason([ends], 2, "1m", None)[2]


# --- API ----------------------------------------------------------------------------------------

STRAIGHT = [(0, 100.0), (10, 120.0), (20, 110.0), (30, 140.0), (40, 130.0), (50, 150.0), (60, 140.0)]
NEW_FIELDS = ("unverified_counts", "total_unverified_counts", "unverified_truncated")


def _body(**extra: object) -> dict[str, object]:
    candles = [
        {
            "timestamp": c.timestamp.isoformat(),
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        }
        for c in generate_synthetic_ohlcv(STRAIGHT).series
    ]
    return {"pivot_scale": 4, "candles": candles, **extra}


def test_request_field_defaults_to_false_and_schema_is_1_15() -> None:
    assert API_SCHEMA_VERSION == "1.18"
    assert AnalyzeRequest.model_validate(_body()).include_unverified is False


def test_list_keeps_the_best_per_ends_and_structure_then_ten(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R-DEC-2a: the first 3 of every first pivot, last pivot, structure (P52); then 10."""
    captured: dict[str, Any] = {}
    assemble = service.assemble_analysis

    def spy(request: Any, series: Any, levels: Any, structure: Any, **more: Any) -> Any:
        assert more["extra"] == ()
        captured.update(series=series, levels=levels, structure=structure)
        return assemble(request, series, levels, structure, **more)

    monkeypatch.setattr(service, "assemble_analysis", spy)
    # P47: these candles have valid counts (needed for the warning below) only without R-UC-5.
    levels_of = service.analysis_levels
    monkeypatch.setattr(
        service, "analysis_levels", lambda *a, **k: levels_of(*a, **(k | {"wave_ends": False}))
    )
    rows = [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in load_csv(SOL_1M).candles
    ]
    # N given (P47): the list of one N. P53: no ``selection``, a range analysis has one start and
    # one end, so never more than ten groups; the live analysis fills the list.
    body = {"timeframe": "1m", "candles": rows[40:141], "include_unverified": True,
            "pivot_scale": 4}
    resp = service.run_analysis(AnalyzeRequest.model_validate(body))
    structure = captured["structure"]
    ranked = service.rank_unverified(
        captured["series"], captured["levels"], structure, top_k=None
    )
    groups: dict[tuple[int, int, str], int] = {}
    first_three = []
    for rc, _ in ranked:
        bars = rc.count.pivot_indices
        key = (bars[0], bars[-1], rc.count.structure.value)
        groups[key] = groups.get(key, 0) + 1
        if groups[key] <= 3:
            first_three.append((key[2], list(bars)))
    assert len(first_three) > len(groups) > UNVERIFIED_LIST_SIZE == 10
    shown = {(bars[0], bars[-1], kind) for kind, bars in first_three[:10]}
    assert len(shown) < 10  # some group shows more than one candidate
    assert resp.total_unverified_counts == len(groups)  # still the number of groups
    items = resp.unverified_counts
    assert items is not None
    assert [(i.structure, i.pivot_indices) for i in items] == first_three[:10]
    assert [i.rank for i in items] == list(range(1, 11))
    ends = {(c.pivot_indices[0], c.pivot_indices[-1]) for c in structure.outcome.counts}
    flags = [i.verified_same_endpoints for i in items]
    assert flags == [(i.pivot_indices[0], i.pivot_indices[-1]) in ends for i in items]
    # A warning, not a filter: flagged ones stay listed. P52: with three per group they come after
    # the tenth here, so the whole list is read (human decision, 2026-12-22).
    monkeypatch.setattr(service, "UNVERIFIED_LIST_SIZE", len(first_three))
    run = service.ScaleRun(captured["levels"], structure)
    whole, _ = service.unverified_counts(captured["series"], [run])
    assert [(i.structure, i.pivot_indices) for i in whole] == first_three
    whole_flags = [i.verified_same_endpoints for i in whole]
    assert whole_flags == [(i.pivot_indices[0], i.pivot_indices[-1]) in ends for i in whole]
    assert set(whole_flags) == {True, False}
    # R-DEC-2a: a selected candidate may be drawn with draft labels ("W?", "3?"), so every leg
    # names its wave in order and spans its own two boundary pivots.
    names = {
        "impulse": ["1", "2", "3", "4", "5"], "diagonal": ["1", "2", "3", "4", "5"],
        "zigzag": ["A", "B", "C"], "flat": ["A", "B", "C"],
        "triangle": ["A", "B", "C", "D", "E"],
        "double_zigzag": ["W", "X", "Y"], "double_combo": ["W", "X", "Y"],
        "triple_zigzag": ["W", "X", "Y", "XX", "Z"], "triple_combo": ["W", "X", "Y", "XX", "Z"],
    }
    for item in items:
        assert [leg.label for leg in item.legs] == names[item.structure]
        assert [(leg.start_bar, leg.end_bar) for leg in item.legs] == list(
            pairwise(item.pivot_indices)
        )


def test_best_per_endpoints_keeps_the_first_three_of_each_group() -> None:
    """R-DEC-2a (P52): of five candidates with the same ends and structure the first three stay,
    in the order of the whole list; other ends or another structure do not count against them."""

    def ranked(structure: StructureKind, bars: tuple[int, ...]) -> Any:
        return SimpleNamespace(count=SimpleNamespace(structure=structure, pivot_indices=bars))

    zz, imp = StructureKind.ZIGZAG, StructureKind.IMPULSE
    rows = [
        (ranked(zz, (0, 3, 5, 9)), "a1"),
        (ranked(zz, (0, 4, 6, 9)), "a2"),
        (ranked(imp, (0, 1, 2, 3, 4, 9)), "c"),  # same ends, other structure
        (ranked(zz, (0, 2, 6, 9)), "a3"),
        (ranked(zz, (0, 2, 5, 9)), "a4"),  # the fourth: dropped
        (ranked(zz, (1, 3, 5, 9)), "d"),  # other start
        (ranked(zz, (0, 4, 5, 9)), "a5"),  # the fifth: dropped
    ]
    assert [item for _, item in service.best_per_endpoints(rows)] == ["a1", "a2", "c", "a3", "d"]


def test_sol_8h_zigzag_is_first_in_the_list() -> None:
    """The drawn SOL 8h zigzag (06.06.2026 03:00 UTC+3). It was third (P52); the two before it had
    an unseen leg that hid a farther price, which no list of a range analysis shows (P54)."""
    path = label_snapshot("P49") / "SOLUSDT_8h_20260226T0000Z_20261014T0000Z.csv"
    candles = load_csv(path).candles
    first, last = (
        next(i for i, c in enumerate(candles) if c.timestamp == at)
        for at in (datetime(2026, 6, 6, tzinfo=UTC), datetime(2026, 9, 27, 8, tzinfo=UTC))
    )
    rows = [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in candles[first - 36 : last + 37]
    ]
    body = {"symbol": "SOLUSDT", "timeframe": "8h", "candles": rows, "include_unverified": True,
            "check_gaps": False,
            "selection": {"start": rows[36]["timestamp"], "end": rows[-37]["timestamp"]}}
    items = service.run_analysis(AnalyzeRequest.model_validate(body)).unverified_counts
    assert items is not None and len(items) == UNVERIFIED_LIST_SIZE
    assert (items[0].structure, items[0].pivot_indices) == ("zigzag", [0, 84, 170, 340])


def test_same_ends_flats_keep_the_count_order_not_the_highest_score_first() -> None:
    """R-DEC-2a: of two flats with the same ends, the higher-scored one is invalidated by price
    (R-DEC-5: ranked last), so the valid lower-scored one is listed before it.

    Down flat, A = 200 -> 136. Regular: B/A 0.9, level = A start 200 (R-FLT-4). Expanded: B/A
    1.5 (G-FLT-2 lowers its score), level = B end 232. Later price reaches 210: only the
    regular flat's level is passed."""
    prices = {0: 200.0, 10: 136.0, 20: 193.6, 25: 150.0, 30: 232.0, 40: 130.0}
    kinds = {0: "H", 10: "L", 20: "H", 25: "L", 30: "H", 40: "L"}
    pivots = [
        Pivot(index=bar, timestamp=T0 + timedelta(minutes=bar), price=price, kind=kinds[bar],
              scale=5)
        for bar, price in prices.items()
    ]

    def flat(b_end: int) -> WaveNode:
        bars = (0, 10, b_end, 40)
        legs = (StructureKind.ZIGZAG, StructureKind.ZIGZAG, StructureKind.IMPULSE)
        children = tuple(
            WaveNode(structure=leg, degree=1, label=label, start_pivot_index=a,
                     end_pivot_index=b, pivot_indices=(a, b), rules_used=())
            for leg, label, (a, b) in zip(legs, "ABC", pairwise(bars), strict=True)
        )
        return WaveNode(structure=StructureKind.FLAT, degree=0, label="unverified",
                        start_pivot_index=0, end_pivot_index=40, pivot_indices=bars,
                        rules_used=(), children=children)

    regular, expanded = flat(20), flat(30)
    candles = [Candle(T0 + timedelta(minutes=i), 170.0, 171.0, 169.0, 170.0, 1.0)
               for i in range(46)]
    candles[44] = Candle(T0 + timedelta(minutes=44), 170.0, 210.0, 169.0, 205.0, 1.0)
    outcome = ParseOutcome(status="counted", counts=(regular, expanded), fallback_label=None,
                           tentative=False)

    ranked = rank_counts(outcome, pivots, top_k=2, candles=candles).ranked_counts
    by_bars = {rc.count.pivot_indices: rc for rc in ranked}
    assert (by_bars[regular.pivot_indices].score_breakdown.total
            > by_bars[expanded.pivot_indices].score_breakdown.total)
    assert by_bars[regular.pivot_indices].invalidated_by_price is True
    assert by_bars[expanded.pivot_indices].invalidated_by_price is False

    kept = service.best_per_endpoints([(rc, rc.count.pivot_indices) for rc in ranked])
    # Up to three of a group stay (P52): both, the valid one first.
    assert [item for _, item in kept] == [expanded.pivot_indices, regular.pivot_indices]


def test_default_response_is_unchanged_and_flag_adds_only_the_list() -> None:
    client = TestClient(create_app())
    default = client.post("/analyze", json=_body()).json()
    off = client.post("/analyze", json=_body(include_unverified=False)).json()
    on = client.post("/analyze", json=_body(include_unverified=True)).json()

    assert default == off
    assert all(default[field] is None for field in NEW_FIELDS)
    assert on["count_id"] != off["count_id"]  # the request differs
    rest = {k: v for k, v in on.items() if k not in (*NEW_FIELDS, "count_id")}
    assert rest == {k: v for k, v in off.items() if k not in (*NEW_FIELDS, "count_id")}

    items = on["unverified_counts"]
    assert items and on["total_unverified_counts"] >= len(items)
    assert on["unverified_truncated"] is False
    assert [i["rank"] for i in items] == list(range(1, len(items) + 1))
    for item in items:
        legs = item["legs"]
        assert item["pivot_indices"][0] == legs[0]["start_bar"]
        assert item["pivot_indices"][-1] == legs[-1]["end_bar"]
        unverified = [leg for leg in legs if not leg["verified"]]
        assert item["unverified_leg_count"] == len(unverified) >= 1
        for leg in unverified:
            assert leg["structure"] is None
            assert leg["wanted"] in {"motive", "corrective"}
            assert leg["reason"] in {
                "LEG_TOO_SHORT",
                "NO_INNER_PIVOT",
                "OUTSIDE_BAR",
                "INNER_COUNT_NOT_VERIFIED",
            }
            assert leg["rule_id"].startswith("R-") and leg["message"]
        for leg in legs:
            if leg["verified"]:
                assert leg["structure"] and leg["reason"] is None
    # Straight legs on synthetic candles: no interior pivot on any scale.
    assert {leg["reason"] for i in items for leg in i["legs"] if not leg["verified"]} == {
        "NO_INNER_PIVOT"
    }


def test_analysis_job_passes_the_flag_through() -> None:
    client = TestClient(create_app())
    started = client.post("/analysis-jobs", json=_body(include_unverified=True))
    assert started.status_code == 202
    job_id = started.json()["job_id"]
    deadline = time.monotonic() + 10
    job: dict[str, object] = {}
    while time.monotonic() < deadline:
        job = client.get(f"/analysis-jobs/{job_id}").json()
        if job["status"] in {"completed", "failed"}:
            break
        time.sleep(0.01)
    assert job["status"] == "completed"
    result = job["result"]
    assert isinstance(result, dict) and result["unverified_counts"]
