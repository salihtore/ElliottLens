"""P37.2 measurement: the include_unverified list (labels, fixtures, noise, time). Not for main.

    P37_WORK=DIR python scripts/experiments/p37_measure.py labels|fixtures|noise|timing

DIR/req/*.json are the range requests built for P36 (label ranges cur__/P31__ with .off/.low,
long selections long__XRP5m__*/long__SOL5s__*). SOL 15m c1 is left out of both label sets
(P37.0). Engine = the repo's src. Results are printed as markdown tables (docs/gates/P37.md).
"""

import json
import os
import random
import re
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

HERE = Path(os.environ["P37_WORK"])
REPO = Path(__file__).resolve().parent.parent.parent
NOISE_TIMEOUT_S = 150
MOD = HERE / "label_range_copy.py"
if not MOD.exists():
    text = subprocess.run(["git", "-C", str(REPO), "show", "exp/label-range:scripts/experiments/label_range.py"],
                          capture_output=True, check=True).stdout.decode("utf-8")
    MOD.write_text(text.replace("ROOT = Path(__file__).resolve().parent.parent.parent", f'ROOT = Path("{REPO.as_posix()}")'),
                   encoding="utf-8")
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(HERE))
import label_range_copy as lr

from elliottlens.api import selection, service
from elliottlens.api.models import AnalyzeRequest
from elliottlens.labels.compare import BAR_TOLERANCE
from elliottlens.labels.types import label_structures
from elliottlens.parser.near_miss import evaluate_pattern

REMOVED = "SOLUSDT_15m_20261203T1330Z_20261207T0115Z__c1"
P37_DIR = REPO / "data" / "labels_snapshots" / "P37"
cap = {}
STORE: list = []
HEAD: list = []
LIST = "ana"
_assemble = service.assemble_analysis


def assemble(request, series, levels, structure):
    cap.update(series=series, levels=levels, structure=structure)
    return _assemble(request, series, levels, structure)


service.assemble_analysis = assemble


def run(request):
    """Response, all ranked counts, all ranked unverified candidates, seconds."""
    t = time.perf_counter()
    resp = service.run_analysis(request)
    sec = time.perf_counter() - t
    s = cap["structure"]
    ranked = service.rank_parsed(cap["series"], cap["levels"], s.outcome, mode=s.mode, top_k=None)
    unv = service.rank_unverified(cap["series"], cap["levels"], s, top_k=None)
    return resp, ranked.ranked_counts, unv, sec


def rank_of(items, gold, structures):
    """First rank whose structure fits and whose pivots are all within BAR_TOLERANCE (and exact)."""
    near = exact = None
    for i, rc in enumerate(items, 1):
        bars = rc.count.pivot_indices
        if rc.count.structure in structures and len(bars) == len(gold):
            off = max(abs(a - b) for a, b in zip(bars, gold))
            exact = exact or (i if off == 0 else None)
            near = near or (i if off <= BAR_TOLERANCE else None)
    return near, exact


def block(gold, kinds, structures):
    """First obstacle of a label count found in neither list (P36 wording)."""
    levels = cap["levels"]
    keys = set(zip(gold, kinds))
    scales = {s: lr.without_outside_bars(levels.hierarchy.at_scale(s)) for s in levels.count_scales}
    holding = [s for s in levels.count_scales if keys <= {(p.index, p.kind) for p in scales[s]}]
    if not holding:
        return "pivot ölçekte yok", []
    reach = [s for s in holding if gold[-1] in [p.index for p in scales[s][-2:]]]
    if not reach:
        return "bitiş son iki pivotta değil", []
    opts = []
    for s in reach:
        for st in structures:
            got = evaluate_pattern(levels.pivots_by_scale, scale=s, structure=st, bars=gold, max_depth=2,
                                   lower_verifier=levels.lower_verifier(2)).violations
            opts.append((len(got), s, [lr._rule(v) for v in got]))
    _, _, rules = min(opts)
    if rules and all(r.startswith("R-FRC-3") for r in rules):
        return "yalnız R-FRC-3 ama listede yok", rules
    return (re.sub(r" \(.*", "", rules[0]) if rules else "ihlal yok, aramada dönmedi"), rules


def label(path):
    doc = json.loads(path.read_text())
    m = doc["meta"]
    row = {"case": path.stem, "set": m["set"], "low": path.stem.endswith(".low"), "candles": m["candles"],
           "structure": m["structure"]}
    if m["candles"] < selection.MIN_SELECTION_CANDLES:
        return row | {"refused": True}
    resp, ranked, unv, sec = run(AnalyzeRequest.model_validate(doc["request"] | {"include_unverified": True}))
    structures = label_structures(m["structure"])
    near, exact = rank_of(ranked, m["gold"], structures)
    unear, uexact = rank_of([rc for rc, _ in unv], m["gold"], structures)
    row |= {"n": resp.pivot_scale, "seconds": round(sec, 2), "total": len(ranked), "near": near, "exact": exact,
            "unv_total": len(unv), "unv_near": unear, "unv_exact": uexact, "truncated": resp.unverified_truncated}
    if unear:
        item = unv[unear - 1][1]
        reasons = {leg.start_bar: leg.reason for leg in service.explain_legs(
            item, cap["structure"].pivots_by_scale, cap["levels"].lower_verifier(2))}
        row["unv_reasons"] = [reasons.get(leg.start_bar) for leg in item.candidate.legs if not leg.verified]
    if near is None and unear is None:
        row["block"], row["rules"] = block(m["gold"], m["kinds"], structures)
    return row


def label_files():
    files = sorted(p for p in (HERE / "req").glob("*.json")
                   if p.name.startswith(("cur__", "P31__")) and REMOVED not in p.name)
    # The current set is the P37 snapshot: same label files, one request per count and condition.
    per_file = Counter(re.sub(r"__c\d+\.(low|off)$", "", p.stem)[5:].replace("(1)", " (1)")
                       for p in files if p.stem.startswith("cur__") and p.stem.endswith(".off"))
    snapshot = {p.stem: len(json.loads(p.read_text(encoding="utf-8"))["counts"])
                for p in P37_DIR.glob("*.json")}
    assert per_file == snapshot, (per_file, snapshot)
    return files


def labels():
    files = label_files()
    with ProcessPoolExecutor(4) as ex:
        rows = list(ex.map(label, files))
    (HERE / "p37_labels.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    print("| küme | alt mum | sayım | analiz | ana listede (±2) | ana #1 | unverified'da (±2) | unverified #1 / ilk 10 | hiçbirinde |")
    for name in ("labels", "P31"):
        for low in (False, True):
            r = [x for x in rows if x["set"] == name and x["low"] == low]
            ran = [x for x in r if "refused" not in x]
            near = [x["near"] for x in ran if x["near"]]
            un = [x["unv_near"] for x in ran if x["unv_near"]]
            print(f"| {name} | {'var' if low else 'yok'} | {len(r)} | {len(ran)} | {len(near)} | {near.count(1)} | "
                  f"{len(un)} | {un.count(1)} / {sum(v <= 10 for v in un)} | {sum(1 for x in ran if 'block' in x)} |")
    for x in rows:
        if "refused" in x:
            print("  ", x["case"][:70], "reddedildi", x["candles"])
            continue
        print("  ", x["case"][:70], x["structure"], x["candles"], f"N={x['n']}", f"ana={x['near']}/{x['total']}",
              f"unv={x['unv_near']}/{x['unv_total']}{' kesik' if x['truncated'] else ''}",
              x.get("unv_reasons") or "", x.get("block") or "", x.get("rules") or [])


def fixtures():
    """Forbidden structures of the invalid-expected fixtures in either list (range analysis)."""
    def analyse(whole, first, last, cond, margin="N"):
        rows = [{"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
                 "close": c.close, "volume": c.volume} for c in whole.candles]
        resp, ranked, unv, _ = run(AnalyzeRequest.model_validate({
            "candles": rows, "check_gaps": False, "include_unverified": True,
            "selection": {"start": rows[first]["timestamp"], "end": rows[last]["timestamp"]}}))
        part = lr.Part(resp.pivot_scale, cap["series"], first, cap["levels"])
        items = ranked if LIST == "ana" else [rc for rc, _ in unv]
        STORE.append((Counter(rc.count.structure.value for rc in items
                              if (rc.count.pivot_indices[0] + first, rc.count.pivot_indices[-1] + first) == (first, last)
                              or margin == "0"), len(items)))
        return [part], [lr.Found((), tuple(b + first for b in rc.count.pivot_indices), rc) for rc in items], len(items)

    def show(*args, **kw):
        line = " ".join(str(a) for a in args)
        if not line.startswith(" "):
            HEAD[:] = [line.split(":")[0], set(re.findall(r"'(\w+)'", line.split("needs")[0]))]
            return
        span, total = STORE[-1]
        name, wrong = HEAD
        bad = {s: span[s] for s in sorted(wrong) if span[s]}
        same = re.search(r"same pivots=(\[.*?\])", line).group(1)
        print(f"| {name} | {LIST} | {total} | {sum(span.values())} | {sum(bad.values())} {bad or ''} | {same} |")

    global LIST
    lr.analyse = analyse
    lr.print = show
    print("| fikstür | liste | aday | aynı uçta | yasak yapı aynı uçta | yasak yapı aynı pivotlarda |")
    for LIST in ("ana", "unverified"):
        lr.CONDITIONS = {LIST: ("a", "N1")}
        lr.fixtures()


def noise_one(src, length, start, flag):
    """One window, printed as JSON (run in its own process: some windows never finish)."""
    doc = json.loads((HERE / "req" / f"{src}.json").read_text())
    rows = doc["request"]["candles"]
    req = doc["request"] | {
        "selection": {"start": rows[start]["timestamp"], "end": rows[start + length - 1]["timestamp"]},
        "include_unverified": flag,
    }
    t = time.perf_counter()  # totals only: the response's own top_k ranking, no full ranking
    resp = service.run_analysis(AnalyzeRequest.model_validate(req))
    print(json.dumps([resp.pivot_scale, resp.total_valid_counts, resp.total_unverified_counts,
                      resp.unverified_truncated, round(time.perf_counter() - t, 1)]))


def windows(seed, sources):
    rng = random.Random(seed)
    jobs = []
    for _ in range(5 if seed == 37 else 3):
        src = rng.choice(sources)
        n = len(json.loads((HERE / "req" / f"{src}.json").read_text())["request"]["candles"])
        length = rng.randint(200, 500)
        jobs.append((src, length, rng.randint(20, n - 20 - length)))
    return jobs


def noise():
    """Five random 200-500 candle selections (seed 37), three more on XRP 5m (seed 38)."""
    jobs = windows(37, ["long__XRP5m__2000.off", "long__SOL5s__2000.off"]) + windows(38, ["long__XRP5m__2000.off"])

    def go(job):
        out = []
        for flag in ("0", "1"):
            try:
                done = subprocess.run([sys.executable, __file__, "noise-one", *map(str, job), flag], capture_output=True,
                                      text=True, timeout=NOISE_TIMEOUT_S, check=True)
                out.append(json.loads(done.stdout.strip().splitlines()[-1]))
            except subprocess.TimeoutExpired:
                out.append(None)
        return job, out

    with ThreadPoolExecutor(4) as ex:
        results = list(ex.map(go, jobs))
    print("| kaynak | başlangıç | mum | N | ana liste | unverified | kesik | sn (kapalı / açık) |")
    for (src, length, start), (off, on) in results:
        if on is None:
            print(f"| {src} | {start} | {length} | – | – | – | – | > {NOISE_TIMEOUT_S} / > {NOISE_TIMEOUT_S} |"
                  if off is None else f"| {src} | {start} | {length} | {off[0]} | {off[1]} | – | – | {off[4]} / > {NOISE_TIMEOUT_S} |")
        else:
            print(f"| {src} | {start} | {length} | {on[0]} | {on[1]} | {on[2]} | {on[3]} | {off and off[4]} / {on[4]} |")


def timing_one(args):
    name, flag = args
    doc = json.loads((HERE / "req" / f"{name}.json").read_text())
    req = AnalyzeRequest.model_validate(doc["request"] | {"include_unverified": flag})
    t = time.perf_counter()
    resp = service.run_analysis(req)
    return name, flag, round(time.perf_counter() - t, 1), resp.total_valid_counts, resp.total_unverified_counts, \
        resp.unverified_truncated


def timing():
    jobs = [(f"long__XRP5m__{n}.{c}", f) for n in (500, 1000) for c in ("off", "low") for f in (False, True)]
    # Two at a time: four parallel runs share the CPU and slow every one of them.
    with ProcessPoolExecutor(2) as ex:
        out = list(ex.map(timing_one, jobs))
    print("| istek | include_unverified | sn | ana liste | unverified | kesik |")
    for r in out:
        print("| " + " | ".join(str(v) for v in r) + " |")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1] == "noise-one":
        noise_one(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5] == "1")
    else:
        {"labels": labels, "fixtures": fixtures, "noise": noise, "timing": timing}[sys.argv[1]]()
