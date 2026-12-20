"""P38 gate: acceptance measurements of the shipped V6 limit and unverified list. Not for main.

    P38_SRC=<repo>/src P37_WORK=DIR python scripts/experiments/p38_accept.py fixtures|labels|timing

The engine is the one in P38_SRC (feat/p38-limits), not this worktree's. DIR holds req/ (built
by exp/p37-measure's p37_requests.py) and label_range_copy.py (fixtures of exp/label-range).
``eq49`` is measured with DIR/pool.py + one.py and DIR/cmp38.py.
"""

import json
import os
import re
import statistics
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

HERE = Path(os.environ["P37_WORK"])
SRC = Path(os.environ["P38_SRC"])
sys.path.insert(0, str(SRC))
sys.path.insert(0, str(HERE))
import elliottlens

assert Path(elliottlens.__file__).is_relative_to(SRC)
import label_range_copy as lr

from elliottlens.api import selection, service
from elliottlens.api.models import AnalyzeRequest
from elliottlens.labels.compare import BAR_TOLERANCE
from elliottlens.labels.types import label_structures

REMOVED = "SOLUSDT_15m_20261203T1330Z_20261207T0115Z__c1"
TIMING = [("long__SOL5s__2000.off", 1101, 424), ("long__SOL5s__2000.off", 1527, 393),
          ("long__SOL5s__2000.off", 315, 427), ("long__XRP5m__1000.off", None, None),
          ("long__XRP5m__1000.low", None, None)]
TIMEOUT_S = 300
cap: dict = {}
_assemble = service.assemble_analysis


def _spy(request, series, levels, structure):
    cap.update(series=series, levels=levels, structure=structure)
    return _assemble(request, series, levels, structure)


service.assemble_analysis = _spy


def run(request):
    """Response and every ranked count (main list, all of them)."""
    resp = service.run_analysis(request)
    s = cap["structure"]
    ranked = service.rank_parsed(cap["series"], cap["levels"], s.outcome, mode=s.mode, top_k=None)
    return resp, [(rc.count.structure.value, list(rc.count.pivot_indices)) for rc in ranked.ranked_counts]


def rank_of(items, gold, structures):
    for i, (structure, bars) in enumerate(items, 1):
        near = len(bars) == len(gold) and max(abs(a - b) for a, b in zip(bars, gold)) <= BAR_TOLERANCE
        if structure in structures and near:
            return i
    return None


def label(path):
    doc = json.loads(path.read_text())
    m = doc["meta"]
    row = {"case": path.stem, "set": m["set"], "low": path.stem.endswith(".low")}
    if m["candles"] < selection.MIN_SELECTION_CANDLES:
        return row | {"refused": True}
    resp, main = run(AnalyzeRequest.model_validate(doc["request"] | {"include_unverified": True}))
    structures = {s.value for s in label_structures(m["structure"])}
    unv = [(u.structure, u.pivot_indices) for u in resp.unverified_counts or []]
    u_rank = rank_of(unv, m["gold"], structures)
    return row | {"main": rank_of(main, m["gold"], structures), "unv": u_rank,
                  "flag": resp.unverified_counts[u_rank - 1].verified_same_endpoints if u_rank else None,
                  "groups": resp.total_unverified_counts, "truncated": resp.unverified_truncated,
                  "variants_truncated": resp.variants_truncated}


def labels():
    files = sorted(p for p in (HERE / "req").glob("*.json")
                   if p.name.startswith(("cur__", "P31__")) and REMOVED not in p.name)
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(label, files))
    print("| küme | alt mum | analiz | ana listede (±2) [sıra] | unverified ilk 10'da (±2) [sıra] | uyarılı | variants_truncated |")
    for name in ("labels", "P31"):
        for low in (False, True):
            r = [x for x in rows if x["set"] == name and x["low"] == low and "refused" not in x]
            main = sorted(x["main"] for x in r if x["main"])
            unv = sorted(x["unv"] for x in r if x["unv"])
            print(f"| {'güncel' if name == 'labels' else 'P31'} | {'var' if low else 'yok'} | {len(r)} | "
                  f"{len(main)}/{len(r)} {main} | {len(unv)}/{len(r)} {unv} | {sum(bool(x['flag']) for x in r)} | "
                  f"{sum(x['variants_truncated'] for x in r)} |")
    for x in rows:
        if "refused" not in x and (x["main"] or x["unv"]):
            print("  ", x["case"][:75], "ana", x["main"], "unv", x["unv"], "uyarı", x["flag"], "grup", x["groups"])


def fixtures():
    """Forbidden structures: main list (all counts) and the listed unverified candidates."""
    out, head = [], {}

    def analyse(whole, first, last, cond, margin="N"):
        rows = [{"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
                 "close": c.close, "volume": c.volume} for c in whole.candles]
        resp, main = run(AnalyzeRequest.model_validate({
            "candles": rows, "check_gaps": False, "include_unverified": True,
            "selection": {"start": rows[first]["timestamp"], "end": rows[last]["timestamp"]}}))
        bars = sys._getframe(1).f_locals["ends"]
        unv = [(u.structure, [b + first for b in u.pivot_indices], u.verified_same_endpoints)
               for u in resp.unverified_counts or []]
        main = [(s, [b + first for b in p]) for s, p in main]
        wrong = set(head["wrong"])
        span = (first, last)
        out.append({
            "case": head["case"], "main_wrong": sum(s in wrong for s, _ in main),
            "main_same": sum(s in wrong and p == list(bars or ()) for s, p in main),
            "unv": len(unv), "unv_same": sum(s in wrong and p == list(bars or ()) for s, p, _ in unv),
            "unv_span": sum(s in wrong and (p[0], p[-1]) == span for s, p, _ in unv),
            "unv_span_flag": sum(s in wrong and (p[0], p[-1]) == span and f for s, p, f in unv),
            "groups": resp.total_unverified_counts,
        })
        return [], [], 0

    def show(*args, **kw):
        line = " ".join(str(a) for a in args)
        if not line.startswith(" "):
            head.clear()
            head.update(case=line.split(":")[0], wrong=re.findall(r"'(\w+)'", line.split("needs")[0]))

    lr.analyse, lr.print = analyse, show
    lr.CONDITIONS = {"x": ("a", "N1")}
    lr.fixtures()
    print("| fikstür | ana listede yasak | unverified (grup / liste) | listede aynı pivotta yasak | listede aynı uçta yasak (uyarılı) |")
    for r in out:
        print(f"| {r['case']} | {r['main_wrong']} | {r['groups']} / {r['unv']} | {r['unv_same']} | "
              f"{r['unv_span']} ({r['unv_span_flag']}) |")
    print("toplam: ana yasak", sum(r["main_wrong"] for r in out), "unv aynı pivot", sum(r["unv_same"] for r in out),
          "unv aynı uç", sum(r["unv_span"] for r in out), "uyarılı", sum(r["unv_span_flag"] for r in out))


def timing_one(src, start, length, flag):
    doc = json.loads((HERE / "req" / f"{src}.json").read_text())
    req = doc["request"] | {"include_unverified": flag == "1"}
    if start != "-":
        rows = req["candles"]
        req["selection"] = {"start": rows[int(start)]["timestamp"], "end": rows[int(start) + int(length) - 1]["timestamp"]}
    t = time.perf_counter()
    resp = service.run_analysis(AnalyzeRequest.model_validate(req))
    print(json.dumps([round(time.perf_counter() - t, 1), resp.pivot_scale, resp.total_valid_counts,
                      getattr(resp, "variants_truncated", None),  # None: an engine before 1.15
                      resp.total_unverified_counts, resp.unverified_truncated]))


def timing():
    jobs = [(src, start, length, flag) for src, start, length in TIMING for flag in ("0", "1")]

    def go(job):
        src, start, length, flag = job
        args = [src, "-" if start is None else str(start), "-" if length is None else str(length), flag]
        try:
            done = subprocess.run([sys.executable, __file__, "timing-one", *args], capture_output=True, text=True,
                                  timeout=TIMEOUT_S, check=True)
            return job, json.loads(done.stdout.strip().splitlines()[-1])
        except subprocess.TimeoutExpired:
            return job, None

    with ThreadPoolExecutor(2) as ex:  # two at a time: four share the CPU and slow each other
        out = list(ex.map(go, jobs))
    print("| istek | include_unverified | sn | N | ana liste | variants_truncated | unverified grup | kesik |")
    for (src, start, length, flag), r in out:
        name = src.replace("long__", "").replace(".off", "") + (f" {start}+{length}" if start else "")
        cells = [f"bitmedi (>{TIMEOUT_S})"] if r is None else r
        print(f"| {name} | {'açık' if flag == '1' else 'kapalı'} | " + " | ".join(map(str, cells)) + " |")
    secs = [r[0] for _, r in out if r]
    print("en çok", max(secs) if secs else None, "medyan", statistics.median(secs) if secs else None,
          "60 sn'yi aşan:", [j for j, r in out if r is None or r[0] > 60])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "timing-one":
        timing_one(*sys.argv[2:])
    else:
        {"labels": labels, "fixtures": fixtures, "timing": timing}[sys.argv[1]]()
