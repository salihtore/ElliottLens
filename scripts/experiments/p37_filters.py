"""P38 A: price of filters that shorten the include_unverified list (P37). Not for main.

    P37_WORK=DIR python scripts/experiments/p37_filters.py collect|report

``collect`` runs the engine once per request with the unverified step budget x10 (no truncation
bias) and stores every candidate (structure, pivots, score, reasons of its unverified legs) and
the ends of the verified counts in DIR/p38a.json. ``report`` applies the filters offline (the
filters exist only here) and prints the markdown tables of docs/gates/P38_olcum.md.
Sets: labels = P37 snapshot and P31_tam, SOL 15m c1 left out (p37_measure.label_files); noise =
the XRP 5m selections of P37 (seed 37 and 38); fixtures = p37_measure's fixture run.
"""

import json
import os
import re
import statistics
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p37_measure as m

from elliottlens.api import service
from elliottlens.api.models import AnalyzeRequest
from elliottlens.labels.compare import BAR_TOLERANCE
from elliottlens.labels.types import label_structures
from elliottlens.parser import unverified

BUDGET_FACTOR = 10
service.search_unverified = partial(unverified.search_unverified,
                                    step_budget=BUDGET_FACTOR * unverified.UNVERIFIED_STEP_BUDGET)
OUT = m.HERE / "p38a.json"
PART = m.HERE / "p38a_parts"
TIMEOUT_S = 900
INNER = "INNER_COUNT_NOT_VERIFIED"


def collect_request(request):
    """Every verified count's ends and every unverified candidate of ``request``."""
    resp, ranked, unv, sec = m.run(request)
    pbs, lower = m.cap["structure"].pivots_by_scale, m.cap["levels"].lower_verifier(2)
    items = []
    for rc, item in unv:
        legs = service.explain_legs(item, pbs, lower)
        items.append({"s": rc.count.structure.value, "p": list(rc.count.pivot_indices),
                      "score": rc.confidence, "r": [str(getattr(leg.reason, "value", leg.reason)) for leg in legs]})
    main = [{"s": rc.count.structure.value, "p": list(rc.count.pivot_indices)} for rc in ranked]
    return {"seconds": round(sec, 2), "truncated": resp.unverified_truncated, "n": resp.pivot_scale,
            "main": main, "unv": items}


def one_label(path):
    doc = json.loads(path.read_text())
    meta = doc["meta"]
    row = {"case": path.stem, "set": meta["set"], "low": path.stem.endswith(".low"), "gold": meta["gold"],
           "structures": sorted(s.value for s in label_structures(meta["structure"]))}
    if meta["candles"] < m.selection.MIN_SELECTION_CANDLES:
        return row | {"refused": True}
    return row | collect_request(AnalyzeRequest.model_validate(doc["request"] | {"include_unverified": True}))


def one_noise(src, length, start):
    doc = json.loads((m.HERE / "req" / f"{src}.json").read_text())
    rows = doc["request"]["candles"]
    req = doc["request"] | {"include_unverified": True,
                            "selection": {"start": rows[start]["timestamp"], "end": rows[start + length - 1]["timestamp"]}}
    return {"case": f"{src}@{start}+{length}"} | collect_request(AnalyzeRequest.model_validate(req))


def one_fixtures():
    """The fixtures of p37_measure (N1 range analysis), each with its forbidden structures."""
    out, head = [], {}

    def analyse(whole, first, last, cond, margin="N"):
        rows = [{"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
                 "close": c.close, "volume": c.volume} for c in whole.candles]
        data = collect_request(AnalyzeRequest.model_validate({
            "candles": rows, "check_gaps": False, "include_unverified": True,
            "selection": {"start": rows[first]["timestamp"], "end": rows[last]["timestamp"]}}))
        for item in data["main"] + data["unv"]:
            item["p"] = [b + first for b in item["p"]]
        bars = sys._getframe(1).f_locals["ends"]  # the fixture's own boundary bars (lr.fixtures)
        out.append(head | data | {"ends": [first, last], "same_pivots": list(bars) if bars else None})
        return [], [], 0

    def show(*args, **kw):
        line = " ".join(str(a) for a in args)
        if not line.startswith(" "):
            head.clear()
            head.update(case=line.split(":")[0], wrong=sorted(set(re.findall(r"'(\w+)'", line.split("needs")[0]))))

    m.lr.analyse, m.lr.print = analyse, show
    m.lr.CONDITIONS = {"x": ("a", "N1")}
    m.lr.fixtures()
    return out


def child(kind, *args):
    """One job in this process, its JSON to PART."""
    PART.mkdir(exist_ok=True)
    if kind == "label":
        data = one_label(m.HERE / "req" / f"{args[0]}.json")
    elif kind == "noise":
        data = one_noise(args[0], int(args[1]), int(args[2]))
    else:
        data = one_fixtures()
    (PART / f"{kind}__{'__'.join(args) or 'all'}.json").write_text(json.dumps(data), encoding="utf-8")


# The XRP 5m selections of docs/gates/P37.md (start, length). The committed p37_measure.windows(38)
# draws other ones (it calls rng.choice first); the gate's three extra windows came from
# Random(38) without that call. Listed here so that the set is exactly the gate's.
NOISE = [(92, 463), (1250, 433), (898, 415), (155, 252), (1449, 387)]


def collect():
    kinds = sys.argv[2:] or ["fixtures", "noise", "label"]
    jobs = [("fixtures",)] if "fixtures" in kinds else []
    jobs += [("noise", "long__XRP5m__2000.off", str(length), str(start))
             for start, length in NOISE] if "noise" in kinds else []
    jobs += [("label", p.stem) for p in m.label_files()] if "label" in kinds else []

    def go(job):
        t = time.perf_counter()
        try:
            subprocess.run([sys.executable, __file__, "child", *job], check=True, timeout=TIMEOUT_S)
            return job, round(time.perf_counter() - t, 1)
        except subprocess.TimeoutExpired:
            return job, None

    with ThreadPoolExecutor(4) as ex:
        done = list(ex.map(go, jobs))
    key = {"label": "labels", "noise": "noise", "fixtures": "fixtures"}
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    data |= {key[k]: [] for k in kinds} | {"timeouts": [j for j, s in done if s is None]}
    data.setdefault("job_seconds", []).extend(done)
    for job, sec in done:
        f = PART / f"{job[0]}__{'__'.join(job[1:]) or 'all'}.json"
        if sec is not None and f.exists():
            got = json.loads(f.read_text())
            data[key[job[0]]] += got if isinstance(got, list) else [got]
    OUT.write_text(json.dumps(data), encoding="utf-8")
    print("timeouts", data["timeouts"], "truncated", [r["case"] for k in ("labels", "noise", "fixtures")
                                                       for r in data[k] if r.get("truncated")])


# --- filters (only here) -------------------------------------------------------------------------


def ends(item):
    return item["p"][0], item["p"][-1]


def f1(items, main):
    return [x for x in items if len(x["r"]) == 1]


def f2(items, main):
    return [x for x in items if len(x["r"]) <= 2]


def f3(items, main):
    return [x for x in items if all(r == INNER for r in x["r"])]


def f4(items, main):
    known = {ends(x) for x in main}
    return [x for x in items if ends(x) not in known]


def f5(items, main):
    seen, out = set(), []
    for x in items:  # items are in score order: the first of a group is its best
        key = (ends(x), x["s"])
        if key not in seen:
            seen.add(key)
            out.append(x)
    return out


def top(k):
    return lambda items, main: items[:k]


def chain(*steps):
    def run(items, main):
        for step in steps:
            items = step(items, main)
        return items
    return run


FILTERS = {
    "yok (P37)": chain(),
    "F1 bacak=1": f1, "F2 bacak≤2": f2, "F3 yalnız iç sayım": f3, "F4 uçta doğrulanmış yok": f4,
    "F5 uç+yapı başına en iyi": f5, "F6 ilk 10": top(10), "F6 ilk 20": top(20), "F6 ilk 50": top(50),
    "F1+F5": chain(f1, f5), "F1+F4+F5": chain(f1, f4, f5), "F3+F5": chain(f3, f5), "F2+F4+F5": chain(f2, f4, f5),
}
EXTRA = {  # candidates for the at most two extra combinations
    "F5+ilk 10": chain(f5, top(10)), "F5+ilk 20": chain(f5, top(20)), "F4+F5": chain(f4, f5),
    "F4+F5+ilk 10": chain(f4, f5, top(10)), "F3+F4+F5": chain(f3, f4, f5),
}
FILTERS |= {k: EXTRA[k] for k in os.environ.get("P38_EXTRA", "F5+ilk 10,F4+F5").split(",")}


def found(items, gold, structures):
    for i, x in enumerate(items, 1):
        if x["s"] in structures and len(x["p"]) == len(gold) and max(abs(a - b) for a, b in zip(x["p"], gold)) <= BAR_TOLERANCE:
            return i
    return None


def report():
    data = json.loads(OUT.read_text())
    print("kesilen/biten olmayan:", data["timeouts"],
          "| kesik:", [r["case"] for k in ("labels", "noise", "fixtures") for r in data[k] if r.get("truncated")])
    labels = [r for r in data["labels"] if "refused" not in r]
    groups = [("labels", False), ("labels", True), ("P31", False), ("P31", True)]
    print("| filtre | liste boyu medyan / en çok (gürültü) | güncel alt mumsuz | güncel alt mumlu | P31 alt mumsuz | "
          "P31 alt mumlu | fikstür: aynı uçta yasak | aynı pivotta yasak | filtre süresi en çok (ms) |")
    for name, flt in FILTERS.items():
        sizes, ms = [], []
        for r in data["noise"] + labels + data["fixtures"]:
            t = time.perf_counter()
            kept = flt(r["unv"], r["main"])
            ms.append((time.perf_counter() - t) * 1000)
            r["_kept"] = kept
            if r in data["noise"]:
                sizes.append(len(kept))
        cells = []
        for name_set, low in groups:
            rows = [r for r in labels if r["set"] == name_set and r["low"] == low]
            ranks = sorted(x for x in (found(r["_kept"], r["gold"], r["structures"]) for r in rows) if x)
            cells.append(f"{len(ranks)}/{len(rows)} {ranks}")
        wrong = same = 0
        for r in data["fixtures"]:
            for x in r["_kept"]:
                if x["s"] in r["wrong"]:
                    wrong += ends(x) == tuple(r["ends"])
                    same += x["p"] == r.get("same_pivots")
        print(f"| {name} | {statistics.median(sizes):g} / {max(sizes)} | " + " | ".join(cells)
              + f" | {wrong} | {same} | {max(ms):.1f} |")
    print("\nfikstür başına aynı uçta yasak (filtresiz):",
          {r["case"]: sum(1 for x in r["unv"] if x["s"] in r["wrong"] and ends(x) == tuple(r["ends"])) for r in data["fixtures"]})
    print("gürültü:", [(r["case"], len(r["main"]), len(r["unv"]), r["seconds"]) for r in data["noise"]])
    print("etiket süreleri en çok:", max(r["seconds"] for r in labels))
    reasons = Counter(code for r in data["noise"] for x in r["unv"] for code in x["r"])
    print("gürültü nedenleri:", dict(reasons), "bacak sayısı:",
          dict(Counter(len(x["r"]) for r in data["noise"] for x in r["unv"])))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "child":
        child(*sys.argv[2:])
    else:
        {"collect": collect, "report": report}[sys.argv[1]]()
