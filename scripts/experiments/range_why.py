"""P36 experiment (never merged to main): why range analysis does not find the drawn counts.

Every drawn count is sent through the real range path (``run_analysis`` with ``selection`` and
20 margin candles). For a count that is not found, the script explains each leg blocked by
R-FRC-3 (scales tried, pivots there, nearest inner count and the rule that rejects it, the
user's own inner count) and each drawn pivot that is on no scale. The engine is not changed:
the "what if" sweep only calls the engine's verifier with other lower scales.

Usage: .venv312/Scripts/python.exe scripts/experiments/range_why.py OUT.json
"""

from __future__ import annotations

import json
import sys
from collections.abc import Mapping, Sequence
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "src"))

from elliottlens.api import service
from elliottlens.api.models import AnalyzeRequest
from elliottlens.api.selection import MIN_SELECTION_CANDLES
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.labels.compare import BAR_TOLERANCE
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.types import label_structures
from elliottlens.parser.lower_tf import LowerTimeframeVerifier, _extreme
from elliottlens.parser.near_miss import (
    LegDiagnosis,
    NearMiss,
    _label_families,
    diagnose_leg,
    evaluate_pattern,
    evaluate_trusted,
)
from elliottlens.parser.recursive import (
    same_bar_high_low_bars,
    without_outside_bars,
)
from elliottlens.pivots.alternation import enforce_alternation
from elliottlens.pivots.multiscale import PivotMargin, extract_multiscale_pivots
from elliottlens.pivots.types import Pivot
from elliottlens.rules import Violation
from elliottlens.validators.types import MOTIVE_STRUCTURES, WavePosition

SETS = ("data/labels", "data/labels_snapshots/P31")
MARGIN = 20
MAX_DEPTH = 2  # the API default; a leg of the root has MAX_DEPTH - 1 left
SWEEP = (1, 2, 3, 4, 5, 6, 8, 10, 15, 20, 30, 40)
DEEP_PIVOTS = 40  # the deeper-search trial is run only up to this many pivots

_captured: dict[str, Any] = {}
_assemble = service.assemble_analysis


def _capture(request: Any, series: Any, levels: Any, structure: Any) -> Any:
    _captured.update(series=series, levels=levels, structure=structure)
    return _assemble(request, series, levels, structure)


service.assemble_analysis = _capture


def _rows(candles: Sequence[Candle]) -> list[dict[str, Any]]:
    return [
        {
            "timestamp": c.timestamp.isoformat(),
            "open": c.open,
            "high": c.high,
            "low": c.low,
            "close": c.close,
            "volume": c.volume,
        }
        for c in candles
    ]


def _request(file: Any, count: Any, with_lower: bool) -> AnalyzeRequest | None:
    series = file.candles_of(count)
    lower = file.lower_of(count)
    if with_lower and lower is None:
        return None
    candles = series.candles
    first, last = count.pivots[0].bar, count.pivots[-1].bar
    body: dict[str, Any] = {
        "symbol": file.symbol,
        "timeframe": series.timeframe or count.interval or file.interval,
        "candles": _rows(candles[max(0, first - MARGIN) : last + MARGIN + 1]),
        "top_k": 10,
        "selection": {
            "start": candles[first].timestamp.isoformat(),
            "end": candles[last].timestamp.isoformat(),
        },
    }
    if with_lower:
        begin, stop = candles[first].timestamp, candles[min(last + 1, len(candles) - 1)].timestamp
        part = [
            c
            for c in lower.series.candles
            if begin <= c.timestamp and (c.timestamp < stop or last == len(candles) - 1)
        ]
        if not part:
            return None
        body |= {"lower_interval": lower.interval, "lower_candles": _rows(part)}
    return AnalyzeRequest.model_validate(body)


def _rule(violation: Any) -> str:
    leg = getattr(violation, "leg", None)
    return violation.rule_id.value + (f" ({leg})" if leg else "")


def _candidate(item: NearMiss | None) -> dict[str, Any] | None:
    if item is None:
        return None
    return {
        "structure": item.structure.value,
        "bars": list(item.pivot_indices),
        "rules": [_rule(v) for v in item.violations],
        "messages": [v.message for v in item.violations],
    }


def _levels(diagnosis: LegDiagnosis | None, motive: bool) -> list[dict[str, Any]]:
    """Each scale of a diagnosis, with the nearest candidate of the wanted kind."""
    out = []
    for level in () if diagnosis is None else diagnosis.levels:
        fitting = [c for c in level.candidates if (c.structure in MOTIVE_STRUCTURES) == motive]
        out.append(
            {
                "scale": level.scale,
                "status": level.status.value,
                "used": level.used_by_parser,
                "verified": level.verified,
                "sub_legs": level.sub_leg_count,
                "wanted": _candidate(next(iter(fitting), None)),
                "best": _candidate(next(iter(level.candidates), None)),
            }
        )
    return out


def _with_scale(verifier: LowerTimeframeVerifier, n: int) -> LowerTimeframeVerifier:
    """The same verifier on the single lower scale ``n`` (what-if, not an engine path)."""
    lower = verifier.lower
    series = OHLCVSeries(candles=lower.candles, symbol="X", timeframe=lower.interval)
    level = extract_multiscale_pivots(series, (n,)).at_scale(n)
    return replace(
        verifier, lower=replace(lower, scales=(n,), levels=(level,)), _memo={}
    )


def _kinds(nodes: Sequence[Any]) -> list[str]:
    """``5``/``3`` for the kinds of the verified parses."""
    return sorted({"5" if n.structure in MOTIVE_STRUCTURES else "3" for n in nodes})


def _sweep(
    verifier: LowerTimeframeVerifier, a: Pivot, b: Pivot, position: WavePosition
) -> list[dict[str, Any]]:
    found = []
    for n in SWEEP:
        trial = _with_scale(verifier, n)
        prepared = trial._prepare(a, b)
        if isinstance(prepared, Violation):
            found.append({"n": n, "blocked": prepared.rule_id.value})
            continue
        level = prepared[2][n]
        assert level is not None
        nodes, _ = trial.verify(a, b, MAX_DEPTH - 1, position)
        row = {
            "n": n,
            "pivots": len(level),
            "outside": len(same_bar_high_low_bars(level)),
            "kinds": _kinds(nodes),
        }
        if not nodes and len(level) <= DEEP_PIVOTS:
            row["deeper"] = _kinds(trial.verify(a, b, MAX_DEPTH, position)[0])
        found.append(row)
    return found


def _without_outside(verifier: LowerTimeframeVerifier) -> LowerTimeframeVerifier:
    """The same verifier with the lower bars that are both H and L left out (what-if R-PIV-6)."""
    lower = verifier.lower
    levels = tuple(
        enforce_alternation(without_outside_bars(level), preserve_ties=True)
        for level in lower.levels
    )
    return replace(verifier, lower=replace(lower, levels=levels), _memo={})


def _with_chain(verifier: LowerTimeframeVerifier) -> LowerTimeframeVerifier:
    """The same verifier on every lower scale >= 2 of the sweep (what-if)."""
    lower = verifier.lower
    series = OHLCVSeries(candles=lower.candles, symbol="X", timeframe=lower.interval)
    scales = tuple(sorted((n for n in SWEEP if n > 1), reverse=True))
    hierarchy = extract_multiscale_pivots(series, tuple(sorted(scales)))
    levels = tuple(hierarchy.at_scale(n) for n in scales)
    return replace(verifier, lower=replace(lower, scales=scales, levels=levels), _memo={})


def _what_if(
    levels: Any, verifier: LowerTimeframeVerifier, scale: int, kind: Any, gold: Sequence[int]
) -> dict[str, list[str]]:
    """Violations left on the whole drawn count with other lower scales (not engine paths)."""
    trials = {f"N={n}": _with_scale(verifier, n) for n in SWEEP}
    trials |= {"chain": _with_chain(verifier), "no_outside": _without_outside(verifier)}
    return {
        name: [
            _rule(v)
            for v in evaluate_pattern(
                levels.pivots_by_scale,
                scale=scale,
                structure=kind,
                bars=gold,
                max_depth=MAX_DEPTH,
                lower_verifier=trial,
            ).violations
        ]
        for name, trial in trials.items()
    }


def _drawn_inner(
    folder: str, count: Any, a: Pivot, b: Pivot, series: OHLCVSeries, levels: Any, scale: int
) -> list[dict[str, Any]]:
    """The user's counts (any file of the set) that span the leg ``a -> b``.

    The ends match when they lie inside the leg's end candles, so a count drawn on a lower
    timeframe chart of the same symbol is found too.
    """
    step = series.candles[1].timestamp - series.candles[0].timestamp
    lower = levels.lower
    out: list[dict[str, Any]] = []
    for entry in discover_label_set(ROOT / folder).entries:
        file = entry.label_file
        if file is None or file.symbol != series.symbol:
            continue
        for other in file.counts:
            drawn = file.candles_of(other)
            times = [drawn.candles[p.bar].timestamp for p in other.pivots]
            if not (
                a.timestamp <= times[0] < a.timestamp + step
                and b.timestamp <= times[-1] < b.timestamp + step
                and len(other.pivots) > 2
            ):
                continue
            structures = label_structures(other.root_structure)
            pivots = [
                Pivot(
                    p.bar,
                    drawn.candles[p.bar].timestamp,
                    drawn.candles[p.bar].high if p.kind == "H" else drawn.candles[p.bar].low,
                    p.kind,
                    scale,
                )
                for p in other.pivots
            ]
            interval = drawn.timeframe or other.interval or file.interval
            row: dict[str, Any] = {
                "file": file.path.name,
                "id": other.id,
                "interval": interval,
                "structure": other.root_structure,
                "linked": other.parent_id == count.id,
                "price_rules": min(
                    ([_rule(v) for v in evaluate_trusted(s, pivots, {})] for s in structures),
                    key=len,
                ),
                "scales": [],
            }
            if any(
                (r["interval"], r["structure"], r["id"]) == (interval, row["structure"], other.id)
                for r in out
            ):
                continue  # the same count in an older copy of the file
            at = {c.timestamp: i for i, c in enumerate(series.candles)}
            if interval == series.timeframe:
                bars = [at[t] for t in times]
                for s in sorted((s for s in levels.pivots_by_scale if s <= scale), reverse=True):
                    row["scales"].append(
                        _drawn_on(levels.pivots_by_scale, s, bars, other, structures, "same")
                    )
            if lower is not None:
                low_at = {c.timestamp: i for i, c in enumerate(lower.candles)}
                if interval == lower.interval and all(t in low_at for t in times):
                    indices = [low_at[t] for t in times]
                elif interval == series.timeframe and all(
                    lower.bar_ranges[at[t]][0] < lower.bar_ranges[at[t]][1] for t in times
                ):
                    indices = [
                        _extreme(lower.candles, *lower.bar_ranges[at[t]], p.kind)
                        for t, p in zip(times, other.pivots, strict=True)
                    ]
                else:
                    out.append(row)
                    continue
                verifier = levels.lower_verifier(MAX_DEPTH)
                for n in SWEEP:
                    prepared = _with_scale(verifier, n)._prepare(a, b)
                    if not isinstance(prepared, Violation) and prepared[2][n] is not None:
                        row["scales"].append(
                            _drawn_on({n: prepared[2][n]}, n, indices, other, structures, "lower")
                        )
            out.append(row)
    return out


def _drawn_on(
    by_scale: Mapping[int, Sequence[Pivot]],
    n: int,
    bars: Sequence[int],
    other: Any,
    structures: Sequence[Any],
    where: str,
) -> dict[str, Any]:
    have = {(p.index, p.kind) for p in without_outside_bars(by_scale[n])}
    missing = [
        p.label
        for bar, p in zip(bars, other.pivots, strict=True)
        if (bar, p.kind) not in have
    ]
    row: dict[str, Any] = {"where": where, "n": n, "missing": missing}
    if not missing:
        row["rules"] = min(
            (
                [
                    _rule(v)
                    for v in evaluate_pattern(
                        by_scale, scale=n, structure=s, bars=bars, max_depth=MAX_DEPTH - 1
                    ).violations
                ]
                for s in structures
            ),
            key=len,
        )
    return row


def _legs(folder: str, count: Any, levels: Any, series: Any, scale: int, kind: Any) -> Any:
    first = count.pivots[0].bar
    gold = [p.bar - first for p in count.pivots]
    verifier = levels.lower_verifier(MAX_DEPTH)
    pattern = evaluate_pattern(
        levels.pivots_by_scale,
        scale=scale,
        structure=kind,
        bars=gold,
        max_depth=MAX_DEPTH,
        lower_verifier=verifier,
    )
    by_bar = {p.index: p for p in without_outside_bars(levels.pivots_by_scale[scale])}
    out = []
    positions = _label_families(kind, len(gold) - 1)[0].positions
    finest = min(levels.pivots_by_scale)
    read = []
    for index, leg in enumerate(pattern.legs):
        a, b = by_bar[leg.start_bar], by_bar[leg.end_bar]
        if leg.verified:
            inner = _drawn_inner(folder, count, a, b, series, levels, scale)
            read.append({"leg": leg.label, "read_as": leg.structure.value, "drawn": inner})
            continue
        motive = leg.structure in MOTIVE_STRUCTURES
        same = diagnose_leg(
            levels.pivots_by_scale,
            start_bar=a.index,
            end_bar=b.index,
            scale=scale,
            remaining_depth=MAX_DEPTH - 1,
            wave_position=positions[index],
        )
        row: dict[str, Any] = {
            "leg": leg.label,
            "start": series.candles[a.index].timestamp.isoformat(),
            "end": series.candles[b.index].timestamp.isoformat(),
            "candles": b.index - a.index + 1,
            "wanted": "5" if motive else "3",
            "same": _levels(same, motive),
            "pivots_same": sum(
                a.index <= p.index <= b.index for p in levels.pivots_by_scale[finest]
            ),
            "drawn": _drawn_inner(folder, count, a, b, series, levels, scale),
        }
        if verifier is not None:
            lower = levels.lower
            covered = [
                lower.bar_ranges[i][0] < lower.bar_ranges[i][1]
                for i in range(a.index, b.index + 1)
            ]
            diagnosis = verifier.diagnose(a, b, MAX_DEPTH - 1, positions[index])
            prepared = verifier._prepare(a, b)
            row["lower"] = {
                "interval": lower.interval,
                "scales": list(lower.scales),
                "covered": sum(covered),
                "reason": None if diagnosis.reason is None else diagnosis.reason.message,
                "rule": None if diagnosis.reason is None else diagnosis.reason.rule_id.value,
                "levels": _levels(diagnosis.diagnosis, motive),
            }
            if not isinstance(prepared, Violation):
                low, high, anchored = prepared
                row["lower"] |= {
                    "lower_candles": high - low + 1,
                    "pivots": {n: None if v is None else len(v) for n, v in anchored.items()},
                }
            if all(covered):
                row["sweep"] = _sweep(verifier, a, b, positions[index])
        out.append(row)
    trials = {} if verifier is None else _what_if(levels, verifier, scale, kind, gold)
    return {"blocked": out, "read": read, "what_if": trials}, [
        _rule(v) for v in pattern.violations
    ]


def _missing_pivots(
    file: Any, count: Any, request: AnalyzeRequest, levels: Any
) -> list[dict[str, Any]]:
    candles = file.candles_of(count).candles
    first, last = count.pivots[0].bar, count.pivots[-1].bar
    n = levels.base_scale
    selected = replace(file.candles_of(count), candles=candles[first : last + 1])

    def keys(scale: int, margin: int) -> set[tuple[int, str]]:
        around = PivotMargin(
            before=tuple(candles[max(0, first - margin) : first]),
            after=tuple(candles[last + 1 : last + 1 + margin]),
        )
        level = extract_multiscale_pivots(selected, (scale,), margin=around).at_scale(scale)
        return {(p.index, p.kind) for p in without_outside_bars(level)}

    have = {
        s: {(p.index, p.kind) for p in without_outside_bars(levels.hierarchy.at_scale(s))}
        for s in levels.count_scales
    }
    out = []
    for p in count.pivots:
        key = (p.bar - first, p.kind)
        if key in have[n]:
            continue
        sign = 1 if p.kind == "H" else -1

        def wick(bar: int, kind: str = p.kind, sign: int = sign) -> float:
            return sign * (candles[bar].high if kind == "H" else candles[bar].low)

        window = [b for b in range(max(0, p.bar - n), p.bar + n + 1) if b < len(candles)]
        out.append(
            {
                "label": p.label,
                "time": candles[p.bar].timestamp.isoformat(),
                "kind": p.kind,
                "from_start": p.bar - first,
                "from_end": last - p.bar,
                "margin_before": min(MARGIN, first),
                "margin_after": min(MARGIN, len(candles) - 1 - last),
                "n": n,
                "beyond": [b - p.bar for b in window if wick(b) > wick(p.bar)],
                "window_full": p.bar - n >= 0 and p.bar + n < len(candles),
                "with_margin": {m: key in keys(n, m) for m in (0, MARGIN, 10**6)},
                "scales_with_it": [s for s in range(1, n) if key in keys(s, MARGIN)],
            }
        )
    return out


def explain(task: tuple[str, str, str, bool]) -> dict[str, Any] | None:
    """One drawn count with or without lower candles."""
    folder, file_name, count_id, with_lower = task
    file = next(
        e.label_file
        for e in discover_label_set(ROOT / folder).entries
        if e.label_file is not None and e.label_file.path.name == file_name
    )
    count = next(c for c in file.counts if c.id == count_id)
    size = count.pivots[-1].bar - count.pivots[0].bar + 1
    request = _request(file, count, with_lower)
    if request is None:
        return None
    row: dict[str, Any] = {
        "set": Path(folder).name,
        "file": file_name,
        "id": count_id,
        "lower": with_lower,
        "structure": count.root_structure,
        "candles": size,
    }
    if size < MIN_SELECTION_CANDLES:
        return row | {"status": "refused"}
    service.run_analysis(request)
    levels, series = _captured["levels"], _captured["series"]
    ranked = service.rank_parsed(
        series, levels, _captured["structure"].outcome, mode="recent", top_k=None
    ).ranked_counts
    gold = [p.bar - count.pivots[0].bar for p in count.pivots]
    structures = label_structures(count.root_structure)
    row["n"] = levels.base_scale
    if any(
        r.count.structure in structures
        and len(r.count.pivot_indices) == len(gold)
        and all(
            abs(x - y) <= BAR_TOLERANCE for x, y in zip(r.count.pivot_indices, gold, strict=True)
        )
        for r in ranked
    ):
        return row | {"status": "found"}
    keys = {(bar, p.kind) for bar, p in zip(gold, count.pivots, strict=True)}
    holding = [
        s
        for s in levels.count_scales
        if keys
        <= {(p.index, p.kind) for p in without_outside_bars(levels.hierarchy.at_scale(s))}
    ]
    if not holding:
        return row | {
            "status": "pivot",
            "pivots": _missing_pivots(file, count, request, levels),
        }
    options = []
    for s in holding:
        for kind in structures:
            legs, rules = _legs(folder, count, levels, series, s, kind)
            options.append((len(rules), s, kind.value, rules, legs))
    _, scale, kind_name, rules, legs = min(options, key=lambda o: (o[0], o[1]))
    status = "R-FRC-3" if rules and rules[0].startswith("R-FRC-3") else "other"
    return row | {
        "status": status,
        "scale": scale,
        "kind": kind_name,
        "rules": rules,
        "legs": legs,
    }


def main() -> None:
    """Explain every drawn count of both sets and write the rows as JSON."""
    tasks = [
        (folder, e.label_file.path.name, c.id, low)
        for folder in SETS
        for e in discover_label_set(ROOT / folder).entries
        if e.label_file is not None
        for c in e.label_file.counts
        for low in (False, True)
    ]
    with ProcessPoolExecutor(4) as pool:
        rows = [r for r in pool.map(explain, tasks) if r is not None]
    Path(sys.argv[1]).write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in rows:
        print(r["set"], r["file"][:24], r["id"], "low" if r["lower"] else "off", r["status"])


if __name__ == "__main__":
    main()
