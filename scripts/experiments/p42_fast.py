"""P42: same search result, less repeated work (experiment only; ``src`` is unchanged).

``install(lower=..., joint=...)`` replaces two engine functions in this process:

  lower  R-FRC-5 lower timeframe verification. A leg's ends, anchored pivots and parser are built
         once per leg, not once per (leg, depth, wave position), and its interior pivots are cut
         out by binary search instead of scanning the whole lower series.
  joint  R-PIV-2 equal-wick variants. The engine parses every variant on its own and, for each,
         replays the statistics of every span it shares with an earlier one. Two variants have the
         same pivot kinds and prices at every position (a run of equal wicks gives one pivot), so
         their search trees are the same; only the bars at the tied positions differ. Here one
         search walks that tree for all variants at once. Every partial result carries the set of
         variants it holds for (an ``int`` used as a bit set) and is split only where they differ.

Nothing is cut or bounded: every variant is still searched completely. The statistics
(attempted groupings, rejections with their first message, partial counts) are the ones the
engine reports: a state counts once for each variant that reaches it, and the first message is
that of the lowest variant, in its own search order.
"""

from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

from elliottlens.parser import decision, lower_tf, recursive
from elliottlens.parser.candidates import limit_tie_variants
from elliottlens.parser.recursive import (
    _END_KIND,
    _START_KIND,
    ABC_FAMILY,
    ABC_POSITIONS,
    ATOMIC_LEG_COUNT,
    COMPLEX_FAMILY,
    DOUBLE_POSITIONS,
    FIVE_LEG_COUNT,
    FOUR_PIVOT_COUNT,
    IMPULSE_POSITIONS,
    MOTIVE_FAMILY,
    RECENT_END_OFFSETS,
    THREE_LEG_COUNT,
    TRIANGLE_FAMILY,
    TRIANGLE_POSITIONS,
    TRIPLE_POSITIONS,
    RecursiveParser,
    RuleRejectionStat,
    _node_sort_key,
    _option_key,
    _redegree,
    _sanitize_ties,
    end_matches_last_move,
    labels_verified,
    same_bar_high_low_bars,
    wave_node_to_wave,
    without_outside_bars,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.validators.fractal import check_wave_fractal
from elliottlens.validators.types import StructureKind

NO_PIVOTS = "Leg has no interior pivots on the lowest scale (base degree, unverified)"
OUTSIDE_END = ("R-PIV-6: Leg starts or ends at a bar that is both a high and a low pivot on "
               "the verifying scale (intra-bar order unknown, unverified there)")
OUTSIDE_SPAN = ("R-PIV-6: Leg spans a bar that is both a high and a low pivot on the verifying "
                "scale (intra-bar order unknown, unverified there)")
ROOT_UNVERIFIED = "Count rejected: its legs are base degree without verified internal pivots"
ROOT_END = ("R-DEC-5: count end pivot kind does not match its last move "
            "(down must end at L, up at H)")
FIVE_FAMILIES = ((MOTIVE_FAMILY, IMPULSE_POSITIONS), (TRIANGLE_FAMILY, TRIANGLE_POSITIONS),
                 (COMPLEX_FAMILY, TRIPLE_POSITIONS))
THREE_FAMILIES = ((ABC_FAMILY, ABC_POSITIONS), (COMPLEX_FAMILY, DOUBLE_POSITIONS))

# A number per variant, bit-sliced: plane k holds bit k of every variant's number.
Planes = list[int]


def add_planes(a: Planes, b: Planes) -> Planes:
    """Sum per variant of two bit-sliced numbers."""
    out, carry = [], 0
    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else 0
        y = b[i] if i < len(b) else 0
        both = x ^ y
        out.append(both ^ carry)
        carry = (x & y) | (carry & both)
    if carry:
        out.append(carry)
    return out


def total(planes: Planes, mask: int) -> int:
    """Sum over the variants of ``mask``."""
    return sum((plane & mask).bit_count() << k for k, plane in enumerate(planes))


def low_bit(mask: int) -> int:
    """The lowest variant of a non-empty set."""
    return (mask & -mask).bit_length() - 1


class _Level(RecursiveParser):
    """The engine's own rule evaluation for one scale; its rejections go to ``sink``."""

    def __init__(self, sink: Callable[[int, RuleId, str], None], level: int, **kw: Any) -> None:
        super().__init__(level=level, **kw)
        self._sink = sink

    def _record(self, rule_id: RuleId, message: str) -> None:
        self._sink(self._level, rule_id, message)


class JointSearch:
    """One search over all equal-wick ``variants`` of a count scale (module docstring)."""

    def __init__(self, variants: Sequence[tuple[Pivot, ...]], sub_scales: Sequence[Sequence[Pivot]],
                 lower: Any, max_depth: int, max_counts: int, allow_root_triangle: bool) -> None:
        self.size = len(variants)
        self.full = (1 << self.size) - 1
        self.lower = lower
        self.max_depth = max_depth
        self.max_counts = max_counts
        self.mask = self.full  # variants the running rule evaluation stands for
        # (level, rule) -> [count, lowest variant, its first message]
        self.stats: dict[tuple[int, RuleId], list[Any]] = {}
        self.attempted = 0
        self.published: list[tuple[int, tuple[Any, ...]]] = []
        raw = [tuple(s) for s in sub_scales]
        self.levels = [list(variants)]
        for scale in raw:
            done: dict[tuple[int, ...], tuple[Pivot, ...]] = {}
            level = []
            for pivots in self.levels[-1]:
                bars = tuple(p.index for p in pivots)
                if bars not in done:
                    done[bars] = _sanitize_ties(scale, frozenset(bars))
                level.append(done[bars])
            self.levels.append(level)
        self.rules = [
            _Level(self._sink, i, max_depth=max_depth, max_counts_per_span=max_counts,
                   allow_root_triangle=allow_root_triangle and i == 0)
            for i in range(len(self.levels))]
        # Per level and position: the variants of each bar there (one entry: no tie).
        self.bars: list[list[dict[int, int]]] = []
        self.moves: list[list[list[int]]] = []  # positions a leg from each position may end at
        for level in self.levels:
            at: list[dict[int, int]] = [{} for _ in level[0]]
            grouped: dict[int, tuple[tuple[Pivot, ...], int]] = {}
            for v, pivots in enumerate(level):
                seen, mask = grouped.get(id(pivots), (pivots, 0))
                grouped[id(pivots)] = (seen, mask | 1 << v)
            for pivots, mask in grouped.values():
                for pos, p in enumerate(pivots):
                    at[pos][p.index] = at[pos].get(p.index, 0) | mask
            self.bars.append(at)
            first = level[0]
            self.moves.append([
                [b for b in range(a + 1, len(first))
                 if first[b].price != p.price
                 and p.kind == _START_KIND[1 if first[b].price > p.price else -1]
                 and first[b].kind == _END_KIND[1 if first[b].price > p.price else -1]]
                for a, p in enumerate(first)])
        # Outside bars are judged on the raw scale (R-PIV-6); position of every other bar.
        self.outside = [frozenset[int](), *(same_bar_high_low_bars(s) for s in raw)]
        self.pos_of = [
            {bar: (pos, mask) for pos, options in enumerate(at) for bar, mask in options.items()
             if bar not in out}
            for at, out in zip(self.bars, self.outside, strict=True)]
        self.blocked = [
            {pos: hit for pos, options in enumerate(at)
             if (hit := sum(mask for bar, mask in options.items() if bar in out))}
            for at, out in zip(self.bars, self.outside, strict=True)]
        self._by_bar: dict[tuple[int, int], dict[int, Pivot]] = {}
        self._spans: dict[tuple[Any, ...], list[Any]] = {}
        self._legs: dict[tuple[Any, ...], list[Any]] = {}
        self._tails: dict[tuple[Any, ...], list[Any]] = {}

    @staticmethod
    def fits(variants: Sequence[tuple[Pivot, ...]]) -> bool:
        """Whether every variant has the same kinds and prices by position (always, if every run
        of same-kind pivots is an equal-wick one)."""
        shape = [(p.kind, p.price) for p in variants[0]]
        return len(shape) >= FOUR_PIVOT_COUNT and all(
            len(v) == len(shape) and all((p.kind, p.price) == s for p, s in zip(v, shape, strict=True))
            and without_outside_bars(v) == v for v in variants)

    # ----------------------------------------------------------------- statistics

    def _sink(self, level: int, rule_id: RuleId, message: str) -> None:
        count, first = self.mask.bit_count(), low_bit(self.mask)
        row = self.stats.get((level, rule_id))
        if row is None:
            self.stats[(level, rule_id)] = [count, first, message]
            return
        row[0] += count
        if first < row[1]:
            row[1], row[2] = first, message

    def _note(self, level: int, mask: int, rule_id: RuleId, message: str) -> None:
        self.mask = mask
        self._sink(level, rule_id, message)

    def rejections(self) -> tuple[RuleRejectionStat, ...]:
        """Per rule: every rejection, and the message the engine reports for it."""
        rows: dict[RuleId, tuple[int, int, int, str]] = {}
        for (level, rule_id), (count, first, message) in self.stats.items():
            seen = rows.get(rule_id)
            if seen is None:
                rows[rule_id] = (count, first, level, message)
            else:
                best = min((seen[1], seen[2], seen[3]), (first, level, message), key=lambda r: r[:2])
                rows[rule_id] = (seen[0] + count, *best)
        return tuple(RuleRejectionStat(rule_id, rows[rule_id][0], rows[rule_id][3])
                     for rule_id in sorted(rows, key=lambda item: item.value))

    # ----------------------------------------------------------------- pivots

    def by_bar(self, level: int, variant: int) -> dict[int, Pivot]:
        """``RecursiveParser._all_by_bar`` of ``variant`` on ``level``."""
        found = self._by_bar.get((level, variant))
        if found is None:
            found = {} if level == len(self.levels) - 1 else dict(self.by_bar(level + 1, variant))
            pivots = self.levels[level][variant]
            own = same_bar_high_low_bars(pivots)
            found.update({p.index: p for p in pivots if p.index not in own})
            self._by_bar[(level, variant)] = found
        return found

    def _split(self, level: int, positions: Sequence[int], mask: int) -> list[int]:
        """``mask`` split into sets of variants with the same bars at ``positions``."""
        parts = [mask]
        for pos in positions:
            options = self.bars[level][pos]
            if len(options) > 1:
                parts = [both for part in parts for m in options.values() if (both := part & m)]
        return parts

    # ----------------------------------------------------------------- search

    def leg(self, level: int, a: int, b: int, depth: int, position: Any, mask: int) -> list[Any]:
        """``_leg_span``: ``(variants, parses, one parse per structure)``, only where any."""
        key = (level, a, b, depth, position)
        memo = self._legs.get(key)
        if memo is None:
            memo = self._legs[key] = [0, []]
        new = mask & ~memo[0]
        if new:
            memo[0] |= new
            for m, nodes in self._compute_leg(level, a, b, depth, position, new):
                by_struct: dict[Any, Any] = {}
                for node in nodes:
                    by_struct.setdefault(_option_key(node), node)
                memo[1].append((m, nodes, tuple(by_struct.values())))
        found = memo[1]
        return [(m & mask, nodes, few) for m, nodes, few in found if m & mask] if found else found

    def _compute_leg(self, level: int, a: int, b: int, depth: int, position: Any, mask: int) -> list[Any]:
        found = [(m, nodes) for m, nodes in self.span(level, a, b, depth, position, mask) if nodes]
        rest = mask
        for m, _ in found:
            rest &= ~m
        if rest and b - a > ATOMIC_LEG_COUNT and level + 1 < len(self.levels):
            for m, nodes in self._finer(level, a, b, depth, position, rest):
                found.append((m, nodes))
                rest &= ~m
        if rest and self.lower is not None:
            for part in self._split(level, (a, b), rest):
                pivots = self.levels[level][low_bit(part)]
                nodes, reason = self.lower.verify(pivots[a], pivots[b], depth, position)
                if reason is not None:
                    self._note(level, part, reason.rule_id, reason.message)
                if nodes:
                    found.append((part, nodes))
        return found

    def _finer(self, level: int, a: int, b: int, depth: int, position: Any, mask: int) -> list[Any]:
        """``_verify_on_finer`` of the leg ``a..b`` of ``level``."""
        out: list[Any] = []
        for part in self._split(level, (a, b), mask):
            pivots = self.levels[level][low_bit(part)]
            out += self._finer_bars(level, pivots[a].index, pivots[b].index, depth, position, part)
        return out

    def _finer_bars(self, level: int, start: int, end: int, depth: int, position: Any, mask: int) -> list[Any]:
        finer = level + 1
        if finer >= len(self.levels):
            self._note(level, mask, RuleId.R_FRC_4, NO_PIVOTS)
            return []
        if start in self.outside[finer] or end in self.outside[finer]:
            self._note(level, mask, RuleId.R_PIV_6, OUTSIDE_END)
            return self._finer_bars(finer, start, end, depth, position, mask)
        a, with_a = self.pos_of[finer].get(start, (0, 0))
        b, with_b = self.pos_of[finer].get(end, (0, 0))
        here = mask & with_a & with_b
        if missing := mask & ~here:
            self._note(level, missing, RuleId.R_FRC_4, NO_PIVOTS)
        if not here:
            return []
        out: list[Any] = []
        crossed = 0
        for pos, variants in self.blocked[finer].items():
            if a <= pos <= b:
                crossed |= variants
        crossed &= here
        if crossed:
            self._note(level, crossed, RuleId.R_PIV_6, OUTSIDE_SPAN)
            out += self._finer_bars(finer, start, end, depth, position, crossed)
        if here := here & ~crossed:
            out += [(m, nodes) for m, nodes, _ in self.leg(finer, a, b, depth, position, here)]
        return out

    def span(self, level: int, a: int, b: int, depth: int, position: Any, mask: int) -> list[Any]:
        """``_parse_span``: ``(variants, parses)``, only where there is a parse."""
        key = (level, a, b, depth, position)
        memo = self._spans.get(key)
        if memo is None:
            memo = self._spans[key] = [0, []]
        new = mask & ~memo[0]
        if new:
            memo[0] |= new
            found = self._compute_span(level, a, b, depth, position, new)
            memo[1] += found
            if level == 0:
                self.published += found
        return [(m & mask, nodes) for m, nodes in memo[1] if m & mask]

    def _compute_span(self, level: int, a: int, b: int, depth: int, position: Any, mask: int) -> list[Any]:
        length = b - a
        if length == ATOMIC_LEG_COUNT:
            return [(m, nodes) for m, nodes in self._finer(level, a, b, depth, position, mask) if nodes]
        rules = self.rules[level]
        pivots = self.levels[level]
        collected: list[tuple[int, Any]] = []
        if length in (THREE_LEG_COUNT, FIVE_LEG_COUNT):
            for part in self._split(level, range(a, b + 1), mask):
                self.mask = part
                nodes = rules._geometric_nodes(pivots[low_bit(part)][a: b + 1], position=position)
                collected += [(part, node) for node in nodes]
        if depth > 0:
            for count, families, evaluate in (
                    (FIVE_LEG_COUNT, FIVE_FAMILIES, rules._evaluate_five_leg),
                    (THREE_LEG_COUNT, THREE_FAMILIES, rules._evaluate_three_leg)):
                if length < count:
                    continue
                for family, positions in families:
                    items, planes = self._suffixes((level, positions, depth, b), a, 0, mask)
                    self.attempted += total(planes, mask)
                    for part, bounds, options in items:
                        variant = low_bit(part)
                        self.mask = part
                        own = pivots[variant]
                        nodes = evaluate(self.by_bar(level, variant), list(options),
                                         tuple(own[i] for i in (a, *bounds)), position=position, family=family)
                        collected += [(part, node) for node in nodes]
        kept = []
        for part, node in collected:
            self.mask = part
            by_bar = self.by_bar(level, low_bit(part))
            if (rules._is_valid(check_wave_fractal(wave_node_to_wave(node, by_bar)))
                    and rules._holds_own_invalidation(node, by_bar)):
                kept.append((part, node, _node_sort_key(node)))
        # The bound per structure applies to one variant's list: split where the lists differ.
        parts: list[tuple[int, list[Any]]] = [(mask, [])]
        for part, node, key in kept:
            split = []
            for m, nodes in parts:
                if inside := m & part:
                    split.append((inside, [*nodes, (key, node)]))
                if outside := m & ~part:
                    split.append((outside, nodes))
            parts = split
        return [(m, self._bounded(nodes)) for m, nodes in parts if nodes]

    def _bounded(self, items: list[Any]) -> tuple[Any, ...]:
        """The engine's last step of a span: no duplicate, sorted, at most N per structure."""
        unique: dict[Any, Any] = {}
        for key, node in items:
            unique.setdefault(key, node)
        seen: dict[Any, int] = {}
        out = []
        for key in sorted(unique):
            node = unique[key]
            kind = _option_key(node)
            if seen.get(kind, 0) < self.max_counts:
                out.append(node)
                seen[kind] = seen.get(kind, 0) + 1
        return tuple(out)

    def _suffixes(self, family: tuple[Any, ...], prev: int, slot: int, mask: int) -> tuple[list[Any], Planes]:
        """Completions from ``prev`` to the span's end, and the last-leg attempts per variant."""
        key = (family, prev, slot)
        memo = self._tails.get(key)
        if memo is None:
            memo = self._tails[key] = [0, [], []]
        new = mask & ~memo[0]
        if new:
            memo[0] |= new
            level, positions, depth, end = family
            count = len(positions)
            items: list[Any] = []
            planes: Planes = []
            if slot == count - 1:
                if end in self._targets(level, prev, end):
                    planes = [new]
                    items = [(m, (end,), (few,))
                             for m, _, few in self.leg(level, prev, end, depth - 1, positions[slot], new)]
            else:
                stop = end - (count - slot) + 1
                for nxt in self.moves[level][prev]:
                    if nxt > stop:
                        break
                    legs = self.leg(level, prev, nxt, depth - 1, positions[slot], new)
                    if not legs:
                        continue
                    alive = 0
                    for m, _, _ in legs:
                        alive |= m
                    tails, attempts = self._suffixes(family, nxt, slot + 1, alive)
                    planes = add_planes(planes, [plane & alive for plane in attempts])
                    items += [(both, (nxt, *bounds), (few, *options))
                              for m, _, few in legs for t, bounds, options in tails if (both := m & t)]
            memo[1] += items
            memo[2] = add_planes(memo[2], planes)
        return [(m & mask, bounds, options) for m, bounds, options in memo[1] if m & mask], memo[2]

    def _targets(self, level: int, prev: int, end: int) -> tuple[int, ...]:
        moves = self.moves[level][prev]
        at = bisect_left(moves, end)
        return (end,) if at < len(moves) and moves[at] == end else ()

    # ----------------------------------------------------------------- roots

    def _roots(self, found: Sequence[tuple[int, Any]]) -> list[tuple[int, Any]]:
        """``_verified_roots``."""
        kept = []
        for mask, nodes in found:
            for node in nodes:
                if labels_verified(node):
                    kept.append((mask, _redegree(node, degree=0, label="root")))
                else:
                    self._note(0, mask, RuleId.R_FRC_4, ROOT_UNVERIFIED)
        return kept

    def parse(self, mode: str, position: Any) -> list[Any]:
        """Every variant's roots, in the order the engine finds them variant by variant."""
        last = len(self.levels[0][0]) - 1
        found: list[tuple[int, int, Any]] = []
        if mode != "recent":
            roots = self._roots(self.span(0, 0, last, self.max_depth, position, self.full))
            found = [(low_bit(m), i, node) for i, (m, node) in enumerate(roots)]
        else:
            kinds = [p.kind for p in self.levels[0][0]]
            for offset in RECENT_END_OFFSETS:
                end = last - offset
                for start in range(end - THREE_LEG_COUNT + 1):
                    if kinds[start] == kinds[end]:
                        continue
                    for m, node in self._roots(self.span(0, start, end, self.max_depth, position, self.full)):
                        if end_matches_last_move(node, self.by_bar(0, low_bit(m))):
                            found.append((low_bit(m), len(found), node))
                        else:
                            self._note(0, m, RuleId.R_DEC_5, ROOT_END)
        return [node for _, _, node in sorted(found, key=lambda item: item[:2])]

    def partials(self) -> list[Any]:
        """``verified_substructures`` of every variant that end before its last pivot."""
        ends = self.bars[0][-1]
        best: dict[Any, tuple[int, int, Any]] = {}
        for seq, (mask, nodes) in enumerate(self.published):
            for node in nodes:
                if len(node.pivot_indices) < FOUR_PIVOT_COUNT or not labels_verified(node):
                    continue
                open_ = sum(m for bar, m in ends.items() if node.end_pivot_index < bar) & mask
                if not open_:
                    continue
                key = _node_sort_key(node)
                rank = (low_bit(open_), seq)
                if key not in best or rank < best[key][:2]:
                    best[key] = (*rank, node)
        return [_redegree(node, 0, "partial") for _, _, node in best.values()]


class LastVariant:
    """What ``search_unverified`` reads of the parser after the parse: the last variant's legs."""

    def __init__(self, search: JointSearch) -> None:
        self.search = search
        self.variant = search.size - 1

    @property
    def pivots_by_bar(self) -> dict[int, Pivot]:
        return dict(self.search.by_bar(0, self.variant))

    def leg_options(self, pivots: Any, *, start_pos: int, end_pos: int, remaining_depth: int,
                    position: Any) -> tuple[Any, ...]:
        found = self.search.leg(0, start_pos, end_pos, remaining_depth, position, 1 << self.variant)
        return found[0][1] if found else ()


def joint_analyze(original: Callable[..., Any]) -> Callable[..., Any]:
    """``analyze_pivots`` with one search for all variants; one variant uses ``original``."""

    def analyze_pivots(pivots: Sequence[Pivot], *, mode: Any = "full",
                       max_depth: int = recursive.DEFAULT_MAX_DEPTH,
                       max_counts_per_span: int = recursive.DEFAULT_MAX_COUNTS_PER_SPAN,
                       position: Any = None, truncated_start: bool = False, sub_scales: Any = (),
                       lower_verifier: Any = None, allow_root_triangle: bool = False,
                       on_parsed: Any = None) -> Any:
        variants, truncated = limit_tie_variants(without_outside_bars(pivots), decision.VARIANT_LIMIT)
        if len(variants) < 2 or not JointSearch.fits(variants):
            return original(
                pivots, mode=mode, max_depth=max_depth, max_counts_per_span=max_counts_per_span,
                position=position, truncated_start=truncated_start, sub_scales=sub_scales,
                lower_verifier=lower_verifier, allow_root_triangle=allow_root_triangle, on_parsed=on_parsed)
        search = JointSearch(variants, sub_scales, lower_verifier, max_depth, max_counts_per_span,
                             allow_root_triangle)
        mark = decision._mark_tentative if truncated_start else (lambda node: node)
        unique: dict[Any, Any] = {}
        for node in search.parse(mode, position):
            if node.structure is StructureKind.UNKNOWN or not node.children:
                continue
            node = mark(node)
            unique.setdefault(_node_sort_key(node), node)
        attempted, rejected = search.attempted, search.rejections()
        partial = () if unique else tuple(sorted(
            (mark(node) for node in search.partials()),
            key=lambda n: (-n.end_pivot_index, n.start_pivot_index, _node_sort_key(n))))
        if on_parsed is not None:
            on_parsed(LastVariant(search), tuple(variants[-1]))
        return decision.ParseOutcome(
            status="counted" if unique else "corrective_or_uncertain",
            counts=tuple(sorted(unique.values(), key=decision._decision_sort_key)),
            fallback_label=None if unique else decision.FALLBACK_LABEL,
            tentative=truncated_start, attempted_groupings=attempted, rejected_by_rule=rejected,
            partial_counts=partial, variants_truncated=truncated)

    return analyze_pivots


# --------------------------------------------------------------------------- R-FRC-5


def fast_prepare(self: Any, start: Pivot, end: Pivot) -> Any:
    """``LowerTimeframeVerifier._prepare`` on the lower pivots between the two end candles."""
    lower = self.lower
    ranges = lower.bar_ranges
    if (not lower.scales or start.index > end.index
            or ranges[start.index][0] == ranges[start.index][1] or ranges[end.index][0] == ranges[end.index][1]):
        return _PREPARE(self, start, end)
    first = lower_tf._extreme(lower.candles, *ranges[start.index], start.kind)
    last = lower_tf._extreme(lower.candles, *ranges[end.index], end.kind)
    bars = _BARS.get(id(lower))
    if bars is None or bars[0] is not lower:
        bars = _BARS[id(lower)] = (lower, [[p.index for p in level] for level in lower.levels])
    levels = tuple(level[bisect_left(at, first): bisect_right(at, last)]
                   for level, at in zip(lower.levels, bars[1], strict=True))
    whole = self.lower
    self.lower = replace(whole, levels=levels)
    try:
        return _PREPARE(self, start, end)
    finally:
        self.lower = whole


_PREPARE: Any = lower_tf.LowerTimeframeVerifier._prepare
_BARS: dict[int, Any] = {}
_LEG_PARSERS: dict[int, Any] = {}


def fast_verify(self: Any, start: Pivot, end: Pivot, remaining_depth: int, position: Any) -> Any:
    """``LowerTimeframeVerifier._verify``: one prepared parser per leg, its memo kept."""
    owner = _LEG_PARSERS.get(id(self))
    if owner is None or owner[0] is not self:
        _LEG_PARSERS.clear()  # one analysis at a time
        _BARS.clear()
        owner = _LEG_PARSERS[id(self)] = (self, {})
    key = (start.index, start.kind, end.index, end.kind)
    ready = owner[1].get(key)
    if ready is None:
        prepared = fast_prepare(self, start, end)
        if isinstance(prepared, Violation):
            ready = prepared
        else:
            first, last, anchored = prepared
            usable = tuple(level for level in anchored.values() if level is not None)
            parser = RecursiveParser(max_depth=self.max_depth, max_counts_per_span=self.max_counts_per_span,
                                     sub_scales=usable)
            scale = usable[0][0].scale
            a = lower_tf._lower_pivot(start, first, self.lower.candles, scale)
            b = lower_tf._lower_pivot(end, last, self.lower.candles, scale)
            parser._reset((a, b))
            ready = (parser, a, b)
        owner[1][key] = ready
    if isinstance(ready, Violation):
        return (), ready
    parser, a, b = ready
    nodes = parser._verify_on_finer(a, b, remaining_depth, position)
    if not nodes:
        return (), Violation(
            RuleId.R_FRC_3,
            f"R-FRC-5: leg {start.index}->{end.index} is not verified on the "
            f"{self.lower.interval} candles either (R-FRC-3 holds)")
    return tuple(lower_tf._lifted(node, start, end, self.lower.interval) for node in nodes), None


def install(*, lower: bool = True, joint: bool = True) -> None:
    """Use the faster functions in this process (after ``p40_rule_ideas.install``; no MONO)."""
    from elliottlens.api import service

    if lower:
        lower_tf.LowerTimeframeVerifier._verify = fast_verify
    if joint:
        service.analyze_pivots = joint_analyze(decision.analyze_pivots)
