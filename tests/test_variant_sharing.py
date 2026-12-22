"""P36.4, P43: sharing work between equal-wick variants (R-PIV-2) changes nothing but the time.

Every case is analyzed with each variant on its own (``variant_reference``) and with the
product's one search; counts, scores, order, partial counts and statistics must be identical.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from variant_reference import analyze_each_variant

from elliottlens.api import service
from elliottlens.api.models import AnalyzeRequest
from elliottlens.api.service import run_analysis
from elliottlens.data.loader import load_csv
from elliottlens.data.schema import Candle
from elliottlens.parser.candidates import resolve_tie_variants
from elliottlens.parser.recursive import RecursiveParser, without_outside_bars

FIXTURES = Path(__file__).parent / "fixtures"
SOL_1M = FIXTURES / "outside_bars/SOLUSDT_1m_20261206T1545Z_20261206T1952Z.csv"
SOL_15M = FIXTURES / "non_alternating/SOLUSDT_15m_20261203T1330Z_20261207T0115Z.csv"


def _rows(candles: Any) -> list[dict[str, Any]]:
    return [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in candles
    ]


def _three_minutes(candles: tuple[Candle, ...]) -> list[Candle]:
    groups = [candles[i : i + 3] for i in range(0, len(candles) - 2, 3)]
    return [
        Candle(g[0].timestamp, g[0].open, max(c.high for c in g), min(c.low for c in g),
               g[-1].close, sum(c.volume for c in g))
        for g in groups
    ]


def _cases() -> dict[str, dict[str, Any]]:
    sol = load_csv(SOL_1M).candles
    upper = _three_minutes(sol)
    quarter = load_csv(SOL_15M).candles

    def selected(candles: Any, first: int, last: int) -> dict[str, Any]:
        rows = _rows(candles)
        bounds = {"start": rows[first]["timestamp"], "end": rows[last]["timestamp"]}
        return {"candles": rows, "selection": bounds}

    return {
        "range_n5": {"timeframe": "1m", **selected(sol, 40, 200)},
        # P53: ranges whose real start is a pivot (without one a range analysis parses nothing).
        "range_n3": {"timeframe": "1m", "pivot_scale": 3, **selected(sol, 80, 170)},
        "range_lower": {
            "timeframe": "3m", **selected(upper, 14, 69),
            "lower_interval": "1m", "lower_candles": _rows(sol),
        },
        "recent_15m": {"timeframe": "15m", "candles": _rows(quarter[:200]), "pivot_scale": 2},
        "full": {
            "timeframe": "1m", "candles": _rows(sol[:80]), "pivot_scale": 4,
            "analysis_mode": "full",
        },
    }


CASES = _cases()


@pytest.mark.parametrize("name", sorted(CASES))
def test_sharing_gives_the_identical_analysis(name: str, monkeypatch: pytest.MonkeyPatch) -> None:
    variants: list[int] = []
    outcomes: list[Any] = []
    computed = [0]
    together, bounded = service.analyze_pivots, RecursiveParser._bounded

    def counted(self: RecursiveParser, *args: Any) -> Any:
        computed[0] += 1  # the last step of every parsed span
        return bounded(self, *args)

    monkeypatch.setattr(RecursiveParser, "_bounded", counted)
    request = AnalyzeRequest.model_validate({"symbol": "SOL", "top_k": 10, **CASES[name]})

    def run(sharing: bool) -> tuple[Any, list[Any], int]:
        outcomes.clear()
        computed[0] = 0
        analyze = together if sharing else analyze_each_variant

        def spy(pivots: Any, **kwargs: Any) -> Any:
            variants.append(len(resolve_tie_variants(without_outside_bars(pivots))))
            outcomes.append(analyze(pivots, **kwargs))
            return outcomes[-1]

        monkeypatch.setattr(service, "analyze_pivots", spy)
        response = run_analysis(request).model_dump(mode="json")
        # ``ParseOutcome`` leaves its statistics out of ``==``: compare them explicitly.
        found = [
            (o, o.attempted_groupings, o.rejected_by_rule, o.partial_counts) for o in outcomes
        ]
        return response, found, computed[0]

    alone, shared = run(False), run(True)
    assert max(variants) > 1, "the case has no equal wicks"
    assert shared[0] == alone[0]  # counts, scores, order, near misses, diagnostics
    assert shared[1] == alone[1]  # every count of every scale, partial counts, statistics
    assert shared[2] < alone[2]  # and fewer spans were parsed
