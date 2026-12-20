#!/usr/bin/env python3
"""Experiment: top-down pivot methods against the hand-made labels (no rule or src change).

    .venv312/Scripts/python.exe scripts/experiments/top_down_pivots.py coverage
    .venv312/Scripts/python.exe scripts/experiments/top_down_pivots.py run --out DIR

Methods: ``A`` the tool's scales at the automatic N; ``T1`` percentage ZigZag hierarchy;
``T2`` prominence levels. T thresholds are ``range * 25% / 2**k`` for both methods, so a level
of T1 and the same level of T2 answer the same size of swing.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator, Sequence
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from functools import partial
from itertools import groupby, pairwise
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from elliottlens.api import service
from elliottlens.api.service import AnalysisLevels, analysis_levels, rank_levels
from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.compare import BAR_TOLERANCE
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.types import label_structures
from elliottlens.parser.decision import analyze_pivots
from elliottlens.parser.lower_tf import LowerTimeframeInput
from elliottlens.parser.recursive import RecursiveParser, WaveNode, without_outside_bars
from elliottlens.pivots.alternation import enforce_alternation
from elliottlens.pivots.multiscale import PivotHierarchy
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.pivots.ties import mark_tie_groups
from elliottlens.pivots.types import Pivot, PivotKind
from elliottlens.validators.types import StructureKind, WavePosition

LEVEL_COUNT = 7
TOP_FRACTION = 0.25
METHODS = ("A", "T1", "T2")

Levels = dict[int, tuple[Pivot, ...]]  # scale id -> pivots; a larger id is a coarser level


def thresholds(series: OHLCVSeries) -> dict[int, float]:
    """Scale id -> swing size. Id ``2**(LEVEL_COUNT-1)`` is the coarsest level, 1 the finest."""
    span = max(c.high for c in series.candles) - min(c.low for c in series.candles)
    return {2 ** (LEVEL_COUNT - 1 - k): span * TOP_FRACTION / 2**k for k in range(LEVEL_COUNT)}


def _pivot(series: OHLCVSeries, bar: int, kind: PivotKind, scale: int) -> Pivot:
    candle = series.candles[bar]
    price = candle.high if kind == "H" else candle.low  # R-MEAS-1
    return Pivot(bar, candle.timestamp, price, kind, scale)


# --- T1 ---------------------------------------------------------------------------------------


def _split(
    highs: Sequence[float], lows: Sequence[float], a: int, b: int, up: bool, size: float
) -> list[tuple[int, PivotKind]]:
    """Pivots strictly inside the leg ``a -> b`` whose counter-swings are at least ``size``.

    The largest counter-swing (strictly later bar, so never inside one candle) is taken first,
    then its three parts are searched.
    """
    first, second = (highs, lows) if up else (lows, highs)
    sign = 1 if up else -1
    best, pair, ext, floor = 0.0, None, None, 0.0
    for j in range(a + 1, b):
        if ext is None or sign * (first[j] - first[ext]) > 0:
            ext, floor = j, second[j]  # a candle with a new extreme is no reversal
            continue
        if sign * (second[j] - floor) <= 0:  # the most extreme candle since ``ext``
            floor = second[j]
            swing = sign * (first[ext] - second[j])
            if swing > best:
                best, pair = swing, (ext, j)
    if pair is None or best < size:
        return []
    i, j = pair
    kinds: tuple[PivotKind, PivotKind] = ("H", "L") if up else ("L", "H")
    return [
        *_split(highs, lows, a, i, up, size),
        (i, kinds[0]),
        *_split(highs, lows, i, j, not up, size),
        (j, kinds[1]),
        *_split(highs, lows, j, b, up, size),
    ]


def _extend(
    highs: Sequence[float],
    lows: Sequence[float],
    edge: tuple[int, PivotKind],
    size: float,
    step: int,
) -> list[tuple[int, PivotKind]]:
    """Pivots from the outermost one to the data edge (the last swing may still be open)."""
    found: list[tuple[int, PivotKind]] = []
    bar, kind = edge
    while True:
        bars = range(bar + 1, len(highs)) if step > 0 else range(bar - 1, -1, -1)
        if not bars:
            return found
        if kind == "H":
            nxt = min(bars, key=lambda i: lows[i])
            swing = highs[bar] - lows[nxt]
        else:
            nxt = max(bars, key=lambda i: highs[i])
            swing = highs[nxt] - lows[bar]
        if swing < size:
            return found
        bar, kind = nxt, ("L" if kind == "H" else "H")
        found.append((bar, kind))


def _with_ties(
    series: OHLCVSeries,
    level: list[tuple[int, PivotKind]],
    scale: int,
    above: Sequence[Pivot],
) -> tuple[Pivot, ...]:
    """R-PIV-2: every candle of equal extreme between the neighbouring opposite pivots is kept.

    The pivots of the level ``above`` (its equal twins included) stay pivots.
    """
    out = {(p.index, p.kind): _pivot(series, p.index, p.kind, scale) for p in above}
    for pos, (bar, kind) in enumerate(level):
        mine = _pivot(series, bar, kind, scale)
        lo = level[pos - 1][0] + 1 if pos else 0
        hi = level[pos + 1][0] if pos + 1 < len(level) else len(series.candles)
        for i in range(min(lo, bar), max(hi, bar + 1)):
            twin = _pivot(series, i, kind, scale)
            if twin.price == mine.price:
                out[(i, kind)] = twin
    return mark_tie_groups(sorted(out.values(), key=lambda p: (p.index, p.kind)))


def zigzag_levels(series: OHLCVSeries) -> Levels:
    """T1: halve the swing size level by level, searching only inside the legs of the level above."""
    highs = [c.high for c in series.candles]
    lows = [c.low for c in series.candles]
    top = max(range(len(highs)), key=lambda i: highs[i])
    low = min(range(len(lows)), key=lambda i: lows[i])
    if top == low:
        raise ValueError("the highest high and the lowest low share one candle")
    level: list[tuple[int, PivotKind]] = sorted([(top, "H"), (low, "L")])
    result: Levels = {}
    above: tuple[Pivot, ...] = ()
    for scale, size in thresholds(series).items():
        level = [
            *reversed(_extend(highs, lows, level[0], size, -1)),
            *level,
            *_extend(highs, lows, level[-1], size, 1),
        ]
        finer = [level[0]]
        for (a, kind), (b, end_kind) in pairwise(level):
            finer += [*_split(highs, lows, a, b, kind == "L", size), (b, end_kind)]
        level = finer
        above = result[scale] = _with_ties(series, level, scale, above)
    return result


# --- T2 ---------------------------------------------------------------------------------------


def prominences(series: OHLCVSeries) -> list[tuple[int, PivotKind, float]]:
    """Prominence of every candle's high and low.

    Each side is walked to the first strictly more extreme candle; the side's drop is measured on
    the candles passed. A side that reaches the data edge does not limit the prominence (the
    swing may still be open), as T1 treats the edges.
    """
    candles = series.candles
    out: list[tuple[int, PivotKind, float]] = []
    for i in range(len(candles)):
        for kind in ("H", "L"):
            sign = 1 if kind == "H" else -1
            mine = sign * (candles[i].high if kind == "H" else candles[i].low)
            sides: list[float] = []
            reached: list[float] = []
            for bars in (range(i - 1, -1, -1), range(i + 1, len(candles))):
                drop, stopped = 0.0, False
                for j in bars:
                    if sign * (candles[j].high if kind == "H" else candles[j].low) > mine:
                        stopped = True
                        break
                    opposite = sign * (candles[j].low if kind == "H" else candles[j].high)
                    drop = max(drop, mine - opposite)
                reached.append(drop)
                if stopped:
                    sides.append(drop)
            out.append((i, kind, min(sides) if sides else max(reached)))
    return out


def prominence_levels(series: OHLCVSeries) -> Levels:
    """T2: the extremes of prominence >= each threshold, High/Low alternation kept (R-PIV-3)."""
    ranked = prominences(series)
    return {
        scale: mark_tie_groups(
            enforce_alternation(
                [_pivot(series, i, k, scale) for i, k, size in ranked if size >= limit],
                preserve_ties=True,
            )
        )
        for scale, limit in thresholds(series).items()
    }


def method_levels(method: str, series: OHLCVSeries) -> Levels:
    """Scale id -> pivots of ``method`` (``A``: 4N, 2N, N, N/2, N/4 at the automatic N)."""
    if method == "T1":
        return zigzag_levels(series)
    if method == "T2":
        return prominence_levels(series)
    return analysis_levels(series, select_pivot_scale(series)).pivots_by_scale


def engine_levels(
    method: str, series: OHLCVSeries, lower: LowerTimeframeInput | None, max_pivots: int
) -> AnalysisLevels:
    """The levels the engine parses.

    T: a level of at most ``max_pivots`` pivots is a count scale; a denser one only verifies
    legs, like N/2 and N/4 in A. The lower timeframe is A's (same scales), so only the pivots of
    the analyzed timeframe differ between the methods.
    """
    base = analysis_levels(series, select_pivot_scale(series), lower=lower)
    if method == "A":
        return base
    levels = method_levels(method, series)
    count = tuple(sorted(s for s, p in levels.items() if len(p) <= max_pivots))
    fine = tuple(sorted(s for s in levels if s not in count))
    return AnalysisLevels(
        count[0],
        count,
        PivotHierarchy(count, {s: levels[s] for s in count}),
        fine,
        {s: levels[s] for s in fine},
        base.lower,
    )


# --- engine -----------------------------------------------------------------------------------

_FIVE = {WavePosition(p) for p in ("1", "3", "5", "A", "C")}
_NO_CAP = 10**9


def _assumed_leg(
    self: RecursiveParser,
    pivots: tuple[Pivot, ...],
    *,
    start_pos: int,
    end_pos: int,
    remaining_depth: int,
    position: WavePosition | None,
) -> tuple[WaveNode, ...]:
    """Condition b: every leg is taken as verified; only price rules are left to fail.

    1/3/5/A/C may be an impulse or a zigzag, W/Y/Z a zigzag or a flat, the rest a zigzag.
    """
    if position in _FIVE:
        kinds = (StructureKind.IMPULSE, StructureKind.ZIGZAG)
    elif position in (WavePosition.WAVE_W, WavePosition.WAVE_Y, WavePosition.WAVE_Z):
        kinds = (StructureKind.ZIGZAG, StructureKind.FLAT)
    else:
        kinds = (StructureKind.ZIGZAG,)
    start, end = pivots[start_pos], pivots[end_pos]
    return tuple(
        WaveNode(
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
        for kind in kinds
    )


@contextmanager
def condition(name: str) -> Iterator[None]:
    """``a``: the engine as it is. ``b``: no inner structure check and no 32-per-span cap."""
    if name == "a":
        yield
        return
    saved = (RecursiveParser._leg_span, service.analyze_pivots)
    RecursiveParser._leg_span = _assumed_leg  # type: ignore[method-assign]
    service.analyze_pivots = partial(analyze_pivots, max_counts_per_span=_NO_CAP)  # type: ignore[assignment]
    try:
        yield
    finally:
        RecursiveParser._leg_span, service.analyze_pivots = saved  # type: ignore[method-assign]


# --- labels -----------------------------------------------------------------------------------

LABEL_DIRS = ("data/labels", "data/labels_snapshots/P31")
#: A denser T level only verifies legs (cost): first the first limit, after a timeout the next.
PIVOT_LIMITS = (45, 25, 16)
TIMEOUT_S = 60
WORKERS = 6


def label_files() -> list[tuple[str, Any]]:
    """``(set name, label file)`` of every label file, the current set first."""
    return [
        (Path(d).name, entry.label_file)
        for d in LABEL_DIRS
        for entry in discover_label_set(ROOT / d).entries
        if entry.label_file is not None
    ]


def _reachable(levels: AnalysisLevels, gold: set[tuple[int, str]], end: int) -> bool:
    """Whether recent mode can form the count at all: one count scale holds all its pivots and
    its end is that scale's last or previous pivot (R-DEC-5)."""
    for scale in levels.count_scales:
        pivots = without_outside_bars(levels.hierarchy.at_scale(scale))  # R-PIV-6
        runs = [[p.index for p in run] for _, run in groupby(pivots, key=lambda p: p.kind)]
        last_bars = {bar for run in runs[-2:] for bar in run}  # equal wicks are one pivot
        if gold <= {(p.index, p.kind) for p in pivots} and end in last_bars:
            return True
    return False


def run_label(index: int, method: str, cond: str, mode: str, limit: int) -> list[dict[str, Any]]:
    """One analysis; a result for every label file drawn on the same candles."""
    files = label_files()
    series, lower = files[index][1].analysis_series(), files[index][1].lower
    started = time.process_time()
    with condition(cond):
        levels = engine_levels(method, series, lower, limit)
        _, ranking = rank_levels(series, levels, mode=mode, max_depth=2, top_k=None)  # type: ignore[arg-type]
    seconds = time.process_time() - started
    results = []
    for name, file in files:
        if (file.analysis_series(), file.lower) != (series, lower):
            continue
        rows = []
        for count in file.counts:
            kinds = label_structures(count.root_structure)
            gold = tuple(p.bar for p in count.pivots)
            exact = near = None
            for item in ranking.ranked_counts:
                bars = item.count.pivot_indices
                if item.count.structure not in kinds or len(bars) != len(gold):
                    continue
                off = max(abs(a - b) for a, b in zip(bars, gold, strict=True))
                if off == 0 and exact is None:
                    exact = item.rank
                if off <= BAR_TOLERANCE and near is None:
                    near = item.rank
            reachable = _reachable(levels, {(p.bar, p.kind) for p in count.pivots}, gold[-1])
            rows.append({"id": count.id, "exact": exact, "near": near, "reachable": reachable})
        results.append(
            {
                "set": name,
                "file": file.path.stem,
                "method": method,
                "cond": cond,
                "mode": mode,
                "limit": limit,
                "seconds": seconds,
                "total": ranking.total_valid_counts,
                "structures": Counter(r.count.structure.value for r in ranking.ranked_counts),
                "count_levels": {s: len(levels.hierarchy.at_scale(s)) for s in levels.count_scales},
                "counts": rows,
            }
        )
    return results


def run_all(out: Path) -> None:
    """Every file x method x condition x mode, each in its own process with a timeout."""
    files = label_files()
    seen: dict[Any, int] = {}
    for i, (_, file) in enumerate(files):  # the same candles in both sets: one analysis
        seen.setdefault((file.analysis_series(), file.lower), i)
    jobs = [
        (i, m, c, mode)
        for i in seen.values()
        for m in METHODS
        for c in ("a", "b")
        for mode in ("full", "recent")
    ]

    def one(job: tuple[int, str, str, str]) -> list[dict[str, Any]]:
        for limit in PIVOT_LIMITS:
            args = [sys.executable, __file__, "one", *map(str, job), str(limit)]
            try:
                done = subprocess.run(
                    args, check=False, capture_output=True, text=True, timeout=TIMEOUT_S
                )
            except subprocess.TimeoutExpired:
                print("timeout", *job, limit, flush=True)
                continue
            if done.returncode == 0:
                return json.loads(done.stdout)
            return [{"job": job, "error": done.stderr[-500:]}]
        return [{"job": job, "error": "timeout"}]

    with ThreadPoolExecutor(WORKERS) as pool:
        results = [row for rows in pool.map(one, jobs) for row in rows]
    out.write_text(json.dumps(results, indent=1), encoding="utf-8")
    print("analyses:", len(jobs), "errors:", [r for r in results if "error" in r])


# --- coverage ---------------------------------------------------------------------------------


def coverage() -> None:
    """Measure 1: label pivots on the levels of each method (same candle and kind; +-1 candle)."""
    from elliottlens.labels.check import LBL_PIVOT_SCALE, check_label_file

    for wanted in ("labels", "P31"):
        total = warned = counts = 0
        hit: Counter[tuple[str, str]] = Counter()
        level_hit: Counter[tuple[str, int]] = Counter()
        level_bars: Counter[tuple[str, int]] = Counter()
        level_counts: Counter[tuple[str, int]] = Counter()
        bars = 0
        per_count = []
        for name, file in label_files():
            if name != wanted:
                continue
            items = check_label_file(file.path).items
            flagged = {(i.count_id, i.label) for i in items if i.code == LBL_PIVOT_SCALE}
            series = file.analysis_series()
            bars += len(series)
            pivots = [(c.id, p) for c in file.counts for p in c.pivots]
            total += len(pivots)
            warned += len(flagged)
            counts += len(file.counts)
            cells: dict[str, list[str]] = {c.id: [] for c in file.counts}
            for method in METHODS:
                levels = method_levels(method, series)
                # A's scales are compared by their place: 4N, 2N, N, N/2, N/4.
                ordered = sorted(levels, reverse=True)
                sets = [{(p.index, p.kind) for p in levels[s]} for s in ordered]
                for place, keys in enumerate(sets):
                    level_bars[method, place] += len({b for b, _ in keys})
                    level_hit[method, place] += sum((p.bar, p.kind) in keys for _, p in pivots)
                union = set().union(*sets)
                for cid, p in pivots:
                    same = (p.bar, p.kind) in union
                    near = any((p.bar + d, p.kind) in union for d in (-1, 0, 1))
                    hit[method, "same"] += same
                    hit[method, "near"] += near
                    if (cid, p.label) in flagged:
                        hit[method, "flag same"] += same
                        hit[method, "flag near"] += near
                for count in file.counts:
                    keys = {(p.bar, p.kind) for p in count.pivots}
                    places = [i for i, s in enumerate(sets) if keys <= s]
                    hit[method, "single"] += bool(places)
                    for place in places:
                        level_counts[method, place] += 1
                    cells[count.id].append(
                        f"{sum(k in union for k in keys)}/{len(keys)}"
                        + (f" @{places[0] + 1}" if places else " -")
                    )
            per_count += [(f"{file.path.stem}#{cid}", *c) for cid, c in cells.items()]
        print(f"\n## {wanted}: {counts} counts, {total} pivots, {warned} LBL-PIVOT-SCALE")
        for method in METHODS:
            print(method, {k: v for (m, k), v in sorted(hit.items()) if m == method})
            places = sorted(p for m, p in level_bars if m == method)
            print(
                "   level: pivot candles % / label pivots % / whole counts",
                [
                    f"{100 * level_bars[method, p] / bars:.0f}/"
                    f"{100 * level_hit[method, p] / total:.0f}/{level_counts[method, p]}"
                    for p in places
                ],
            )
        for row in per_count:
            print("  ", " | ".join(row))


# --- fixtures ---------------------------------------------------------------------------------

#: tests/test_fractal_verification.py, wave 1 has three sub-legs; majors by position.
WAVE_1_IS_THREE = (
    *(100.0, 112.0, 106.0, 120.0, 114.0, 117.0, 110.0, 122.0, 116.0, 142.0),
    *(132.0, 155.0, 142.0, 148.0, 135.0, 144.0, 139.0, 156.0, 149.0, 165.0),
)
#: tests/test_parser_recursive.py::test_parse_pivots_rejects_impulse_when_leg_1_is_internally_3_wave
LEG_1_IS_THREE = (100.0, 112.0, 106.0, 120.0, 110.0, 150.0, 130.0, 165.0)
MOTIVE = ("impulse", "diagonal")
STEP = 10  # candles between two fixture prices
PAD = 40  # candles before and after, moving away from the first/last price


def _series(prices: Sequence[float], pad: bool) -> tuple[OHLCVSeries, int]:
    """Candles on the straight lines between ``prices`` (high = low = path) and the first bar."""
    from datetime import UTC, datetime, timedelta

    from elliottlens.data.schema import Candle

    path = list(prices)
    steps = [STEP] * (len(path) - 1)
    if pad:
        away = 0.15 * (max(path) - min(path))
        path = [
            path[0] + (away if path[1] > path[0] else -away),
            *path,
            path[-1] + (-away if path[-1] > path[-2] else away),
        ]
        steps = [PAD, *steps, PAD]
    mids = [path[0]]
    for (x, y), n in zip(pairwise(path), steps, strict=True):
        mids += [x + (y - x) * i / n for i in range(1, n)] + [y]
    start = datetime(2026, 1, 1, tzinfo=UTC)
    candles = tuple(
        Candle(start + timedelta(hours=i), m, m, m, m, 1.0) for i, m in enumerate(mids)
    )
    return OHLCVSeries(candles=candles), PAD if pad else 0


def fixtures() -> None:
    """Measure 5: forbidden structures found on the invalid-expected fixtures of ``tests/``."""
    doc = json.loads((ROOT / "tests/golden/verified_wave_counts.json").read_text(encoding="utf-8"))
    cases: list[tuple[str, OHLCVSeries, tuple[int, int] | None, set[str], set[str], Any]] = []
    for case in doc["cases"]:
        prices = case["prices"]
        long = len(prices) > 3
        series, first = _series(prices, long)
        span = (first, first + STEP * (len(prices) - 1)) if long else None
        wrong = {StructureKind(s).value for s in case["forbidden_structures"]}
        need = {StructureKind(s).value for s in case["required_structures"]}
        cases.append((case["id"], series, span, wrong, need, None))
    series, first = _series(WAVE_1_IS_THREE, True)
    bars = tuple(first + STEP * i for i in (0, 3, 6, 11, 14, 19))
    cases.append(("wave_1_is_three", series, (bars[0], bars[-1]), set(MOTIVE), set(), bars))
    series, first = _series(LEG_1_IS_THREE, True)
    bars = tuple(first + STEP * i for i in (0, 3, 4, 5, 6, 7))
    cases.append(("leg_1_is_three", series, (bars[0], bars[-1]), {"impulse"}, set(), bars))
    series, _ = _series((100.0, 120.0, 110.0), False)
    cases.append(("api_two_legs", series, None, set(MOTIVE), set(), None))
    nested = discover_label_set(ROOT / "tests/fixtures/labels/nested/tree").entries[0].label_file
    assert nested is not None
    d3 = next(c for c in nested.counts if c.id == "d3")
    bars = tuple(p.bar for p in d3.pivots)
    cut = OHLCVSeries(candles=nested.series.candles[: bars[-1] + PAD])
    cases.append(("nested_d3 (R-DIA-7)", cut, (bars[0], bars[-1]), {"diagonal"}, set(), bars))

    for name, series, span, wrong, need, exact in cases:
        cells = []
        for cond in ("a", "b"):
            for method in METHODS:
                found: set[str] = set()
                with condition(cond):
                    levels = engine_levels(method, series, None, PIVOT_LIMITS[0])
                    for mode in ("full", "recent"):
                        _, r = rank_levels(series, levels, mode=mode, max_depth=2, top_k=None)  # type: ignore[arg-type]
                        for item in r.ranked_counts:
                            b = item.count.pivot_indices
                            if span is not None and (b[0], b[-1]) != span:
                                continue
                            if exact is None or b == exact:
                                found.add(item.count.structure.value)
                bad = found if span is None else found & wrong
                cells.append(
                    f"{method}{cond}: wrong={sorted(bad)} "
                    f"need={len(found & need)}/{len(need)} any={len(found)}"
                )
        print(f"{name} forbids {sorted(wrong)}\n   " + "\n   ".join(cells), flush=True)


# --- summary ----------------------------------------------------------------------------------


def summary(path: Path) -> None:
    """Measures 2-4 from the results of ``run``."""
    rows = [r for r in json.loads(path.read_text(encoding="utf-8")) if "error" not in r]
    for name in ("labels", "P31"):
        print(f"\n## {name}")
        for cond in ("a", "b"):
            for method in METHODS:
                for mode in ("full", "recent"):
                    part = [
                        r
                        for r in rows
                        if (r["set"], r["cond"], r["method"], r["mode"])
                        == (name, cond, method, mode)
                    ]
                    counts = [c for r in part for c in r["counts"]]
                    ranks = {k: [c[k] for c in counts if c[k]] for k in ("exact", "near")}
                    kinds: Counter[str] = Counter()
                    for r in part:
                        kinds.update(r["structures"])
                    print(
                        cond,
                        method,
                        mode,
                        f"n={len(counts)} reachable={sum(c['reachable'] for c in counts)}",
                        *(
                            f"{k}: found={len(v)} #1={v.count(1)} top5={sum(x <= 5 for x in v)} {v}"
                            for k, v in ranks.items()
                        ),
                        f"candidates={sum(r['total'] for r in part)} {dict(kinds.most_common())}",
                        f"cpu={sum(r['seconds'] for r in part):.1f}s",
                    )
    print("\n## per file (current + P31): candidates full+recent, cpu s, count levels, limit")
    for r in rows:
        ranks = {c["id"]: (c["exact"], c["near"]) for c in r["counts"] if c["near"]}
        print(
            r["set"],
            r["file"][:34],
            r["method"],
            r["cond"],
            r["mode"],
            r["total"],
            f"{r['seconds']:.1f}",
            list(r["count_levels"].values()),
            r["limit"],
            ranks or "",
        )


def main(argv: Sequence[str] | None = None) -> int:
    """Command line: ``coverage``, ``fixtures``, ``run --out F``, ``summary --out F``."""
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("coverage")
    sub.add_parser("fixtures")
    for name in ("run", "summary"):
        sub.add_parser(name).add_argument("--out", type=Path, required=True)
    one = sub.add_parser("one")
    one.add_argument("index", type=int)
    for name in ("method", "cond", "mode"):
        one.add_argument(name)
    one.add_argument("limit", type=int)
    args = parser.parse_args(argv)
    if args.command == "coverage":
        coverage()
    elif args.command == "fixtures":
        fixtures()
    elif args.command == "run":
        run_all(args.out)
    elif args.command == "summary":
        summary(args.out)
    else:
        print(json.dumps(run_label(args.index, args.method, args.cond, args.mode, args.limit)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
