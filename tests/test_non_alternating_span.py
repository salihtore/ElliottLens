"""P18.3 regression: a span whose consecutive pivots alternate in kind but not in price.

Found when the v2 gold set (SOL 15m, 20261203T1330Z) entered ``data/labels``: on its scale-4
pivots ``83H 68.51 -> 95L 65.31 -> 107H 64.81 -> 134L 52.0`` the "up" leg 95L -> 107H moves
down. The geometric 3-leg classification (R-FRC-2) built a corrective from it and ``Wave``
raised "Consecutive wave legs must alternate direction" (``/analyze`` -> 500) instead of the
span being rejected like ``_viable_groupings`` already rejects such legs (P15.4).
Pivots are never changed; only the span is not counted (R-FRC-1).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise
from pathlib import Path

import pytest

from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import run_analysis
from elliottlens.data.loader import load_csv
from elliottlens.parser import RecursiveParser, WaveNode
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId

T0 = datetime(2026, 12, 3, 13, 30, tzinfo=UTC)
CSV = (
    Path(__file__).resolve().parent
    / "fixtures"
    / "non_alternating"
    / "SOLUSDT_15m_20261203T1330Z_20261207T0115Z.csv"
)


def _p(index: int, price: float, kind: str, scale: int = 4) -> Pivot:
    return Pivot(
        index=index,
        timestamp=T0 + timedelta(minutes=15 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=scale,
    )


SCALE_4 = (
    _p(76, 66.09, "L"),
    _p(83, 68.51, "H"),
    _p(95, 65.31, "L"),
    _p(107, 64.81, "H"),
    _p(134, 52.0, "L"),
    _p(137, 58.28, "H"),
)


def test_geometric_three_with_a_reversed_middle_leg_is_rejected() -> None:
    parser = RecursiveParser()
    assert parser._geometric_nodes(SCALE_4[1:5], position=None) == []
    assert RuleId.R_FRC_1 in parser._rejections_by_rule


def _legs_alternate(node: WaveNode, price: dict[int, float]) -> bool:
    bounds = [node.start_pivot_index, *(c.end_pivot_index for c in node.children)]
    moves = [price[b] - price[a] for a, b in pairwise(bounds)]
    ok = all(m != 0 for m in moves) and all((a > 0) != (b > 0) for a, b in pairwise(moves))
    return (ok or not node.children) and all(_legs_alternate(c, price) for c in node.children)


def test_parse_of_the_non_alternating_scale_does_not_raise() -> None:
    price = {p.index: p.price for p in SCALE_4}
    nodes = RecursiveParser().parse(SCALE_4)
    assert all(_legs_alternate(node, price) for node in nodes)


@pytest.mark.parametrize("n", [None, 10])
def test_sol_15m_analysis_succeeds(n: int | None) -> None:
    series = load_csv(CSV, check_gaps=False)
    request = AnalyzeRequest(
        candles=[
            CandleIn(
                timestamp=c.timestamp,
                open=c.open,
                high=c.high,
                low=c.low,
                close=c.close,
                volume=c.volume,
            )
            for c in series.candles
        ],
        pivot_scale=n,
        check_gaps=False,
    )
    response = run_analysis(request)
    assert response.pivot_scale >= 1
    assert response.status is not None
