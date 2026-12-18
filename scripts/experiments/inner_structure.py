#!/usr/bin/env python3
"""Inner structure verification experiment (A / E1 / E2 / E3); not a rule change.

    .venv312/Scripts/python.exe scripts/experiments/inner_structure.py [--out FILE]
        [--conditions A,E1,E2,E3] [--skip-fp]

The rule text, ``config/`` and ``src/`` are unchanged. The experiment switches live only
here: for a condition other than A, ``RecursiveParser._leg_span`` (the single entry every
leg verification goes through: the parser, the ranking and the gold audit's near-miss
evaluation) is patched in this process to verify a leg as follows. Condition A runs the
unpatched code.

E1  A leg of L candles (``end - start + 1``) is verified on the pivot scales
    N = max(2, L // 4) down to max(2, L // 12) of the analyzed candles, coarse to fine. For
    each type (5-wave: impulse/diagonal; 3-wave: every corrective) the first scale giving
    that type is kept. The R-FRC-4 ladder (own scale, N/2, N/4) is not used. When a type is
    not found on the analyzed candles and lower candles exist, the same scan runs on the
    lower candles (L in lower candles, R-FRC-5 ends and anchors unchanged). R-PIV-6 blocks a
    scale exactly as in A. A diagonal's waves 1, 3, 5 use the type(s) found at the coarsest
    verifying scale only (as A, which stops at the first verifying scale).
E2  E1 + on the lower candles an outside candle (a candle that is both a high and a low
    pivot of a lower scale, or the analysed outside bar whose high and low share one lower
    candle) is tried in both orders (high first / low first); the leg passes if one order
    verifies. On the analyzed candles R-PIV-6 is unchanged.
E3  E2 + a diagonal's waves 1, 3, 5 may use any verified type, so the parser and the gold
    audit look for the assignment that makes them all 5-wave or all 3-wave (R-DIA-3).

Verified legs are passed up without their sub-tree (structure, scale and sub-wave count,
as A does for R-FRC-5 legs); every sub-tree was fractally checked when it was built.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from bisect import bisect_left, bisect_right
from collections import Counter
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from itertools import pairwise, product
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from elliottlens.api.service import analysis_levels
from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels import load_label_file
from elliottlens.labels.audit import CountAudit, audit_count
from elliottlens.labels.compare import (
    Comparison,
    ComparisonCache,
    _Analysis,
    compare_gold_set,
    compare_gold_set_at_label_scale,
)
from elliottlens.labels.goldset import GoldSet, discover_label_set, label_set_of_file
from elliottlens.labels.label_scale import label_scales
from elliottlens.parser import near_miss
from elliottlens.parser import recursive as rec
from elliottlens.parser.decision import analyze_pivots
from elliottlens.parser.lower_tf import (
    LowerTimeframe,
    LowerTimeframeVerifier,
    _breaks_leg,
    _extreme,
    anchored_level,
)
from elliottlens.pivots.alternation import enforce_alternation
from elliottlens.pivots.multiscale import extract_multiscale_pivots
from elliottlens.pivots.ties import mark_tie_groups
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import (
    MOTIVE_STRUCTURES,
    StructureKind,
    WavePosition,
)

P31_DIR = ROOT / "data" / "labels_snapshots" / "P31"
NEW_FILE = ROOT / "data" / "labels" / "SOLUSDT_5m_20261205T1535Z_20261207T0515Z.json"
DEFAULT_OUT = ROOT / "docs" / "quality" / "inner_structure_experiment.md"
CONDITIONS: tuple[str, ...] = ("A", "E1", "E2", "E3")
MODES: tuple[str, ...] = ("full", "recent")
MAX_DEPTH = 2
# E1 scan range: N in [max(2, L // SCAN_FINE), max(2, L // SCAN_COARSE)].
SCAN_COARSE = 4
SCAN_FINE = 12
MIN_SCALE = 2
# E2: at most this many outside candles in one lower span are ordered (2**k sequences);
# a span with more is left unverified on that scale (counted in the stats).
MAX_ORDERED_OUTSIDE = 4
MOTIVE = "5"
CORRECTIVE = "3"
DIAGONAL_ACTIONARY = (0, 2, 4)

MODE = "A"


# --------------------------------------------------------------------------- leg templates


@dataclass(frozen=True, slots=True)
class Template:
    """A verified leg without its end points (wrapped on the caller's pivots)."""

    structure: StructureKind
    rules_used: tuple[RuleId, ...]
    scale: int
    variant: str | None
    timeframe: str | None
    sub_count: int
    triangle_ended: bool


def _cls(structure: StructureKind) -> str:
    return MOTIVE if structure in MOTIVE_STRUCTURES else CORRECTIVE


def _template(node: rec.WaveNode, scale: int, timeframe: str | None) -> Template:
    return Template(
        node.structure,
        node.rules_used,
        scale,
        node.diagonal_variant,
        timeframe,
        len(node.children) or node.lower_subwave_count,
        node.is_triangle_ended,
    )


def _wrap(t: Template, start: Pivot, end: Pivot) -> rec.WaveNode:
    return rec.WaveNode(
        structure=t.structure,
        degree=0,
        label=t.structure.value,
        start_pivot_index=start.index,
        end_pivot_index=end.index,
        pivot_indices=(start.index, end.index),
        rules_used=t.rules_used,
        verified=True,
        verification_scale=t.scale,
        diagonal_variant=t.variant,
        verified_timeframe=t.timeframe,
        lower_subwave_count=t.sub_count,
        triangle_ended=t.triangle_ended,
    )


def scan_scales(length: int) -> range:
    """E1 scales of a leg of ``length`` candles, coarse to fine."""
    coarse = max(MIN_SCALE, length // SCAN_COARSE)
    fine = max(MIN_SCALE, length // SCAN_FINE)
    return range(coarse, fine - 1, -1)


def _merge(
    found: dict[str, list[Template]], primary: list[frozenset[str]], ts: Sequence[Template]
) -> None:
    """Keep each type from the first (coarsest) scale that gives it."""
    if ts and not primary:
        primary.append(frozenset(_cls(t.structure) for t in ts))
    new = {_cls(t.structure) for t in ts} - set(found)
    for t in ts:
        c = _cls(t.structure)
        if c in new and t not in found.setdefault(c, []):
            found[c].append(t)


def _ordered(found: dict[str, list[Template]]) -> tuple[Template, ...]:
    return tuple(t for c in (MOTIVE, CORRECTIVE) for t in found.get(c, ()))


def _beats(x: Pivot, y: Pivot) -> bool:
    """``x`` is strictly more extreme than ``y`` (same kind; equality is not, R-MEAS-1)."""
    return x.price > y.price if x.kind == "H" else x.price < y.price


def _alternate(seq: list[Pivot], head: Pivot, tail: Pivot) -> tuple[Pivot, ...] | None:
    """R-PIV-3 on an ordered sequence: a run of one kind keeps its extreme (the earlier one,
    or the end pivot, on equality). ``None`` when an end pivot is beaten (as P28 anchors)."""
    out: list[Pivot] = []
    for p in seq:
        if out and out[-1].kind == p.kind:
            prev = out[-1]
            if prev is head:
                if _beats(p, prev):
                    return None
                continue
            if p is tail:
                if _beats(prev, p):
                    return None
                out[-1] = p
                continue
            if _beats(p, prev):
                out[-1] = p
            continue
        out.append(p)
    if not out or out[0] is not head or out[-1] is not tail:
        return None
    return tuple(out)


# --------------------------------------------------------------------------- fast pivots


class RangeTable:
    """Sparse tables of the candles' highs and lows: window max/min in O(1).

    Speed only: ``level_at`` gives exactly ``extract_multiscale_pivots(series, (n,))``'s
    level (same R-PIV-1 test, then the same ``enforce_alternation`` and ``mark_tie_groups``),
    without re-scanning every window (the detector is O(candles x N); E1 asks for up to
    thousands of N on 1s candles). ``check_fast_pivots`` proves the equality on real data.
    """

    def __init__(self, series: OHLCVSeries) -> None:
        self.candles = series.candles
        highs = [c.high for c in series.candles]
        lows = [c.low for c in series.candles]
        self.tables = [self._build(highs, max), self._build(highs, min)]
        self.tables += [self._build(lows, min), self._build(lows, max)]
        self.highs, self.lows = highs, lows

    @staticmethod
    def _build(values: list[float], pick: Callable[[float, float], float]) -> list[list[float]]:
        levels = [values]
        width = 1
        while 2 * width <= len(values):
            prev = levels[-1]
            levels.append([pick(prev[i], prev[i + width]) for i in range(len(prev) - width)])
            width *= 2
        return levels

    @staticmethod
    def _query(table: list[list[float]], lo: int, hi: int, pick: Callable[..., float]) -> float:
        k = (hi - lo + 1).bit_length() - 1
        row = table[k]
        return pick(row[lo], row[hi - (1 << k) + 1])

    def level_at(self, n: int) -> tuple[Pivot, ...]:
        count = len(self.candles)
        raw: list[Pivot] = []
        if count >= 2 * n + 1:
            hmax, hmin, lmin, lmax = self.tables
            q = self._query
            for idx in range(n, count - n):
                lo, hi = idx - n, idx + n
                high, low = self.highs[idx], self.lows[idx]
                top = q(hmax, lo, hi, max)
                if high == top and top > q(hmin, lo, hi, min):
                    ts = self.candles[idx].timestamp
                    raw.append(Pivot(index=idx, timestamp=ts, price=high, kind="H", scale=n))
                bottom = q(lmin, lo, hi, min)
                if low == bottom and bottom < q(lmax, lo, hi, max):
                    ts = self.candles[idx].timestamp
                    raw.append(Pivot(index=idx, timestamp=ts, price=low, kind="L", scale=n))
        return mark_tie_groups(enforce_alternation(raw, preserve_ties=True))


def check_fast_pivots(series: OHLCVSeries, scales: Sequence[int]) -> None:
    """Raise when ``RangeTable`` differs from ``extract_multiscale_pivots`` on ``scales``."""
    table = RangeTable(series)
    for n in scales:
        if table.level_at(n) != extract_multiscale_pivots(series, (n,)).at_scale(n):
            raise AssertionError(f"fast pivots differ at N={n}")


# --------------------------------------------------------------------------- context


@dataclass
class Stats:
    an_scales: int = 0
    lo_scales: int = 0
    e2_sequences: int = 0
    e2_outside_spans: int = 0
    e2_skipped: int = 0
    e2_same_candle_lifted: int = 0
    diag_filtered: int = 0


@dataclass
class Context:
    """Per analyzed series (and lower candles): pivot levels and verification memo."""

    series: OHLCVSeries
    lower_full: LowerTimeframe | None
    stats: Stats = field(default_factory=Stats)
    _an: dict[int, tuple[tuple[Pivot, ...], frozenset[int], dict[tuple[int, str], int]]] = field(
        default_factory=dict
    )
    _lo: dict[int, tuple[tuple[Pivot, ...], list[int]]] = field(default_factory=dict)
    _memo: dict[tuple[object, ...], tuple[Template, ...]] = field(default_factory=dict)
    _span_memo: dict[tuple[object, ...], tuple[Template, ...]] = field(default_factory=dict)
    primary: dict[tuple[object, ...], frozenset[str]] = field(default_factory=dict)
    _tables: dict[str, RangeTable] = field(default_factory=dict)

    def _an_table(self) -> RangeTable:
        if "an" not in self._tables:
            self._tables["an"] = RangeTable(self.series)
        return self._tables["an"]

    def _lo_table(self) -> RangeTable:
        assert self.lower_full is not None
        if "lo" not in self._tables:
            self._tables["lo"] = RangeTable(OHLCVSeries(self.lower_full.candles))
        return self._tables["lo"]

    # -- levels
    def an_level(
        self, n: int
    ) -> tuple[tuple[Pivot, ...], frozenset[int], dict[tuple[int, str], int]]:
        found = self._an.get(n)
        if found is None:
            level = self._an_table().level_at(n)
            pos = {(p.index, p.kind): i for i, p in enumerate(level)}
            found = self._an[n] = (level, rec.same_bar_high_low_bars(level), pos)
            self.stats.an_scales += 1
        return found

    def lo_level(self, n: int) -> tuple[tuple[Pivot, ...], list[int]]:
        found = self._lo.get(n)
        if found is None:
            level = self._lo_table().level_at(n)
            found = self._lo[n] = (level, [p.index for p in level])
            self.stats.lo_scales += 1
        return found

    # -- analyzed candles
    def verify_an(
        self,
        s: Pivot,
        e: Pivot,
        depth: int,
        pos: WavePosition | None,
        v: LowerTimeframeVerifier | None,
    ) -> tuple[Template, ...]:
        lsig = None if v is None else (len(v.lower.candles), v.outside_bars)
        key = ("an", s.index, s.kind, e.index, e.kind, depth, pos, lsig)
        got = self._memo.get(key)
        if got is not None:
            return got
        assert self.series[s.index].timestamp == s.timestamp, "context / series mismatch"
        found: dict[str, list[Template]] = {}
        primary: list[frozenset[str]] = []
        for n in scan_scales(e.index - s.index + 1):
            if len(found) == 2:
                break
            _merge(found, primary, self._parse_an(n, s, e, depth, pos, v))
        if len(found) < 2 and v is not None:
            for ts in self._lower_top(s, e, depth, pos, v):
                if len(found) == 2:
                    break
                _merge(found, primary, ts)
        result = _ordered(found)
        if primary:
            self.primary[key] = primary[0]
        self._memo[key] = result
        return result

    def _parse_an(
        self,
        n: int,
        s: Pivot,
        e: Pivot,
        depth: int,
        pos: WavePosition | None,
        v: LowerTimeframeVerifier | None,
    ) -> tuple[Template, ...]:
        level, outside, where = self.an_level(n)
        i, j = where.get((s.index, s.kind)), where.get((e.index, e.kind))
        if i is None or j is None or j - i < 2:
            return ()
        raw = level[i : j + 1]
        # R-PIV-6 (unchanged in every condition): ends at or span over an outside bar.
        if any(p.index in outside for p in raw):
            return ()
        seq = rec._sanitize_ties(raw, frozenset({s.index, e.index}))
        if len(seq) < 3 or seq[0].index != s.index or seq[-1].index != e.index:
            return ()
        lsig = None if v is None else (len(v.lower.candles), v.outside_bars)
        key = ("an", tuple((p.index, p.kind) for p in seq), depth, pos, lsig)
        got = self._span_memo.get(key)
        if got is None:
            parser = rec.RecursiveParser(max_depth=MAX_DEPTH)
            parser.prepare(seq)
            parser._lower = v  # type: ignore[attr-defined]
            nodes = parser._parse_span(
                seq,
                parser._all_by_bar,
                start_pos=0,
                end_pos=len(seq) - 1,
                remaining_depth=depth,
                position=pos,
            )
            got = self._span_memo[key] = tuple(
                dict.fromkeys(_template(node, n, None) for node in nodes)
            )
        return got

    # -- lower candles
    def _lower_top(
        self,
        s: Pivot,
        e: Pivot,
        depth: int,
        pos: WavePosition | None,
        v: LowerTimeframeVerifier,
    ) -> Iterator[tuple[Template, ...]]:
        lower = v.lower
        ranges = lower.bar_ranges
        if not lower.candles or any(
            b >= len(ranges) or ranges[b][0] == ranges[b][1] for b in range(s.index, e.index + 1)
        ):
            return
        candles = lower.candles
        first = _extreme(candles, *ranges[s.index], s.kind)
        last = _extreme(candles, *ranges[e.index], e.kind)
        if self._outside_block(v, s, e, first, last):
            return
        anchors = ((first, s.kind), (last, e.kind))
        stop = len(candles)
        for n in scan_scales(last - first + 1):
            yield self._lower_at(
                n, first, s.kind, last, e.kind, depth, pos, anchors, stop, lower.interval
            )

    def _outside_block(
        self, v: LowerTimeframeVerifier, s: Pivot, e: Pivot, first: int, last: int
    ) -> bool:
        if MODE == "E1":
            return v._outside_bar_block(s, e, first, last) is not None
        candles = v.lower.candles
        up = e.price > s.price
        for bar in range(s.index, e.index + 1):
            if bar not in v.outside_bars:
                continue
            begin, stop = v.lower.bar_ranges[bar]
            hi = _extreme(candles, begin, stop, "H")
            same = hi == _extreme(candles, begin, stop, "L")
            if same:
                self.stats.e2_same_candle_lifted += 1
            for i in range(max(begin, first), min(stop, last + 1)):
                # E2: the candle holding both extremes is ordered so that the other extreme
                # falls outside the leg when it is an end candle.
                if same and i == hi and i in (first, last):
                    continue
                if _breaks_leg(candles[i], s, e, up):
                    return True
        return False

    def verify_lo(
        self,
        a: tuple[int, str],
        b: tuple[int, str],
        depth: int,
        pos: WavePosition | None,
        anchors: tuple[tuple[int, str], ...],
        stop: int,
        interval: str,
    ) -> tuple[Template, ...]:
        key = ("lo", a, b, depth, pos, anchors, stop)
        got = self._memo.get(key)
        if got is not None:
            return got
        found: dict[str, list[Template]] = {}
        primary: list[frozenset[str]] = []
        for n in scan_scales(b[0] - a[0] + 1):
            if len(found) == 2:
                break
            level, idx = self.lo_level(n)
            present = {
                (p.index, p.kind)
                for p in level[bisect_left(idx, a[0]) : bisect_right(idx, b[0])]
                if p.index < stop
            }
            if (a not in present and a not in anchors) or (b not in present and b not in anchors):
                continue
            _merge(
                found,
                primary,
                self._lower_at(n, a[0], a[1], b[0], b[1], depth, pos, anchors, stop, interval),
            )
        result = _ordered(found)
        if primary:
            self.primary[key] = primary[0]
        self._memo[key] = result
        return result

    def _lower_at(
        self,
        n: int,
        a: int,
        ka: str,
        b: int,
        kb: str,
        depth: int,
        pos: WavePosition | None,
        anchors: tuple[tuple[int, str], ...],
        stop: int,
        interval: str,
    ) -> tuple[Template, ...]:
        assert self.lower_full is not None
        level, idx = self.lo_level(n)
        part = [p for p in level[bisect_left(idx, a) : bisect_right(idx, b)] if p.index < stop]
        candles = self.lower_full.candles
        anchored = anchored_level(part, candles, start=(a, ka), end=(b, kb), scale=n)
        if anchored is None:
            return ()
        out: list[Template] = []
        for seq in self._orderings(anchored):
            out.extend(self._parse_lo(seq, n, depth, pos, anchors, stop, interval))
        return tuple(dict.fromkeys(out))

    def _orderings(self, anchored: tuple[Pivot, ...]) -> list[tuple[Pivot, ...]]:
        by_index = Counter(p.index for p in anchored)
        dup = sorted(i for i, c in by_index.items() if c > 1)
        if not dup:
            return [anchored]
        if MODE == "E1":
            return []  # R-PIV-6 on that lower scale, as A
        self.stats.e2_outside_spans += 1
        if len(dup) > MAX_ORDERED_OUTSIDE:
            self.stats.e2_skipped += 1
            return []
        head, tail = anchored[0], anchored[-1]
        groups: dict[int, list[Pivot]] = {}
        for p in anchored:
            groups.setdefault(p.index, []).append(p)
        seqs: list[tuple[Pivot, ...]] = []
        for choice in product(("H", "L"), repeat=len(dup)):
            first_kind = dict(zip(dup, choice, strict=True))
            ordered: list[Pivot] = []
            for i in sorted(groups):
                members = groups[i]
                if i in first_kind:
                    members = sorted(members, key=lambda p: p.kind != first_kind[i])
                    if head in members and members[0] is not head:
                        members = members[members.index(head) :]  # other extreme before start
                    if tail in members and members[-1] is not tail:
                        members = members[: members.index(tail) + 1]  # after the end
                ordered.extend(members)
            seq = _alternate(ordered, head, tail)
            if seq is not None and seq not in seqs:
                seqs.append(seq)
        self.stats.e2_sequences += len(seqs)
        return seqs

    def _parse_lo(
        self,
        seq: tuple[Pivot, ...],
        n: int,
        depth: int,
        pos: WavePosition | None,
        anchors: tuple[tuple[int, str], ...],
        stop: int,
        interval: str,
    ) -> tuple[Template, ...]:
        if len(seq) < 3:
            return ()
        origin = tuple((p.index, p.kind) for p in seq)
        key = ("lo", origin, depth, pos, anchors, stop)
        got = self._span_memo.get(key)
        if got is None:
            local = tuple(
                Pivot(index=j, timestamp=p.timestamp, price=p.price, kind=p.kind, scale=n)
                for j, p in enumerate(seq)
            )
            parser = rec.RecursiveParser(max_depth=MAX_DEPTH)
            parser.prepare(local)
            parser._lower = None  # type: ignore[attr-defined]
            parser._exp_space = (origin, anchors, stop, interval)  # type: ignore[attr-defined]
            nodes = parser._parse_span(
                local,
                parser._all_by_bar,
                start_pos=0,
                end_pos=len(local) - 1,
                remaining_depth=depth,
                position=pos,
            )
            got = self._span_memo[key] = tuple(
                dict.fromkeys(_template(node, n, interval) for node in nodes)
            )
        return got

    # -- R-DIA-3 primary types (E1/E2)
    def primary_key(
        self, parser: rec.RecursiveParser, s: Pivot, e: Pivot, depth: int, pos: WavePosition
    ) -> tuple[object, ...]:
        space = getattr(parser, "_exp_space", None)
        if space is None:
            v = getattr(parser, "_lower", None)
            lsig = None if v is None else (len(v.lower.candles), v.outside_bars)
            return ("an", s.index, s.kind, e.index, e.kind, depth, pos, lsig)
        origin, anchors, stop, _ = space
        return ("lo", origin[s.index], origin[e.index], depth, pos, anchors, stop)


CTX: Context | None = None


# --------------------------------------------------------------------------- patches

_ORIG_LEG_SPAN = rec.RecursiveParser._leg_span
_ORIG_PARSE_SPAN = rec.RecursiveParser._parse_span
_ORIG_FIVE = rec.RecursiveParser._evaluate_five_leg
_ORIG_CHOICES = near_miss._choices
_ORIG_SEARCH_EVAL = near_miss._ScaleSearch._evaluate
_SEARCH: list[Any] = []
_ORIG_LOWER_VERIFY = LowerTimeframeVerifier.verify
_ORIG_LOWER_DIAGNOSE = LowerTimeframeVerifier.diagnose
# Depth of A-code calls running unpatched inside a condition (see ``_lower_verify``).
_PASSTHROUGH: list[bool] = []


def _lower_verify(self: LowerTimeframeVerifier, *args: Any, **kwargs: Any) -> Any:
    """A's own R-FRC-5 verifier, unpatched in every condition.

    Under E the parser never calls it (``_leg_span`` scans the lower candles itself); only the
    gold audit's per-leg listing (``LegAudit``, reporting) does, and that stays A's.
    """
    _PASSTHROUGH.append(True)
    try:
        return _ORIG_LOWER_VERIFY(self, *args, **kwargs)
    finally:
        _PASSTHROUGH.pop()


def _lower_diagnose(self: LowerTimeframeVerifier, *args: Any, **kwargs: Any) -> Any:
    """A's R-FRC-5 diagnosis (gold audit reporting only), unpatched in every condition."""
    _PASSTHROUGH.append(True)
    try:
        return _ORIG_LOWER_DIAGNOSE(self, *args, **kwargs)
    finally:
        _PASSTHROUGH.pop()


def _leg_span(
    self: rec.RecursiveParser,
    pivots: tuple[Pivot, ...],
    *,
    start_pos: int,
    end_pos: int,
    remaining_depth: int,
    position: WavePosition | None,
) -> tuple[rec.WaveNode, ...]:
    if MODE == "A" or _PASSTHROUGH:
        return _ORIG_LEG_SPAN(
            self,
            pivots,
            start_pos=start_pos,
            end_pos=end_pos,
            remaining_depth=remaining_depth,
            position=position,
        )
    key = (start_pos, end_pos, remaining_depth, position)
    if key in self._leg_memo:
        return self._leg_memo[key]
    assert CTX is not None
    s, e = pivots[start_pos], pivots[end_pos]
    space = getattr(self, "_exp_space", None)
    if space is None:
        ts = CTX.verify_an(s, e, remaining_depth, position, getattr(self, "_lower", None))
    else:
        origin, anchors, stop, interval = space
        ts = CTX.verify_lo(
            origin[start_pos], origin[end_pos], remaining_depth, position, anchors, stop, interval
        )
    result = tuple(_wrap(t, s, e) for t in ts)
    self._leg_memo[key] = result
    return result


def _parse_span(self: rec.RecursiveParser, *args: Any, **kwargs: Any) -> Any:
    stack = self.__dict__.setdefault("_exp_depth", [])
    stack.append(kwargs["remaining_depth"])
    try:
        return _ORIG_PARSE_SPAN(self, *args, **kwargs)
    finally:
        stack.pop()


def _evaluate_five_leg(
    self: rec.RecursiveParser,
    pivots_by_bar: dict[int, Pivot],
    child_options: list[tuple[rec.WaveNode, ...]],
    boundary_pivots: tuple[Pivot, ...],
    *,
    position: WavePosition | None,
    family: str,
) -> list[rec.WaveNode]:
    found = _ORIG_FIVE(
        self, pivots_by_bar, child_options, boundary_pivots, position=position, family=family
    )
    if MODE not in ("E1", "E2") or family != rec.MOTIVE_FAMILY or _PASSTHROUGH:
        return found
    assert CTX is not None
    depth = self.__dict__["_exp_depth"][-1] - 1
    allowed = []
    for i in DIAGONAL_ACTIONARY:
        k = CTX.primary_key(
            self, boundary_pivots[i], boundary_pivots[i + 1], depth, rec.IMPULSE_POSITIONS[i]
        )
        allowed.append(CTX.primary.get(k, frozenset()))
    kept = []
    for node in found:
        if node.structure is StructureKind.DIAGONAL and not all(
            _cls(node.children[i].structure) in ok
            for i, ok in zip(DIAGONAL_ACTIONARY, allowed, strict=True)
        ):
            CTX.stats.diag_filtered += 1
            continue
        kept.append(node)
    return kept


def _search_evaluate(self: Any, *args: Any, **kwargs: Any) -> Any:
    _SEARCH.append(self)
    try:
        return _ORIG_SEARCH_EVAL(self, *args, **kwargs)
    finally:
        _SEARCH.pop()


def _choices(options: Sequence[rec.WaveNode], family: Any, index: int) -> Any:
    if (
        MODE in ("E1", "E2")
        and not _PASSTHROUGH
        and options
        and family.structure is StructureKind.DIAGONAL
        and index in DIAGONAL_ACTIONARY
        and _SEARCH
    ):
        assert CTX is not None
        search = _SEARCH[-1]
        node = options[0]
        s, e = search.by_bar[node.start_pivot_index], search.by_bar[node.end_pivot_index]
        k = CTX.primary_key(search.parser, s, e, search.max_depth - 1, rec.IMPULSE_POSITIONS[index])
        ok = CTX.primary.get(k, frozenset())
        options = [o for o in options if _cls(o.structure) in ok] or list(options)
    return _ORIG_CHOICES(options, family, index)


rec.RecursiveParser._leg_span = _leg_span  # type: ignore[method-assign]
rec.RecursiveParser._parse_span = _parse_span  # type: ignore[method-assign]
rec.RecursiveParser._evaluate_five_leg = _evaluate_five_leg  # type: ignore[method-assign]
near_miss._choices = _choices
LowerTimeframeVerifier.verify = _lower_verify  # type: ignore[method-assign]
LowerTimeframeVerifier.diagnose = _lower_diagnose  # type: ignore[method-assign]
near_miss._ScaleSearch._evaluate = _search_evaluate  # type: ignore[method-assign]
# Measurement shortcut (not a rule): the near-miss search of an empty analysis only feeds
# ``nearest_rejected``, which this experiment does not report.
_Analysis.rejected = lambda self: ()  # type: ignore[method-assign]


@contextmanager
def condition(mode: str, series: OHLCVSeries | None, lower_full: LowerTimeframe | None):
    """Run under ``mode`` with a fresh verification context for ``series``."""
    global MODE, CTX
    MODE = mode
    CTX = None if series is None else Context(series, lower_full)
    try:
        yield CTX
    finally:
        MODE, CTX = "A", None


# --------------------------------------------------------------------------- measurement


def _short(key: str) -> str:
    """``SOL 5m 1535Z c1``; counts of the new file get ``(yeni)``."""
    stem, count = key.rsplit("#", 1)
    symbol, interval, start = stem.split("_")[:3]
    tag = " (yeni)" if stem == NEW_FILE.stem else ""
    return f"{symbol.removesuffix('USDT')} {interval} {start.split('T')[1]} {count}{tag}"


def _rank(row: Comparison | None) -> dict[str, Any]:
    if row is None:
        return {"exact": None, "tolerant": None, "valid_counts": None, "error": None}
    return {
        "exact": None if row.exact is None else row.exact.rank,
        "tolerant": None if row.tolerant is None else row.tolerant.rank,
        "valid_counts": row.total_valid_counts,
        "error": row.error,
    }


def _distribution(cache: ComparisonCache) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for analysis in cache.analyses.values():
        if analysis.pivot_scale is not None:
            continue
        kinds: Counter[str] = Counter()
        for item in analysis.ranked:
            node = item.count
            name = node.structure.value
            if node.diagonal_variant:
                name += f"({node.diagonal_variant.removeprefix('diagonal_')})"
            kinds[name] += 1
        out[analysis.mode] = {
            "base": analysis.base,
            "total": analysis.total_valid_counts,
            "kinds": dict(sorted(kinds.items())),
            "error": analysis.error,
        }
    return out


def _lower_full(label_file: Any, series: OHLCVSeries) -> LowerTimeframe | None:
    if label_file.lower is None:
        return None
    from elliottlens.pivots.scale_selection import select_pivot_scale

    return analysis_levels(series, select_pivot_scale(series), lower=label_file.lower).lower


def _leg_types(audit: CountAudit, count: Any, series: OHLCVSeries, lower: Any) -> dict[str, str]:
    """Types (5 / 3) each leg of a gold count is verified as under the active condition.

    A: the audit's own leg verification (R-FRC-4 descent, then R-FRC-5). E: the condition's
    scan (``Context.verify_an``) with the audit's depth (legs get depth 1).
    """
    from elliottlens.labels.audit import wave_position_for_label
    from elliottlens.pivots.scale_selection import select_pivot_scale

    out: dict[str, str] = {}
    if CTX is None:
        for leg in audit.legs:
            kinds = {_cls(StructureKind(x)) for x in leg.verified_structures}
            out[leg.label] = "/".join(sorted(kinds, reverse=True)) or "—"
        return out
    levels = analysis_levels(series, select_pivot_scale(series), lower=lower)
    v = levels.lower_verifier(MAX_DEPTH)
    pts = [
        Pivot(p.bar, series[p.bar].timestamp, p.price, p.kind, 0)  # type: ignore[arg-type]
        for p in count.pivots
    ]
    for (a, b), lp in zip(pairwise(pts), count.pivots[1:], strict=True):
        ts = CTX.verify_an(a, b, MAX_DEPTH - 1, wave_position_for_label(lp.label), v)
        kinds = {_cls(t.structure) for t in ts}
        out[lp.label] = "/".join(sorted(kinds, reverse=True)) or "—"
    return out


def _audit_record(audit: CountAudit, legs: dict[str, str], *, scanned: bool) -> dict[str, Any]:
    """The audit as JSON. ``NOT_ON_SCALE`` (a label pivot is a pivot of no count scale) can
    never be valid; its leg list is the audit's own leg diagnosis, which runs A's R-FRC-4
    logic. Under E (``scanned``) those R-FRC-3 entries are replaced by the condition's own
    leg verification (``legs``); the price violations stay."""

    def name(v: Any) -> str:
        return v.rule_id.value + (f" ({v.leg})" if v.leg else "")

    missing = [f"{p.label}@{p.bar}{p.kind}" for p in audit.pivots if not p.scales]
    if audit.status.value == "not_on_scale":
        price = [name(v) for v in audit.price_violations]
        if scanned:
            frc3 = [f"R-FRC-3 ({lab})" for lab, t in legs.items() if t == "—"]
        else:
            frc3 = [name(v) for v in audit.violations if v.rule_id is RuleId.R_FRC_3]
        violations = ["NOT_ON_SCALE", *price, *frc3]
    else:
        violations = [name(v) for v in audit.violations]
    return {
        "structure": audit.root_structure,
        "valid": audit.valid,
        "status": audit.status.value,
        "count_scale": audit.count_scale,
        "missing_pivots": missing,
        "first": violations[0] if violations else None,
        "violations": list(dict.fromkeys(violations)),
        "legs": legs,
    }


def measure_file(gold: GoldSet, mode: str) -> dict[str, Any]:
    """Audit, oto N / N_label ranks and oto N candidate counts of one label file."""
    entry = gold.entries[0]
    label_file = entry.label_file
    assert label_file is not None
    series = label_file.analysis_series()
    lower_full = _lower_full(label_file, series) if mode != "A" else None
    out: dict[str, Any] = {"counts": {}}
    with condition(mode, series if mode != "A" else None, lower_full) as ctx:
        t0 = time.perf_counter()
        for key, lf, count in gold.gold_counts():
            audit = audit_count(lf.analysis_series(), count, key=key, lower=lf.lower)
            legs = _leg_types(audit, count, lf.analysis_series(), lf.lower)
            out["counts"][key] = _audit_record(audit, legs, scanned=mode != "A")
        t1 = time.perf_counter()
        cache = ComparisonCache()
        auto = compare_gold_set(gold, scales=(None,), cache=cache)
        t2 = time.perf_counter()
        scales = label_scales(gold)
        by_label = {
            row.key: row for row in compare_gold_set_at_label_scale(gold, scales, cache=cache)
        }
        t3 = time.perf_counter()
        for row in auto:
            rec_ = out["counts"][row.key]
            rec_["n_auto"] = row.base_scale
            rec_["n_label"] = scales[row.key].n
            label_row = by_label.get(row.key)
            rec_["ranks"] = {
                "oto": {"full": _rank(row), "recent": _rank(row.secondary)},
                "N_label": {
                    "full": _rank(label_row),
                    "recent": _rank(None if label_row is None else label_row.secondary),
                },
            }
        out["candidates"] = _distribution(cache)
        out["seconds"] = {
            "audit": round(t1 - t0, 2),
            "oto": round(t2 - t1, 2),
            "N_label": round(t3 - t2, 2),
            "total": round(t3 - t0, 2),
        }
        out["stats"] = None if ctx is None else vars(ctx.stats).copy()
    return out


# --------------------------------------------------------------------------- false positives


def _golden_case_series(prices: Sequence[float], spacing: int) -> tuple[OHLCVSeries, list[Pivot]]:
    """A golden pivot scenario as candles: one vertex every ``spacing`` bars.

    One extra vertex before the first pivot and one after the last (beyond them, away from
    the count) make every scenario pivot a confirmed candle extreme; they are no pivots of
    the scenario.
    """
    from label_helpers import series_from_vertices

    up = prices[1] > prices[0]
    swing = abs(prices[1] - prices[0])
    last_up = len(prices) % 2 == 0 if up else len(prices) % 2 == 1  # last pivot is H
    before = prices[0] + (swing if up else -swing)
    after = prices[-1] + (-swing if last_up else swing)
    padded = [before, *prices, after]
    series = series_from_vertices([(i * spacing, p) for i, p in enumerate(padded)])
    pivots = []
    for i, _ in enumerate(prices):
        kind = ("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L")
        candle = series[(i + 1) * spacing]
        pivots.append(
            Pivot(
                index=(i + 1) * spacing,
                timestamp=candle.timestamp,
                price=candle.high if kind == "H" else candle.low,
                kind=kind,  # type: ignore[arg-type]
                scale=spacing,
            )
        )
    return series, pivots


GOLDEN_SPACING = 5


def false_positives(mode: str) -> list[dict[str, Any]]:
    """Expected-invalid fixtures of ``tests/`` judged under ``mode`` (no pytest)."""
    from label_helpers import make_count, series_from_vertices

    rows: list[dict[str, Any]] = []
    fixture = (
        ROOT / "tests" / "fixtures" / "labels" / "SYNUSDT_1h_20260101T0000Z_20260102T0700Z.json"
    )
    label_file = load_label_file(fixture)
    impulse = label_file.counts[0]
    for n in (4, None):
        with condition(mode, label_file.series if mode != "A" else None, None):
            audit = audit_count(label_file.series, impulse, key="c1", base_scale=n)
        rows.append(
            {
                "case": f"fixtures/labels SYNUSDT c1 impulse (N={'oto' if n is None else n})",
                "expected": "geçersiz",
                "got": "geçerli" if audit.valid else "geçersiz",
                "detail": ", ".join(dict.fromkeys(v.rule_id.value for v in audit.violations)),
                "ok": audit.valid is False,
            }
        )
    series = series_from_vertices(
        [(0, 110), (5, 100), (8, 106), (11, 102), (16, 115), (21, 104), (25, 118), (31, 110)]
    )
    count = make_count(
        series,
        "impulse",
        [
            ("0", 5, "L"),
            ("1", 8, "H"),
            ("2", 11, "L"),
            ("3", 16, "H"),
            ("4", 21, "L"),
            ("5", 25, "H"),
        ],
    )
    with condition(mode, series if mode != "A" else None, None):
        audit = audit_count(series, count, key="imp", base_scale=2)
    rows.append(
        {
            "case": "test_label_audit: R-IMP-3 sentetik itki (N=2)",
            "expected": "geçersiz",
            "got": "geçerli" if audit.valid else "geçersiz",
            "detail": ", ".join(dict.fromkeys(v.rule_id.value for v in audit.violations)),
            "ok": audit.valid is False,
        }
    )
    cases = json.loads((ROOT / "tests" / "golden" / "verified_wave_counts.json").read_text("utf-8"))
    for case in cases["cases"]:
        series, pivots = _golden_case_series(case["prices"], GOLDEN_SPACING)
        pos = WavePosition(case["position"]) if case["position"] is not None else None
        with condition(mode, series if mode != "A" else None, None):
            outcome = analyze_pivots(pivots, max_depth=int(case["max_depth"]), position=pos)
        produced = {node.structure.value for node in outcome.counts}
        forbidden = {StructureKind(f).value for f in case["forbidden_structures"]}
        bad = sorted(produced & forbidden)
        # False positive: a forbidden structure, or a count where none is expected.
        ok = not bad and not (
            case["expected_status"] == "corrective_or_uncertain" and outcome.counts
        )
        lost = case["expected_status"] == "counted" and not outcome.counts
        by_bar = {q.index: q for q in pivots}
        extra = "; ".join(
            f"{node.structure.value} "
            + "-".join(f"{by_bar[i].price:g}" for i in node.pivot_indices)
            for node in outcome.counts
            if not ok
            and (node.structure.value in forbidden or case["expected_status"] != "counted")
        )
        rows.append(
            {
                "case": f"verified_wave_counts: {case['id']}",
                "expected": f"{case['expected_status']}; yasak: {', '.join(sorted(forbidden)) or '—'}",
                "got": f"{outcome.status}; {', '.join(sorted(produced)) or 'sayım yok'}",
                "detail": extra or ", ".join(bad) or ("beklenen sayım yok" if lost else "—"),
                "ok": ok,
                "lost": lost,
            }
        )
    return rows


# --------------------------------------------------------------------------- report


def _best(r: dict[str, Any]) -> str:
    if r["exact"] is not None:
        return f"#{r['exact']}"
    if r["tolerant"] is not None:
        return f"≈#{r['tolerant']}"
    return "—"


def _rank_cell(rec_: dict[str, Any]) -> str:
    ranks = rec_.get("ranks")
    if ranks is None:
        return "—"
    oto = " / ".join(_best(ranks["oto"][m]) for m in MODES)
    if rec_.get("n_label") is None:
        lab = "N_label yok"
    else:
        lab = " / ".join(_best(ranks["N_label"][m]) for m in MODES)
    return f"oto {oto} · N_label {lab}"


def _summary_counts(results: dict[str, dict[str, Any]], keys: Sequence[str]) -> tuple[int, int]:
    valid = sum(results["audit"][k]["valid"] is True for k in keys)
    first = sum(
        any(
            results["audit"][k]["ranks"][n][m]["exact"] == 1
            or results["audit"][k]["ranks"][n][m]["tolerant"] == 1
            for n in ("oto", "N_label")
            for m in MODES
        )
        for k in keys
        if "ranks" in results["audit"][k]
    )
    return valid, first


def render(data: dict[str, Any]) -> str:
    conds = data["conditions"]
    gold_keys = data["gold_keys"]
    new_keys = data["new_keys"]
    lines = [
        "# İç yapı doğrulaması deneyi (A / E1 / E2 / E3)",
        "",
        (
            "`scripts/experiments/inner_structure.py` üretir; elle düzenlenmez. Kural belgesi, "
            "`config/` ve `src/` değişmedi: deney anahtarları yalnızca betikte, süreç içi yama "
            "olarak (`RecursiveParser._leg_span`). Bütün koşullarda P31 kuralları açık, R-FRC-3 "
            "açık; aracın rakip sayımları da aynı koşulla üretilir. Kural önerisi yoktur."
        ),
        "",
        "## Koşullar",
        "",
        "- **A**: mevcut kod (R-FRC-4 merdiveni: kendi ölçek, N/2, N/4; sonra R-FRC-5).",
        (
            f"- **E1**: L mumluk bacak, N = max(2, ⌊L/{SCAN_COARSE}⌋) … max(2, ⌊L/{SCAN_FINE}⌋) "
            "kabadan inceye taranır; 5'li ve 3'lü için ayrı ayrı, o türü veren ilk ölçek "
            "alınır. Etiket ZD'de bulunmayan tür için aynı tarama alt veride (L alt mum). "
            "R-PIV-6 her iki veride A gibi. Diyagonalin 1-3-5'i, A gibi, ilk doğrulayan "
            "ölçeğin türünü kullanır."
        ),
        (
            "- **E2**: E1 + alt veride dış mum (bir alt ölçekte hem tepe hem dip olan mum ya da "
            "etiket ZD dış mumunun tepe ve dibini taşıyan tek alt mum) iki sırayla denenir; biri "
            f"doğrulanırsa geçer (aralıkta en çok {MAX_ORDERED_OUTSIDE} dış mum = 2^"
            f"{MAX_ORDERED_OUTSIDE} sıra). Etiket ZD'de R-PIV-6 aynen."
        ),
        (
            "- **E3**: E2 + diyagonalin 1-3-5'inde bacak hem 3'lü hem 5'li doğrulanabiliyorsa "
            "bütün bacakları aynı türde yapan atama aranır (R-DIA-3)."
        ),
        "",
        "## Kısa özet",
        "",
        (
            "| Koşul | Altın (9) geçerli | Altın #1 | Yeni dosya (7) geçerli | Yeni #1 | "
            "Oto N aday, altın full / recent | Sahte pozitif | Süre (sn) |"
        ),
        "|---|---|---|---|---|---|---|---|",
    ]
    base_totals = None
    for c in conds:
        r = data["results"][c]
        gv, g1 = _summary_counts(r, gold_keys)
        nv, n1 = _summary_counts(r, new_keys)
        totals = [
            sum(f["candidates"].get(m, {}).get("total", 0) for f in r["gold_files"].values())
            for m in MODES
        ]
        if base_totals is None:
            base_totals = totals
        ratio = " / ".join(
            f"{t} (×{t / b:.2f})" if b else f"{t}" for t, b in zip(totals, base_totals, strict=True)
        )
        fp = r["false_positives"]
        fp_text = "—" if fp is None else f"{sum(not x['ok'] for x in fp)}/{len(fp)}"
        secs = sum(f["seconds"]["total"] for f in r["files"].values())
        lines.append(f"| {c} | {gv}/9 | {g1} | {nv}/7 | {n1} | {ratio} | {fp_text} | {secs:.0f} |")
    lines += [
        "",
        (
            "#1: sayım oto N ya da N_label'da, full ya da recent'te birinci sırada (birebir ya "
            "da ±2 mum). Aday: oto N'de aracın etikete bakmadan bulduğu geçerli sayım sayısı, "
            "altın P31 dosyalarının toplamı; parantezde A'ya oran. Sahte pozitif: geçersiz "
            "beklenen fikstürlerden geçerli çıkan / toplam. Süre: denetim + oto N + N_label "
            "analizleri, bütün dosyalar."
        ),
        "",
    ]

    # per count
    lines += [
        "## 1. Sayım başına",
        "",
        (
            "Sıra hücresi: `oto full / recent · N_label full / recent`; `#k` birebir, `≈#k` "
            "yalnızca ±2 mumla, `—` yok. İlk engel: denetimin ilk ihlali (parantez içi bacak)."
        ),
        "",
    ]
    for title, keys in (
        ("Altın sayımlar (P31)", gold_keys),
        ("Yeni dosya (SOL 5m 1535Z–0515Z)", new_keys),
    ):
        lines += [f"### {title}", ""]
        header = "| Sayım | Yapı | " + " | ".join(conds) + " |"
        lines += [header, "|---|---|" + "---|" * len(conds)]
        for k in keys:
            cells = []
            for c in conds:
                a = data["results"][c]["audit"][k]
                state = "geçerli" if a["valid"] else "geçersiz"
                block = "" if a["valid"] else f"; ilk engel {a['first']}"
                if a["status"] == "not_on_scale":
                    block += f" (ölçekte yok: {', '.join(a['missing_pivots']) or 'pivotlar ortak bir ölçekte değil ya da R-PIV-6'})"
                cells.append(f"{state}{block}<br>{_rank_cell(a)}")
            a0 = data["results"][conds[0]]["audit"][k]
            lines.append(f"| {_short(k)} | {a0['structure']} | " + " | ".join(cells) + " |")
        lines.append("")
        lines += [
            (
                "Bacak başına doğrulanan tür (5 = itkisel/diyagonal, 3 = düzeltici, — = "
                "doğrulanmadı) ve tüm ihlaller:"
            ),
            "",
            "| Sayım | " + " | ".join(conds) + " |",
            "|---|" + "---|" * len(conds),
        ]
        for k in keys:
            cells = []
            for c in conds:
                a = data["results"][c]["audit"][k]
                legs = " ".join(f"{lab}:{t}" for lab, t in a["legs"].items())
                cells.append(f"{legs}<br>{', '.join(a['violations']) or 'ihlal yok'}")
            lines.append(f"| {_short(k)} | " + " | ".join(cells) + " |")
        lines.append("")

    # candidates
    lines += [
        "## 2. Gevşeme: oto N'de geçerli aday sayısı ve yapı türleri",
        "",
        "Etikete bakılmadan, dosyanın oto N analizinde aracın bulduğu bütün geçerli sayımlar.",
        "",
        "| Dosya | Koşul | N | full toplam | full türler | recent toplam | recent türler |",
        "|---|---|---|---|---|---|---|",
    ]
    for group in ("gold_files", "new_files"):
        stems = sorted(data["results"][conds[0]][group])
        for stem in stems:
            for c in conds:
                cand = data["results"][c][group][stem]["candidates"]
                full, recent = cand.get("full", {}), cand.get("recent", {})

                def kinds(x: dict[str, Any]) -> str:
                    return ", ".join(f"{k} {v}" for k, v in x.get("kinds", {}).items()) or "—"

                lines.append(
                    f"| {stem.replace('USDT', '')[:32]} | {c} | {full.get('base', '—')} | "
                    f"{full.get('total', '—')} | {kinds(full)} | {recent.get('total', '—')} | "
                    f"{kinds(recent)} |"
                )
    lines.append("")
    lines += ["Altın P31 dosyalarının toplamı (oto N), yapı türüne göre:", ""]
    lines += ["| Koşul | full | recent |", "|---|---|---|"]
    for c in conds:
        cells = []
        for m in MODES:
            agg: Counter[str] = Counter()
            for f in data["results"][c]["gold_files"].values():
                agg.update(f["candidates"].get(m, {}).get("kinds", {}))
            cells.append(", ".join(f"{k} {v}" for k, v in sorted(agg.items())) or "—")
        lines.append(f"| {c} | " + " | ".join(cells) + " |")
    lines.append("")

    # false positives
    lines += [
        "## 3. Sahte pozitif: geçersiz beklenen fikstürler",
        "",
        (
            "Betikten, pytest değil. `verified_wave_counts.json` senaryoları pivot dizisidir; "
            f"her pivot {GOLDEN_SPACING} mum arayla `label_helpers.series_from_vertices` mumlarına "
            "konur (E koşulları ölçek taraması için mum ister); A aynı mumlarla koşar. "
            "`tests/fixtures/labels/invalid` biçimce geçersiz etiket dosyasıdır (içe aktarma "
            "reddeder), sayım denetimine girmez."
        ),
        "",
    ]
    header = "| Fikstür | Beklenen | " + " | ".join(conds) + " |"
    lines += [header, "|---|---|" + "---|" * len(conds)]
    fp_cases = [x["case"] for x in data["results"][conds[0]]["false_positives"]]
    for i, case in enumerate(fp_cases):
        cells = []
        for c in conds:
            x = data["results"][c]["false_positives"][i]
            mark = "✓" if x["ok"] else "✗ SAHTE POZİTİF"
            detail = f" ({x['detail']})" if x["detail"] and x["detail"] != "—" else ""
            cells.append(f"{mark} {x['got']}{detail}")
        expected = data["results"][conds[0]]["false_positives"][i]["expected"]
        lines.append(f"| {case} | {expected} | " + " | ".join(cells) + " |")
    lines.append("")

    # time
    lines += [
        "## 4. Süre",
        "",
        (
            "Dosya başına, saniye: denetim + oto N (full, recent) + N_label (full, recent). "
            "Aynı makine, tek süreç, sırayla. E koşullarında bacak doğrulaması dosya içinde "
            "bütün N ve kipler arasında paylaşılır (bacak doğrulaması sayım N'inden bağımsız)."
        ),
        "",
    ]
    header = "| Dosya | " + " | ".join(conds) + " | E3 / A |"
    lines += [header, "|---|" + "---|" * len(conds) + "---|"]
    stems = sorted(data["results"][conds[0]]["files"])
    for stem in stems:
        secs = [data["results"][c]["files"][stem]["seconds"]["total"] for c in conds]
        ratio = (
            f"×{secs[conds.index('E3')] / secs[0]:.1f}"
            if "E3" in conds and conds[0] == "A" and secs[0]
            else "—"
        )
        lines.append(
            f"| {stem.replace('USDT', '')[:40]} | "
            + " | ".join(f"{s:.1f}" for s in secs)
            + f" | {ratio} |"
        )
    lines.append("")
    lines += [
        "E koşullarının iç sayaçları (bütün dosyalar):",
        "",
        (
            "| Koşul | ZD ölçeği | alt ölçek | E2 dış mumlu aralık | E2 sıra | E2 atlanan (>"
            f"{MAX_ORDERED_OUTSIDE}) | E2 tek-mum engeli kalkan | E1/E2 diyagonal süzülen |"
        ),
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in conds:
        if c == "A":
            continue
        agg = Counter()
        for f in data["results"][c]["files"].values():
            agg.update(f["stats"] or {})
        lines.append(
            f"| {c} | {agg['an_scales']} | {agg['lo_scales']} | {agg['e2_outside_spans']} | "
            f"{agg['e2_sequences']} | {agg['e2_skipped']} | {agg['e2_same_candle_lifted']} | "
            f"{agg['diag_filtered']} |"
        )
    lines += [
        "",
        "## Ölçüm notları",
        "",
        (
            "- Doğrulanan bacak üst ağaca alt ağacı olmadan, yapı + ölçek + alt dalga sayısıyla "
            "geçer (A'nın R-FRC-5 bacağı gibi). Alt ağaç kurulurken fraktal denetimden geçti. "
            "Puanlamanın alt ağaca bakan kısımları bu yüzden E'de A'dan farklı görebilir; "
            "geçerlilik etkilenmez."
        ),
        (
            "- E'de bacak, uçları o ölçeğin pivotu (aynı tür) değilse o ölçekte denenmez "
            "(A'daki gibi). Alt veride üst bacağın iki ucu P28 gereği her ölçekte pivottur; "
            "alt bacakların uçları ise o alt ölçeğin pivotu olmalıdır."
        ),
        (
            "- Etiket ZD dış mumu için R-PIV-6 kapsamı A'daki gibi analizin ölçekleridir "
            "(`outside_bars_of`)."
        ),
        (
            "- Boş analizlerde yakın-ret (near-miss) araması kapatıldı (yalnızca "
            "`nearest_rejected`'i besler; burada raporlanmıyor)."
        ),
        "- Derinlik bütçesi 2 (analiz varsayılanı), her koşulda aynı.",
        "",
    ]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- main


def _per_file_sets() -> tuple[list[GoldSet], list[GoldSet]]:
    gold = discover_label_set(P31_DIR)
    if not gold.ok:
        raise SystemExit("P31 etiketleri geçersiz")
    gold_sets = [
        label_set_of_file(entry.json_path)
        for entry in gold.entries
        if entry.label_file is not None and entry.label_file.counts
    ]
    new = label_set_of_file(NEW_FILE)
    return gold_sets, [new]


def run(conds: Sequence[str], with_fp: bool, log: Callable[[str], None]) -> dict[str, Any]:
    gold_sets, new_sets = _per_file_sets()
    data: dict[str, Any] = {"conditions": list(conds), "results": {}}
    gold_keys: list[str] = []
    new_keys: list[str] = []
    for c in conds:
        res: dict[str, Any] = {"audit": {}, "files": {}, "gold_files": {}, "new_files": {}}
        for group, sets, keys in (
            ("gold_files", gold_sets, gold_keys),
            ("new_files", new_sets, new_keys),
        ):
            for gs in sets:
                stem = gs.entries[0].json_path.stem
                log(f"{c} {stem} ...")
                m = measure_file(gs, c)
                log(f"  {m['seconds']}")
                res["files"][stem] = res[group][stem] = m
                res["audit"].update(m["counts"])
                if c == conds[0]:
                    keys.extend(m["counts"])
        log(f"{c} sahte pozitif fikstürleri ...")
        t_fp = time.perf_counter()
        res["false_positives"] = false_positives(c) if with_fp else None
        log(f"  {time.perf_counter() - t_fp:.1f} sn")
        data["results"][c] = res
    data["gold_keys"] = gold_keys
    data["new_keys"] = new_keys
    return data


def main(argv: Sequence[str] | None = None) -> int:
    """Run the experiment and write the report (and the raw JSON next to it)."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--json", type=Path, default=None, help="raw results (default: none)")
    parser.add_argument("--conditions", default=",".join(CONDITIONS))
    parser.add_argument("--skip-fp", action="store_true")
    parser.add_argument(
        "--from-json",
        type=Path,
        nargs="+",
        default=None,
        help="render one report from raw results of separate runs (no measurement)",
    )
    args = parser.parse_args(argv)
    conds = [c.strip() for c in args.conditions.split(",") if c.strip()]
    if any(c not in CONDITIONS for c in conds):
        parser.error(f"conditions: {CONDITIONS}")

    def log(text: str) -> None:
        print(text, file=sys.stderr, flush=True)

    if args.from_json:
        parts = [json.loads(path.read_text("utf-8")) for path in args.from_json]
        results = {c: r for part in parts for c, r in part["results"].items()}
        data = {
            "conditions": [c for c in CONDITIONS if c in results],
            "results": results,
            "gold_keys": parts[0]["gold_keys"],
            "new_keys": parts[0]["new_keys"],
        }
        args.out.write_text(render(data), encoding="utf-8", newline="\n")
        return 0

    data = run(conds, not args.skip_fp, log)
    if args.json is not None:
        args.json.write_text(json.dumps(data, ensure_ascii=False, indent=1, default=str), "utf-8")
    args.out.write_text(render(data), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
