"""P42: why is PIV-K slow, and a faster PIV-K with the same result. Not for main.

    P42_WORK=DIR P37_REQ=REQDIR .venv312/Scripts/python.exe scripts/experiments/p42_pivk_speed.py diag VARIANT CASE
    P42_WORK=DIR P37_REQ=REQDIR .venv312/Scripts/python.exe scripts/experiments/p42_pivk_speed.py profile VARIANT CASE

``diag`` counts the engine's work (pivots per scale, equal-wick variants, groupings, verified
legs, cache reuse, lower timeframe pivots) and writes DIR/diag_<variant>_<case>.json;
``profile`` prints cProfile's own-time table. CASE is a request file of REQDIR without
``.json`` (e.g. ``long__XRP5m__500.low``). The variants are those of ``p40_rule_ideas``.
``time VARIANT slow|lower|fast CASE [LIMIT]`` times one analysis (LIMIT: another R-PIV-2 variant
limit, to show the cause only); ``lost START LENGTH`` and ``lostlegs START LENGTH`` explain the
counts PIV-K drops from an XRP 5m noise selection; ``ties CASE`` counts equal-wick choices; ``results VARIANT slow|fast WORKERS``
stores the full result of the 49 P36 requests and the P40 labels, ``compare VARIANT slow fast``
compares them field by field. The counters only wrap engine functions in this process; no result changes.
"""

from __future__ import annotations

import cProfile
import json
import math
import os
import pstats
import sys
import time
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import p40_rule_ideas as p40

COUNTS: Counter[str] = Counter()
SECONDS: Counter[str] = Counter()
SCALES: list[dict[str, Any]] = []


def tie_summary(pivots: Sequence[Any], limit: int) -> dict[str, Any]:
    """Equal-wick runs of one count scale: how many, their product and what is parsed."""
    from elliottlens.parser.candidates import _tie_runs

    lengths = [len(run) for run in _tie_runs(pivots) if len(run) > 1]
    product = math.prod(lengths)
    return {"runs": len(lengths), "product": product, "parsed": product if product <= limit else 1,
            "truncated": product > limit}


def _timed(owner: Any, name: str, label: str) -> None:
    """Wrap ``owner.name``: call count and wall time (outermost call only)."""
    original = getattr(owner, name)
    depth = [0]

    def run(*args: Any, **kw: Any) -> Any:
        COUNTS[label] += 1
        if depth[0]:
            return original(*args, **kw)
        depth[0] += 1
        t = time.perf_counter()
        try:
            return original(*args, **kw)
        finally:
            depth[0] -= 1
            SECONDS[label] += time.perf_counter() - t

    setattr(owner, name, run)


def instrument() -> None:
    """Count the engine's work; call after ``p40.install``."""
    from elliottlens.api import service
    from elliottlens.parser import decision, lower_tf, recursive, variant_cache
    from elliottlens.parser.recursive import without_outside_bars

    analyze = service.analyze_pivots

    def analyze_pivots(pivots: Any, **kw: Any) -> Any:
        row = {"scale": pivots[0].scale if pivots else None, "pivots": len(pivots),
               "sub": [len(s) for s in kw.get("sub_scales", ())],
               **tie_summary(without_outside_bars(pivots), decision.VARIANT_LIMIT)}
        before = Counter(COUNTS)
        t = time.perf_counter()
        out = analyze(pivots, **kw)
        row["seconds"] = round(time.perf_counter() - t, 2)
        row["groupings"] = out.attempted_groupings
        row["counts"] = len(out.counts)
        row["work"] = dict(COUNTS - before)
        SCALES.append(row)
        return out

    service.analyze_pivots = analyze_pivots
    _timed(lower_tf.LowerTimeframeVerifier, "verify", "lower_asked")
    _timed(lower_tf.LowerTimeframeVerifier, "_verify", "lower_computed")
    _timed(recursive.RecursiveParser, "_compute_leg", "leg_computed")
    _timed(recursive.RecursiveParser, "_compute_span", "span_computed")
    _timed(recursive.RecursiveParser, "_reset", "reset")
    _timed(recursive.RecursiveParser, "_span_entry", "span_asked")
    _timed(recursive.RecursiveParser, "_verified_roots", "roots")
    _timed(variant_cache.VariantCache, "entry", "cache_asked")
    _timed(variant_cache.VariantCache, "_run", "cache_computed")
    _timed(variant_cache.VariantCache, "_replay", "cache_replayed")
    _timed(service, "search_unverified", "unverified")
    _timed(service, "search_near_misses", "near_misses")
    _timed(service, "analysis_levels", "pivot_extraction")
    sub = recursive.RecursiveParser.verified_substructures.fget

    def verified_substructures(self: Any) -> Any:
        COUNTS["partials"] += 1
        t = time.perf_counter()
        try:
            return sub(self)
        finally:
            SECONDS["partials"] += time.perf_counter() - t

    recursive.RecursiveParser.verified_substructures = property(verified_substructures)


def request(case: str) -> dict[str, Any]:
    return p40.stored(case) | {"include_unverified": False}


def diag(variant: str, case: str) -> dict[str, Any]:
    p40.install(variant)
    instrument()
    _, ranked, sec = p40.analyse(request(case))
    levels = p40._CAP["levels"]
    lower = levels.lower
    doc = {"variant": variant, "case": case, "seconds": round(sec, 1), "main": len(ranked),
           "levels": {str(s): len(levels.hierarchy.at_scale(s)) for s in levels.count_scales},
           "fine": {str(s): len(v) for s, v in levels.fine_levels.items()},
           "lower": None if lower is None else
           {str(s): len(v) for s, v in zip(lower.scales, lower.levels, strict=True)},
           "scales": SCALES, "counts": dict(COUNTS), "secs": {k: round(v, 2) for k, v in SECONDS.items()}}
    (Path(os.environ["P42_WORK"]) / f"diag_{variant}_{case}.json").write_text(json.dumps(doc), encoding="utf-8")
    return doc


class _Stop(Exception):
    """Raised by ``ties`` right before the search."""


def ties(variant: str, case: str) -> dict[str, Any]:
    """Pivots and equal-wick choices per scale, without any search (about a second)."""
    from elliottlens.api import service
    from elliottlens.api.models import AnalyzeRequest
    from elliottlens.parser.decision import VARIANT_LIMIT
    from elliottlens.parser.recursive import without_outside_bars

    p40.install(variant)
    found: list[Any] = []

    def stop(levels: Any, **_: Any) -> Any:
        found.append(levels.structural())
        raise _Stop

    original, service.structural_analysis = service.structural_analysis, stop
    try:
        service.run_analysis(AnalyzeRequest.model_validate(request(case)))
    except _Stop:
        pass
    finally:
        service.structural_analysis = original
    levels = found[0]
    return {"variant": variant, "case": case,
            "count": {s: {"pivots": len(levels.hierarchy.at_scale(s)),
                          **tie_summary(without_outside_bars(levels.hierarchy.at_scale(s)), VARIANT_LIMIT)}
                      for s in levels.count_scales},
            "fine": {s: len(v) for s, v in levels.fine_levels.items()},
            "lower": {} if levels.lower is None else
            {s: len(v) for s, v in zip(levels.lower.scales, levels.lower.levels, strict=True)}}


def profile(variant: str, case: str) -> None:
    p40.install(variant)
    p40._spy()
    req = request(case)
    prof = cProfile.Profile()
    prof.enable()
    p40.analyse(req)
    prof.disable()
    pstats.Stats(prof).strip_dirs().sort_stats("tottime").print_stats(22)


# --------------------------------------------------------------------------- slow against fast

ENGINES = {"slow": None, "lower": {"lower": True, "joint": False}, "fast": {"lower": True, "joint": True}}


def use(variant: str, engine: str) -> None:
    """``variant`` on P41's engine (``slow``) or with the first / both speed-ups."""
    p40.install(variant)
    if ENGINES[engine] is not None:
        import p42_fast

        p42_fast.install(**ENGINES[engine])


def cases() -> list[str]:
    """The 49 requests of P36 and the P40 label requests, the long ones first."""
    labels = [f"label:{i}" for i, job in enumerate(p40.label_jobs()) if "request" in job]
    return sorted((*p40.EQ49, *labels), key=lambda c: (not c.startswith("long__XRP5m__1000"), "long" not in c))


def result(case: str) -> dict[str, Any]:
    """Every ranked count with its score, in order, and the whole response."""
    from elliottlens.api import selection

    body = p40.label_jobs()[int(case[6:])]["request"] if case.startswith("label:") else p40.stored(case)
    try:
        resp, ranked, sec = p40.analyse(body)
    except selection.SelectionError as exc:
        return {"case": case, "error": type(exc).__name__}
    return {"case": case, "seconds": round(sec, 1),
            "counts": [[rc.count.structure.value, list(rc.count.pivot_indices),
                        [rc.rank, rc.confidence, repr(rc.score_breakdown)], repr(rc)]
                       for rc in ranked],
            "response": resp.model_dump_json()}


def results(variant: str, engine: str, workers: int) -> None:
    """Write DIR/eq_<variant>_<engine>/<n>.json for every case that is not there yet."""
    out = Path(os.environ["P42_WORK"]) / f"eq_{variant}_{engine}"
    out.mkdir(exist_ok=True)
    todo = [(i, c) for i, c in enumerate(cases()) if not (out / f"{i}.json").exists()]
    with ProcessPoolExecutor(workers, initializer=use, initargs=(variant, engine)) as ex:
        waiting = {ex.submit(result, case): i for i, case in todo}
        for job in as_completed(waiting):
            (out / f"{waiting[job]}.json").write_text(json.dumps(job.result()), encoding="utf-8")


def compare(variant: str, a: str, b: str) -> list[tuple[str, dict[str, bool]]]:
    """Per case: are the counts, the scores with their order, and the whole response the same?"""
    work = Path(os.environ["P42_WORK"])
    rows = []
    for i, case in enumerate(cases()):
        paths = [work / f"eq_{variant}_{e}" / f"{i}.json" for e in (a, b)]
        if not all(p.exists() for p in paths):
            rows.append((case, {"missing": False}))
            continue
        x, y = (json.loads(p.read_text(encoding="utf-8")) for p in paths)
        rows.append((case, {
            "counts": [c[:2] for c in x.get("counts", [])] == [c[:2] for c in y.get("counts", [])],
            "scores": [c[:3] for c in x.get("counts", [])] == [c[:3] for c in y.get("counts", [])],
            "trees": x.get("counts") == y.get("counts"), "error": x.get("error") == y.get("error"),
            "response": x.get("response") == y.get("response")}))
    return rows


def against_p41(variant: str, engine: str) -> list[str]:
    """Cases of P41's stored run (P40_WORK) whose list of counts differs from ``engine``'s."""
    stored = {row["case"]: row.get("counts") for row in p40.load(variant)["eq"]}
    work = Path(os.environ["P42_WORK"]) / f"eq_{variant}_{engine}"
    bad = []
    for i, case in enumerate(cases()):
        if case in stored:
            row = json.loads((work / f"{i}.json").read_text(encoding="utf-8"))
            now = None if "error" in row else [f"{c[0]}:{','.join(map(str, c[1]))}" for c in row["counts"]]
            if now != stored[case]:
                bad.append(case)
    return bad


def timed(variant: str, engine: str, case: str, limit: int | None = None) -> dict[str, Any]:
    """One analysis. ``limit`` replaces R-PIV-2's variant limit: only to show what costs the time
    (another limit is another result), never part of a speed-up."""
    from elliottlens.parser import decision

    use(variant, engine)
    if limit is not None:
        decision.VARIANT_LIMIT = limit
    _, ranked, sec = p40.analyse(request(case))
    return {"variant": variant, "engine": engine, "case": case, "limit": limit, "seconds": round(sec, 1),
            "main": len(ranked)}


# --------------------------------------------------------------------------- the lost noise counts


def noise_view(args: tuple[str, int, int, list[Any]]) -> dict[str, Any]:
    """One noise selection under ``variant``: counts, pivots per scale, and why ``asked`` fail."""
    from elliottlens.validators.types import StructureKind

    variant, start, length, asked = args
    use(variant, "fast")
    resp, ranked, _ = p40.analyse(p40.window(start, length) | {"include_unverified": False})
    levels = p40._CAP["levels"]
    kinds = {p.index: p.kind for ps in levels.pivots_by_scale.values() for p in ps}
    why = []
    for structure, bars, bar_kinds in asked:
        first, rules = p40.block(bars, bar_kinds, [StructureKind(structure)])
        scales = {s: {(p.index, p.kind) for p in levels.hierarchy.at_scale(s)} for s in levels.count_scales}
        why.append({"count": [structure, bars], "first": first, "rules": rules,
                    "missing": {s: [b for b, k in zip(bars, bar_kinds, strict=True) if (b, k) not in have]
                                for s, have in scales.items()}})
    return {"n": resp.pivot_scale, "mode": p40._CAP["structure"].mode, "why": why,
            "counts": [[rc.count.structure.value, list(rc.count.pivot_indices),
                        [kinds.get(b) for b in rc.count.pivot_indices], rc.count.children[0].verification_scale]
                       for rc in ranked],
            "scale_of": [rc.count.verification_scale for rc in ranked],
            "pivots": {str(s): [[p.index, p.kind, p.price] for p in ps]
                       for s, ps in sorted(levels.pivots_by_scale.items())}}


def lost(start: int, length: int) -> dict[str, Any]:
    """Counts of V0 that PIV-K no longer lists in one noise selection, with their first obstacle."""
    def one(*args: Any) -> dict[str, Any]:
        with ProcessPoolExecutor(1) as ex:
            return ex.submit(noise_view, args).result()

    v0 = one("V0", start, length, [])
    k = one("PIV-K", start, length, [])
    now = {(c[0], tuple(c[1])) for c in k["counts"]}
    gone = [c for c in v0["counts"] if (c[0], tuple(c[1])) not in now]
    why = one("PIV-K", start, length, [c[:3] for c in gone])["why"]
    doc = {"v0": v0, "k": k, "why": why}
    (Path(os.environ["P42_WORK"]) / f"lost_{start}_{length}.json").write_text(json.dumps(doc), encoding="utf-8")
    return doc


def failed_legs(doc: dict[str, Any]) -> dict[tuple[str, int, int], int]:
    """(slot, start bar, end bar) of the one unverified leg of each lost count -> how many counts."""
    found: Counter[tuple[str, int, int]] = Counter()
    for row in doc["why"]:
        bars = row["count"][1]
        for rule in row["rules"]:
            slot = rule.split("(")[1][0]
            i = "ABCDE".index(slot) if slot.isalpha() else int(slot) - 1
            found[(slot, bars[i], bars[i + 1])] += 1
    return dict(found)


def leg_view(args: tuple[str, int, int, list[tuple[str, int, int]], list[Any]]) -> dict[str, Any]:
    """The verified readings of ``legs`` under ``variant`` and the finest pivots inside them."""
    from elliottlens.parser.recursive import RecursiveParser, _sanitize_ties, without_outside_bars
    from elliottlens.validators.types import WavePosition

    variant, start, length, legs, asked = args
    use(variant, "fast")
    resp, _, _ = p40.analyse(p40.window(start, length) | {"include_unverified": True})
    levels, structure = p40._CAP["levels"], p40._CAP["structure"]
    candles = p40._CAP["series"].candles
    by_scale = levels.pivots_by_scale
    finest = by_scale[min(by_scale)]
    out = []
    for slot, a, b in legs:
        scale = next(s for s in reversed(levels.count_scales)
                     if {a, b} <= {p.index for p in without_outside_bars(by_scale[s])})
        pivots = _sanitize_ties(without_outside_bars(by_scale[scale]), frozenset((a, b)))
        parser = RecursiveParser(max_depth=2, lower_verifier=levels.lower_verifier(2), sub_scales=tuple(
            tuple(by_scale[s]) for s in sorted(by_scale, reverse=True) if s < scale))
        parser.prepare(pivots)
        at = {p.index: i for i, p in enumerate(pivots)}
        position = {w.value: w for w in WavePosition}[slot]
        nodes = parser.leg_options(pivots, start_pos=at[a], end_pos=at[b], remaining_depth=1, position=position)
        out.append({"leg": [slot, a, b], "time": [str(candles[a].timestamp), str(candles[b].timestamp)],
                    "scale": scale, "types": sorted({n.structure.value for n in nodes}),
                    "inner": sorted({n.pivot_indices for n in nodes})[:3],
                    "finest": [[p.index, p.kind, p.price] for p in finest if a <= p.index <= b],
                    "coarse": [p.index for p in pivots if a <= p.index <= b],
                    "why": [r.message for r in parser.stats.rejected_by_rule]})
    listed = {(u.node.structure.value, tuple(u.node.pivot_indices)) for u in structure.unverified.candidates}
    return {"legs": out, "unverified_total": resp.total_unverified_counts,
            "unverified_has": sum((s, tuple(b)) in listed for s, b in asked)}


def main(argv: Sequence[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if argv[0] == "diag":
        print(json.dumps(diag(argv[1], argv[2]), indent=1))
    elif argv[0] == "ties":
        for variant in ("V0", "PIV", "PIV-K"):
            print(json.dumps(ties(variant, argv[1])))
    elif argv[0] == "results":
        results(argv[1], argv[2], int(argv[3]))
    elif argv[0] == "compare":
        rows = compare(*argv[1:4])
        print(len(rows), "cases;", sum(all(r.values()) for _, r in rows), "identical")
        for case, row in rows:
            if not all(row.values()):
                print(case, row)
        print("differs from P41's stored counts:", against_p41(argv[1], argv[3]))
    elif argv[0] == "lost":
        doc = lost(int(argv[1]), int(argv[2]))
        print("N", doc["v0"]["n"], "->", doc["k"]["n"], doc["v0"]["mode"], "counts",
              len(doc["v0"]["counts"]), "->", len(doc["k"]["counts"]), "lost", len(doc["why"]))
        print(Counter(row["first"] for row in doc["why"]))
        for row, scale in zip(doc["why"], doc["v0"]["scale_of"], strict=False):
            print(row["count"], scale, row["first"], row["rules"], row["missing"])
        for s, was in doc["v0"]["pivots"].items():
            a, b = ({(x[0], x[1], x[2]) for x in ps} for ps in (was, doc["k"]["pivots"].get(s, [])))
            print("scale", s, len(a), "->", len(b), "new", sorted(b - a), "gone", sorted(a - b))
    elif argv[0] == "lostlegs":
        start, length = int(argv[1]), int(argv[2])
        doc = json.loads((Path(os.environ["P42_WORK"]) / f"lost_{start}_{length}.json").read_text(encoding="utf-8"))
        legs = failed_legs(doc)
        asked = [row["count"] for row in doc["why"]]
        with ProcessPoolExecutor(2) as ex:
            views = dict(zip(("V0", "PIV-K"), ex.map(
                leg_view, [(v, start, length, list(legs), asked) for v in ("V0", "PIV-K")]), strict=True))
        for variant, view in views.items():
            print(variant, "unverified list", view["unverified_total"], "holds", view["unverified_has"], "of", len(asked))
        for i, (leg, many) in enumerate(legs.items()):
            print("\n", leg, "counts:", many)
            for variant, view in views.items():
                print("  ", variant, json.dumps(view["legs"][i], ensure_ascii=False))
    elif argv[0] == "time":
        print(json.dumps(timed(*argv[1:4], *map(int, argv[4:5]))), flush=True)
    elif argv[0] == "profile":
        profile(argv[1], argv[2])


if __name__ == "__main__":
    main(sys.argv[1:])
