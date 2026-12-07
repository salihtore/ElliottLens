"""P18.4: gold comparison in full mode (primary) with recent as the secondary column;
sub-counts (parent_id) are also located in the tool's tree as the sub-structure of the same
leg; the comparison table shows the gold degree. Counting and ranking are unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path

import pytest
from label_helpers import T0, ZIGZAG_POINTS, ZIGZAG_VERTICES, make_count, series_from_vertices
from script_loader import load_script

from elliottlens.labels import LabelCount, LabelPivot
from elliottlens.labels.compare import (
    COMPARE_SCALES,
    PRIMARY_MODE,
    SECONDARY_MODE,
    compare_count,
    compare_gold_set,
    match_sub_count,
    parent_leg_bars,
)
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.regression import baseline_entries, regressions
from elliottlens.parser import WaveNode
from elliottlens.validators.types import StructureKind

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
SERIES = series_from_vertices(ZIGZAG_VERTICES)


def test_full_is_primary_and_recent_secondary() -> None:
    assert (PRIMARY_MODE, SECONDARY_MODE) == ("full", "recent")


def test_compare_count_defaults_to_full_mode() -> None:
    count = make_count(SERIES, "zigzag", ZIGZAG_POINTS)
    full = compare_count(SERIES, count, key="zz", pivot_scale=8)
    recent = compare_count(SERIES, count, key="zz", pivot_scale=8, mode="recent")
    assert (full.mode, recent.mode) == ("full", "recent")
    assert full.exact is not None and recent.exact is not None


@pytest.fixture(scope="module")
def fixture_rows():  # type: ignore[no-untyped-def]
    return compare_gold_set(discover_label_set(FIXTURES))


def test_gold_set_rows_are_full_with_a_recent_secondary(fixture_rows) -> None:  # type: ignore[no-untyped-def]
    assert [(r.key, r.pivot_scale) for r in fixture_rows] == [
        (f"{STEM}#{cid}", n) for cid in ("c1", "c2") for n in COMPARE_SCALES
    ]
    for row in fixture_rows:
        assert row.mode == "full"
        assert row.secondary is not None
        assert row.secondary.mode == "recent"
        assert row.secondary.secondary is None
        assert (row.secondary.key, row.secondary.pivot_scale) == (row.key, row.pivot_scale)
        assert row.secondary.base_scale == row.base_scale


def test_gold_set_rows_equal_single_comparisons(fixture_rows) -> None:  # type: ignore[no-untyped-def]
    gold = discover_label_set(FIXTURES)
    (key, label_file, count), *_ = gold.gold_counts()
    single = compare_count(label_file.series, count, key=key, pivot_scale=10)
    row = next(r for r in fixture_rows if r.key == key and r.pivot_scale == 10)
    assert (row.total_valid_counts, row.exact, row.tolerant, row.nearest) == (
        single.total_valid_counts,
        single.exact,
        single.tolerant,
        single.nearest,
    )


def test_degree_and_parent_are_carried(fixture_rows) -> None:  # type: ignore[no-untyped-def]
    c1 = next(r for r in fixture_rows if r.key.endswith("#c1"))
    c2 = next(r for r in fixture_rows if r.key.endswith("#c2"))
    assert (c1.degree, c2.degree) == ("minor", "minute")
    assert c1.sub is None
    assert c2.sub is not None
    assert (c2.sub.parent_key, c2.sub.parent_label) == (f"{STEM}#c1", "2")
    assert c2.sub.leg_bars == (8, 13)


def _pivot(label: str, bar: int, kind: str) -> LabelPivot:
    return LabelPivot(T0 + timedelta(hours=bar), 1.0, kind, label, bar)  # type: ignore[arg-type]


def _count(cid: str, structure: str, points: list[tuple[str, int, str]], **kw: str) -> LabelCount:
    pivots = tuple(_pivot(label, bar, kind) for label, bar, kind in points)
    return LabelCount(
        cid,
        structure,
        None,
        "mid",
        True,
        kw.get("parent_id"),
        kw.get("parent_label"),
        pivots,
        "",
    )


PARENT = _count(
    "p",
    "impulse",
    [("0", 0, "L"), ("1", 10, "H"), ("2", 20, "L"), ("3", 40, "H"), ("4", 50, "L"), ("5", 60, "H")],
)
CHILD = _count(
    "c",
    "zigzag",
    [("0", 10, "H"), ("A", 14, "L"), ("B", 16, "H"), ("C", 20, "L")],
    parent_id="p",
    parent_label="2",
)


def _node(structure: StructureKind, label: str, bars: tuple[int, ...], *kids: WaveNode) -> WaveNode:
    return WaveNode(structure, 0, label, bars[0], bars[-1], bars, (), tuple(kids))


def _leaf(label: str, a: int, b: int) -> WaveNode:
    return _node(StructureKind.UNKNOWN, label, (a, b))


@dataclass(frozen=True)
class _Ranked:
    rank: int
    count: WaveNode
    tie_group: int | None = None
    end_provisional: bool = False


def _impulse(wave2: WaveNode) -> WaveNode:
    return _node(
        StructureKind.IMPULSE,
        "impulse",
        (0, 10, 20, 40, 50, 60),
        _leaf("1", 0, 10),
        wave2,
        _leaf("3", 20, 40),
        _leaf("4", 40, 50),
        _leaf("5", 50, 60),
    )


def test_parent_leg_bars_follow_the_parent_label() -> None:
    assert parent_leg_bars(PARENT, "2") == (10, 20)
    assert parent_leg_bars(PARENT, "5") == (50, 60)


def test_sub_count_matches_the_same_leg_in_the_tool_tree() -> None:
    zz = _node(StructureKind.ZIGZAG, "2", (10, 14, 16, 20))
    near = _node(StructureKind.ZIGZAG, "2", (10, 13, 16, 20))
    flat = _node(StructureKind.FLAT, "2", (10, 14, 16, 20))
    ranked = [
        _Ranked(1, _impulse(flat)),
        _Ranked(2, _impulse(near), tie_group=2),
        _Ranked(3, _impulse(zz), end_provisional=True),
    ]
    sub = match_sub_count(ranked, CHILD, parent_key="k#p", parent=PARENT)
    assert sub.leg_bars == (10, 20)
    assert sub.exact is not None and sub.exact.rank == 3
    assert sub.exact.structure == "zigzag" and sub.exact.end_provisional
    assert sub.tolerant is not None and sub.tolerant.rank == 2
    assert sub.tolerant.tie_group == 2
    assert sub.tolerant.bar_diffs == (("0", 0), ("A", -1), ("B", 0), ("C", 0))
    assert sub.nearest is None


def test_sub_count_other_label_or_leg_never_matches() -> None:
    # Same bars but labelled as wave 4 of another tree, or root-level: not this leg.
    wrong_label = _node(StructureKind.ZIGZAG, "4", (10, 14, 16, 20))
    root = _node(StructureKind.ZIGZAG, "zigzag", (10, 14, 16, 20))
    ranked = [_Ranked(1, _impulse(_leaf("2", 10, 20))), _Ranked(2, root)]
    other = _node(
        StructureKind.IMPULSE, "impulse", (0, 10, 20, 40, 50, 60), _leaf("1", 0, 10),
        _leaf("2", 10, 20), _leaf("3", 20, 40), wrong_label, _leaf("5", 50, 60),
    )  # fmt: skip
    ranked.append(_Ranked(3, other))
    sub = match_sub_count(ranked, CHILD, parent_key="k#p", parent=PARENT)
    assert sub.exact is None and sub.tolerant is None
    # Nearest: the leg the tool has for wave 2 (atomic here), reported with its structure.
    assert sub.nearest is not None
    assert (sub.nearest.rank, sub.nearest.structure, sub.nearest.bars) == (1, "unknown", (10, 20))


def test_sub_count_found_at_any_depth() -> None:
    zz = _node(StructureKind.ZIGZAG, "2", (10, 14, 16, 20))
    outer = _node(
        StructureKind.ZIGZAG, "zigzag", (0, 60, 30, 70), _impulse(zz), _leaf("B", 60, 30),
        _leaf("C", 30, 70),
    )  # fmt: skip
    sub = match_sub_count([_Ranked(5, outer)], CHILD, parent_key="k#p", parent=PARENT)
    assert sub.exact is not None and sub.exact.rank == 5


def test_regression_reads_the_baseline_mode(fixture_rows) -> None:  # type: ignore[no-untyped-def]
    recent = baseline_entries([r.secondary for r in fixture_rows])
    full = baseline_entries(fixture_rows)
    assert regressions(recent, fixture_rows, mode="recent") == []
    assert regressions(full, fixture_rows, mode="full") == []
    assert regressions(full, fixture_rows) == []


@pytest.fixture(scope="module")
def report():  # type: ignore[no-untyped-def]
    return load_script("gold_report")


def test_compare_table_has_full_recent_and_degree_columns(report, fixture_rows) -> None:  # type: ignore[no-untyped-def]
    table = report.render_compare_table(fixture_rows)
    header = table.splitlines()[0]
    assert "Derece" in header
    assert "full birebir" in header and "full ±2" in header
    assert "recent birebir" in header and "recent ±2" in header
    row = next(line for line in table.splitlines() if f"{STEM}#c2" in line)
    assert "| minute |" in row


def test_sub_count_table_lists_children(report, fixture_rows) -> None:  # type: ignore[no-untyped-def]
    table = report.render_sub_count_table(fixture_rows)
    lines = table.splitlines()
    assert lines[0].startswith("| Alt sayım |")
    assert any(f"{STEM}#c2" in line and f"{STEM}#c1" in line for line in lines[2:])
    assert all(line.split("|")[1].strip() != f"{STEM}#c1" for line in lines[2:])


def test_baseline_mode_defaults_to_the_p17_recent_mode() -> None:
    from elliottlens.labels.regression import baseline_mode

    assert baseline_mode({}) == "recent"
    assert baseline_mode({"mode": "full"}) == "full"
    with pytest.raises(ValueError):
        baseline_mode({"mode": "fast"})
    gold_baseline = load_script("gold_baseline")
    assert gold_baseline.PRIMARY_MODE == PRIMARY_MODE
