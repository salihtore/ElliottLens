"""P37.1: opt-in list of candidates whose only obstacle is R-FRC-3 (inner structure not verified)."""

from __future__ import annotations

import time
from itertools import pairwise

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices, major_positions, pivots_from_prices

from elliottlens.api import create_app
from elliottlens.api.models import API_SCHEMA_VERSION, AnalyzeRequest
from elliottlens.data import generate_synthetic_ohlcv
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

MAX_DEPTH = 2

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


def test_request_field_defaults_to_false_and_schema_is_1_14() -> None:
    assert API_SCHEMA_VERSION == "1.14"
    assert AnalyzeRequest.model_validate(_body()).include_unverified is False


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
