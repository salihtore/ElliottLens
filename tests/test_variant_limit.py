"""P38.2: upper bound of the equal-wick variants of one count scale (R-PIV-2, VARIANT_LIMIT).

At most ``VARIANT_LIMIT`` choices: every choice is parsed (as before). More: one member of every
tie run only, and the analysis says ``variants_truncated``. The product is never computed past
the limit. P52: that member is the one with more of its two neighbouring legs verified inside,
the first one when equal.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from elliottlens.api import create_app
from elliottlens.data.loader import load_csv
from elliottlens.parser import decision
from elliottlens.parser.candidates import (
    limit_tie_variants,
    resolve_tie_variants,
    variant_count_exceeds,
)
from elliottlens.parser.decision import analyze_pivots
from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.types import Pivot
from elliottlens.validators.types import StructureKind

SOL_1M = Path(__file__).parent / "fixtures/outside_bars/SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv"
T0 = datetime(2026, 1, 1, tzinfo=UTC)


def _pivots(runs: list[int]) -> tuple[Pivot, ...]:
    """Alternating tie runs: run ``i`` has ``runs[i]`` equal-wick pivots of one kind."""
    out: list[Pivot] = []
    bar = 0
    for i, size in enumerate(runs):
        kind = "H" if i % 2 else "L"
        price = 110.0 + i if kind == "H" else 100.0 - i
        for _ in range(size):
            out.append(Pivot(index=bar, timestamp=T0 + timedelta(minutes=bar), price=price,
                             kind=kind, scale=2, tie_group=i if size > 1 else None))
            bar += 2
    return tuple(out)


def test_the_limit_is_the_number_of_the_rule_text() -> None:
    assert decision.VARIANT_LIMIT == 1024  # R-PIV-2 (tests/test_rules_p38_text.py)


@pytest.mark.parametrize("runs", [[1, 1, 1], [2, 1, 3], [2] * 10, [4, 4, 4, 4, 4]])
def test_at_most_the_limit_every_choice_is_kept(runs: list[int]) -> None:
    pivots = _pivots(runs)
    variants, truncated = limit_tie_variants(pivots, 1024)
    assert variants == resolve_tie_variants(pivots)
    assert truncated is False


def test_exactly_the_limit_is_not_truncated_one_more_choice_is() -> None:
    assert limit_tie_variants(_pivots([2] * 10), 1024)[1] is False  # 1024
    pivots = _pivots([2] * 11)  # 2048
    variants, truncated = limit_tie_variants(pivots, 1024)
    assert truncated is True
    assert len(variants) == 1
    first = [p for i, p in enumerate(pivots) if i % 2 == 0]
    assert variants[0] == tuple(first)  # the first candle of every group


def test_huge_products_return_at_once_with_the_first_members() -> None:
    pivots = _pivots([3] * 400)  # 3**400 choices
    variants, truncated = limit_tie_variants(pivots, 1024)
    assert truncated is True
    assert variants == (tuple(pivots[0::3]),)


def test_the_product_stops_as_soon_as_it_passes_the_limit() -> None:
    def lengths() -> Iterator[int]:
        yield from (2,) * 11  # 2048 > 1024 after the eleventh factor
        raise AssertionError("read past the limit")

    assert variant_count_exceeds(lengths(), 1024) is True
    assert variant_count_exceeds(iter([2] * 10), 1024) is False
    assert variant_count_exceeds(iter([]), 1024) is False


def test_empty_pivots() -> None:
    assert limit_tie_variants((), 1024) == ((), False)


def test_decision_reports_the_truncation_and_is_deterministic(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    pivots = _pivots([2, 1, 2, 1, 2, 1, 2])  # 16 choices
    assert analyze_pivots(pivots, max_depth=2).variants_truncated is False
    monkeypatch.setattr(decision, "VARIANT_LIMIT", 8)
    first = analyze_pivots(pivots, max_depth=2)
    assert first.variants_truncated is True
    assert analyze_pivots(pivots, max_depth=2) == first
    monkeypatch.setattr(decision, "VARIANT_LIMIT", 16)
    assert analyze_pivots(pivots, max_depth=2).variants_truncated is False


class _Verifier:
    """R-FRC-5 stand-in: verifies the legs between the given bars (``None``: every leg)."""

    def __init__(self, legs: set[tuple[int, int]] | None) -> None:
        self.legs = legs

    def verify(
        self, start: Pivot, end: Pivot, remaining_depth: int, position: Any
    ) -> tuple[tuple[WaveNode, ...], None]:
        bars = (start.index, end.index)
        if self.legs is not None and bars not in self.legs:
            return (), None
        return (WaveNode(structure=StructureKind.ZIGZAG, degree=0, label="leg",
                         start_pivot_index=bars[0], end_pivot_index=bars[1], pivot_indices=bars,
                         rules_used=(), verified=True),), None


def _parsed_bars(pivots: tuple[Pivot, ...], verifier: _Verifier) -> tuple[bool, list[int]]:
    """Whether the variants were cut, and the bars of the variant parsed last."""
    seen: list[list[int]] = []
    out = analyze_pivots(pivots, max_depth=2, lower_verifier=verifier,
                         on_parsed=lambda _, variant: seen.append([p.index for p in variant]))
    assert len(seen) == 1
    return out.variants_truncated, seen[0]


# Eleven groups of two candles, 2048 choices: group ``i`` has the bars 4i and 4i + 2.
FIRSTS = [4 * i for i in range(11)]


def test_above_the_limit_the_candle_with_more_verified_legs_is_taken() -> None:
    """R-PIV-2 (P52): bar 14 has both legs verified, bar 12 of the same group only one."""
    legs = {(8, 12), (8, 14), (14, 16)}
    assert _parsed_bars(_pivots([2] * 11), _Verifier(legs)) == (
        True, [14 if bar == 12 else bar for bar in FIRSTS]
    )


def test_the_next_group_is_judged_from_the_candle_taken_before_it() -> None:
    """Bar 18 has a verified leg only from bar 14, the candle its neighbour group took."""
    legs = {(8, 14), (14, 18)}
    assert _parsed_bars(_pivots([2] * 11), _Verifier(legs)) == (
        True, [{12: 14, 16: 18}.get(bar, bar) for bar in FIRSTS]
    )


@pytest.mark.parametrize("legs", [None, set(), {(8, 12), (14, 16)}])
def test_above_the_limit_the_first_candle_is_taken_when_equal(
    legs: set[tuple[int, int]] | None,
) -> None:
    assert _parsed_bars(_pivots([2] * 11), _Verifier(legs)) == (True, FIRSTS)


def test_at_the_limit_nothing_is_chosen(monkeypatch: pytest.MonkeyPatch) -> None:
    """1024 choices: all are parsed as before; the choice of P52 is not even asked."""

    def refuse(*_: object, **__: object) -> None:
        raise AssertionError("chosen at the limit")

    monkeypatch.setattr(decision, "select_tied_pivots", refuse)
    pivots = _pivots([2] * 10)
    truncated, last = _parsed_bars(pivots, _Verifier({(8, 12), (14, 16)}))
    assert truncated is False
    assert last == [p.index for p in resolve_tie_variants(pivots)[-1]]


def _rows(candles: Any) -> list[dict[str, Any]]:
    return [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in candles
    ]


def _range_body() -> dict[str, Any]:
    rows = _rows(load_csv(SOL_1M).candles)
    return {"timeframe": "1m", "candles": rows,
            "selection": {"start": rows[40]["timestamp"], "end": rows[200]["timestamp"]}}


def test_api_flag_is_false_below_and_true_above_the_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    client = TestClient(create_app())
    below = client.post("/analyze", json=_range_body()).json()
    assert below["variants_truncated"] is False
    monkeypatch.setattr(decision, "VARIANT_LIMIT", 1)  # this range has equal wicks
    above = client.post("/analyze", json=_range_body()).json()
    again = client.post("/analyze", json=_range_body()).json()
    assert above["variants_truncated"] is True
    assert above == again
