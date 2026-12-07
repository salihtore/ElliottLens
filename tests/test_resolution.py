"""P19.3: resolution indicator — shortest leg in candles and whether a leg's inner structure can
be seen on the finest scale of the levels (at least 2 interior pivots = 3 sub-legs, R-FRC-4).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from script_loader import load_script

from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.resolution import MIN_VISIBLE_INTERIOR_PIVOTS, count_resolution
from elliottlens.pivots.detector import extract_pivots

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"


@pytest.fixture(scope="module")
def c1():  # type: ignore[no-untyped-def]
    gold = discover_label_set(FIXTURES)
    return next((lf, c) for key, lf, c in gold.gold_counts() if key == f"{STEM}#c1")


def test_three_sub_legs_need_two_interior_pivots() -> None:
    assert MIN_VISIBLE_INTERIOR_PIVOTS == 2


def test_leg_candles_and_interior_pivots_on_the_finest_scale(c1) -> None:  # type: ignore[no-untyped-def]
    label_file, count = c1
    res = count_resolution(label_file.series, count, key="k", base_scale=4)
    assert res.base_scale == 4
    assert res.finest_scale == 2  # R-FRC-4: 4/2 = 2, 4/4 -> min 2
    finest = extract_pivots(label_file.series, 2)
    assert len(res.legs) == len(count.pivots) - 1
    for leg, (a, b) in zip(res.legs, zip(count.pivots, count.pivots[1:], strict=False), strict=True):
        assert (leg.label, leg.start_bar, leg.end_bar) == (b.label, a.bar, b.bar)
        assert leg.candles == b.bar - a.bar + 1
        interior = sum(1 for p in finest if a.bar < p.index < b.bar)
        assert leg.interior_pivots == interior
        assert leg.visible == (interior >= 2)
    assert res.shortest == min(res.legs, key=lambda leg: (leg.candles, leg.start_bar))
    assert res.visible_legs == sum(leg.visible for leg in res.legs)


def test_two_candle_leg_is_not_visible(c1) -> None:  # type: ignore[no-untyped-def]
    label_file, count = c1
    a = count.pivots[0]
    pivots = (a, replace(count.pivots[1], bar=a.bar + 1), *count.pivots[2:])
    res = count_resolution(label_file.series, replace(count, pivots=pivots), key="k", base_scale=4)
    assert res.shortest.candles == 2
    assert res.shortest.interior_pivots == 0
    assert not res.shortest.visible


def test_automatic_base_scale(c1) -> None:  # type: ignore[no-untyped-def]
    from elliottlens.pivots.scale_selection import select_pivot_scale

    label_file, count = c1
    res = count_resolution(label_file.series, count, key="k")
    assert res.base_scale == select_pivot_scale(label_file.series)
    assert res.base_scale_auto


def test_report_resolution_table_has_both_n() -> None:
    report = load_script("gold_report")
    gold = discover_label_set(FIXTURES)
    table = report.render_resolution_table(gold)
    header = table.splitlines()[0]
    for column in ("Oto N", "N_label", "En kısa bacak (mum)", "görülebilir"):
        assert column in header, column
    row = next(line for line in table.splitlines() if f"{STEM}#c1" in line)
    assert "| 4 |" in row  # N_label of c1
