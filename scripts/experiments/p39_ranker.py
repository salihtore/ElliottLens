"""P39: can a ranker learn, from the drawn labels, to put the user's count first? Not for main.

    P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py collect
    P39_WORK=DIR .venv312/Scripts/python.exe scripts/experiments/p39_ranker.py table <name>|all

``collect`` runs the engine (the repo's src, unchanged) on every label range and on the 13
invalid-expected fixtures and writes DIR/pools.json. ``table`` reads it (running ``collect``
first when it is missing) and prints one markdown table of docs/gates/P39_fizibilite.md:
coverage, loo, symbol, curve, fixtures, features, lambda (``all`` prints every table).

Groups: one label count (P37 snapshot and P31_tam, SOL 15m c1 left out) = its own first..last
pivot as a range selection (20 margin candles), without and with its lower candles; counts
under ``MIN_SELECTION_CANDLES`` are refused by the range mode and are not groups.
Pool of a group: every valid count (main list, its order) then every candidate whose only
obstacle is R-FRC-3 (the P37 ``include_unverified`` path: price rules only, inner structure
not required), at most ``POOL_LIMIT`` by score. A candidate is the label when its structure is
one the label may mean and every pivot is within ``BAR_TOLERANCE`` (2) candles.

Models are pure Python (no numpy/scikit-learn in .venv312, no network for packages):
L2 logistic regression fitted by Newton's method, pointwise and pairwise.
"""

from __future__ import annotations

import json
import math
import operator
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "src"))

PAY = 20  # margin candles around a label range (same as the P36-P38 requests)
POOL_LIMIT = 200
SEED = 39
LAMBDA = 1.0  # L2 strength on standardized features, fixed before looking at results
CURVE_SIZES = (5, 10, 15)
CURVE_REPEATS = 30
SETS = (("cur", "data/labels_snapshots/P37"), ("P31", "data/labels_snapshots/P31_tam"))
REMOVED = ("SOLUSDT_15m_20261203T1330Z_20261207T0115Z", "c1")  # P37.0 human decision
REASONS = ("LEG_TOO_SHORT", "NO_INNER_PIVOT", "OUTSIDE_BAR", "INNER_COUNT_NOT_VERIFIED")
STRUCTURES = ("impulse", "diagonal", "zigzag", "flat", "triangle", "double_zigzag", "triple_zigzag",
              "double_combo", "triple_combo")
TF_MINUTES = {"s": 1 / 60, "m": 1.0, "h": 60.0, "d": 1440.0}
RATIO_CLIP = 3.0  # |log ratio| cap

# One line per feature (the report copies these).
FEATURES: dict[str, str] = {
    "score_total": "motorun bileşik puanı (0-1)",
    "score_fib": "Fibonacci oran puanı",
    "score_alt": "değişim (alternation) puanı",
    "score_time": "süre oranı puanı",
    "truncated_c": "kısa kalan C sayısı (R-ZZ-3)",
    "diagonal_shape": "genişlemeyen diyagonal payı (G-DIA-2)",
    "flat_marks": "flat uyarıları toplamı (G-FLT-2/3/4)",
    **{f"is_{s}": f"yapı türü = {s}" for s in STRUCTURES},
    "legs": "bacak sayısı (3 ya da 5)",
    "log_n": "aralık ölçeği N (log)",
    "scale_rel": "adayın pivot ölçeği / N",
    "log_span": "adayın kapsadığı mum sayısı (log)",
    "span_frac": "kapsam / seçim uzunluğu",
    "at_start": "ilk pivot seçimin başında (±2 mum)",
    "at_end": "son pivot seçimin sonunda (±2 mum)",
    "r21": "log(2. dalga / 1. dalga) fiyat",
    "r31": "log(3 / 1) fiyat",
    "r43": "log(4 / 3) fiyat",
    "r51": "log(5 / 1) fiyat",
    "r53": "log(5 / 3) fiyat",
    "rCA": "log(C / A) fiyat (3 bacaklı)",
    "rBA": "log(B / A) fiyat (3 bacaklı)",
    "t21": "log(2 / 1) süre",
    "t31": "log(3 / 1) süre",
    "t43": "log(4 / 3) süre",
    "t51": "log(5 / 1) süre",
    "t53": "log(5 / 3) süre",
    "tCA": "log(C / A) süre",
    "tBA": "log(B / A) süre",
    "retr_max": "bacakların içindeki en büyük geri çekilme, bacağın payı (en büyüğü)",
    "retr_mean": "aynı geri çekilme, bacakların ortalaması",
    "retr_trend": "yön bacaklarında (1-3-5 ya da A-C) en büyük iç geri çekilme",
    "unverified_legs": "iç yapısı doğrulanamayan bacak sayısı",
    **{f"why_{r}": f"doğrulanamama nedeni {r} olan bacak sayısı" for r in REASONS},
    "verified": "ana listede (iç yapı doğrulandı)",
    "invalidated": "invalidated_by_price",
    "log_tf": "zaman dilimi, dakika (log)",
    "has_lower": "istekte alt zaman dilimi mumları var",
}
SPAN_FEATURES = ("span_frac", "at_start", "at_end")


# --------------------------------------------------------------------------- pure helpers


def tf_minutes(tf: str) -> float:
    """``"5m"`` -> 5.0, ``"1s"`` -> 1/60, ``"1h"`` -> 60.0."""
    m = re.fullmatch(r"(\d+)([smhd])", tf)
    if m is None:
        raise ValueError(tf)
    return int(m.group(1)) * TF_MINUTES[m.group(2)]


def log_ratio(a: float, b: float) -> float:
    """log(a / b), clipped to ±RATIO_CLIP; 0 when either is not positive."""
    if a <= 0 or b <= 0:
        return 0.0
    return max(-RATIO_CLIP, min(RATIO_CLIP, math.log(a / b)))


def inner_retracement(highs: Sequence[float], lows: Sequence[float], a: int, b: int,
                      start: float, end: float) -> float:
    """Deepest pullback inside the leg a..b (wicks, R-MEAS-1), as a share of the leg's length.

    Up leg: the largest drop from the running high (from ``start``) to a later low, candles
    a+1..b-1 (the pivot candles' own other wick is ambiguous in time and left out). Down leg:
    mirrored. Clipped to [0, 2].
    """
    length = abs(end - start)
    if length == 0 or b - a < 2:
        return 0.0
    worst, up = 0.0, end > start
    extreme = start
    for i in range(a + 1, b):
        if up:
            worst = max(worst, extreme - lows[i])
            extreme = max(extreme, highs[i])
        else:
            worst = max(worst, highs[i] - extreme)
            extreme = min(extreme, lows[i])
    return max(0.0, min(2.0, worst / length))


def wave_features(bars: Sequence[int], prices: Sequence[float], highs: Sequence[float],
                  lows: Sequence[float]) -> dict[str, float]:
    """Length and duration ratios and inner retracements of a count's legs."""
    legs = [abs(b - a) for a, b in pairwise(prices)]
    times = [max(1, b - a) for a, b in pairwise(bars)]
    out = {k: 0.0 for k in ("r21", "r31", "r43", "r51", "r53", "rCA", "rBA",
                            "t21", "t31", "t43", "t51", "t53", "tCA", "tBA")}
    if len(legs) == 5:
        for name, (i, j) in {"21": (1, 0), "31": (2, 0), "43": (3, 2), "51": (4, 0), "53": (4, 2)}.items():
            out["r" + name] = log_ratio(legs[i], legs[j])
            out["t" + name] = log_ratio(times[i], times[j])
    elif len(legs) == 3:
        for name, (i, j) in {"CA": (2, 0), "BA": (1, 0)}.items():
            out["r" + name] = log_ratio(legs[i], legs[j])
            out["t" + name] = log_ratio(times[i], times[j])
    retr = [inner_retracement(highs, lows, a, b, pa, pb)
            for a, b, pa, pb in zip(bars, bars[1:], prices, prices[1:])]
    out["retr_max"] = max(retr) if retr else 0.0
    out["retr_mean"] = sum(retr) / len(retr) if retr else 0.0
    out["retr_trend"] = max(retr[0::2]) if retr else 0.0
    return out


def first_hit(order: Sequence[int], positives: set[int]) -> int | None:
    """1-based rank of the first positive candidate in ``order`` (candidate indices)."""
    for rank, i in enumerate(order, 1):
        if i in positives:
            return rank
    return None


def solve(a: list[list[float]], b: list[float]) -> list[float]:
    """Gaussian elimination with partial pivoting (small dense systems)."""
    n = len(b)
    m = [row[:] + [b[i]] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        m[c], m[p] = m[p], m[c]
        piv = m[c][c]
        if abs(piv) < 1e-12:
            continue
        for r in range(c + 1, n):
            f = m[r][c] / piv
            if f:
                row_r, row_c = m[r], m[c]
                for k in range(c, n + 1):
                    row_r[k] -= f * row_c[k]
    x = [0.0] * n
    for c in range(n - 1, -1, -1):
        s = m[c][n] - sum(m[c][k] * x[k] for k in range(c + 1, n))
        x[c] = s / m[c][c] if abs(m[c][c]) >= 1e-12 else 0.0
    return x


def _sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))


def fit_logistic(rows: Sequence[Sequence[float]], ys: Sequence[int], ws: Sequence[float], lam: float,
                 *, intercept: bool, iters: int = 25) -> list[float]:
    """Weighted L2 logistic regression by damped Newton steps; the intercept is not penalized.

    Returns the coefficients (``[bias, *beta]`` with ``intercept``).
    """
    xs = [[1.0, *r] for r in rows] if intercept else [list(r) for r in rows]
    d = len(xs[0])
    cols = [[x[j] for x in xs] for j in range(d)]
    pen = [0.0 if (intercept and j == 0) else lam for j in range(d)]
    beta = [0.0] * d

    def loss(bt: list[float]) -> float:
        total = 0.0
        for x, y, w in zip(xs, ys, ws):
            z = sum(map(operator.mul, x, bt))
            total += w * (math.log1p(math.exp(-abs(z))) + max(z, 0) - y * z)
        return total + 0.5 * sum(p * v * v for p, v in zip(pen, bt))

    current = loss(beta)
    for _ in range(iters):
        ps = [_sigmoid(sum(map(operator.mul, x, beta))) for x in xs]
        resid = [w * (p - y) for p, y, w in zip(ps, ys, ws)]
        s = [w * p * (1 - p) for p, w in zip(ps, ws)]
        grad = [sum(map(operator.mul, resid, cols[j])) + pen[j] * beta[j] for j in range(d)]
        h = [[0.0] * d for _ in range(d)]
        for j in range(d):
            sx = list(map(operator.mul, s, cols[j]))
            for k in range(j, d):
                h[j][k] = h[k][j] = sum(map(operator.mul, sx, cols[k]))
            h[j][j] += pen[j] + 1e-9
        step = solve(h, grad)
        t = 1.0
        while t > 1e-4:
            cand = [b - t * g for b, g in zip(beta, step)]
            new = loss(cand)
            if new <= current:
                break
            t /= 2
        else:
            break
        done = current - new < 1e-8 * max(1.0, abs(current))
        beta, current = cand, new
        if done:
            break
    return beta


# --------------------------------------------------------------------------- collect


def _rows(candles: Sequence[Any]) -> list[dict[str, Any]]:
    return [{"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
             "close": c.close, "volume": c.volume} for c in candles]


def label_jobs() -> list[dict[str, Any]]:
    """One job per label count and condition (same requests as the P37 measurement)."""
    from elliottlens.api import selection
    from elliottlens.labels.goldset import discover_label_set

    jobs = []
    for set_name, folder in SETS:
        for entry in discover_label_set(REPO / folder).entries:
            f = entry.label_file
            if f is None:
                continue
            for c in f.counts:
                if (f.path.stem, c.id) == REMOVED:
                    continue
                s = f.candles_of(c)
                candles = s.candles
                bars = [p.bar for p in c.pivots]
                first, last = bars[0], bars[-1]
                if last - first + 1 < selection.MIN_SELECTION_CANDLES:
                    continue
                tf = s.timeframe or c.interval or f.interval
                b, e = max(0, first - PAY), min(len(candles), last + PAY + 1)
                body = {"symbol": f.symbol, "timeframe": tf, "candles": _rows(candles[b:e]), "top_k": 10,
                        "include_unverified": True,
                        "selection": {"start": candles[first].timestamp.isoformat(),
                                      "end": candles[last].timestamp.isoformat()}}
                meta = {"set": set_name, "file": f.path.stem, "count": c.id, "symbol": f.symbol, "tf": tf,
                        "structure": c.root_structure, "gold": [x - first for x in bars],
                        "identity": f"{f.symbol}|" + ",".join(candles[x].timestamp.isoformat() for x in bars)}
                jobs.append({"meta": meta | {"lower": False}, "request": body})
                lo = f.lower_of(c)
                if lo is not None:
                    st, t = candles[first].timestamp, candles[min(last + 1, len(candles) - 1)].timestamp
                    part = [x for x in lo.series.candles
                            if st <= x.timestamp and (x.timestamp < t or last == len(candles) - 1)]
                    if part:
                        jobs.append({"meta": meta | {"lower": True},
                                     "request": body | {"lower_interval": lo.interval, "lower_candles": _rows(part)}})
    return jobs


_CAP: dict[str, Any] = {}


def _spy_install() -> None:
    from elliottlens.api import service

    if getattr(service, "_p39_spy", False):
        return
    original = service.assemble_analysis

    def spy(request: Any, series: Any, levels: Any, structure: Any) -> Any:
        _CAP.update(series=series, levels=levels, structure=structure)
        return original(request, series, levels, structure)

    service.assemble_analysis = spy
    service._p39_spy = True


def pool_of(request: dict[str, Any], gold: Sequence[int] | None, structures: set[str],
            tf: str, has_lower: bool) -> dict[str, Any]:
    """Run the engine on ``request`` and describe every candidate of its pool."""
    from elliottlens.api import service
    from elliottlens.api.models import AnalyzeRequest
    from elliottlens.labels.compare import BAR_TOLERANCE

    _spy_install()
    resp = service.run_analysis(AnalyzeRequest.model_validate(request))
    series, levels, st = _CAP["series"], _CAP["levels"], _CAP["structure"]
    main = service.rank_parsed(series, levels, st.outcome, mode=st.mode, top_k=None).ranked_counts
    unv = service.rank_unverified(series, levels, st, top_k=None)
    items: list[tuple[Any, Any]] = [(rc, None) for rc in main] + list(unv)
    raw = len(items)
    if raw > POOL_LIMIT:
        # The main list is the product's answer and is always kept; the unverified candidates
        # fill the rest by score (best first), then the engine's order is restored.
        room = max(0, POOL_LIMIT - len(main))
        keep = sorted(range(len(main), raw), key=lambda i: (-items[i][0].score_breakdown.total, i))[:room]
        items = items[: len(main)] + [items[i] for i in sorted(keep)]
    candles = series.candles
    highs, lows = [c.high for c in candles], [c.low for c in candles]
    sel_len = len(candles)
    by_scale = st.pivots_by_scale
    scales = sorted(st.levels.count_scales)
    verifier = st.levels.lower_verifier(st.max_depth)
    n = resp.pivot_scale

    def is_label(kind: str, bars: Sequence[int]) -> bool:
        return (gold is not None and kind in structures and len(bars) == len(gold)
                and max(abs(a - b) for a, b in zip(bars, gold)) <= BAR_TOLERANCE)

    in_main = next((i for i, rc in enumerate(main, 1)
                    if is_label(rc.count.structure.value, rc.count.pivot_indices)), None)
    in_unv = next((i for i, (rc, _) in enumerate(unv, 1)
                   if is_label(rc.count.structure.value, rc.count.pivot_indices)), None)
    cands = []
    for rc, item in items:
        bars = list(rc.count.pivot_indices)
        kind = rc.count.structure.value
        if item is not None:
            scale = item.scale
        else:
            scale = next((s for s in scales if set(bars) <= {p.index for p in by_scale[s]}), scales[0])
        piv = {p.index: p for p in by_scale.get(scale, ())}
        prices = [piv[b].price if b in piv else (highs[b] + lows[b]) / 2 for b in bars]
        sb = rc.score_breakdown
        why = Counter()
        if item is not None:
            for leg in service.explain_legs(item, by_scale, verifier):
                why[leg.reason] += 1
        f: dict[str, float] = {
            "score_total": sb.total, "score_fib": sb.fibonacci, "score_alt": sb.alternation,
            "score_time": sb.time_ratio, "truncated_c": sb.truncated_c_count, "diagonal_shape": sb.diagonal_shape,
            "flat_marks": sb.flat_b_over_max_count + sb.flat_triple_leg_count + sb.flat_shallow_b_count,
            **{f"is_{s}": float(kind == s) for s in STRUCTURES},
            "legs": len(bars) - 1, "log_n": math.log(n), "scale_rel": scale / n,
            "log_span": math.log(bars[-1] - bars[0] + 1), "span_frac": (bars[-1] - bars[0] + 1) / sel_len,
            "at_start": float(bars[0] <= BAR_TOLERANCE), "at_end": float(bars[-1] >= sel_len - 1 - BAR_TOLERANCE),
            **wave_features(bars, prices, highs, lows),
            "unverified_legs": 0 if item is None else item.unverified_legs,
            **{f"why_{r}": float(why[r]) for r in REASONS},
            "verified": float(item is None), "invalidated": float(rc.invalidated_by_price),
            "log_tf": math.log(tf_minutes(tf)), "has_lower": float(has_lower),
        }
        cands.append({"structure": kind, "bars": bars, "label": is_label(kind, bars), "f": f})
    return {"n": n, "selection": sel_len, "raw_pool": raw, "main": len(main), "unverified": len(unv),
            "truncated": raw > POOL_LIMIT, "search_truncated": bool(resp.unverified_truncated),
            "label_main_rank": in_main, "label_unv_rank": in_unv, "candidates": cands}


def run_label(job: dict[str, Any]) -> dict[str, Any]:
    from elliottlens.labels.types import label_structures

    m = job["meta"]
    structures = {s.value for s in label_structures(m["structure"])}
    return {"meta": m, **pool_of(job["request"], m["gold"], structures, m["tf"], m["lower"])}


def fixture_pools() -> list[dict[str, Any]]:
    """Pools of the 13 invalid-expected fixtures (exp/label-range harness, range mode, N1)."""
    text = subprocess.run(["git", "-C", str(REPO), "show", "exp/label-range:scripts/experiments/label_range.py"],
                          capture_output=True, check=True).stdout.decode("utf-8")
    work = Path(os.environ["P39_WORK"])
    mod = work / "label_range_copy.py"
    mod.write_text(text.replace("ROOT = Path(__file__).resolve().parent.parent.parent",
                                f'ROOT = Path("{REPO.as_posix()}")'), encoding="utf-8")
    sys.path.insert(0, str(work))
    import label_range_copy as lr

    out: list[dict[str, Any]] = []
    head: dict[str, Any] = {}

    def analyse(whole: Any, first: int, last: int, cond: Any, margin: str = "N") -> Any:
        rows = _rows(whole.candles)
        ends = sys._getframe(1).f_locals["ends"]
        req = {"candles": rows, "check_gaps": False, "include_unverified": True,
               "selection": {"start": rows[first]["timestamp"], "end": rows[last]["timestamp"]}}
        pool = pool_of(req, None, set(), "1m", False)
        out.append({"case": head["case"], "wrong": head["wrong"],
                    "ends": None if ends is None else [b - first for b in ends], **pool})
        return [], [], 0

    def show(*args: Any, **kw: Any) -> None:
        line = " ".join(str(a) for a in args)
        if not line.startswith(" "):
            head.clear()
            head.update(case=line.split(":")[0], wrong=re.findall(r"'(\w+)'", line.split("needs")[0]))

    lr.analyse, lr.print = analyse, show
    lr.CONDITIONS = {"x": ("a", "N1")}
    lr.fixtures()
    return out


def collect() -> None:
    work = Path(os.environ["P39_WORK"])
    work.mkdir(parents=True, exist_ok=True)
    jobs = label_jobs()
    with ProcessPoolExecutor(4) as ex:
        groups = list(ex.map(run_label, jobs))
    fixtures = fixture_pools()
    (work / "pools.json").write_text(json.dumps({"groups": groups, "fixtures": fixtures}), encoding="utf-8")
    print(len(groups), "label groups,", len(fixtures), "fixtures ->", work / "pools.json")


# --------------------------------------------------------------------------- models


def loo_key(g: dict[str, Any]) -> str:
    """A label for leave-one-out: symbol + first and last pivot time (versions of one drawing,
    e.g. P31 and current AVAX 1h c1 with other middle pivots, are left out together)."""
    sym, stamps = g["meta"]["identity"].split("|")
    parts = stamps.split(",")
    return f"{sym}|{parts[0]}|{parts[-1]}"


class Data:
    """Groups of pools.json, duplicates (same label pivots and condition) dropped."""

    def __init__(self, doc: dict[str, Any], features: Sequence[str]) -> None:
        self.features = list(features)
        seen: dict[tuple[str, bool], int] = {}
        self.all_groups = doc["groups"]
        self.groups: list[dict[str, Any]] = []
        for g in sorted(doc["groups"], key=lambda g: (g["meta"]["set"] != "cur", g["meta"]["file"],
                                                       g["meta"]["count"], g["meta"]["lower"])):
            key = (g["meta"]["identity"], g["meta"]["lower"])
            if key in seen:
                continue
            seen[key] = 1
            self.groups.append(g)
        self.fixtures = doc["fixtures"]
        self.labels = sorted({loo_key(g) for g in self.groups})
        self.covered = sorted({loo_key(g) for g in self.groups if any(c["label"] for c in g["candidates"])})

    def vec(self, c: dict[str, Any]) -> list[float]:
        return [float(c["f"][k]) for k in self.features]


Scorer = Callable[[list[float]], float]


def standardizer(rows: Sequence[Sequence[float]]) -> tuple[list[float], list[float]]:
    d = len(rows[0])
    mean = [sum(r[j] for r in rows) / len(rows) for j in range(d)]
    std = [math.sqrt(sum((r[j] - mean[j]) ** 2 for r in rows) / len(rows)) or 1.0 for j in range(d)]
    return mean, std


def train(data: Data, groups: Sequence[dict[str, Any]], kind: str, lam: float = LAMBDA) -> tuple[Scorer, list[float]]:
    """Fit ``kind`` ("point" or "pair") on ``groups``; returns a scorer and standardized weights."""
    usable = [g for g in groups if any(c["label"] for c in g["candidates"])]
    if not usable:
        return (lambda v: 0.0), [0.0] * len(data.features)
    allrows = [data.vec(c) for g in usable for c in g["candidates"]]
    mean, std = standardizer(allrows)

    def z(v: Sequence[float]) -> list[float]:
        return [(a - m) / s for a, m, s in zip(v, mean, std)]

    xs: list[list[float]] = []
    ys: list[int] = []
    ws: list[float] = []
    for g in usable:
        pos = [z(data.vec(c)) for c in g["candidates"] if c["label"]]
        neg = [z(data.vec(c)) for c in g["candidates"] if not c["label"]]
        if kind == "point":
            for v in pos:
                xs.append(v), ys.append(1), ws.append(1 / len(pos))
            for v in neg:
                xs.append(v), ys.append(0), ws.append(1 / len(neg))
        else:  # pairwise: label minus other, both orientations (symmetric, no intercept)
            k = len(pos) * len(neg)
            for p in pos:
                for q in neg:
                    diff = [a - b for a, b in zip(p, q)]
                    xs.append(diff), ys.append(1), ws.append(0.5 / k)
                    xs.append([-a for a in diff]), ys.append(0), ws.append(0.5 / k)
    if not xs:
        return (lambda v: 0.0), [0.0] * len(data.features)
    beta = fit_logistic(xs, ys, ws, lam, intercept=kind == "point")
    w = beta[1:] if kind == "point" else beta
    return (lambda v: sum(a * b for a, b in zip(z(v), w))), w


def ranks(data: Data, groups: Sequence[dict[str, Any]], scorer: Scorer | None) -> list[int | None]:
    """Rank of the label in each group (``None``: not in the pool). ``scorer`` None = engine order."""
    out = []
    for g in groups:
        cands = g["candidates"]
        order = list(range(len(cands)))
        if scorer is not None:
            scores = [scorer(data.vec(c)) for c in cands]
            order.sort(key=lambda i: (-scores[i], i))
        out.append(first_hit(order, {i for i, c in enumerate(cands) if c["label"]}))
    return out


def hits(rs: Sequence[int | None]) -> tuple[int, int, int]:
    return (sum(r is not None and r <= 1 for r in rs), sum(r is not None and r <= 3 for r in rs),
            sum(r is not None and r <= 10 for r in rs))


def cross_val(data: Data, kind: str, key: Callable[[dict[str, Any]], str], lam: float = LAMBDA) -> list[int | None]:
    """Leave one ``key`` value out; ranks in ``data.groups`` order."""
    out: dict[int, int | None] = {}
    for value in sorted({key(g) for g in data.groups}):
        test = [i for i, g in enumerate(data.groups) if key(g) == value]
        scorer, _ = train(data, [g for g in data.groups if key(g) != value], kind, lam)
        for i, r in zip(test, ranks(data, [data.groups[i] for i in test], scorer)):
            out[i] = r
    return [out[i] for i in range(len(data.groups))]


# --------------------------------------------------------------------------- tables


def _load() -> dict[str, Any]:
    work = Path(os.environ["P39_WORK"])
    path = work / "pools.json"
    if not path.exists():
        collect()
    return json.loads(path.read_text(encoding="utf-8"))


def _fmt(rs: Sequence[int | None], pool_only: bool = False) -> str:
    rs = [r for r in rs if not pool_only or r is not None]
    h1, h3, h10 = hits(rs)
    found = sorted(r for r in rs if r is not None)
    med = found[len(found) // 2] if found else "–"
    return f"{len(rs)} | {h1} | {h3} | {h10} | {med}"


def _name(g: dict[str, Any]) -> str:
    m = g["meta"]
    parts = m["file"].split("_")
    start = parts[2]  # e.g. 20261206T1545Z
    return (f"{m['symbol'].replace('USDT', '')} {m['tf']} {m['count']} "
            f"(dosya {parts[1]} {start[6:8]}.12 {start[9:11]}:{start[11:13]}{' (1)' if '(1)' in m['file'] else ''})")


def table_coverage(doc: dict[str, Any]) -> None:
    data = Data(doc, FEATURES)
    inpool = [any(c["label"] for c in g["candidates"]) for g in data.groups]
    lost = sum(1 for g, p in zip(data.groups, inpool) if not p and (g["label_main_rank"] or g["label_unv_rank"]))
    print(f"Grup (etiket × alt mum koşulu): {len(doc['groups'])} ham, {len(data.groups)} tekil "
          f"(aynı pivotlu kopya çıkarıldı); havuzda olan grup: {sum(inpool)}. Benzersiz çizim (sembol + ilk ve son "
          f"pivot zamanı): {len(data.labels)}, havuzda olan: {len(data.covered)}. "
          f"{POOL_LIMIT} sınırı yüzünden havuzdan düşen etiket: {lost}.")
    print()
    print("| etiket | yapı | TF | alt mum | N | havuz (kesilmeden) | ana liste | unverified | kesildi | "
          "ana listede sıra | unverified'da sıra | havuzda |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for g in data.groups:
        m = g["meta"]
        inpool = any(c["label"] for c in g["candidates"])
        print(f"| {_name(g)} | {m['structure']} | {m['tf']} | {'var' if m['lower'] else 'yok'} | {g['n']} | "
              f"{len(g['candidates'])} ({g['raw_pool']}) | {g['main']} | {g['unverified']}"
              f"{' (arama kesik)' if g['search_truncated'] else ''} | {'evet' if g['truncated'] else 'hayır'} | "
              f"{g['label_main_rank'] or '–'} | {g['label_unv_rank'] or '–'} | {'evet' if inpool else '**hayır**'} |")


def _model_rows(data: Data, key: Callable[[dict[str, Any]], str]) -> None:
    print("| model | grup | ilk 1 | ilk 3 | ilk 10 | medyan sıra | havuzdaki grup | ilk 1 | ilk 3 | ilk 10 | medyan sıra |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    base = ranks(data, data.groups, None)
    rows = [("motorun bugünkü sırası", base)]
    for kind, name in (("point", "lojistik regresyon"), ("pair", "ikili karşılaştırma")):
        rows.append((name, cross_val(data, kind, key)))
    span_free = Data({"groups": data.all_groups, "fixtures": data.fixtures},
                     [f for f in FEATURES if f not in SPAN_FEATURES])
    rows.append(("ikili, seçim-kapsam özellikleri yok", cross_val(span_free, "pair", key)))
    for name, rs in rows:
        print(f"| {name} | {_fmt(rs)} | {_fmt(rs, True)} |")
    print()
    print("Grup başına sıra (motor / lojistik / ikili / ikili kapsam-yok):")
    for i, g in enumerate(data.groups):
        print(f"- {_name(g)} {'alt' if g['meta']['lower'] else ''}: " + " / ".join(str(rs[i] or '–') for _, rs in rows))


def table_loo(doc: dict[str, Any]) -> None:
    _model_rows(Data(doc, FEATURES), loo_key)


def table_symbol(doc: dict[str, Any]) -> None:
    data = Data(doc, FEATURES)
    print("Semboller (grup):", dict(Counter(g["meta"]["symbol"] for g in data.groups)))
    print()
    _model_rows(data, lambda g: g["meta"]["symbol"])


def table_curve(doc: dict[str, Any]) -> None:
    data = Data(doc, FEATURES)
    labels = data.labels
    rng = random.Random(SEED)
    sizes = [k for k in CURVE_SIZES if k < len(labels)]
    print(f"Benzersiz etiket {len(labels)}; her boyutta {CURVE_REPEATS} rastgele eğitim kümesi (tohum {SEED}), "
          "test = eğitimde olmayan, havuzda bulunan etiketlerin grupları. 'tümü' = birini dışarıda bırak.")
    print()
    print("| eğitim etiketi | model | test grubu (ort.) | ilk 1 % | ilk 3 % | ilk 10 % | ilk 3 % aralığı (10.–90. yüzdelik) |")
    print("|---|---|---|---|---|---|---|")
    curve: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for k in sizes:
        subsets = [sorted(rng.sample(labels, k)) for _ in range(CURVE_REPEATS)]
        for kind, name in (("base", "motor"), ("point", "lojistik"), ("pair", "ikili")):
            per = []
            for train_ids in subsets:
                tr = [g for g in data.groups if loo_key(g) in train_ids]
                te = [g for g in data.groups if loo_key(g) not in train_ids
                      and any(c["label"] for c in g["candidates"])]
                if not te:
                    continue
                scorer = None if kind == "base" else train(data, tr, kind)[0]
                rs = ranks(data, te, scorer)
                h1, h3, h10 = hits(rs)
                per.append((len(te), h1 / len(te), h3 / len(te), h10 / len(te)))
            per3 = sorted(p[2] for p in per)
            lo, hi = per3[int(0.1 * (len(per3) - 1))], per3[int(0.9 * (len(per3) - 1))]
            avg = [sum(p[i] for p in per) / len(per) for i in range(4)]
            curve[kind].append((k, avg[2]))
            print(f"| {k} | {name} | {avg[0]:.1f} | {100 * avg[1]:.0f} | {100 * avg[2]:.0f} | {100 * avg[3]:.0f} | "
                  f"{100 * lo:.0f}–{100 * hi:.0f} |")
    pool_groups = [i for i, g in enumerate(data.groups) if any(c["label"] for c in g["candidates"])]
    for kind, name in (("base", "motor"), ("point", "lojistik"), ("pair", "ikili")):
        rs = ranks(data, data.groups, None) if kind == "base" else cross_val(data, kind, loo_key)
        rs = [rs[i] for i in pool_groups]
        h1, h3, h10 = hits(rs)
        curve[kind].append((len(labels) - 1, h3 / len(rs)))
        print(f"| tümü ({len(labels) - 1}) | {name} | {len(rs)} | {100 * h1 / len(rs):.0f} | {100 * h3 / len(rs):.0f} | "
              f"{100 * h10 / len(rs):.0f} | – |")
    for k in CURVE_SIZES:
        if k >= len(labels):
            print(f"| {k} | – | – | – | – | – | ölçülemedi: yalnızca {len(labels)} benzersiz çizim var |")
    print()
    print("Kaba tahmin (ilk 3 isabeti ~ a + b·ln(etiket), en küçük kareler; havuzdaki etiketler için):")
    for kind in ("point", "pair"):
        pts = curve[kind]
        xs, ys = [math.log(k) for k, _ in pts], [v for _, v in pts]
        mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
        sxx = sum((x - mx) ** 2 for x in xs)
        b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / sxx if sxx else 0.0
        a = my - b * mx
        guess = {n: min(1.0, max(0.0, a + b * math.log(n))) for n in (30, 50)}
        print(f"- {kind}: eğim {100 * b:.1f} puan / ln(etiket); 30 etiket ≈ %{100 * guess[30]:.0f}, "
              f"50 etiket ≈ %{100 * guess[50]:.0f}")


def table_fixtures(doc: dict[str, Any]) -> None:
    data = Data(doc, FEATURES)
    scorers: dict[str, Scorer | None] = {"motor": None}
    for kind, name in (("point", "lojistik"), ("pair", "ikili")):
        scorers[name] = train(data, data.groups, kind)[0]
    print(f"{sum(bool(fx['wrong']) for fx in data.fixtures)} fikstür yasak yapı taşıyor (diğer "
          f"{sum(not fx['wrong'] for fx in data.fixtures)}'ü kontrol). Modeller bütün etiketlerle eğitildi. "
          "Hücre: ilk 1 / ilk 3'te yasak yapı (aynı pivotlarda; parantezde aynı ilk-son pivotta; köşelide "
          "herhangi bir yerde).")
    print()
    print("| fikstür | yasak | havuz | " + " | ".join(scorers) + " |")
    print("|---|---|---|" + "---|" * len(scorers))
    total: dict[str, list[int]] = {k: [0] * 6 for k in scorers}
    for fx in data.fixtures:
        cands = fx["candidates"]
        wrong = set(fx["wrong"])
        ends = fx["ends"]
        cells = []
        for name, scorer in scorers.items():
            order = list(range(len(cands)))
            if scorer is not None:
                sc = [scorer(data.vec(c)) for c in cands]
                order.sort(key=lambda i: (-sc[i], i))
            vals = []
            for top in (1, 3):
                pick = [cands[i] for i in order[:top]]
                same = sum(c["structure"] in wrong and (ends is None or c["bars"] == ends) for c in pick)
                span = sum(c["structure"] in wrong and (ends is None or (c["bars"][0], c["bars"][-1]) == (ends[0], ends[-1]))
                           for c in pick)
                anyw = sum(c["structure"] in wrong for c in pick)
                vals.append((same, span, anyw))
            for j, v in enumerate((*vals[0], *vals[1])):
                total[name][j] += v
            cells.append(f"{vals[0][0]} ({vals[0][1]}) [{vals[0][2]}] / {vals[1][0]} ({vals[1][1]}) [{vals[1][2]}]")
        print(f"| {fx['case']} | {', '.join(sorted(wrong))} | {len(cands)} | " + " | ".join(cells) + " |")
    print("| **toplam** | | | " + " | ".join(
        f"{t[0]} ({t[1]}) [{t[2]}] / {t[3]} ({t[4]}) [{t[5]}]" for t in total.values()) + " |")


def table_features(doc: dict[str, Any]) -> None:
    data = Data(doc, FEATURES)
    _, w = train(data, data.groups, "pair")
    usable = [g for g in data.groups if any(c["label"] for c in g["candidates"])]

    def med(vals: list[float]) -> float:
        vals = sorted(vals)
        return vals[len(vals) // 2] if vals else float("nan")

    print(f"İkili karşılaştırma modeli, bütün etiketler ({len(usable)} havuzlu grup). Ağırlık standartlaştırılmış "
          "özellik başına; + etiketi yukarı taşır. Medyanlar: etiket adayları / aynı gruptaki diğer adaylar.")
    print()
    print("| # | özellik | anlamı | ağırlık | etiket medyanı | diğerleri medyanı |")
    print("|---|---|---|---|---|---|")
    order = sorted(range(len(w)), key=lambda j: -abs(w[j]))[:10]
    for n, j in enumerate(order, 1):
        name = data.features[j]
        pos = [c["f"][name] for g in usable for c in g["candidates"] if c["label"]]
        neg = [c["f"][name] for g in usable for c in g["candidates"] if not c["label"]]
        print(f"| {n} | `{name}` | {FEATURES[name]} | {w[j]:+.2f} | {med(pos):.2f} | {med(neg):.2f} |")
    print()
    for name in ("retr_max", "retr_trend", "unverified_legs", "score_total", "span_frac"):
        pos = sorted(c["f"][name] for g in usable for c in g["candidates"] if c["label"])
        neg = sorted(c["f"][name] for g in usable for c in g["candidates"] if not c["label"])
        if pos and neg:
            print(f"- `{name}`: etiket min/medyan/maks {pos[0]:.2f}/{med(pos):.2f}/{pos[-1]:.2f}; "
                  f"diğerleri {neg[0]:.2f}/{med(neg):.2f}/{neg[-1]:.2f}")


def table_lambda(doc: dict[str, Any]) -> None:
    data = Data(doc, FEATURES)
    print("Duyarlılık (seçim için kullanılmadı; ana sonuç λ = 1): birini dışarıda bırak, havuzdaki gruplar.")
    print()
    print("| λ | model | ilk 1 | ilk 3 | ilk 10 |")
    print("|---|---|---|---|---|")
    for lam in (0.1, 1.0, 10.0):
        for kind, name in (("point", "lojistik"), ("pair", "ikili")):
            rs = [r for r in cross_val(data, kind, loo_key, lam) if r is not None]
            print(f"| {lam:g} | {name} | " + " | ".join(map(str, hits(rs))) + " |")


TABLES = {"coverage": table_coverage, "loo": table_loo, "symbol": table_symbol, "curve": table_curve,
          "fixtures": table_fixtures, "features": table_features, "lambda": table_lambda}


def main(argv: Sequence[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if argv[0] == "collect":
        collect()
        return
    doc = _load()
    names = list(TABLES) if argv[1] == "all" else [argv[1]]
    for name in names:
        print(f"## {name}\n")
        TABLES[name](doc)
        print()


if __name__ == "__main__":
    main(sys.argv[1:])
