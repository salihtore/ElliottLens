"""P29.2: classes of the R-PIV-6 outside candles that block (d) legs on the lower data.

``scripts/piv6_lower_report.py`` only measures: the engine, the pivots and the rules are
unchanged. "Not counting" a class exists only inside the script.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from labels_snapshot import label_snapshot
from script_loader import load_script

from elliottlens.data.schema import Candle
from elliottlens.pivots.types import Pivot

ROOT = Path(__file__).resolve().parent.parent
START = datetime(2026, 1, 1, tzinfo=UTC)

report = load_script("piv6_lower_report")
OutsideClass = report.OutsideClass


def _candles(ranges: list[tuple[float, float]]) -> tuple[Candle, ...]:
    """Candles with the given (high, low)."""
    return tuple(
        Candle(START + timedelta(minutes=i), low, high, low, high, 1.0)
        for i, (high, low) in enumerate(ranges)
    )


def _pivot(candles: tuple[Candle, ...], index: int, kind: str, tie: int | None = None) -> Pivot:
    candle = candles[index]
    price = candle.high if kind == "H" else candle.low
    return Pivot(index, candle.timestamp, price, kind, 2, tie)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("high", "low", "tied", "expected"),
    [
        (12.0, 10.0, (False, False), "SINGLE"),
        (12.0, 10.0, (True, False), "TIED"),
        (12.0, 10.0, (False, True), "TIED"),
        (12.0, 10.0, (True, True), "TIED"),
        (10.0, 10.0, (False, False), "FLAT"),
        (10.0, 10.0, (True, True), "FLAT"),  # flat wins: the classes are disjoint
    ],
)
def test_classes_are_disjoint_and_flat_comes_first(
    high: float, low: float, tied: tuple[bool, bool], expected: str
) -> None:
    candle = _candles([(high, low)])[0]
    found = report.classify_outside_candle(candle, high_tied=tied[0], low_tied=tied[1])
    assert found is OutsideClass[expected]


def _level() -> tuple[tuple[Candle, ...], tuple[Pivot, ...]]:
    """Leg 0 (L) -> 5 (H): candle 2 is a plain outside candle, candle 4's high is tied."""
    candles = _candles([(11, 10), (13, 12), (15, 11), (14, 13), (15, 12), (18, 16)])
    level = (
        _pivot(candles, 0, "L"),
        _pivot(candles, 2, "H", 1),
        _pivot(candles, 2, "L"),
        _pivot(candles, 4, "H", 1),
        _pivot(candles, 4, "L"),
        _pivot(candles, 5, "H"),
    )
    return candles, level


def test_outside_candles_of_a_leg_are_found_with_their_ties() -> None:
    candles, level = _level()
    found = report.outside_candles(level, level, candles, first=0, last=5)
    assert [(c.index, c.high_tied, c.low_tied, c.at_end) for c in found] == [
        (2, True, False, False),
        (4, True, False, False),
    ]
    untied = tuple(Pivot(p.index, p.timestamp, p.price, p.kind, p.scale) for p in level)
    found = report.outside_candles(untied, untied, candles, first=0, last=5)
    assert [c.cls for c in found] == [OutsideClass.SINGLE] * 2


def test_the_block_lifts_only_when_every_outside_candle_is_ignored() -> None:
    candles, level = _level()
    mixed = [p if p.index != 2 else Pivot(p.index, p.timestamp, p.price, p.kind, 2) for p in level]
    found = report.outside_candles(mixed, mixed, candles, first=0, last=5)
    assert [c.cls for c in found] == [OutsideClass.SINGLE, OutsideClass.TIED]
    assert not report.block_lifts(found, frozenset({OutsideClass.TIED}))
    assert not report.block_lifts(found, frozenset({OutsideClass.FLAT}))
    assert report.block_lifts(found, frozenset({OutsideClass.SINGLE, OutsideClass.TIED}))


def test_ignored_candles_leave_the_measured_level_and_the_input_is_unchanged() -> None:
    _, level = _level()
    before = tuple(level)
    kept = report.level_without(level, frozenset({2, 4}))
    assert [(p.index, p.kind) for p in kept] == [(0, "L"), (5, "H")]
    assert level == before


def test_committed_report_is_reproducible() -> None:
    """Made from ``data/labels`` after the widened backfill (P29.1), pinned as the P29 snapshot."""
    labels = label_snapshot("P29")
    committed = (ROOT / "docs" / "quality" / "P29_piv6_lower.md").read_text(encoding="utf-8")
    assert committed == report.render_report(labels), f"regenerate: {report.COMMAND}"
