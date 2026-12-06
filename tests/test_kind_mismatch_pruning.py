"""P15.4 (search improvement, not a rule): prune legs whose endpoint kinds oppose their move.

An up leg must run L -> H and a down leg H -> L (wick prices, R-MEAS-1). A leg such as
H -> H (down) can never be verified on any scale: its last atomic sub-leg ends on its end pivot
moving against the leg (P14.1 finding; R-FRC-1, R-FRC-4). Candidate pivot sequences that
produce such legs are dropped from count generation and from near-miss candidates. The set
of valid counts must not change (checked on real data in the P15 report).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from itertools import pairwise

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import RecursiveParser, analyze_pivots
from elliottlens.parser.near_miss import find_near_misses
from elliottlens.parser.recursive import (
    ABC_POSITIONS,
    IMPULSE_POSITIONS,
    leg_kinds_match,
)
from elliottlens.pivots import Pivot

T0 = datetime(2025, 1, 1, tzinfo=UTC)


def _p(index: int, price: float, kind: str) -> Pivot:
    return Pivot(index, T0 + timedelta(minutes=5 * index), price, kind, 5)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [
        (_p(0, 100.0, "L"), _p(5, 120.0, "H"), True),  # up L -> H
        (_p(0, 120.0, "H"), _p(5, 100.0, "L"), True),  # down H -> L
        (_p(0, 120.0, "H"), _p(5, 110.0, "H"), False),  # down but ends at H
        (_p(0, 100.0, "L"), _p(5, 110.0, "L"), False),  # up but ends at L
        (_p(0, 130.0, "L"), _p(5, 120.0, "H"), False),  # down L -> H
        (_p(0, 100.0, "H"), _p(5, 120.0, "L"), False),  # up H -> L
        (_p(0, 100.0, "L"), _p(5, 100.0, "H"), False),  # flat
    ],
)
def test_leg_kinds_match(start: Pivot, end: Pivot, expected: bool) -> None:
    assert leg_kinds_match(start, end) is expected


def _fixture() -> tuple[Pivot, ...]:
    """Impulse up with a tail: many geometric legs between same-kind pivots exist."""
    return pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535") + (140.0, 150.0)
    )


def _legs(bounds: tuple[int, ...]) -> list[tuple[int, int]]:
    return list(pairwise(bounds))


def test_groupings_contain_only_kind_matched_legs() -> None:
    pivots = _fixture()
    parser = RecursiveParser(max_depth=2)
    parser.prepare(pivots)
    end = len(pivots) - 3  # the impulse top (H 165); the tail legs are atomic (unverified)
    seen = 0
    for positions in (IMPULSE_POSITIONS, ABC_POSITIONS):
        for start in range(end - len(positions) + 1):
            for bounds, _ in parser._viable_groupings(
                pivots,
                parser.pivots_by_bar,
                start_pos=start,
                end_pos=end,
                positions=positions,
                remaining_depth=2,
            ):
                seen += 1
                for a, b in _legs(bounds):
                    assert leg_kinds_match(pivots[a], pivots[b])
    assert seen


def test_pruning_never_attempts_a_kind_mismatched_leg(monkeypatch) -> None:
    pivots = _fixture()
    parser = RecursiveParser(max_depth=2)
    calls: list[tuple[int, int]] = []
    original = parser._leg_span

    def spy(p: tuple[Pivot, ...], *, start_pos: int, end_pos: int, **kw: object):  # type: ignore[no-untyped-def]
        calls.append((start_pos, end_pos))
        return original(p, start_pos=start_pos, end_pos=end_pos, **kw)  # type: ignore[arg-type]

    monkeypatch.setattr(parser, "_leg_span", spy)
    parser.parse_recent(pivots)
    assert calls
    assert all(leg_kinds_match(pivots[a], pivots[b]) for a, b in calls)


def test_valid_counts_are_unchanged_on_fixtures() -> None:
    """Every valid count already has kind-matched legs at every node."""
    pivots = _fixture()
    by_bar = {p.index: p for p in pivots}
    for mode in ("recent", "full"):
        out = analyze_pivots(pivots, max_depth=2, mode=mode)  # type: ignore[arg-type]
        for count in out.counts:
            stack = [count]
            while stack:
                node = stack.pop()
                if node.start_pivot_index in by_bar and node.end_pivot_index in by_bar:
                    assert leg_kinds_match(
                        by_bar[node.start_pivot_index], by_bar[node.end_pivot_index]
                    )
                stack.extend(node.children)


def test_near_miss_candidates_have_no_kind_mismatched_leg() -> None:
    # Coarse scale 8 sees the impulse majors plus a tail; scale 2 holds every sub-leg.
    fine = tuple(
        Pivot(p.index, p.timestamp, p.price, p.kind, 2) for p in _fixture()
    )
    majors = (0, 5, 8, 13, 16, 21, 22, 23)
    coarse = tuple(Pivot(fine[i].index, fine[i].timestamp, fine[i].price, fine[i].kind, 8)
                   for i in majors)
    items = find_near_misses({8: coarse, 2: fine}, max_depth=2, count_scales=(8,), limit=None)
    by_bar = {p.index: p for p in coarse}
    assert items
    for item in items:
        assert leg_kinds_match(by_bar[item.start_bar], by_bar[item.end_bar])
        for leg in item.legs:
            assert leg_kinds_match(by_bar[leg.start_bar], by_bar[leg.end_bar])


# --- real XRP: valid count sets with and without the pruning are identical -------------------


def _real_csv():  # type: ignore[no-untyped-def]
    import os
    from pathlib import Path

    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    root = Path(__file__).resolve().parent.parent
    for candidate in (Path(env) if env else None, root / "data" / "xrpusdt_5m.csv"):
        if candidate is not None and candidate.is_file():
            return candidate
    return None


@pytest.mark.parametrize("n", [10, 15, 20])
def test_real_xrp_valid_count_sets_equal_with_and_without_pruning(monkeypatch, n: int) -> None:
    import importlib.util
    import json
    from pathlib import Path

    from elliottlens.parser import recursive
    from elliottlens.parser.schema import wave_node_to_dict

    csv = _real_csv()
    if csv is None:
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    root = Path(__file__).resolve().parent.parent
    spec = importlib.util.spec_from_file_location(
        "diagnosis_report", root / "scripts" / "diagnosis_report.py"
    )
    assert spec is not None and spec.loader is not None
    dr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dr)
    series = dr.load_csv(csv)

    def counts() -> list[str]:
        ranking = dr.rank_all_counts(series, n)
        return [json.dumps(wave_node_to_dict(rc.count), sort_keys=True)
                for rc in ranking.ranked_counts]

    pruned = counts()
    monkeypatch.setattr(recursive, "KIND_MISMATCH_PRUNING", False)
    unpruned = counts()
    assert pruned == unpruned
    assert pruned
