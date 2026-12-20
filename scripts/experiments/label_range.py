#!/usr/bin/env python3
"""Experiment: the engine on the candles of each hand-made count only (no rule or src change).

    .venv312/Scripts/python.exe scripts/experiments/label_range.py run --out FILE
    .venv312/Scripts/python.exe scripts/experiments/label_range.py summary --out FILE
    .venv312/Scripts/python.exe scripts/experiments/label_range.py fixtures

The path is crypto-chart's range analysis: ``POST /analyze`` defaults (recent, automatic N,
depth 2) on the selected candles, no lower timeframe candles.

Conditions: ``a`` the engine as it is; ``b`` every leg is taken as verified (price rules only);
``c`` a + a triangle is allowed as the root (R-TRI-2 only there); ``d`` b + c.
Small N instead of the automatic one, root triangle allowed: ``a-N1``, ``b-N1`` (c, d with one N
from the length of the range), ``a-N2``, ``b-N2`` (c, d with every N of 2..5, one merged list).
Margins: ``0`` the selection itself, as crypto-chart sends it; ``N`` the smallest margin that is
at least the N in use, so that the count's two ends can be pivots (R-PIV-1). ``run`` measures
``N``; ``--margin 0`` the other one (conditions a-d only).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from collections.abc import Iterator, Sequence
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from functools import partial
from itertools import groupby, pairwise
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from elliottlens.api import service
from elliottlens.api.service import AnalysisLevels, analysis_levels, rank_levels
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.labels.compare import BAR_TOLERANCE
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.types import label_structures
from elliottlens.parser import recursive
from elliottlens.parser.decision import analyze_pivots
from elliottlens.parser.near_miss import NearMissViolation, evaluate_pattern, evaluate_prices
from elliottlens.parser.recursive import RecursiveParser, WaveNode, without_outside_bars
from elliottlens.pivots.scale_selection import AUTO_SCALE_MAX_N, select_pivot_scale
from elliottlens.pivots.types import Pivot
from elliottlens.scoring.composite import ScoreBreakdown, score_count
from elliottlens.scoring.config import load_scoring_config
from elliottlens.scoring.ranking import RankedCount, _ranking_sort_key
from elliottlens.validators.triangle import is_triangle
from elliottlens.validators.types import Result, StructureKind, Wave, WavePosition

LABEL_DIRS = ("data/labels", "data/labels_snapshots/P31")
#: name -> (engine condition, how N is chosen)
CONDITIONS = {
    **{name: (name, "auto") for name in "abcd"},
    "a-N1": ("c", "N1"),
    "b-N1": ("d", "N1"),
    "a-N2": ("c", "N2"),
    "b-N2": ("d", "N2"),
}
SMALL_N = (2, 3, 4, 5)
CANDLES_PER_N = 25
REPEATS = 5  # a short analysis is timed this often, the fastest counts
SHORT_SECONDS = 0.2
MARGINS = ("0", "N")
MAX_DEPTH = 2
RANGE_MIN_CANDLES = 150  # crypto-chart refuses a shorter selection
WORKERS = 6
_NO_CAP = 10**9
_FIVE = {WavePosition(p) for p in ("1", "3", "5", "A", "C")}
_COMPONENT = {WavePosition(p) for p in ("W", "Y", "Z")}


# --- conditions -------------------------------------------------------------------------------


def _assumed_node(start: Pivot, end: Pivot, kind: StructureKind) -> WaveNode:
    return WaveNode(
        structure=kind,
        degree=1,
        label=kind.value,
        start_pivot_index=start.index,
        end_pivot_index=end.index,
        pivot_indices=(start.index, end.index),
        rules_used=(),
        verification_scale=start.scale,
        lower_subwave_count=5 if kind is StructureKind.IMPULSE else 3,
    )


def _assumed_leg(
    self: RecursiveParser,
    pivots: tuple[Pivot, ...],
    *,
    start_pos: int,
    end_pos: int,
    remaining_depth: int,
    position: WavePosition | None,
) -> tuple[WaveNode, ...]:
    """Conditions b, d: 1/3/5/A/C may be an impulse or a zigzag, W/Y/Z a zigzag or a flat, the
    rest a zigzag; nothing about the inside of a leg is checked."""
    if position in _FIVE:
        kinds = (StructureKind.IMPULSE, StructureKind.ZIGZAG)
    elif position in _COMPONENT:
        kinds = (StructureKind.ZIGZAG, StructureKind.FLAT)
    else:
        kinds = (StructureKind.ZIGZAG,)
    return tuple(_assumed_node(pivots[start_pos], pivots[end_pos], kind) for kind in kinds)


def _once(evaluate: Any) -> Any:
    """Conditions b, d: evaluate one grouping once over all tie variants (R-PIV-2).

    With assumed legs a grouping reads its boundary pivots only, and ``analyze_pivots`` keeps
    the union over the variants without a cap: a repeat can add nothing. Hundreds of variants
    would otherwise repeat the same groupings for hours.
    """
    seen: set[tuple[Any, ...]] = set()

    def wrapper(
        self: RecursiveParser, by_bar: Any, options: Any, pivots: tuple[Pivot, ...], **kw: Any
    ) -> list[WaveNode]:
        key = (kw["family"], kw["position"], *((p.index, p.kind, p.scale) for p in pivots))
        if key in seen:
            return []
        seen.add(key)
        return evaluate(self, by_bar, options, pivots, **kw)

    return wrapper


def _root_triangle(wave: Wave, *, position: WavePosition | None = None) -> Result:
    """Conditions c, d: only the root has no position; it is read as a possible 4/B/X."""
    if position is None and wave.position is None:
        position = WavePosition.WAVE_4
    return is_triangle(wave, position=position)


@contextmanager
def condition(name: str) -> Iterator[None]:
    """Apply one condition inside this process; everything is restored on exit."""
    saved = (RecursiveParser._leg_span, service.analyze_pivots, recursive.is_triangle)
    five, three = RecursiveParser._evaluate_five_leg, RecursiveParser._evaluate_three_leg
    partial_counts = RecursiveParser.verified_substructures
    if name in "bd":
        RecursiveParser._leg_span = _assumed_leg  # type: ignore[method-assign]
        service.analyze_pivots = partial(analyze_pivots, max_counts_per_span=_NO_CAP)  # type: ignore[assignment]
        RecursiveParser._evaluate_five_leg = _once(five)  # type: ignore[method-assign]
        RecursiveParser._evaluate_three_leg = _once(three)  # type: ignore[method-assign]
        RecursiveParser.verified_substructures = ()  # type: ignore[assignment,method-assign]
    if name in "cd":
        recursive.is_triangle = _root_triangle  # type: ignore[assignment]
    try:
        yield
    finally:
        (
            RecursiveParser._leg_span,  # type: ignore[method-assign]
            service.analyze_pivots,  # type: ignore[assignment]
            recursive.is_triangle,
        ) = saved
        RecursiveParser._evaluate_five_leg = five  # type: ignore[method-assign]
        RecursiveParser._evaluate_three_leg = three  # type: ignore[method-assign]
        RecursiveParser.verified_substructures = partial_counts  # type: ignore[method-assign]


# --- one count --------------------------------------------------------------------------------


def label_counts() -> list[tuple[str, Any, Any]]:
    """``(set name, label file, count)`` of every count, the current set first."""
    return [
        (Path(d).name, entry.label_file, count)
        for d in LABEL_DIRS
        for entry in discover_label_set(ROOT / d).entries
        if entry.label_file is not None
        for count in entry.label_file.counts
    ]


def cut(series: OHLCVSeries, first: int, last: int, margin: int) -> tuple[OHLCVSeries, int]:
    """The candles ``first - margin .. last + margin`` that exist, and the bar of the first one."""
    begin = max(0, first - margin)
    return OHLCVSeries(candles=series.candles[begin : last + margin + 1]), begin


def margin_of(series: OHLCVSeries, first: int, last: int, name: str) -> int:
    """Candles added on each side."""
    if name == "0":
        return 0
    return next(
        m
        for m in range(1, AUTO_SCALE_MAX_N + 1)
        if m >= select_pivot_scale(cut(series, first, last, m)[0])
    )


def _parts(score: ScoreBreakdown) -> dict[str, float]:
    """Weighted components; ``penalty`` is what the multipliers take away."""
    w = load_scoring_config().weights
    parts = {
        "fib": w.fibonacci * score.fibonacci,
        "alternation": w.alternation * score.alternation,
        "time": w.time_ratio * score.time_ratio,
        "diagonal": w.diagonal_shape * score.diagonal_shape,
    }
    return {**parts, "penalty": score.total - sum(parts.values())}


def _label_score(kinds: Sequence[StructureKind], pivots: Sequence[Pivot]) -> ScoreBreakdown:
    """Score of a count the engine did not return, its legs taken as verified (as in b)."""
    five = {
        StructureKind.IMPULSE: (0, 2, 4),
        StructureKind.ZIGZAG: (0, 2),
        StructureKind.FLAT: (2,),
    }
    best: ScoreBreakdown | None = None
    for kind in kinds:
        names = recursive.IMPULSE_LABELS if len(pivots) == 6 else recursive.ABC_LABELS
        if kind is StructureKind.TRIANGLE:
            names = recursive.TRIANGLE_LABELS
        legs = tuple(
            _assumed_node(
                a,
                b,
                StructureKind.IMPULSE if i in five.get(kind, ()) else StructureKind.ZIGZAG,
            )
            for i, (a, b) in enumerate(pairwise(pivots))
        )
        bars = tuple(p.index for p in pivots)
        node = WaveNode(
            structure=kind,
            degree=0,
            label="root",
            start_pivot_index=bars[0],
            end_pivot_index=bars[-1],
            pivot_indices=bars,
            rules_used=(),
            children=tuple(replace(leg, label=name) for leg, name in zip(legs, names, strict=True)),
        )
        score = score_count(node, {p.index: p for p in pivots})
        if best is None or score.total > best.total:
            best = score
    assert best is not None
    return best


def _rule(violation: NearMissViolation) -> str:
    return violation.rule_id.value + (f" ({violation.leg})" if violation.leg else "")


def first_block(
    levels: AnalysisLevels,
    kinds: Sequence[StructureKind],
    pivots: Sequence[Pivot],
    labels: Sequence[str],
    cond: str,
) -> tuple[str, list[str]]:
    """Why the engine does not return the count: the first obstacle and everything found there."""
    gold = {(p.index, p.kind): label for p, label in zip(pivots, labels, strict=True)}
    scales = {s: without_outside_bars(levels.hierarchy.at_scale(s)) for s in levels.count_scales}
    keys = {s: {(p.index, p.kind) for p in found} for s, found in scales.items()}
    holding = [s for s in levels.count_scales if gold.keys() <= keys[s]]
    if not holding:
        best = min(levels.count_scales, key=lambda s: (len(gold.keys() - keys[s]), s))
        missing = [gold[k] for k in gold if k not in keys[best]]
        ends = {labels[0], labels[-1]}
        where = "uçlar" if set(missing) <= ends else "iç pivotlar"
        return f"pivot ölçekte yok ({where})", [f"N={best}: {', '.join(missing)}"]
    reach = []
    for s in holding:
        runs = [[p.index for p in run] for _, run in groupby(scales[s], key=lambda p: p.kind)]
        if any(pivots[-1].index in run for run in runs[-2:]):
            reach.append(s)
    if not reach:
        return "bitiş son iki pivotta değil (R-DEC-5)", [f"N={holding[0]}"]
    options = []
    for s in reach:
        for kind in kinds:
            relaxed = cond in "cd" and kind is StructureKind.TRIANGLE
            position = WavePosition.WAVE_4 if relaxed else None
            if cond in "bd":
                found = evaluate_prices(kind, pivots, position)
            else:
                try:
                    found = evaluate_pattern(
                        levels.pivots_by_scale,
                        scale=s,
                        structure=kind,
                        bars=[p.index for p in pivots],
                        max_depth=MAX_DEPTH,
                        wave_position=position,
                    ).violations
                except ValueError as exc:
                    return f"denetlenemedi: {exc}", []
            options.append((len(found), s, [_rule(v) for v in found]))
    _, _, rules = min(options)
    return (rules[0], rules) if rules else ("ihlal yok, aramada dönmedi", [])


@dataclass(frozen=True)
class Found:
    """One count of a merged list; ``bars`` are bars of the whole series."""

    key: tuple[Any, ...]
    bars: tuple[int, ...]
    item: RankedCount


@dataclass(frozen=True)
class Part:
    """One analysis: its N, its candles and the bar of the first one."""

    n: int
    series: OHLCVSeries
    begin: int
    levels: AnalysisLevels


def scales_of(whole: OHLCVSeries, first: int, last: int, how: str, margin: str) -> list[int]:
    """The base N values of one condition."""
    if how == "N1":
        return [min(SMALL_N[-1], max(SMALL_N[0], (last - first + 1) // CANDLES_PER_N))]
    if how == "N2":
        return list(SMALL_N)
    return [select_pivot_scale(cut(whole, first, last, margin_of(whole, first, last, margin))[0])]


def analyse(
    whole: OHLCVSeries, first: int, last: int, cond: str, margin: str = "N"
) -> tuple[list[Part], list[Found], int]:
    """Analyses of one condition, their counts in ranking order and the count before merging.

    Counts with the same structure and pivots found with several N are kept once; one N keeps
    the engine's list as it is (the same pivots with other leg structures are separate counts).
    """
    letter, how = CONDITIONS[cond]
    parts, found = [], []
    for n in scales_of(whole, first, last, how, margin):
        pad = n if how != "auto" else margin_of(whole, first, last, margin)
        series, begin = cut(whole, first, last, pad)
        with condition(letter):
            levels = analysis_levels(series, n)
            _, ranking = rank_levels(series, levels, mode="recent", max_depth=MAX_DEPTH, top_k=None)
        ends = frozenset(
            level[-1].index
            for level in map(levels.hierarchy.at_scale, levels.count_scales)
            if level
        )
        parts.append(Part(n, series, begin, levels))
        for item in ranking.ranked_counts:
            bars = tuple(b + begin for b in item.count.pivot_indices)
            key = _ranking_sort_key(
                (item.count, item.score_breakdown, item.invalidated_by_price), ends
            )
            # The last entry holds bars of the cut: compare bars of the whole series instead.
            found.append(Found((*key[:-1], key[-1][0], bars, n), bars, item))
    total = len(found)
    if len(parts) > 1:
        unique: dict[tuple[Any, ...], Found] = {}
        for f in sorted(found, key=lambda f: f.key):
            unique.setdefault((f.item.count.structure, f.bars), f)
        found = list(unique.values())
    return parts, found, total


def _progress(block: tuple[str, list[str]]) -> tuple[int, int]:
    """Order of the obstacles of several N: the one nearest to the count first."""
    name, details = block
    if name.startswith("pivot"):
        return 2, details[0].count(",")
    return (1, 0) if name.startswith("bitiş") else (0, len(details))


def run_count(job: tuple[int, str, str]) -> dict[str, Any]:
    """One condition of one count with one margin."""
    index, cond, margin = job
    letter, _ = CONDITIONS[cond]
    name, file, count = label_counts()[index]
    whole = file.candles_of(count)
    gold = tuple(p.bar for p in count.pivots)
    first, last = gold[0], gold[-1]
    kinds = label_structures(count.root_structure)
    labels = [p.label for p in count.pivots]

    def pivots_in(part: Part) -> tuple[Pivot, ...]:
        return tuple(
            Pivot(b - part.begin, whole.candles[b].timestamp, p.price, p.kind, part.n)
            for b, p in zip(gold, count.pivots, strict=True)
        )

    analyse(whole, first, last, "a", margin)  # warm up, not timed
    times: list[float] = []
    while not times or (len(times) < REPEATS and times[0] < SHORT_SECONDS):
        started = time.perf_counter()
        parts, found, before = analyse(whole, first, last, cond, margin)
        times.append(time.perf_counter() - started)
    exact = near = None
    for rank, f in enumerate(found, start=1):
        if f.item.count.structure not in kinds or len(f.bars) != len(gold):
            continue
        off = max(abs(a - b) for a, b in zip(f.bars, gold, strict=True))
        exact = rank if off == 0 and exact is None else exact
        near = rank if off <= BAR_TOLERANCE and near is None else near
    pivots = pivots_in(parts[0])
    row: dict[str, Any] = {
        "set": name,
        "file": file.path.stem,
        "id": count.id,
        "structure": count.root_structure,
        "inner": count.parent_id is not None,
        "cond": cond,
        "margin": margin,
        "margin_bars": [[first - p.begin, p.begin + len(p.series) - 1 - last] for p in parts],
        "candles": last - first + 1,
        "n": [p.n for p in parts],
        "seconds": min(times),
        "total": len(found),
        "before_merge": before,
        "distinct": len({(f.item.count.structure, f.bars) for f in found}),
        "exact": exact,
        "near": near,
        "prices": min(
            (
                [
                    _rule(v)
                    for v in evaluate_prices(
                        k, pivots, WavePosition.WAVE_4 if k is StructureKind.TRIANGLE else None
                    )
                ]
                for k in kinds
            ),
            key=len,
        ),
    }
    if near is None:
        blocks = [first_block(p.levels, kinds, pivots_in(p), labels, letter) for p in parts]
        row["block"], row["block_all"] = min(blocks, key=_progress)
        row["block_by_n"] = [[p.n, *b] for p, b in zip(parts, blocks, strict=True)]
    if found and near != 1:
        mine = found[near - 1].item.score_breakdown if near else _label_score(kinds, pivots)
        bars = found[near - 1].bars if near else gold
        top, tb = found[0].item, found[0].bars
        theirs = _parts(top.score_breakdown)
        row["top"] = {
            "structure": top.count.structure.value,
            "bars": tb,
            "coverage": (tb[-1] - tb[0]) - (bars[-1] - bars[0]),
            "label_invalidated": bool(near and found[near - 1].item.invalidated_by_price),
            "invalidated": top.invalidated_by_price,
            "score": top.score_breakdown.total,
            "label_score": mine.total,
            "diff": {k: theirs[k] - v for k, v in _parts(mine).items()},
        }
    return row


def run(out: Path, margin: str) -> None:
    """Every count x condition as its own job, the long ones (many N, long range) first."""
    counts = label_counts()
    jobs = [
        (i, cond, margin)
        for i in range(len(counts))
        for cond, (_, how) in CONDITIONS.items()
        if margin == "N" or how == "auto"
    ]
    order = sorted(
        range(len(jobs)),
        key=lambda j: (
            jobs[j][1] != "b-N2",
            jobs[j][1] != "a-N2",
            counts[jobs[j][0]][2].pivots[0].bar - counts[jobs[j][0]][2].pivots[-1].bar,
        ),
    )
    with ProcessPoolExecutor(WORKERS) as pool:
        done = dict(zip(order, pool.map(run_count, [jobs[j] for j in order]), strict=True))
    rows = [done[j] for j in range(len(jobs))]
    out.write_text(json.dumps(rows, indent=1), encoding="utf-8")
    print("rows", len(rows))


# --- summary ----------------------------------------------------------------------------------


def _source(row: dict[str, Any]) -> str:
    """What puts #1 before the count, in the order the ranking reads it (R-DEC-5, R-DEC-6)."""
    top = row["top"]
    if top["label_invalidated"] and not top["invalidated"]:
        return "R-DEC-5"
    if top["coverage"] != 0:
        return "coverage" if top["coverage"] > 0 else "#1 is shorter"
    if top["score"] <= top["label_score"]:
        return "label scores higher, not returned"
    return max(top["diff"].items(), key=lambda kv: kv[1])[0]


def summary(path: Path) -> None:
    """Tables of measures 1-4."""
    rows = json.loads(path.read_text(encoding="utf-8"))
    for margin in sorted({r["margin"] for r in rows}):
        for name in ("labels", "P31"):
            print(f"\n## margin {margin}, {name}")
            for cond in CONDITIONS:
                part = [
                    r for r in rows if (r["margin"], r["set"], r["cond"]) == (margin, name, cond)
                ]
                if not part:
                    continue
                near = [r["near"] for r in part if r["near"]]
                exact = [r["exact"] for r in part if r["exact"]]
                tops = [r for r in part if "top" in r]
                found = [r for r in tops if r["near"]]
                print(
                    f"{cond}: n={len(part)} exact={len(exact)} near={len(near)} "
                    f"#1={near.count(1)} top5={sum(x <= 5 for x in near)} "
                    f"total={sum(r['total'] for r in part)} "
                    f"before={sum(r['before_merge'] for r in part)} "
                    f"distinct={sum(r['distinct'] for r in part)} "
                    f"none={sum(r['total'] == 0 for r in part)} "
                    f"sec={sum(r['seconds'] for r in part):.3f} "
                    f"max={max(r['seconds'] for r in part):.3f}"
                )
                print("   blocks", Counter(r["block"] for r in part if "block" in r).most_common())
                print("   #1 is", Counter(r["top"]["structure"] for r in tops).most_common())
                print("   source, count found", Counter(map(_source, found)).most_common())
                rest = [r for r in tops if not r["near"]]
                print("   source, count not found", Counter(map(_source, rest)).most_common())
    print("\n## per count")
    for r in rows:
        top = r.get("top")
        print(
            r["margin"], r["set"], r["file"][:24], r["id"], r["structure"], r["cond"],
            f"N={r['n']} candles={r['candles']} pad={r['margin_bars']}",
            f"rank={r['exact']}/{r['near']} of {r['total']} {r['seconds']:.3f}s",
            r.get("block", ""), r.get("block_all", ""), "prices:", r["prices"],
        )  # fmt: skip
        if top:
            diff = {k: round(v, 3) for k, v in top["diff"].items()}
            print(
                f"      #1 {top['structure']} {top['bars']} {_source(r)} cov{top['coverage']:+d} "
                f"{top['score']:.3f} vs {top['label_score']:.3f} {diff}"
            )


# --- fixtures ---------------------------------------------------------------------------------

#: tests/test_fractal_verification.py, wave 1 has three sub-legs.
WAVE_1_IS_THREE = (
    *(100.0, 112.0, 106.0, 120.0, 114.0, 117.0, 110.0, 122.0, 116.0, 142.0),
    *(132.0, 155.0, 142.0, 148.0, 135.0, 144.0, 139.0, 156.0, 149.0, 165.0),
)
#: tests/test_parser_recursive.py::test_parse_pivots_rejects_impulse_when_leg_1_is_internally_3_wave
LEG_1_IS_THREE = (100.0, 112.0, 106.0, 120.0, 110.0, 150.0, 130.0, 165.0)
#: tests/test_validator_triangle.py: boundary prices; every leg gets three sub-legs here.
TRIANGLES = {
    "triangle_expanding": (100.0, 80.0, 96.0, 76.0, 100.0, 72.0),
    "triangle_parallel": (100.0, 80.0, 96.0, 80.0, 96.0, 80.0),
    "triangle_e_beyond_c": (100.0, 80.0, 96.0, 84.0, 92.0, 83.0),
    "triangle_valid (control)": (100.0, 80.0, 96.0, 84.0, 92.0, 86.0),
}
CORRECTIVE_FRACTIONS = (0.65, 0.35, 1.0)
MOTIVE = {"impulse", "diagonal"}
STEP = 10  # candles between two fixture prices
PAD = 40  # candles before and after, moving away from the first and the last price


def _fixture_series(prices: Sequence[float]) -> OHLCVSeries:
    """Candles (high = low) on the straight lines between ``prices``, with ``PAD`` on each side."""
    away = 0.15 * (max(prices) - min(prices))
    path = [
        prices[0] + (away if prices[1] > prices[0] else -away),
        *prices,
        prices[-1] + (-away if prices[-1] > prices[-2] else away),
    ]
    mids = [path[0]]
    for (x, y), n in zip(pairwise(path), [PAD, *[STEP] * (len(prices) - 1), PAD], strict=True):
        mids += [x + (y - x) * i / n for i in range(1, n)] + [y]
    start = datetime(2026, 1, 1, tzinfo=UTC)
    return OHLCVSeries(
        candles=tuple(
            Candle(start + timedelta(hours=i), m, m, m, m, 1.0) for i, m in enumerate(mids)
        )
    )


def fixtures() -> None:
    """Measure 5: forbidden structures on the invalid-expected fixtures of ``tests/``."""
    # name, candles, boundary bars (None: any count is wrong), forbidden, required
    cases: list[tuple[str, OHLCVSeries, tuple[int, ...] | None, set[str], set[str]]] = []

    def add(
        name: str, prices: Sequence[float], ends: Sequence[int], wrong: set[str], need: set[str]
    ) -> None:
        bars = tuple(PAD + STEP * i for i in ends)
        cases.append((name, _fixture_series(prices), bars, wrong, need))

    doc = json.loads((ROOT / "tests/golden/verified_wave_counts.json").read_text(encoding="utf-8"))
    for case in doc["cases"]:
        wrong = {StructureKind(x).value for x in case["forbidden_structures"]}
        need = {StructureKind(x).value for x in case["required_structures"]}
        if "internal_structure" not in case:
            continue
        ends = [0]
        for legs in case["internal_structure"].split("-"):
            ends.append(ends[-1] + int(legs))
        add(case["id"], case["prices"], ends, wrong, need)
    add("wave_1_is_three", WAVE_1_IS_THREE, (0, 3, 6, 11, 14, 19), MOTIVE, set())
    add("leg_1_is_three", LEG_1_IS_THREE, (0, 3, 4, 5, 6, 7), {"impulse"}, set())
    for name, ends_prices in TRIANGLES.items():
        prices = [ends_prices[0]]
        for a, b in pairwise(ends_prices):
            prices += [a + f * (b - a) for f in CORRECTIVE_FRACTIONS]
        control = "control" in name
        add(
            name,
            prices,
            range(0, 16, 3),
            set() if control else {"triangle"},
            {"triangle"} if control else set(),
        )
    for name, short in (
        ("too_few_pivots", (100.0, 120.0, 90.0)),
        ("api_two_legs", (100.0, 120.0, 110.0)),
    ):
        series = _fixture_series(short)
        inner = OHLCVSeries(candles=series.candles[PAD : PAD + 2 * STEP + 1])
        cases.append((name, inner, None, MOTIVE | {"zigzag", "flat", "triangle"}, set()))
    nested = discover_label_set(ROOT / "tests/fixtures/labels/nested/tree").entries[0].label_file
    assert nested is not None
    d3 = next(c for c in nested.counts if c.id == "d3")
    bars = tuple(p.bar for p in d3.pivots)
    cut_series = OHLCVSeries(candles=nested.series.candles[: bars[-1] + PAD])
    cases.append(("nested_d3 (R-DIA-7)", cut_series, bars, {"diagonal"}, set()))

    for name, series, ends, wrong, need in cases:
        print(f"{name}: forbids {sorted(wrong)} needs {sorted(need)}")
        for cond in CONDITIONS:
            if CONDITIONS[cond][1] == "auto":  # the whole fixture with its PAD
                parts, found, _ = analyse(series, 0, len(series) - 1, cond, "0")
            else:  # the fixture's own range + N, as for a label
                first, last = (ends[0], ends[-1]) if ends else (0, len(series) - 1)
                parts, found, _ = analyse(series, first, last, cond)
            span, same = set(), set()
            for f in found:
                kind = f.item.count.structure.value
                if ends is None or (f.bars[0], f.bars[-1]) == (ends[0], ends[-1]):
                    span.add(kind)
                if f.bars == ends:
                    same.add(kind)
            print(
                f"   {cond} N={[p.n for p in parts]}: wrong span={sorted(span & wrong)} same pivots={sorted(same & wrong)} "
                f"need={sorted(span & need)} all={sorted(span)}"
            )


def main(argv: Sequence[str] | None = None) -> int:
    """Command line: ``run --out F``, ``summary --out F``, ``fixtures``."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fixtures")
    for name in ("run", "summary"):
        command = sub.add_parser(name)
        command.add_argument("--out", type=Path, required=True)
        if name == "run":
            command.add_argument("--margin", choices=MARGINS, default="N")
    args = parser.parse_args(argv)
    if args.command == "fixtures":
        fixtures()
    elif args.command == "run":
        run(args.out, args.margin)
    else:
        summary(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
