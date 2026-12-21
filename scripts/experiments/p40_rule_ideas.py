"""P40: measurement of two rule ideas (PIV, MONO). Not for main; the engine is unchanged.

    P40_WORK=DIR P37_REQ=REQDIR .venv312/Scripts/python.exe scripts/experiments/p40_rule_ideas.py run [VARIANT ...]
    P40_WORK=DIR P37_REQ=REQDIR .venv312/Scripts/python.exe scripts/experiments/p40_rule_ideas.py table a|b|c|d|e|f|g|r|all

``run`` measures every variant (default: all six) and writes DIR/<variant>.json; ``table``
prints the tables of docs/gates/P40_olcum.md from those files (running what is missing first).
REQDIR is the P36/P37 request folder (``req/*.json``, written by ``p37_requests.py`` on
``exp/p38-variants``); only its 49 equality requests and its long XRP 5m requests are read.
The label requests are built here from the P40 snapshot (no SOL).

The ideas exist only in this process: ``install`` replaces two engine functions.

  PIV   R-PIV-1 with a bounded window: a candle is also a high pivot when its high is the highest
        of the candles between the nearest R-PIV-1 low pivots on each side (at most N candles
        away, those two candles left out); lows mirrored. Every R-PIV-1 pivot stays a pivot.
  M1    a leg that needs a 5 (slots 1, 3, 5, A, C) and has no pivot inside it on any verifying
        scale (the reason NO_INNER_PIVOT of R-DEC-2a: count scales, R-FRC-4 scales and, when
        given, the lower candles' scales) is taken as an impulse. LEG_TOO_SHORT (fewer than 4
        candles) stays unverified. A 3-slot (2, 4, B, triangle legs, W/X/Y) never takes it.
  M2    M1, and every candle of the leg has a lower high and a lower low than the one before
        (down leg; up leg mirrored).

P41 (narrow variants; ``run`` and the tables use ``VARIANTS`` = ``P41_VARIANTS``, P40's six
are ``P40_VARIANTS``):

  PIV-K   PIV, but a side of the window is cut at the opposite pivot's candle only when that
          candle's intra-bar order is proven to put its other wick into the neighbouring wave
          (``bar_order``): left side, the high of a low-pivot candle came before its low; right
          side, after it (lows mirrored). Proof: open = high (high first) or close = high (high
          last), open = low / close = low likewise, otherwise the lower candles of that bar
          (first highest before first lowest). Without proof that side keeps R-PIV-1's N candles.
  PIV-S   PIV on the left side only; the right side keeps R-PIV-1's N candles.
  MONO-O  only when the request has no lower candles: a NO_INNER_PIVOT leg of at least 4 candles
          is a possible impulse in a 5-slot; counts carrying one list it in
          ``possible_motive_legs`` (script only). With lower candles nothing changes.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Sequence
from concurrent.futures import ProcessPoolExecutor
from itertools import pairwise
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO / "src"))

P40_VARIANTS = ("V0", "PIV", "M1", "M2", "PIV+M1", "PIV+M2")
P41_VARIANTS = ("V0", "PIV", "PIV-K", "PIV-S", "MONO-O", "PIV-K+MONO-O")
VARIANTS = P41_VARIANTS
ETH_5M_C1 = ("ETHUSDT_5m_20261217T0140Z_20261219T0055Z", "c1")
SOLO = "long__XRP5m__1000.off"
SOLO_REPEATS = 2
PAY = 20  # margin candles around a label range (same as the P36-P39 requests)
SNAPSHOT = "data/labels_snapshots/P40"
ETH_C1 = ("ETHUSDT_1m_20261219T1204Z_20261219T1820Z", "c1")
NOISE = ((92, 463), (1250, 433), (155, 252), (1449, 387), (898, 415))  # P37 XRP 5m selections
NOISE_SOURCE = "long__XRP5m__2000"
TIMING = ("long__XRP5m__1000.off", "long__XRP5m__1000.low")
# The 49 equality requests of P38 (P36 requests: labels of the P37 and P31 sets, long XRP 5m).
EQ49 = (
    *(f"cur__{n}.{c}" for n in (
        "AVAXUSDT_1h_20261202T2100Z_20261206T1700Z__c1", "ETHUSDT_1m_20261219T1204Z_20261219T1820Z__c1",
        "ETHUSDT_5m_20261217T0140Z_20261219T0055Z__c1", "ETHUSDT_5m_20261217T0140Z_20261219T0055Z__c2",
    ) for c in ("low", "off")),
    "cur__ETHUSDT_5m_20261217T0140Z_20261219T0055Z__c4.off",
    *(f"{s}__{n}.{c}" for s in ("cur", "P31") for n in (
        "SOLUSDT_15m_20261203T1330Z_20261207T0115Z__c1",
        "SOLUSDT_1m_20261206T1545Z_20261206T1952Z(1)__c1", "SOLUSDT_1m_20261206T1545Z_20261206T1952Z(1)__c2",
        "SOLUSDT_1m_20261206T1545Z_20261206T1952Z(1)__c3", "SOLUSDT_1m_20261206T1830Z_20261206T1952Z__c1",
        "SOLUSDT_5m_20261205T1535Z_20261206T2320Z__c1",
    ) for c in ("low", "off")),
    *(f"cur__SOLUSDT_5m_20261205T1535Z_20261207T0515Z__{k}.{c}" for k in ("c1", "c4", "c5", "c7")
      for c in ("low", "off")),
    *(f"cur__XRPUSDT_1h_20261108T1800Z_20261203T1300Z__c1.{c}" for c in ("low", "off")),
    *(f"long__XRP5m__{n}.{c}" for n in (1000, 500) for c in ("low", "off")),
    *(f"P31__AVAXUSDT_1h_20261202T2100Z_20261206T1700Z__c1.{c}" for c in ("low", "off")),
)
MOTIVE_LABELS = ("1", "3", "5", "A", "C")


# --------------------------------------------------------------------------- the two ideas


def ohlc_order(candle: Any) -> str | None:
    """Intra-bar order proven by the candle alone: ``"HL"`` (high first), ``"LH"`` or ``None``.

    open = high or close = low puts the high first; open = low or close = high the low first.
    Both at once (or neither) proves nothing.
    """
    high_first = candle.open == candle.high or candle.close == candle.low
    low_first = candle.open == candle.low or candle.close == candle.high
    if high_first == low_first:
        return None
    return "HL" if high_first else "LH"


def lower_order(candles: Sequence[Any]) -> str | None:
    """Order shown by the lower candles of one bar: first highest high vs first lowest low."""
    if not candles:
        return None
    hi = max(range(len(candles)), key=lambda i: (candles[i].high, -i))
    lo = min(range(len(candles)), key=lambda i: (candles[i].low, i))
    if hi == lo:
        return None
    return "HL" if hi < lo else "LH"


def piv_extrema(series: Any, n: int, base: Sequence[Any], mode: str = "full",
                order: Any = None) -> tuple[Any, ...]:
    """PIV: R-PIV-1 pivots ``base`` of ``series`` at ``n`` plus the bounded-window ones.

    A candle ``i`` (N candles on each side, as R-PIV-1) is a high pivot when its high is the
    highest of the candles strictly between the nearest R-PIV-1 low pivot on its left and on its
    right, each searched at most ``n`` candles away (none found: the side stays ``n`` candles).
    The R-PIV-1 plateau rule is kept (the ``2n + 1`` candles are not all equal). Lows mirrored.
    Equal wicks both qualify (R-PIV-2 marks them later). Pure and deterministic.

    ``mode``: ``"full"`` (P40), ``"S"`` (left side only) or ``"K"`` (a side is cut only when
    ``order(j)``, the proven intra-bar order of the opposite pivot's candle ``j``, gives its
    other wick to the neighbouring wave: left ``"HL"`` for a high candidate, right ``"LH"``).
    """
    from elliottlens.pivots.types import Pivot

    candles = series.candles
    count = len(candles)
    have = {(p.index, p.kind) for p in base}
    raw = {"H": {p.index for p in base if p.kind == "H"}, "L": {p.index for p in base if p.kind == "L"}}
    values = {"H": [c.high for c in candles], "L": [c.low for c in candles]}
    out = list(base)
    for idx in range(n, count - n):
        for kind, opposite in (("H", "L"), ("L", "H")):
            if (idx, kind) in have:
                continue
            vals = values[kind]
            full = vals[idx - n: idx + n + 1]
            if max(full) == min(full):
                continue
            lj = next((j for j in range(idx - 1, idx - n - 1, -1) if j in raw[opposite]), None)
            rj = next((j for j in range(idx + 1, idx + n + 1) if j in raw[opposite]), None)
            if mode == "S":
                rj = None
            elif mode == "K":
                if lj is not None and order(lj) != kind + opposite:
                    lj = None
                if rj is not None and order(rj) != opposite + kind:
                    rj = None
            left = idx - n if lj is None else lj + 1
            right = idx + n if rj is None else rj - 1
            window = vals[left: right + 1]
            if vals[idx] == (max(window) if kind == "H" else min(window)):
                out.append(Pivot(index=idx, timestamp=candles[idx].timestamp, price=vals[idx], kind=kind, scale=n))
    return tuple(sorted(out, key=lambda p: (p.index, p.kind != "H")))


def monotone(candles: Sequence[Any], a: int, b: int, up: bool) -> bool:
    """M2: every candle a+1..b has a higher high and a higher low than the one before (up leg),
    or a lower high and a lower low (down leg)."""
    for prev, cur in zip(candles[a:b], candles[a + 1: b + 1]):
        if up and not (cur.high > prev.high and cur.low > prev.low):
            return False
        if not up and not (cur.high < prev.high and cur.low < prev.low):
            return False
    return True


def no_inner_pivot(levels: Sequence[Sequence[Any]], a: int, b: int) -> bool:
    """No pivot strictly inside a..b and no outside bar on a..b in any level (NO_INNER_PIVOT)."""
    from elliottlens.parser.recursive import same_bar_high_low_bars

    for level in levels:
        span = [p for p in level if a <= p.index <= b]
        if any(a < p.index < b for p in span) or same_bar_high_low_bars(span):
            return False
    return True


STATE: dict[str, Any] = {"variant": "V0", "piv": False, "mono": None, "base": (), "stack": []}


def is_mono(node: Any) -> bool:
    """A MONO leaf: a childless 5 that no lower candles verified."""
    return not node.children and node.lower_subwave_count > 0 and node.verified_timeframe is None


def piv_mode(variant: str) -> str | None:
    """``"K"``, ``"S"``, ``"full"`` or ``None`` (no PIV) of a variant name."""
    if "PIV-K" in variant:
        return "K"
    if "PIV-S" in variant:
        return "S"
    return "full" if "PIV" in variant else None


def possible_motive_legs(node: Any, path: str = "") -> list[str]:
    """MONO-O mark: labels of the possible-impulse legs of a count (``C`` or ``C/3`` nested)."""
    out = []
    for child in node.children:
        label = f"{path}{child.label}"
        if is_mono(child):
            out.append(label)
        out += possible_motive_legs(child, label + "/")
    return out


def install(variant: str) -> None:
    """Replace the engine functions the ideas touch, in this process only."""
    from elliottlens.api import service
    from elliottlens.parser import lower_tf, recursive
    from elliottlens.parser.unverified import MIN_INNER_COUNT_CANDLES
    from elliottlens.pivots import detector, multiscale
    from elliottlens.rules import RuleId, Violation
    from elliottlens.validators.types import StructureKind, WavePosition

    STATE.update(variant=variant, piv=piv_mode(variant),
                 mono=next((m for m in ("M1", "M2", "MONO-O") if m in variant), None))
    if getattr(service, "_p40", False):
        return
    service._p40 = True
    original = detector.detect_extrema_pivots

    def detect(series: Any, n: int) -> tuple[Any, ...]:
        base = original(series, n)
        if not STATE["piv"]:
            return base
        candles = series.candles
        counted = len(candles) > 1 and candles[1].timestamp - candles[0].timestamp == STATE.get("step")

        def order(j: int) -> str | None:
            found = ohlc_order(candles[j])
            if found is None and counted:
                found = STATE["lower_order"].get(candles[j].timestamp)
            return found

        return piv_extrema(series, n, base, STATE["piv"], order)

    detector.detect_extrema_pivots = detect
    multiscale.detect_extrema_pivots = detect

    levels_fn = service.analysis_levels

    def analysis_levels(series: Any, *args: Any, **kw: Any) -> Any:
        STATE["base"] = series.candles
        lower = kw.get("lower")
        STATE["has_lower"] = lower is not None
        candles = series.candles
        STATE["step"] = candles[1].timestamp - candles[0].timestamp if len(candles) > 1 else None
        groups: dict[Any, list[Any]] = {}
        if lower is not None and STATE["step"]:
            t0 = candles[0].timestamp
            for c in lower.series.candles:
                groups.setdefault(t0 + ((c.timestamp - t0) // STATE["step"]) * STATE["step"], []).append(c)
        STATE["lower_order"] = {t: lower_order(g) for t, g in groups.items()}
        return levels_fn(series, *args, **kw)

    service.analysis_levels = analysis_levels

    verify_fn = lower_tf.LowerTimeframeVerifier._verify

    def verify(self: Any, *args: Any) -> Any:
        STATE["stack"].append(self.lower.candles)
        try:
            return verify_fn(self, *args)
        finally:
            STATE["stack"].pop()

    lower_tf.LowerTimeframeVerifier._verify = verify

    parser_cls = recursive.RecursiveParser
    for name in ("parse", "parse_recent", "prepare"):
        def wrap(fn: Any) -> Any:
            def run(self: Any, pivots: Any, *args: Any, **kw: Any) -> Any:
                self._p40_raw = tuple(pivots)
                return fn(self, pivots, *args, **kw)
            return run
        setattr(parser_cls, name, wrap(getattr(parser_cls, name)))
    reset_fn = parser_cls._reset

    def reset(self: Any, pivots: Any) -> None:
        reset_fn(self, pivots)
        if self._finer is not None:
            self._finer._p40_raw = self._raw_sub_scales[0]

    parser_cls._reset = reset
    slots = {WavePosition.WAVE_1, WavePosition.WAVE_3, WavePosition.WAVE_5, WavePosition.WAVE_A,
             WavePosition.WAVE_C}
    leg_fn = parser_cls._compute_leg

    def compute_leg(self: Any, pivots: Any, *, start_pos: int, end_pos: int, remaining_depth: int,
                    position: Any) -> Any:
        result = leg_fn(self, pivots, start_pos=start_pos, end_pos=end_pos, remaining_depth=remaining_depth,
                        position=position)
        if result or STATE["mono"] is None or position not in slots:
            return result
        if STATE["mono"] == "MONO-O" and STATE["has_lower"]:  # MONO-O: never with lower candles
            return result
        start, end = pivots[start_pos], pivots[end_pos]
        levels = [getattr(self, "_p40_raw", pivots), *self._raw_sub_scales]
        if not no_inner_pivot(levels, start.index, end.index):
            return result
        candles = end.index - start.index + 1
        if self._lower is not None:
            inner = self._lower.inner_levels(start, end)
            if isinstance(inner, Violation):
                if inner.rule_id is not RuleId.R_FRC_5:  # R-PIV-6 or R-PIV-3: not NO_INNER_PIVOT
                    return result
            else:
                candles = inner[0]
                ends = [p.index for level in inner[1] for p in level]
                if ends and not no_inner_pivot(inner[1], min(ends), max(ends)):
                    return result
        if candles < MIN_INNER_COUNT_CANDLES:  # LEG_TOO_SHORT stays
            return result
        bars = STATE["stack"][-1] if STATE["stack"] else STATE["base"]
        if STATE["mono"] == "M2" and not monotone(bars, start.index, end.index, end.price > start.price):
            return result
        node = recursive.WaveNode(
            structure=StructureKind.IMPULSE, degree=0, label="mono", start_pivot_index=start.index,
            end_pivot_index=end.index, pivot_indices=(start.index, end.index), rules_used=(RuleId.R_FRC_4,),
            verified=True, verification_scale=start.scale, lower_subwave_count=5)
        return (node,)

    parser_cls._compute_leg = compute_leg


# --------------------------------------------------------------------------- requests


def _rows(candles: Sequence[Any]) -> list[dict[str, Any]]:
    return [{"timestamp": c.timestamp.isoformat(), "open": c.open, "high": c.high, "low": c.low,
             "close": c.close, "volume": c.volume} for c in candles]


def label_jobs() -> list[dict[str, Any]]:
    """One range request per label count of the P40 snapshot, without and with its lower candles."""
    from elliottlens.api import selection
    from elliottlens.labels.goldset import discover_label_set

    jobs = []
    for entry in discover_label_set(REPO / SNAPSHOT).entries:
        f = entry.label_file
        if f is None:
            continue
        for c in f.counts:
            s = f.candles_of(c)
            candles = s.candles
            bars = [p.bar for p in c.pivots]
            first, last = bars[0], bars[-1]
            tf = s.timeframe or c.interval or f.interval
            meta = {"file": f.path.stem, "count": c.id, "symbol": f.symbol, "tf": tf, "structure": c.root_structure,
                    "gold": [x - first for x in bars], "kinds": [p.kind for p in c.pivots],
                    "candles": last - first + 1}
            if last - first + 1 < selection.MIN_SELECTION_CANDLES:
                jobs.append({"meta": meta | {"lower": False, "refused": True}})
                continue
            b, e = max(0, first - PAY), min(len(candles), last + PAY + 1)
            body = {"symbol": f.symbol, "timeframe": tf, "candles": _rows(candles[b:e]), "top_k": 10,
                    "include_unverified": True,
                    "selection": {"start": candles[first].timestamp.isoformat(),
                                  "end": candles[last].timestamp.isoformat()}}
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


def stored(name: str) -> dict[str, Any]:
    return json.loads((Path(os.environ["P37_REQ"]) / f"{name}.json").read_text())["request"]


def window(start: int, length: int, low: bool = False) -> dict[str, Any]:
    req = stored(f"{NOISE_SOURCE}.{'low' if low else 'off'}")
    rows = req["candles"]
    return req | {"selection": {"start": rows[start]["timestamp"], "end": rows[start + length - 1]["timestamp"]}}


# --------------------------------------------------------------------------- one analysis

_CAP: dict[str, Any] = {}


def _spy() -> None:
    from elliottlens.api import service

    if getattr(service, "_p40_spy", False):
        return
    original = service.assemble_analysis

    def spy(request: Any, series: Any, levels: Any, structure: Any) -> Any:
        _CAP.update(series=series, levels=levels, structure=structure)
        return original(request, series, levels, structure)

    service.assemble_analysis = spy
    service._p40_spy = True


def analyse(request: dict[str, Any]) -> tuple[Any, list[Any], float]:
    """Response, every ranked count, seconds."""
    from elliottlens.api import service
    from elliottlens.api.models import AnalyzeRequest

    _spy()
    t = time.perf_counter()
    resp = service.run_analysis(AnalyzeRequest.model_validate(request))
    sec = time.perf_counter() - t
    st = _CAP["structure"]
    ranked = service.rank_parsed(_CAP["series"], _CAP["levels"], st.outcome, mode=st.mode, top_k=None).ranked_counts
    return resp, list(ranked), sec


def walk(node: Any) -> Any:
    yield node
    for child in node.children:
        yield from walk(child)


def mono_legs(ranked: Sequence[Any]) -> list[tuple[int, int]]:
    """MONO legs the counts use, (start bar, end bar), first use order."""
    seen: dict[tuple[int, int], None] = {}
    for rc in ranked:
        for node in walk(rc.count):
            if node is not rc.count and is_mono(node):
                seen.setdefault((node.start_pivot_index, node.end_pivot_index), None)
    return list(seen)


def near_rank(items: Sequence[tuple[str, Sequence[int]]], gold: Sequence[int], structures: set[str]) -> int | None:
    from elliottlens.labels.compare import BAR_TOLERANCE

    for i, (kind, bars) in enumerate(items, 1):
        if kind in structures and len(bars) == len(gold) and max(abs(a - b) for a, b in zip(bars, gold)) <= BAR_TOLERANCE:
            return i
    return None


def block(gold: Sequence[int], kinds: Sequence[str], structures: Sequence[Any]) -> tuple[str, list[str]]:
    """First obstacle of a label count found in neither list (P36/P37 wording)."""
    from elliottlens.parser.near_miss import evaluate_pattern
    from elliottlens.parser.recursive import without_outside_bars

    levels = _CAP["levels"]
    keys = set(zip(gold, kinds))
    scales = {s: without_outside_bars(levels.hierarchy.at_scale(s)) for s in levels.count_scales}
    holding = [s for s in levels.count_scales if keys <= {(p.index, p.kind) for p in scales[s]}]
    if not holding:
        return "pivot ölçekte yok", []
    opts = []
    for s in holding:
        for st in structures:
            got = evaluate_pattern(levels.pivots_by_scale, scale=s, structure=st, bars=gold, max_depth=2,
                                   lower_verifier=levels.lower_verifier(2)).violations
            opts.append((len(got), s, [v.rule_id.value + (f" ({v.leg})" if v.leg else "") for v in got]))
    _, _, rules = min(opts)
    if not rules:
        return "ihlal yok, aramada dönmedi", []
    if all(r.startswith("R-FRC-3") for r in rules):
        return "yalnız R-FRC-3 ama listede yok", rules
    return re.sub(r" \(.*", "", rules[0]), rules


def label_case(job: dict[str, Any]) -> dict[str, Any]:
    from elliottlens.labels.types import label_structures

    m = job["meta"]
    if m.get("refused"):
        return {"meta": m}
    structures = label_structures(m["structure"])
    names = {s.value for s in structures}
    resp, ranked, sec = analyse(job["request"])
    main = [(rc.count.structure.value, rc.count.pivot_indices) for rc in ranked]
    unv = [(u.structure, u.pivot_indices) for u in resp.unverified_counts or ()]
    row = {"meta": m, "n": resp.pivot_scale, "seconds": round(sec, 2), "main_total": len(main),
           "main": near_rank(main, m["gold"], names), "unv_total": resp.total_unverified_counts,
           "unv": near_rank(unv, m["gold"], names), "mono": len(mono_legs(ranked)),
           "flagged": sum(bool(possible_motive_legs(rc.count)) for rc in ranked)}
    if row["main"] is not None:
        row["main_flags"] = possible_motive_legs(ranked[row["main"] - 1].count)
    if row["unv"] is not None:
        item = resp.unverified_counts[row["unv"] - 1]
        row["unv_legs"] = [f"{leg.label}: {leg.reason}" for leg in item.legs if not leg.verified]
    if row["main"] is None and row["unv"] is None:
        row["block"], row["rules"] = block(m["gold"], m["kinds"], structures)
    return row


def eq_case(name: str) -> dict[str, Any]:
    from elliottlens.api import selection

    try:
        resp, ranked, sec = analyse(stored(name))
    except selection.SelectionError as exc:
        return {"case": name, "error": type(exc).__name__}
    counts = [f"{rc.count.structure.value}:{','.join(map(str, rc.count.pivot_indices))}" for rc in ranked]
    return {"case": name, "n": resp.pivot_scale, "seconds": round(sec, 2), "counts": counts,
            "mono": len(mono_legs(ranked)), "variants_truncated": bool(resp.variants_truncated)}


def noise_case(sel: tuple[int, int]) -> dict[str, Any]:
    req = window(*sel) | {"include_unverified": False}
    resp, ranked, sec = analyse(req)
    legs = mono_legs(ranked)
    base = _CAP["series"].candles
    return {"sel": list(sel), "n": resp.pivot_scale, "main": len(ranked), "seconds": round(sec, 2),
            "mono_legs": [[a, b, base[a].timestamp.isoformat(), base[b].timestamp.isoformat()] for a, b in legs],
            "mono_counts": sum(any(n is not rc.count and is_mono(n) for n in walk(rc.count)) for rc in ranked)}


def timing_case(args: tuple[str, bool]) -> dict[str, Any]:
    name, flag = args
    resp, ranked, sec = analyse(stored(name) | {"include_unverified": flag})
    return {"case": name, "flag": flag, "seconds": round(sec, 1), "main": len(ranked),
            "unv": resp.total_unverified_counts}


def fixture_rows() -> list[dict[str, Any]]:
    """Forbidden structures of the 13 invalid-expected fixtures in the main list (range mode, N1)."""
    text = subprocess.run(["git", "-C", str(REPO), "show", "exp/label-range:scripts/experiments/label_range.py"],
                          capture_output=True, check=True).stdout.decode("utf-8")
    work = Path(os.environ["P40_WORK"])
    mod = work / "label_range_copy.py"
    mod.write_text(text.replace("ROOT = Path(__file__).resolve().parent.parent.parent",
                                f'ROOT = Path("{REPO.as_posix()}")'), encoding="utf-8")
    sys.path.insert(0, str(work))
    import label_range_copy as lr

    out: list[dict[str, Any]] = []
    head: dict[str, Any] = {}

    def run_one(whole: Any, first: int, last: int, cond: Any, margin: str = "N") -> Any:
        rows = _rows(whole.candles)
        ends = sys._getframe(1).f_locals["ends"]
        _, ranked, _ = analyse({"candles": rows, "check_gaps": False, "selection": {
            "start": rows[first]["timestamp"], "end": rows[last]["timestamp"]}})
        same_end, same_piv, mono = Counter(), Counter(), 0
        for rc in ranked:
            bars = [b + first for b in rc.count.pivot_indices]
            kind = rc.count.structure.value
            if ends is None or (bars[0], bars[-1]) == (ends[0], ends[-1]):
                same_end[kind] += 1
            if ends is not None and tuple(bars) == tuple(ends):
                same_piv[kind] += 1
            mono += any(n is not rc.count and is_mono(n) for n in walk(rc.count))
        wrong = head["wrong"]
        out.append({"case": head["case"], "wrong": sorted(wrong), "main": len(ranked), "mono_counts": mono,
                    "same_end": {k: v for k, v in same_end.items() if k in wrong},
                    "same_piv": {k: v for k, v in same_piv.items() if k in wrong}})
        return [], [], 0

    def show(*args: Any, **kw: Any) -> None:
        line = " ".join(str(a) for a in args)
        if not line.startswith(" "):
            head.clear()
            head.update(case=line.split(":")[0], wrong=set(re.findall(r"'(\w+)'", line.split("needs")[0])))

    lr.analyse, lr.print = run_one, show
    lr.CONDITIONS = {"x": ("a", "N1")}
    with contextlib.redirect_stdout(io.StringIO()):
        lr.fixtures()
    return out


def judge(legs: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Real-data check of MONO legs (V0 engine): what the XRP 1m candles say about each leg."""
    from elliottlens.pivots.types import Pivot
    from elliottlens.validators.types import MOTIVE_STRUCTURES

    out = []
    for sel, items in legs:
        analyse(window(*sel, low=True) | {"include_unverified": False})
        verifier = _CAP["levels"].lower_verifier(2)
        candles = _CAP["series"].candles
        for a, b in items:
            up = candles[b].high > candles[a].high
            start = Pivot(index=a, timestamp=candles[a].timestamp, price=candles[a].low if up else candles[a].high,
                          kind="L" if up else "H", scale=2)
            end = Pivot(index=b, timestamp=candles[b].timestamp, price=candles[b].high if up else candles[b].low,
                        kind="H" if up else "L", scale=2)
            nodes, reason = verifier.verify(start, end, 1, None)
            kinds = sorted({n.structure.value for n in nodes})
            five = any(n.structure in MOTIVE_STRUCTURES for n in nodes)
            out.append({"sel": sel, "leg": [a, b], "time": [candles[a].timestamp.isoformat(), candles[b].timestamp.isoformat()],
                        "price": [start.price, end.price], "candles": b - a + 1, "lower": kinds,
                        "verdict": "5" if five else ("3" if nodes else "doğrulanamadı"),
                        "reason": None if reason is None else reason.rule_id.value})
    return out


# --------------------------------------------------------------------------- run


def _init(variant: str) -> None:
    install(variant)


def _label(job: dict[str, Any]) -> dict[str, Any]:
    return label_case(job)


def run_variant(variant: str) -> dict[str, Any]:
    work = Path(os.environ["P40_WORK"])
    jobs = label_jobs()
    t = time.perf_counter()
    with ProcessPoolExecutor(4, initializer=_init, initargs=(variant,)) as ex:
        labels = list(ex.map(_label, jobs))
        eq = list(ex.map(eq_case, EQ49))
        noise = list(ex.map(noise_case, NOISE))
        fx = ex.submit(fixture_rows).result()
    with ProcessPoolExecutor(2, initializer=_init, initargs=(variant,)) as ex:
        timing = list(ex.map(timing_case, [(n, f) for n in TIMING for f in (False, True)]))
    doc = {"variant": variant, "labels": labels, "eq": eq, "noise": noise, "fixtures": fx, "timing": timing,
           "wall": round(time.perf_counter() - t)}
    if uses_mono(variant):
        legs = [(x["sel"], [leg[:2] for leg in x["mono_legs"]]) for x in noise if x["mono_legs"]]
        with ProcessPoolExecutor(1, initializer=_init, initargs=("V0",)) as ex:
            doc["judge"] = ex.submit(judge, legs).result()
    (work / f"{variant}.json").write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    print(variant, "done in", doc["wall"], "s")
    return doc


def uses_mono(variant: str) -> bool:
    """Whether ``variant`` contains M1, M2 or MONO-O."""
    return any(m in variant for m in ("M1", "M2", "MONO-O"))


def load(variant: str) -> dict[str, Any]:
    path = Path(os.environ["P40_WORK"]) / f"{variant}.json"
    if not path.exists():
        run_variant(variant)
    return json.loads(path.read_text(encoding="utf-8"))


def solo_case(variant: str) -> float:
    install(variant)
    return timing_case((SOLO, False))["seconds"]


def solo() -> list[dict[str, Any]]:
    """j: XRP 5m 1000 candles, no lower candles, flag off; one run at a time, every variant twice."""
    path = Path(os.environ["P40_WORK"]) / "solo.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    rows = []
    for v in VARIANTS:
        times = []
        for _ in range(SOLO_REPEATS):
            with ProcessPoolExecutor(1) as ex:  # a fresh process each time, nothing else running
                times.append(ex.submit(solo_case, v).result())
        rows.append({"variant": v, "seconds": times})
    path.write_text(json.dumps(rows), encoding="utf-8")
    return rows


# --------------------------------------------------------------------------- tables


def _rank(x: int | None) -> str:
    return "–" if x is None else str(x)


def table_a() -> None:
    print("| Deneme | Alt mum | Ana listede (sıra / toplam) | Unverified ilk 10'da (sıra) | İlk engel |")
    print("| --- | --- | --- | --- | --- |")
    for v in VARIANTS:
        for row in load(v)["labels"]:
            m = row["meta"]
            if (m["file"], m["count"]) != ETH_C1:
                continue
            obstacle = row.get("block", "–")
            if row.get("rules"):
                obstacle += " · " + ", ".join(row["rules"])
            if row.get("unv_legs"):
                obstacle = "takılan bacak " + ", ".join(row["unv_legs"])
            print(f"| {v} | {'var' if m['lower'] else 'yok'} | {_rank(row['main'])} / {row['main_total']} | "
                  f"{_rank(row['unv'])} | {obstacle} |")


def table_b() -> None:
    print("| Deneme | Alt mum | Analiz edilen | Ana listede: bulunan [sıralar] | Unverified ilk 10: bulunan [sıralar] | Hiçbirinde |")
    print("| --- | --- | --- | --- | --- | --- |")
    for v in VARIANTS:
        rows = [r for r in load(v)["labels"] if "n" in r]
        for low in (False, True):
            r = [x for x in rows if x["meta"]["lower"] == low]
            main = [x["main"] for x in r if x["main"]]
            unv = [x["unv"] for x in r if x["unv"]]
            none = sum(1 for x in r if not x["main"] and not x["unv"])
            print(f"| {v} | {'var' if low else 'yok'} | {len(r)} | {len(main)} {sorted(main)} | {len(unv)} {sorted(unv)} | {none} |")


def table_b_detail() -> None:
    names = {}
    print("| Sayım | Alt mum | " + " | ".join(VARIANTS) + " |")
    print("| --- | --- | " + " | ".join("---" for _ in VARIANTS) + " |")
    docs = {v: load(v)["labels"] for v in VARIANTS}
    for i, row in enumerate(docs["V0"]):
        m = row["meta"]
        key = f"{m['symbol'][:-4]} {m['tf']} {m['count']} {m['structure']}"
        names[i] = key
        cells = []
        for v in VARIANTS:
            r = docs[v][i]
            if "n" not in r:
                cells.append("reddedildi")
                continue
            cells.append(f"ana {_rank(r['main'])} · unv {_rank(r['unv'])}" + (f" · {r['block']}" if "block" in r else ""))
        print(f"| {key} | {'var' if m['lower'] else 'yok'} | " + " | ".join(cells) + " |")


def table_c() -> None:
    print("| Deneme | Fikstür | Ana liste | MONO bacaklı sayım | Yasak yapı aynı uçta | Yasak yapı aynı pivotlarda |")
    print("| --- | --- | --- | --- | --- | --- |")
    for v in VARIANTS:
        rows = [r for r in load(v)["fixtures"] if r["wrong"]]  # the 13 invalid-expected ones
        end = sum(sum(r["same_end"].values()) for r in rows)
        piv = sum(sum(r["same_piv"].values()) for r in rows)
        bad = [f"{r['case']} {r['same_end']}" for r in rows if r["same_end"]]
        print(f"| {v} | {len(rows)} | {sum(r['main'] for r in rows)} | {sum(r['mono_counts'] for r in rows)} | {end} | {piv} |")
        for line in bad:
            print(f"|  | ↳ {line} |  |  |  |  |")


def table_d() -> None:
    base = {r["case"]: r for r in load("V0")["eq"]}
    print("| Deneme | İstek | Sonucu değişen | Sayım kümesi değişen | Yalnız sıra değişen | Sayım (V0 → deneme, toplam) | MONO bacaklı istek | V6 sınırına çarpan |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- |")
    examples: dict[str, list[str]] = {}
    for v in VARIANTS:
        rows = load(v)["eq"]
        changed = sets = order = 0
        b_total = v_total = 0
        for r in rows:
            b = base[r["case"]]
            if "counts" not in r or "counts" not in b:
                continue
            b_total += len(b["counts"])
            v_total += len(r["counts"])
            if r["counts"] != b["counts"]:
                changed += 1
                if set(r["counts"]) != set(b["counts"]):
                    sets += 1
                else:
                    order += 1
                if len(examples.setdefault(v, [])) < 3:
                    gone = [c for c in b["counts"][:10] if c not in r["counts"]][:1]
                    new = [c for c in r["counts"][:10] if c not in b["counts"]][:1]
                    examples[v].append(f"{r['case']}: {len(b['counts'])} → {len(r['counts'])}; "
                                       f"ilk 10'dan çıkan {gone or '–'}; ilk 10'a giren {new or '–'}")
        print(f"| {v} | {len(rows)} | {changed} | {sets} | {order} | {b_total} → {v_total} | "
              f"{sum(1 for r in rows if r.get('mono'))} | "
              f"{[r['case'] for r in rows if r.get('variants_truncated')] or 0} |")
    for v, lines in examples.items():
        for line in lines:
            print(f"- {v}: {line}")


def table_e() -> None:
    print("| Deneme | " + " | ".join(f"{s}+{n}" for s, n in NOISE) + " | Toplam | MONO bacaklı sayım |")
    print("| --- | " + " | ".join("---" for _ in NOISE) + " | --- | --- |")
    for v in VARIANTS:
        rows = load(v)["noise"]
        print(f"| {v} | " + " | ".join(str(r["main"]) for r in rows) + f" | {sum(r['main'] for r in rows)} | "
              f"{sum(r['mono_counts'] for r in rows)} |")


def table_f() -> None:
    print("| Deneme | 1000 mum, alt mumsuz (bayrak kapalı / açık) | 1000 mum, 1m alt mumlu (kapalı / açık) |")
    print("| --- | --- | --- |")
    for v in VARIANTS:
        t = {(r["case"], r["flag"]): r["seconds"] for r in load(v)["timing"]}
        cells = [f"{t[(n, False)]} / {t[(n, True)]} sn" for n in TIMING]
        print(f"| {v} | " + " | ".join(cells) + " |")


def table_r() -> None:
    """Real-data forbidden structures: MONO legs (no lower candles) against the XRP 1m candles."""
    print("| Deneme | MONO bacağı (gürültü seçimleri) | 1m'de 5 doğrulanıyor | 1m'de yalnız 3 (yasak) | 1m'de doğrulanamıyor |")
    print("| --- | --- | --- | --- | --- |")
    for v in VARIANTS:
        if not uses_mono(v):
            continue
        rows = load(v).get("judge", [])
        c = Counter(r["verdict"] for r in rows)
        print(f"| {v} | {len(rows)} | {c['5']} | {c['3']} | {c['doğrulanamadı']} |")
    first = next(v for v in VARIANTS if uses_mono(v))
    rows = load(first).get("judge", [])
    print()
    print(f"| Bacak ({first}) | Saat (UTC) | Fiyat | Mum | 1m sonucu |")
    print("| --- | --- | --- | --- | --- |")
    for r in [x for x in rows if x["verdict"] == "3"][:6]:
        print(f"| {r['sel'][0]}+{r['leg'][0]}→{r['leg'][1]} | {r['time'][0][5:16]} → {r['time'][1][11:16]} | "
              f"{r['price'][0]} → {r['price'][1]} | {r['candles']} | {', '.join(r['lower'])} |")


def table_i() -> None:
    """MONO-O: marked counts in the main lists and the 1m check of the marked legs (table r)."""
    print("| Deneme | Gürültü: ana liste | işaretli sayım | Etiketler (alt mumsuz): ana liste | işaretli sayım | "
          "Bulunan etiketlerden işaretli |")
    print("| --- | --- | --- | --- | --- | --- |")
    for v in VARIANTS:
        doc = load(v)
        labels = [r for r in doc["labels"] if "n" in r and not r["meta"]["lower"]]
        found = [r for r in labels if r["main"]]
        print(f"| {v} | {sum(r['main'] for r in doc['noise'])} | {sum(r['mono_counts'] for r in doc['noise'])} | "
              f"{sum(r['main_total'] for r in labels)} | {sum(r.get('flagged', 0) for r in labels)} | "
              f"{sum(bool(r.get('main_flags')) for r in found)} / {len(found)} |")
    print()
    table_r()


def table_j() -> None:
    print(f"| Deneme | {SOLO}, bayrak kapalı, tek başına: 1. koşu | 2. koşu |")
    print("| --- | --- | --- |")
    for row in solo():
        print(f"| {row['variant']} | " + " | ".join(f"{s} sn" for s in row["seconds"]) + " |")


def leg_types(levels: Any, gold: Sequence[int]) -> tuple[int, list[dict[str, Any]], list[str]]:
    """Inner types of each leg of a 5-leg diagonal ``gold`` on the coarsest count scale holding it."""
    from elliottlens.labels.types import label_structures
    from elliottlens.parser.near_miss import evaluate_pattern
    from elliottlens.parser.recursive import RecursiveParser, _sanitize_ties, same_bar_high_low_bars
    from elliottlens.validators.types import WavePosition

    by_scale = levels.pivots_by_scale
    holding = [s for s in levels.count_scales
               if set(gold) <= {p.index for p in by_scale[s]} - same_bar_high_low_bars(by_scale[s])]
    if not holding:
        return 0, [], ["pivot ölçekte yok"]
    scale = holding[-1]
    raw = tuple(by_scale[scale])
    outside = same_bar_high_low_bars(raw)
    pivots = _sanitize_ties(tuple(p for p in raw if p.index not in outside), frozenset(gold))
    pos = {p.index: i for i, p in enumerate(pivots)}
    finer = tuple(tuple(by_scale[s]) for s in sorted(by_scale, reverse=True) if s < scale)
    lv = levels.lower_verifier(2)
    parser = RecursiveParser(max_depth=2, sub_scales=finer, lower_verifier=lv)
    parser.prepare(pivots)
    positions = (WavePosition.WAVE_1, WavePosition.WAVE_2, WavePosition.WAVE_3, WavePosition.WAVE_4,
                 WavePosition.WAVE_5)
    legs = []
    for k, (a, b) in enumerate(pairwise(gold)):
        opts = parser.leg_options(pivots, start_pos=pos[a], end_pos=pos[b], remaining_depth=1, position=positions[k])
        legs.append({"leg": str(k + 1), "bars": [a, b], "types": sorted({o.structure.value for o in opts}),
                     "inner": sorted({tuple(o.pivot_indices) for o in opts})[:3]})
    violations = evaluate_pattern(by_scale, scale=scale, structure=label_structures("diagonal")[0], bars=gold,
                                  max_depth=2, lower_verifier=lv).violations
    return scale, legs, [f"{v.rule_id.value}: {v.message}" for v in violations]


def table_h() -> None:
    """Why ETH 5m c1 (diagonal) leaves the main list under PIV: leg types and the new pivots."""
    jobs = [j for j in label_jobs() if (j["meta"]["file"], j["meta"]["count"]) == ETH_5M_C1 and "request" in j]
    for job in jobs:
        gold = job["meta"]["gold"]
        lower = job["meta"]["lower"]
        print(f"\n**ETH 5m c1, alt mum {'var' if lower else 'yok'}; çizilen pivotlar {gold}**\n")
        seen: dict[str, Any] = {}
        print("| Deneme | Ölçek | Bacak iç tipleri (1..5) | İhlaller |")
        print("| --- | --- | --- | --- |")
        for v in ("V0", "PIV", "PIV-K", "PIV-S"):
            install(v)
            analyse(job["request"])
            levels = _CAP["levels"]
            seen[v] = ({(s, p.index, p.kind) for s, ps in levels.pivots_by_scale.items() for p in ps
                        if gold[0] <= p.index <= gold[-1]}, _CAP["series"].candles, dict(STATE["lower_order"]))
            scale, legs, viol = leg_types(levels, gold)
            cells = "; ".join(f"{x['leg']} {x['bars'][0]}→{x['bars'][1]}: {'/'.join(x['types']) or 'yok'}"
                              f" {x['inner'][:1] if x['inner'] else ''}" for x in legs)
            print(f"| {v} | {scale} | {cells} | {'; '.join(viol) or '–'} |")
        base, candles, orders = seen["V0"]
        from elliottlens.data.schema import OHLCVSeries
        from elliottlens.pivots.detector import iter_extrema_pivot_scan

        def order(j: int, candles: Any = candles, orders: Any = orders) -> str:
            c = candles[j]
            return f"{ohlc_order(c) or '?'}/{orders.get(c.timestamp) or '?'}"

        print()
        print("Sıra: `HL` high önce, `LH` low önce, `?` kanıt yok; önce mumun OHLC'si, sonra alt mumlar. "
              "Ters pivot: yeni pivotun penceresini kesen R-PIV-1 pivotu (mum, OHLC, sıra) ve o yanın kesilmesi için gereken sıra.\n")
        print("| Deneme | Ölçek | Mum | Saat | Pivot | Fiyat | Açılış / High / Low / Kapanış | Sol ters pivot | Sağ ters pivot |")
        print("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
        series = OHLCVSeries(candles=tuple(candles))
        for v in ("PIV", "PIV-K", "PIV-S"):
            for s, i, k in sorted(seen[v][0] ^ base):
                c = candles[i]
                sign = "+" if (s, i, k) in seen[v][0] else "−"
                opp = "L" if k == "H" else "H"
                raw = {pv.index for _, b in iter_extrema_pivot_scan(series, s) for pv in b if pv.kind == opp}
                lj = next((j for j in range(i - 1, i - s - 1, -1) if j in raw), None)
                rj = next((j for j in range(i + 1, i + s + 1) if j in raw), None)

                def side(j: int | None, need: str, candles: Any = candles, order: Any = order) -> str:
                    if j is None:
                        return "–"
                    d = candles[j]
                    return (f"{j} {d.timestamp:%H:%M} ({d.open}/{d.high}/{d.low}/{d.close}) sıra {order(j)}, "
                            f"gereken {need}")

                print(f"| {v} | {s} | {i} | {c.timestamp:%m-%d %H:%M} | {sign}{k} | {c.high if k == 'H' else c.low} | "
                      f"{c.open} / {c.high} / {c.low} / {c.close} | {side(lj, k + opp)} | {side(rj, opp + k)} |")
    install("V0")


RULES_P41 = (
    ("PIV-K", "R-PIV-1, R-PIV-6 (mum içi sıra), R-FRC-5 (alt mum), R-PIV-3, R-PIV-2",
     ("R-PIV-1 (ek, TODO(user)): Bir mum R-PIV-1'e göre tepe değilse de şu durumda tepedir: high'ı, solunda ve "
      "sağında en çok N mum içindeki en yakın dip pivotlarının (R-PIV-1) arasındaki mumların en yükseğidir. Bir "
      "dip mumu karşılaştırmadan ancak o mumun high'ının komşu dalgaya ait olduğu kanıtlıysa çıkarılır: soldaki "
      "dipte high önce (açılış = high ya da kapanış = low, yoksa alt zaman dilimi mumlarında en yüksek, en "
      "düşükten önce), sağdaki dipte high sonra (kapanış = high ya da açılış = low, yoksa alt mumlarda sonra). "
      "Kanıt yoksa o yanda N mum karşılaştırılır. Dip için tersi. N mumun hepsi eşitse pivot yoktur.")),
    ("PIV-S", "R-PIV-1, R-PIV-3, R-PIV-2",
     ("R-PIV-1 (ek, TODO(user)): Bir mum R-PIV-1'e göre tepe değilse de, high'ı solundaki en yakın dip pivotundan "
      "(en çok N mum, o mum hariç) kendisine kadar olan mumların ve sağındaki N mumun en yükseğiyse tepedir. Dip "
      "için tersi.")),
    ("MONO-O", "R-FRC-3, R-FRC-4, R-DEC-2a, R-DEC-7, AGENTS ilke 3",
     ("R-FRC-4 (ek, TODO(user)): İstekte alt zaman dilimi mumu yoksa, hiçbir ölçekte içinde pivot olmayan ve en az "
      "4 mumluk bacak, 5 gereken yerde (1, 3, 5, A, C) \"olası itki\" sayılır. Bu bacağı taşıyan sayım geçerli "
      "listeye girer ama \"olası itki bacakları\" işaretini (bacak etiketleriyle) taşır. 3 gereken yerde ve alt "
      "zaman dilimi mumu verildiğinde uygulanmaz.")),
)


def table_g41() -> None:
    print("| Fikir | Etkilediği kurallar | Önerilen kural metni (TODO(user); kural belgesine yazılmadı) |")
    print("| --- | --- | --- |")
    for name, rules, text in RULES_P41:
        print(f"| {name} | {rules} | {text} |")


RULES = (
    ("PIV", ("R-PIV-1 (tanım), R-PIV-3 (sıra), R-PIV-6 (dış mum), R-PIV-2, R-PIV-5 (oto N yoğunluğu), "
             "R-FRC-4/5 (doğrulama ölçekleri)"),
     ("R-PIV-1 (ek, TODO(user)): Bir mum, R-PIV-1'e göre tepe değilse de, solunda ve sağında en çok N mum "
      "içindeki en yakın dip pivotunun (R-PIV-1) arasındaki mumlar içinde en yüksek high ise tepedir; o iki dip "
      "mumu karşılaştırmaya girmez. Yanında N mum içinde dip pivotu yoksa o yanda N mum karşılaştırılır. Dip için "
      "tersi. N mumun hepsi eşitse pivot yoktur.")),
    ("M1", "R-FRC-3, R-FRC-4 (taban derece), R-DEC-2a (NO_INNER_PIVOT nedeni), R-DEC-7, AGENTS ilke 3",
     ("R-FRC-4 (ek, TODO(user)): Hiçbir doğrulama ölçeğinde (sayım ölçekleri, N/2, N/4 ve varsa alt zaman "
      "diliminin ölçekleri) içinde pivot olmayan ve en az 4 mumluk bacak, 5 gereken yerde (1, 3, 5, A, C) itkisel "
      "kabul edilir. 3 gereken yerde kabul edilmez. 4 mumdan kısa bacak doğrulanmamış kalır.")),
    ("M2", "M1'inkiler",
     ("M1 metni, ek koşulla: bacağın her mumunun high'ı ve low'u bir öncekinden düşüktür (iniş) ya da "
      "yüksektir (çıkış).")),
)


def table_g() -> None:
    print("| Fikir | Etkilediği kurallar | Önerilen kural metni (TODO(user); kural belgesine yazılmadı) |")
    print("| --- | --- | --- |")
    for name, rules, text in RULES:
        print(f"| {name} | {rules} | {text} |")


def table_ex() -> None:
    """ETH 1m c1 (no lower candles): candles 17:04-17:30 and their scale-2 pivots, V0 and PIV."""
    job = next(j for j in label_jobs()
               if (j["meta"]["file"], j["meta"]["count"]) == ETH_C1 and not j["meta"]["lower"])
    marks = {}
    for v in ("V0", "PIV", "PIV-K", "PIV-S"):
        install(v)
        analyse(job["request"])
        marks[v] = {(p.index, p.kind) for p in _CAP["levels"].hierarchy.at_scale(2)}
    candles = _CAP["series"].candles
    print("| Mum | Saat | Açılış | High | Low | Kapanış | Monoton | Pivot V0 | PIV | PIV-K | PIV-S |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for i, c in enumerate(candles):
        if not "17:04" <= c.timestamp.strftime("%H:%M") <= "17:30":
            continue
        down = i > 0 and c.high < candles[i - 1].high and c.low < candles[i - 1].low
        up = i > 0 and c.high > candles[i - 1].high and c.low > candles[i - 1].low
        cell = {v: "/".join(k for k in "HL" if (i, k) in marks[v]) or "" for v in marks}
        print(f"| {i} | {c.timestamp:%H:%M} | {c.open} | {c.high} | {c.low} | {c.close} | "
              f"{'iniş' if down else 'çıkış' if up else ''} | "
              + " | ".join(cell[v] for v in marks) + " |")
    install("V0")


TABLES = {"ex": table_ex, "a": table_a, "b": table_b, "bd": table_b_detail, "c": table_c, "d": table_d, "e": table_e,
          "f": table_f, "r": table_r, "g": table_g, "h": table_h, "i": table_i, "j": table_j, "g41": table_g41}


def main(argv: Sequence[str]) -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if argv[0] == "run":
        for v in argv[1:] or VARIANTS:
            run_variant(v)
    elif argv[0] == "table":
        names = list(TABLES) if argv[1] == "all" else [argv[1]]
        for name in names:
            print(f"\n### {name}\n")
            TABLES[name]()


if __name__ == "__main__":
    main(sys.argv[1:])
