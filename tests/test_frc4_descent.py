"""P15.3: R-FRC-4 descent to the next finer scale, shared by parser, near-miss and diagnose_leg.

R-FRC-4: a leg that cannot be verified on the first scale where it is not atomic, or that
meets an R-PIV-6 block on that scale, is tried on the next finer scale of the R-FRC-4 set
(N/2, N/4, rounded down, at least 2). Never below the set; the count degree does not change.
The leg carries the scale it was verified on as ``verified_scale``.
"""

from __future__ import annotations

import os
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from elliottlens.data.loader import load_csv
from elliottlens.parser import RecursiveParser
from elliottlens.parser.candidates import resolve_tie_variants
from elliottlens.parser.near_miss import LegScaleStatus, diagnose_leg, find_near_misses
from elliottlens.parser.schema import wave_node_to_dict
from elliottlens.pivots import Pivot, extract_multiscale_pivots
from elliottlens.pivots.multiscale import fine_verification_scales
from elliottlens.rules import RuleId
from elliottlens.validators.types import StructureKind

ROOT = Path(__file__).resolve().parent.parent
T0 = datetime(2025, 1, 1, tzinfo=UTC)


def _p(index: int, price: float, kind: str, scale: int) -> Pivot:
    return Pivot(index, T0 + timedelta(minutes=5 * index), price, kind, scale)  # type: ignore[arg-type]


# Count scale 8: one atomic up leg 0 -> 50.
COARSE = (_p(0, 100.0, "L", 8), _p(50, 150.0, "H", 8))
# Scale 4: the leg spans an outside bar (bar 20 is both a low and a high pivot, R-PIV-6).
BLOCKED = (
    _p(0, 100.0, "L", 4),
    _p(10, 120.0, "H", 4),
    _p(20, 110.0, "L", 4),
    _p(20, 125.0, "H", 4),
    _p(30, 115.0, "L", 4),
    _p(50, 150.0, "H", 4),
)
# Scale 2: a clean 5-sub-leg impulse 0 -> 50 (R-IMP-1..3 hold on prices).
CLEAN = (
    _p(0, 100.0, "L", 2),
    _p(10, 120.0, "H", 2),
    _p(20, 110.0, "L", 2),
    _p(35, 140.0, "H", 2),
    _p(42, 130.0, "L", 2),
    _p(50, 150.0, "H", 2),
)


def _leg_options(sub_scales: tuple[tuple[Pivot, ...], ...]) -> tuple[object, ...]:
    parser = RecursiveParser(max_depth=2, sub_scales=sub_scales)
    parser.prepare(COARSE)
    return parser.leg_options(COARSE, start_pos=0, end_pos=1, remaining_depth=1, position=None)


def test_r_piv_6_block_descends_to_the_next_finer_scale() -> None:
    options = _leg_options((BLOCKED, CLEAN))
    assert options, "R-PIV-6 on scale 4 must not stop verification: scale 2 is tried next"
    assert all(node.verification_scale == 2 for node in options)  # type: ignore[attr-defined]
    assert StructureKind.IMPULSE in {node.structure for node in options}  # type: ignore[attr-defined]


def test_descent_never_goes_below_the_set() -> None:
    """Küme dışına inilmez: with no finer scale after the blocked one the leg stays unverified."""
    parser = RecursiveParser(max_depth=2, sub_scales=(BLOCKED,))
    parser.prepare(COARSE)
    assert parser.leg_options(
        COARSE, start_pos=0, end_pos=1, remaining_depth=1, position=None
    ) == ()
    rules = {stat.rule_id for stat in parser.stats.rejected_by_rule}
    assert RuleId.R_PIV_6 in rules


def test_verified_scale_is_in_the_tree_json() -> None:
    node = _leg_options((BLOCKED, CLEAN))[0]
    data = wave_node_to_dict(node)  # type: ignore[arg-type]
    assert data["verified_scale"] == 2
    leaf = data["children"][0]
    assert leaf["verified"] is False
    assert leaf["verified_scale"] is None


def test_diagnose_leg_marks_the_descent_chain_and_verified_scale() -> None:
    levels = {8: COARSE, 4: BLOCKED, 2: CLEAN}
    diag = diagnose_leg(levels, start_bar=0, end_bar=50, scale=8, remaining_depth=1)
    by_scale = {level.scale: level for level in diag.levels}
    assert by_scale[8].status is LegScaleStatus.ATOMIC
    assert by_scale[4].status is LegScaleStatus.OUTSIDE_BAR
    assert by_scale[4].used_by_parser
    assert by_scale[2].used_by_parser
    assert by_scale[2].verified
    assert diag.verified_scale == 2


def test_near_miss_uses_the_same_descent() -> None:
    """A 3-leg range whose first leg needs the descent: near-miss sees that leg verified."""
    coarse = (*COARSE, _p(60, 140.0, "L", 8), _p(70, 160.0, "H", 8))
    blocked = (*BLOCKED, _p(55, 145.0, "L", 4), _p(60, 140.0, "L", 4), _p(70, 160.0, "H", 4))
    blocked = tuple(p for p in blocked if p.index != 55)
    clean = (*CLEAN, _p(55, 145.0, "L", 2), _p(57, 148.0, "H", 2), _p(60, 140.0, "L", 2),
             _p(63, 150.0, "H", 2), _p(66, 146.0, "L", 2), _p(70, 160.0, "H", 2))
    clean = tuple(p for p in clean if p.index not in (55, 57))
    items = find_near_misses(
        {8: coarse, 4: blocked, 2: clean}, max_depth=2, count_scales=(8,), limit=None
    )
    legs = [leg for item in items for leg in item.legs if (leg.start_bar, leg.end_bar) == (0, 50)]
    assert legs
    assert all(leg.verified for leg in legs)


# --- real XRP (P14 finding: 385 -> 846 fails on scale 30, has no violation on scale 15) ------


def _real_csv() -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    for candidate in (Path(env) if env else None, ROOT / "data" / "xrpusdt_5m.csv"):
        if candidate is not None and candidate.is_file():
            return candidate
    return None


def test_real_xrp_n15_leg_385_846_is_verified_below_scale_30() -> None:
    csv = _real_csv()
    if csv is None:
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    series = load_csv(csv)
    scales = (15, 30, 60)
    hierarchy = extract_multiscale_pivots(series, scales, significance_filter=True)
    fine_scales = fine_verification_scales(15)
    fine = extract_multiscale_pivots(series, (*fine_scales, 15))
    sub = (
        hierarchy.at_scale(15),
        *(fine.at_scale(s) for s in reversed(fine_scales)),
    )
    # R-PIV-2: equal-wick tie runs are resolved into variants first, as analyze_pivots does.
    coarse = next(
        (
            variant
            for variant in resolve_tie_variants(hierarchy.at_scale(30))
            if {385, 846} <= {p.index for p in variant}
        ),
        None,
    )
    if coarse is None:
        pytest.skip("Expected scale-30 pivots 385/846 not present in this CSV.")
    bars = [p.index for p in coarse]
    parser = RecursiveParser(max_depth=2, sub_scales=sub)
    parser.prepare(coarse)
    options = parser.leg_options(
        coarse,
        start_pos=bars.index(385),
        end_pos=bars.index(846),
        remaining_depth=1,
        position=None,
    )
    assert options
    assert all(
        node.verification_scale is not None and node.verification_scale < 30 for node in options
    )


def test_r_piv_6_outside_bar_survives_tie_resolution() -> None:
    """Bar 20 is high+low; its high ties bar 15's high (R-PIV-2). Still R-PIV-6 on scale 4."""
    tied = (
        _p(0, 100.0, "L", 4),
        _p(15, 125.0, "H", 4),
        _p(20, 125.0, "H", 4),
        _p(20, 110.0, "L", 4),
        _p(50, 150.0, "H", 4),
    )
    tied = tuple(replace(p, tie_group=1) if p.index in (15, 20) and p.kind == "H" else p
                 for p in tied)
    parser = RecursiveParser(max_depth=2, sub_scales=(tied,))
    parser.prepare(COARSE)
    assert parser.leg_options(
        COARSE, start_pos=0, end_pos=1, remaining_depth=1, position=None
    ) == ()
    assert RuleId.R_PIV_6 in {stat.rule_id for stat in parser.stats.rejected_by_rule}


def _naive_groupings(
    parser: RecursiveParser,
    pivots: tuple[Pivot, ...],
    start: int,
    end: int,
    positions: tuple[object, ...],
    depth: int,
) -> list[tuple[tuple[int, ...], list[tuple[object, ...]]]]:
    """Plain depth-first search with the same child reduction (pre-memo reference)."""
    found: list[tuple[tuple[int, ...], list[tuple[object, ...]]]] = []

    def child(a: int, b: int, slot: int) -> tuple[object, ...]:
        opts = parser.leg_options(
            pivots, start_pos=a, end_pos=b, remaining_depth=depth - 1, position=positions[slot]
        )
        by_struct: dict[object, object] = {}
        for opt in opts:
            by_struct.setdefault(opt.structure, opt)
        return tuple(by_struct.values())

    def walk(chosen: list[int], opts: list[tuple[object, ...]], prev_dir: int) -> None:
        prev, slot = chosen[-1], len(chosen) - 1
        last = slot == len(positions) - 1
        for nxt in (end,) if last else range(prev + 1, end - (len(positions) - slot) + 2):
            if nxt <= prev:
                continue
            delta = pivots[nxt].price - pivots[prev].price
            direction = 1 if delta > 0 else (-1 if delta < 0 else 0)
            if direction == 0 or direction == prev_dir:
                continue
            c = child(prev, nxt, slot)
            if not c:
                continue
            if last:
                found.append(((*chosen, nxt), [*opts, c]))
            else:
                walk([*chosen, nxt], [*opts, c], direction)

    walk([start], [], 0)
    return found


def test_memoized_groupings_equal_a_plain_depth_first_search() -> None:
    from fractal_fixtures import fractal_prices, pivots_from_prices

    from elliottlens.parser.recursive import ABC_POSITIONS, IMPULSE_POSITIONS

    pivots = pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535") + (140.0, 150.0)
    )
    parser = RecursiveParser(max_depth=2)
    parser.prepare(pivots)
    end = len(pivots) - 1
    for positions in (IMPULSE_POSITIONS, ABC_POSITIONS):
        for start in range(end - len(positions) + 1):
            got = parser._viable_groupings(
                pivots,
                parser.pivots_by_bar,
                start_pos=start,
                end_pos=end,
                positions=positions,
                remaining_depth=2,
            )
            assert got == _naive_groupings(parser, pivots, start, end, positions, 2)
