"""P31.1: R-DIA-8 ``possible_role``, R-WXY-4 levels and ``triangle_ended`` (R-CMB-4).

R-DIA-8: a triple zigzag/combo whose end price passed later is not a correction, if at least
one opposite pivot formed between its end and the passing bar. Otherwise wave Z is extending and
R-DEC-5's provisional end applies. Only the root of a recent count is judged.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from fractal_fixtures import fractal_prices

from elliottlens.api import create_app
from elliottlens.data import generate_synthetic_ohlcv
from elliottlens.data.schema import Candle
from elliottlens.parser import WaveNode, wave_node_to_dict
from elliottlens.parser.decision import ParseOutcome
from elliottlens.parser.invalidation import compute_invalidation_level
from elliottlens.parser.schema import wave_node_from_dict
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring import rank_counts
from elliottlens.validators import StructureKind
from elliottlens.validators.types import COMPLEX_STRUCTURES, TRIPLE_STRUCTURES

T0 = datetime(2025, 1, 1, tzinfo=UTC)
SCALE = 5
LABELS = {4: ("W", "X", "Y"), 6: ("W", "X", "Y", "XX", "Z")}
# Down structures ending at bar 2 * (pivots - 1); the triple ends at bar 10, price 60.
TRIPLE_PRICES = (100.0, 80.0, 92.0, 70.0, 82.0, 60.0)
DOUBLE_PRICES = (100.0, 80.0, 92.0, 70.0)
END_BAR = 10


def _pivots(prices: tuple[float, ...]) -> tuple[Pivot, ...]:
    up = prices[1] > prices[0]
    return tuple(
        Pivot(
            index=2 * i,
            timestamp=T0 + timedelta(minutes=10 * i),
            price=p,
            kind="L" if (i % 2 == 0) == up else "H",
            scale=SCALE,
        )
        for i, p in enumerate(prices)
    )


def _node(structure: StructureKind, pivots: tuple[Pivot, ...]) -> WaveNode:
    bars = tuple(p.index for p in pivots)
    return WaveNode(
        structure=structure,
        degree=0,
        label="root",
        start_pivot_index=bars[0],
        end_pivot_index=bars[-1],
        pivot_indices=bars,
        rules_used=(RuleId.R_WXY_1,),
        children=tuple(
            WaveNode(
                structure=StructureKind.ZIGZAG,
                degree=1,
                label=label,
                start_pivot_index=bars[i],
                end_pivot_index=bars[i + 1],
                pivot_indices=(bars[i], bars[i + 1]),
                rules_used=(RuleId.R_ZZ_1,),
            )
            for i, label in enumerate(LABELS[len(bars)])
        ),
        verification_scale=SCALE,
    )


def _candles(lows: dict[int, float], *, base: float = 65.0, length: int = 20) -> tuple[Candle, ...]:
    return tuple(
        Candle(
            timestamp=T0 + timedelta(minutes=5 * i),
            open=base,
            high=base + 1,
            low=lows.get(i, base - 1),
            close=base,
            volume=1.0,
        )
        for i in range(length)
    )


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(index, T0 + timedelta(minutes=5 * index), price, kind, SCALE)  # type: ignore[arg-type]


def _ranked(
    structure: StructureKind,
    lows: dict[int, float],
    extra: tuple[Pivot, ...] = (),
    *,
    recent: bool = True,
    prices: tuple[float, ...] = TRIPLE_PRICES,
):  # type: ignore[no-untyped-def]
    pivots = _pivots(prices)
    outcome = ParseOutcome("counted", (_node(structure, pivots),), None, False)
    result = rank_counts(
        outcome,
        pivots,
        candles=_candles(lows),
        recent_scale_pivots={SCALE: (*pivots, *extra)} if recent else None,
    )
    return result.ranked_counts[0]


HIGH_BETWEEN = (_pivot(END_BAR + 3, 72.0, "H"),)


@pytest.mark.parametrize("structure", sorted(TRIPLE_STRUCTURES))
def test_r_dia_8_passed_end_after_an_opposite_pivot(structure: StructureKind) -> None:
    item = _ranked(structure, {16: 59.0}, HIGH_BETWEEN)
    assert item.possible_role == "diagonal_wave_1"
    assert item.end_provisional is False  # R-DEC-5 exception
    assert item.invalidated_by_price is False
    assert item.count.structure is structure  # the structure is kept, waves 2-5 are not labeled


@pytest.mark.parametrize(
    ("lows", "extra"),
    [
        ({16: 59.0}, ()),  # no pivot in between: wave Z is extending (D1)
        ({16: 59.0}, (_pivot(13, 63.0, "L"),)),  # same-side pivot only
        ({16: 59.0}, (_pivot(17, 72.0, "H"),)),  # opposite pivot after the passing bar
        ({12: 59.5, 16: 59.0}, HIGH_BETWEEN),  # first passed before the opposite pivot
    ],
)
def test_r_dia_8_without_an_opposite_pivot_the_end_is_provisional(
    lows: dict[int, float], extra: tuple[Pivot, ...]
) -> None:
    item = _ranked(StructureKind.TRIPLE_ZIGZAG, lows, extra)
    assert item.possible_role is None
    assert item.end_provisional is True


def test_r_dia_8_touching_the_end_does_not_pass_it() -> None:
    """R-MEAS-1: equality is not beyond."""
    item = _ranked(StructureKind.TRIPLE_ZIGZAG, {16: 60.0}, HIGH_BETWEEN)
    assert (item.possible_role, item.end_provisional) == (None, False)


def test_r_dia_8_only_for_recent_triple_roots() -> None:
    full = _ranked(StructureKind.TRIPLE_ZIGZAG, {16: 59.0}, HIGH_BETWEEN, recent=False)
    assert (full.possible_role, full.end_provisional) == (None, True)
    for structure in COMPLEX_STRUCTURES - TRIPLE_STRUCTURES:
        double = _ranked(structure, {16: 59.0}, HIGH_BETWEEN, prices=DOUBLE_PRICES)
        assert (double.possible_role, double.end_provisional) == (None, True)


@pytest.mark.parametrize("structure", sorted(COMPLEX_STRUCTURES))
def test_r_wxy_4_level_is_w_start_for_all_four_types(structure: StructureKind) -> None:
    prices = TRIPLE_PRICES if structure in TRIPLE_STRUCTURES else DOUBLE_PRICES
    pivots = _pivots(prices)
    level = compute_invalidation_level(_node(structure, pivots), {p.index: p for p in pivots})
    assert (level.price, level.rule_id) == (100.0, RuleId.R_WXY_4)


def test_triangle_ended_survives_the_tree_json() -> None:
    """R-CMB-4: a leg verified on lower candles has no children, so the flag carries it."""
    leaf = replace(
        _node(StructureKind.DOUBLE_COMBO, _pivots(DOUBLE_PRICES)),
        children=(),
        verified_timeframe="1m",
        lower_subwave_count=3,
    )
    assert "triangle_ended" not in wave_node_to_dict(leaf)
    flagged = replace(leaf, triangle_ended=True)
    payload = wave_node_to_dict(flagged)
    assert payload["triangle_ended"] is True
    assert wave_node_from_dict(payload).is_triangle_ended


@pytest.mark.parametrize(
    ("tail", "role"),
    [
        # The new low is not a pivot yet, so the triple still ends at the previous pivot.
        (((24, 75.0), (48, 55.0)), "diagonal_wave_1"),
        (((24, 75.0), (48, 62.0)), None),
    ],
)
def test_api_returns_possible_role(tail: tuple[tuple[int, float], ...], role: str | None) -> None:
    body = [(8 + 6 * i, p) for i, p in enumerate(fractal_prices((100, 80, 88, 70, 78, 60), "z3z3z"))]
    end = body[-1][0]
    series = generate_synthetic_ohlcv(
        [(0, 97.0), *body, *((end + dx, price) for dx, price in tail)]
    ).series
    candles = [
        {"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
         "close": c.close, "volume": c.volume}
        for c in series
    ]
    response = TestClient(create_app()).post(
        "/analyze", json={"pivot_scale": 4, "top_k": 10, "candles": candles}
    ).json()
    triples = [
        rc for rc in response["ranked_counts"]
        if rc["tree"]["structure"] == "triple_zigzag" and rc["tree"]["end_pivot_index"] == end
    ]
    assert triples
    for rc in triples:
        assert rc["possible_role"] == role
        assert rc["end_provisional"] is False
    for rc in response["ranked_counts"]:
        assert rc["possible_role"] is None or rc["tree"]["structure"].startswith("triple_")
