"""P38 B: options for an upper bound on the equal-wick variants (R-PIV-2). Not for main.

    P37_WORK=DIR python scripts/experiments/p38_variants.py dist|probe|run|timing|report

The options exist only here: they replace ``resolve_tie_variants`` as ``analyze_pivots`` sees it.
  V0        today: every choice (Cartesian product of the tie runs)
  V1-K      the first K choices in the product's order (K = 64, 256, 1024)
  V2-ilk    one variant: the first member of every tie run (what _sanitize_ties does on the
            verifying scales); V2-son: the last member
  V3        only the first and the last member of every run (product of those)
  V4-B      every choice, lazily, until B new span computations (VariantCache) are spent;
            variants_truncated is recorded
  V5        V3, then at most 256 choices
  V6        every choice when there are at most 1024, otherwise V2-ilk (and the flag)
``run`` writes DIR/p38b/<option>/<case>.json; ``report`` prints the tables (docs/gates/P38_olcum.md).
"""

import hashlib
import json
import math
import random
import statistics
import subprocess
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import islice, product
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import p37_measure as m

from elliottlens.api import selection, service
from elliottlens.api.models import AnalyzeRequest
from elliottlens.labels.types import label_structures
from elliottlens.parser import decision
from elliottlens.parser.candidates import resolve_tie_variants
from elliottlens.parser.recursive import without_outside_bars
from elliottlens.parser.variant_cache import VariantCache

OUT = m.HERE / "p38b"
LIMIT_S = 120
OPTIONS = ["V0", "V1-64", "V1-256", "V1-1024", "V2-ilk", "V2-son", "V3", "V4-200000", "V4-1000000", "V5", "V6"]
# Materializing more variants than this would exhaust the memory long before the time limit (one
# parse per variant takes milliseconds or more): such a request is recorded as not finished.
MATERIALIZE_LIMIT = 10**7


class TooMany(Exception):
    pass
TIMING = ["win__long__SOL5s__2000.off__1101__424", "win__long__SOL5s__2000.off__1527__393",
          "win__long__SOL5s__2000.off__315__427", "long__XRP5m__1000.off", "long__XRP5m__1000.low"]
STATE = {"steps": 0, "calls": []}


def runs_of(pivots):
    runs = []
    for p in pivots:
        if runs and runs[-1][0].kind == p.kind:
            runs[-1].append(p)
        else:
            runs.append([p])
    return runs


class Lazy:
    """V4: the product, parsed one variant after another while the budget lasts."""

    def __init__(self, runs, budget):
        self.runs, self.budget, self.last = runs, budget, None
        self.fixed = frozenset(r[0] for r in runs if len(r) == 1)
        self.total = math.prod(len(r) for r in runs)

    def __len__(self):
        return min(self.total, sys.maxsize)

    def __getitem__(self, i):
        assert i == -1
        return self.last

    def __iter__(self):
        start = STATE["steps"]
        for used, variant in enumerate(product(*self.runs), 1):
            if used > 1 and STATE["steps"] - start > self.budget:
                STATE["call"]["truncated"] = True
                break
            STATE["call"]["used"] = used
            self.last = variant
            yield variant


class Cache(VariantCache):
    """VariantCache that counts its real computations (the V4 step) and accepts ``Lazy``."""

    def __init__(self, variants):
        if isinstance(variants, Lazy):
            super().__init__([])
            self._fixed = variants.fixed
        else:
            super().__init__(variants)

    def _run(self, entry, compute):
        STATE["steps"] += 1
        return super()._run(entry, compute)


def install(option):
    """Make ``analyze_pivots`` expand the ties as ``option`` says."""

    def resolve(pivots):
        runs = runs_of(pivots)
        total = math.prod(len(r) for r in runs)
        call = {"pivots": len(pivots), "total": total, "used": total, "truncated": False}
        STATE["call"] = call
        STATE["calls"].append(call)
        if option.startswith("V4-"):
            return Lazy(runs, int(option[3:]))
        ends = math.prod(min(len(r), 2) for r in runs)
        if (option == "V0" and total > MATERIALIZE_LIMIT) or (option == "V3" and ends > MATERIALIZE_LIMIT):
            raise TooMany(f"{option}: {total:.3g} variants ({ends:.3g} with the run ends)")
        if option == "V0" or (option == "V6" and total <= 1024):
            out = resolve_tie_variants(pivots)
        elif option.startswith("V1-"):
            out = tuple(islice(product(*runs), int(option[3:])))
        elif option in ("V2-ilk", "V6"):
            out = (tuple(r[0] for r in runs),)
        elif option == "V2-son":
            out = (tuple(r[-1] for r in runs),)
        else:  # V3, V5 (V5 never materializes more than 256)
            ends_only = product(*[[r[0], r[-1]] if len(r) > 1 else r for r in runs])
            out = tuple(islice(ends_only, 256)) if option == "V5" else tuple(ends_only)
        call["used"], call["truncated"] = len(out), len(out) < total
        return tuple(tuple(v) for v in out)

    decision.resolve_tie_variants = resolve
    decision.VariantCache = Cache


def request_of(case, **extra):
    """A request of DIR/req, or ``win__<req>__<start>__<length>`` (a selection of a long request)."""
    if case.startswith("win__"):
        src, start, length = case[5:].rsplit("__", 2)
        doc = json.loads((m.HERE / "req" / f"{src}.json").read_text())
        rows = doc["request"]["candles"]
        start, length = int(start), int(length)
        return {"kind": "window"}, doc["request"] | extra | {
            "selection": {"start": rows[start]["timestamp"], "end": rows[start + length - 1]["timestamp"]}}
    doc = json.loads((m.HERE / "req" / f"{case}.json").read_text())
    return doc["meta"], doc["request"] | extra


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def case(option, name):
    """One case under ``option``: time, variants per call, digests, rank of the label count."""
    install(option)
    dest = OUT / option
    dest.mkdir(parents=True, exist_ok=True)
    if name == "fixtures":
        import contextlib
        import io
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            m.fixtures()
        rows = [line for line in buf.getvalue().splitlines() if "| ana |" in line]
        (dest / "fixtures.json").write_text(json.dumps({"rows": rows}), encoding="utf-8")
        return
    meta, req = request_of(name)
    out = {"case": name}
    t = time.perf_counter()
    try:
        resp, ranked, _, _ = m.run(AnalyzeRequest.model_validate(req))
    except TooMany as exc:
        out["toomany"] = str(exc)
    except selection.SelectionError as exc:  # the refused short selections
        out["error"] = repr(exc)[:200]
    else:
        body = json.loads(resp.model_dump_json())
        out |= {"seconds": round(time.perf_counter() - t, 2), "n": resp.pivot_scale, "total": resp.total_valid_counts,
                "counts": digest([body["status"], body["total_valid_counts"], body["ranked_counts"]]),
                "full": digest(body), "calls": STATE["calls"]}
        if meta.get("kind") == "label":
            out["near"], out["exact"] = m.rank_of(ranked, meta["gold"], label_structures(meta["structure"]))
            out["set"], out["structure"] = meta["set"], meta["structure"]
    (dest / f"{name}.json").write_text(json.dumps(out, default=str), encoding="utf-8")


def pool(jobs, workers):
    def go(job):
        option, name = job
        try:
            subprocess.run([sys.executable, __file__, "case", option, name], check=True, timeout=LIMIT_S,
                           capture_output=True)
        except subprocess.TimeoutExpired:
            (OUT / option).mkdir(parents=True, exist_ok=True)
            (OUT / option / f"{name}.json").write_text(json.dumps({"case": name, "timeout": LIMIT_S}))
        except subprocess.CalledProcessError as exc:
            (OUT / option / f"{name}.json").write_text(json.dumps({"case": name, "crash": exc.stderr.decode()[-500:]}))

    t = time.perf_counter()
    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(go, jobs))
    print("wall", round(time.perf_counter() - t))


def eq_cases():
    return (m.HERE / "eq49.txt").read_text().split()


def run():
    """The 49 equality requests (labels among them), the label requests, the fixtures; 4 at a time."""
    names = sorted(set(eq_cases()) | {p.stem for p in m.label_files()} | {"fixtures"})
    options = sys.argv[2:] or OPTIONS
    pool([(o, n) for o in options for n in names if n not in TIMING], 4)


def timing():
    """The timing cases, two at a time (four share the CPU and slow each other)."""
    options = sys.argv[2:] or OPTIONS
    pool([(o, n) for o in options for n in TIMING], 2)


# --- distribution ----------------------------------------------------------------------------


class Stop(Exception):
    pass


def dist_one(req):
    """Variant count per count scale of ``req`` (no parse)."""
    got = {}

    def structural(levels, **kw):
        lv = levels.structural()
        for s in lv.count_scales:
            pv = without_outside_bars(lv.hierarchy.at_scale(s))
            runs = runs_of(pv)
            got[s] = (len(pv), math.prod(len(r) for r in runs), runs)
        raise Stop

    service.structural_analysis = structural
    try:
        service.run_analysis(AnalyzeRequest.model_validate(req))
    except Stop:
        pass
    return got


def dist():
    jobs = []  # (group, tf, name, request)
    for p in sorted((m.HERE / "req").glob("*.json")):
        meta, req = request_of(p.stem)
        if meta["kind"] == "label" and meta["candles"] < selection.MIN_SELECTION_CANDLES:
            continue
        group = "etiket" if meta["kind"] == "label" else "uzun"
        jobs.append((group, req["timeframe"], p.stem, req))
    for src, length, start in m.windows(37, ["long__XRP5m__2000.off", "long__SOL5s__2000.off"]) + m.windows(
            38, ["long__XRP5m__2000.off"]):
        jobs.append(("gürültü P37", src[6:11], f"win__{src}__{start}__{length}",
                     request_of(f"win__{src}__{start}__{length}")[1]))
    rng = random.Random(39)
    for src in ("long__XRP5m__2000.off", "long__SOL5s__2000.off"):
        n = len(json.loads((m.HERE / "req" / f"{src}.json").read_text())["request"]["candles"])
        for _ in range(100):
            length = rng.randint(200, 500)
            start = rng.randint(20, n - 20 - length)
            jobs.append(("rastgele 200-500", src[6:11], f"win__{src}__{start}__{length}",
                         request_of(f"win__{src}__{start}__{length}")[1]))
    rows, worst = [], None
    for group, tf, name, req in jobs:
        for forced in (None, 2, 3, 4, 5):  # the range's own N, then every N of R-PIV-5's range rule
            got = dist_one(req | ({"pivot_scale": forced} if forced else {}))
            if not got:
                continue
            base = min(got)
            top = max(v[1] for v in got.values())
            rows.append((group, tf, "oto" if forced is None else forced, base, top, name))
            if worst is None or top > worst[0]:
                worst = (top, name, forced, got, req)
    table = defaultdict(list)
    for group, tf, forced, base, top, _ in rows:
        table[(group, tf, forced if forced == "oto" else f"N={forced}")].append(top)
    print("| küme | TF | N | istek | medyan | en çok | >10³ | >10⁴ | >10⁶ |")
    for key in sorted(table, key=str):
        v = table[key]
        print(f"| {key[0]} | {key[1]} | {key[2]} | {len(v)} | {fmt(statistics.median(v))} | {fmt(max(v))} | "
              f"{sum(x > 1e3 for x in v)} | {sum(x > 1e4 for x in v)} | {sum(x > 1e6 for x in v)} |")
    auto = [r for r in rows if r[2] == "oto"]
    print("oto N ile toplam:", len(auto), ">10³", sum(r[4] > 1e3 for r in auto), ">10⁴", sum(r[4] > 1e4 for r in auto),
          ">10⁶", sum(r[4] > 1e6 for r in auto))
    top, name, forced, got, req = worst
    print("\nen çok:", name, "N", forced, {s: (v[0], fmt(v[1])) for s, v in got.items()})
    scale = max(got, key=lambda s: got[s][1])
    runs = got[scale][2]
    print("ölçek", scale, "pivot", got[scale][0], "koşu sayısı", len(runs), "eşitli koşu boyları",
          dict(Counter(len(r) for r in runs if len(r) > 1)))
    rows_c = req["candles"]
    for r in sorted((r for r in runs if len(r) > 1), key=len, reverse=True)[:3]:
        print("  koşu", r[0].kind, "fiyat", r[0].price, [(p.index, rows_c[p.index]["timestamp"][11:19]) for p in r])
    first_runs = [r for r in runs if len(r) > 1][:6]
    print("  ilk eşitli koşular:", [(r[0].kind, r[0].price, [p.index for p in r]) for r in first_runs])
    prices = [float(c["high"]) for c in rows_c] + [float(c["low"]) for c in rows_c]
    print("  fiyat adımı (en küçük fark):", min(b - a for a, b in zip(sorted(set(prices)), sorted(set(prices))[1:])),
          "farklı fiyat:", len(set(prices)), "mum:", len(rows_c))


def fmt(x):
    return f"{x:.0f}" if x < 1e4 else f"{x:.1e}"


def probe():
    """V0 call statistics of a few cases (budget calibration for V4)."""
    for name in sys.argv[2:]:
        STATE["calls"].clear()
        STATE["steps"] = 0
        install("V0")
        t = time.perf_counter()
        service.run_analysis(AnalyzeRequest.model_validate(request_of(name)[1]))
        print(name, round(time.perf_counter() - t, 1), "steps", STATE["steps"], STATE["calls"])


# --- report ----------------------------------------------------------------------------------


def load(option):
    return {p.stem: json.loads(p.read_text()) for p in (OUT / option).glob("*.json")}


def report():
    base = load("V0")
    removed = m.REMOVED
    print("| seçenek | 49'da sayım/puan/sıra aynı | 49'da tam yanıt aynı | farklı istekler | kesilen istek (49) | "
          "ana listede çizili (güncel / P31; alt mumsuz, alt mumlu) | fikstür yasak (ana) | "
          + " | ".join(t.replace("win__long__", "").replace(".off", "") for t in TIMING) + " |")
    for option in OPTIONS:
        got = load(option)
        same = full = 0
        diff, cut = [], 0
        for name in eq_cases():
            a, b = base.get(name, {}), got.get(name, {})
            if "counts" in a and "counts" in b:
                same += a["counts"] == b["counts"]
                full += a["full"] == b["full"]
                if a["counts"] != b["counts"]:
                    diff.append(f"{name[:40]} {a['total']}→{b['total']}")
            cut += any(c["truncated"] for c in b.get("calls", []))
        found = []
        for st in ("labels", "P31"):
            for low in (".off", ".low"):
                hits = [(n.split("__")[1][:12], v["near"]) for n, v in got.items()
                        if v.get("set") == st and n.endswith(low) and removed not in n and v.get("near")]
                found.append(str(len(hits)) + (f" {hits}" if hits else ""))
        fx = got.get("fixtures", {}).get("rows", [])
        bad = sum(int(r.split("|")[5].split()[0]) for r in fx) if fx else "?"
        times = []
        for t in TIMING:
            v = got.get(t, {})
            times.append("bitmedi" if "timeout" in v else "bitmedi (>10⁷ varyant)" if "toomany" in v
                         else (f"{v['seconds']} sn" if "seconds" in v else "?")
                         + (" kesik" if any(c["truncated"] for c in v.get("calls", [])) else ""))
        print(f"| {option} | {same}/49 | {full}/49 | {'; '.join(diff) or '–'} | {cut} | {' / '.join(found)} | {bad} | "
              + " | ".join(times) + " |")
    for option in OPTIONS:
        for name, v in sorted(load(option).items()):
            if "crash" in v:
                print("CRASH", option, name, v["crash"][-300:])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1]
    if cmd == "case":
        case(sys.argv[2], sys.argv[3])
    else:
        {"dist": dist, "probe": probe, "run": run, "timing": timing, "report": report}[cmd]()
