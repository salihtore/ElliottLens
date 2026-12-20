"""P38.2: upper bound of the equal-wick variants of one count scale (R-PIV-2, VARIANT_LIMIT).

At most ``VARIANT_LIMIT`` choices: every choice is parsed (as before). More: the first member of
every tie run only, and the analysis says ``variants_truncated``. The product is never computed
past the limit.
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
from elliottlens.pivots.types import Pivot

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
