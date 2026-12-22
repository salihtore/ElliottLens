"""One search over all equal-wick variants of a count scale (P43; R-PIV-2).

Every choice of equal-wick pivots is a pivot sequence of its own ("variant"), and each has to be
searched completely. Every variant takes one pivot of each run, so all of them have the same
pivot kinds by position; they differ only in the bars at the tied positions (and in the price
there, where dropping an outside bar left neighbours of one kind, R-PIV-6). Their searches are
therefore nearly the same, and ``VariantSearch`` walks them as one. Every partial result carries
the set of variants it holds for (an ``int`` used as a bit set, bit ``v`` is variant ``v``) and
is split only where the variants differ.

The result is the one of parsing every variant on its own with ``RecursiveParser``, statistics
included: a rejection or an attempted grouping counts once for each variant that reaches it, and
the first message of a rule is that of the lowest variant, in its own search order. Nothing is
bounded or skipped, and no rule is decided here: the rules are the methods of
``RecursiveParser``. A single variant is simply a set of one.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from elliottlens.parser import recursive
from elliottlens.parser.candidates import _tie_runs
from elliottlens.parser.count_span import CountSpan
from elliottlens.parser.recursive import (
    ABC_FAMILY,
    ABC_POSITIONS,
    ATOMIC_LEG_COUNT,
    COMPLEX_FAMILY,
    COUNT_END_MESSAGE,
    DEFAULT_MAX_COUNTS_PER_SPAN,
    DOUBLE_POSITIONS,
    FIVE_LEG_COUNT,
    FOUR_PIVOT_COUNT,
    IMPULSE_POSITIONS,
    MOTIVE_FAMILY,
    NO_INTERIOR_PIVOT_MESSAGE,
    OUTSIDE_BAR_END_MESSAGE,
    OUTSIDE_BAR_SPAN_MESSAGE,
    RECENT_END_OFFSETS,
    THREE_LEG_COUNT,
    TRIANGLE_FAMILY,
    TRIANGLE_POSITIONS,
    TRIPLE_POSITIONS,
    UNVERIFIED_LEGS_MESSAGE,
    LegVerifier,
    RecursiveParser,
    RuleRejectionStat,
    WaveNode,
    _node_sort_key,
    _option_key,
    _redegree,
    _sanitize_ties,
    end_matches_last_move,
    labels_verified,
    same_bar_high_low_bars,
    wave_node_to_wave,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.fractal import check_wave_fractal
from elliottlens.validators.types import WavePosition
from elliottlens.validators.wave_ends import Wicks

_FIVE_FAMILIES = (
    (MOTIVE_FAMILY, IMPULSE_POSITIONS),
    (TRIANGLE_FAMILY, TRIANGLE_POSITIONS),
    (COMPLEX_FAMILY, TRIPLE_POSITIONS),
)
_THREE_FAMILIES = ((ABC_FAMILY, ABC_POSITIONS), (COMPLEX_FAMILY, DOUBLE_POSITIONS))
# Start and end pivot kind of an up (+1) or down (-1) leg (P15.4 pruning, ``leg_kinds_match``).
_LEG_KINDS = {1: ("L", "H"), -1: ("H", "L")}

_Nodes = tuple[WaveNode, ...]
# Parses with the variants they hold for; variants without a parse are left out.
_Found = list[tuple[int, _Nodes]]
# The same for a leg, plus one representative per structure (what a parent has to try).
_FoundLeg = list[tuple[int, _Nodes, _Nodes]]
# A number per variant, bit-sliced: plane ``k`` holds bit ``k`` of every variant's number.
_Planes = list[int]
# A completed grouping suffix: its variants, boundary positions and options per leg.
_Suffix = tuple[int, tuple[int, ...], tuple[_Nodes, ...]]
# Level, start position, end position, remaining depth, wave position.
_SpanKey = tuple[int, int, int, int, WavePosition | None]
# What the suffixes of one family have in common: level, positions, remaining depth, end.
_FamilyKey = tuple[int, tuple[WavePosition, ...], int, int]


def add_planes(a: _Planes, b: _Planes) -> _Planes:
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


def planes_total(planes: _Planes, mask: int) -> int:
    """Sum of a bit-sliced number over the variants of ``mask``."""
    return sum((plane & mask).bit_count() << k for k, plane in enumerate(planes))


def low_bit(mask: int) -> int:
    """The lowest variant of a non-empty set."""
    return (mask & -mask).bit_length() - 1


@dataclass(slots=True)
class _Rejections:
    """Rejections per (level, rule): count, and the first message of the lowest variant."""

    variants: int = 0  # the set the running rule evaluation stands for
    rows: dict[tuple[int, RuleId], tuple[int, int, str]] = field(default_factory=dict)

    def add(self, level: int, rule_id: RuleId, message: str) -> None:
        """One rejection in each of the current ``variants``."""
        count, first = self.variants.bit_count(), low_bit(self.variants)
        row = self.rows.get((level, rule_id))
        if row is not None:
            count += row[0]
            if row[1] <= first:
                _, first, message = row
        self.rows[(level, rule_id)] = (count, first, message)

    def by_rule(self) -> tuple[RuleRejectionStat, ...]:
        """Per rule over all levels; the coarsest level's message wins within a variant."""
        found: dict[RuleId, tuple[int, tuple[int, int, str]]] = {}
        for (level, rule_id), (count, first, message) in self.rows.items():
            seen, best = found.get(rule_id, (0, (first, level, message)))
            found[rule_id] = (seen + count, min(best, (first, level, message)))
        return tuple(
            RuleRejectionStat(rule_id, count, best[2])
            for rule_id, (count, best) in sorted(found.items(), key=lambda item: item[0].value)
        )


class _LevelRules(RecursiveParser):
    """``RecursiveParser``'s rule evaluation for one scale, with its rejections sent on."""

    def __init__(self, reject: Callable[[RuleId, str], None], **options: object) -> None:
        super().__init__(**options)  # type: ignore[arg-type]
        self._reject = reject

    def _record(self, rule_id: RuleId, message: str) -> None:
        self._reject(rule_id, message)


class _Level:
    """One scale of the R-FRC-4 chain: the pivot sequence every variant has on it.

    Attributes:
        pivots: The sequence of each variant (one shared object where variants agree).
        bars: Per position, the variants of each bar found there (one entry: no tie).
        outside_bars: Bars that are both a high and a low pivot on the raw scale (R-PIV-6).
        position_of: Of every other bar, its position and the variants that have it.
        blocked: Per position holding an outside bar, the variants that do.
    """

    def __init__(self, pivots: list[tuple[Pivot, ...]], outside_bars: frozenset[int]) -> None:
        self.pivots = pivots
        self.outside_bars = outside_bars
        self.bars: list[dict[int, int]] = [{} for _ in pivots[0]]
        self._kinds = [pivot.kind for pivot in pivots[0]]
        self._prices: list[dict[float, int]] = [{} for _ in pivots[0]]  # as ``bars``
        self._moves: dict[int, list[tuple[int, int, int]]] = {}
        sets: dict[int, tuple[tuple[Pivot, ...], int]] = {}
        for variant, sequence in enumerate(pivots):
            _, mask = sets.get(id(sequence), (sequence, 0))
            sets[id(sequence)] = (sequence, mask | 1 << variant)
        for sequence, mask in sets.values():
            for bars, prices, pivot in zip(self.bars, self._prices, sequence, strict=True):
                bars[pivot.index] = bars.get(pivot.index, 0) | mask
                prices[pivot.price] = prices.get(pivot.price, 0) | mask
        self.position_of = {
            bar: (position, mask)
            for position, options in enumerate(self.bars)
            for bar, mask in options.items()
            if bar not in outside_bars
        }
        self.blocked = {
            position: hit
            for position, options in enumerate(self.bars)
            if (hit := sum(mask for bar, mask in options.items() if bar in outside_bars))
        }

    def split(self, positions: Iterable[int], mask: int) -> list[int]:
        """``mask`` split into sets of variants with the same bars at ``positions``."""
        parts = [mask]
        for position in positions:
            options = self.bars[position]
            if len(options) > 1:
                parts = [both for part in parts for m in options.values() if (both := part & m)]
        return parts

    def directions(self, start: int, end: int) -> list[tuple[int, int]]:
        """``(direction, variants)`` of the leg ``start..end`` where a grouping may use it.

        A leg moves the price, and its end kinds fit its move (search pruning, P15.4).
        """
        kinds = (self._kinds[start], self._kinds[end])
        found: dict[int, int] = {}
        for low, with_low in self._prices[start].items():
            for high, with_high in self._prices[end].items():
                both = with_low & with_high
                if not both or low == high:
                    continue
                direction = 1 if high > low else -1
                if recursive.KIND_MISMATCH_PRUNING and kinds != _LEG_KINDS[direction]:
                    continue
                found[direction] = found.get(direction, 0) | both
        return list(found.items())

    def moves(self, start: int) -> list[tuple[int, int, int]]:
        """``(end, direction, variants)`` of every leg that may start at ``start``, by end."""
        found = self._moves.get(start)
        if found is None:
            found = self._moves[start] = [
                (end, direction, variants)
                for end in range(start + 1, len(self.bars))
                for direction, variants in self.directions(start, end)
            ]
        return found


class VariantSearch:
    """The parse of all ``variants`` of one count scale (module docstring)."""

    def __init__(
        self,
        variants: Sequence[tuple[Pivot, ...]],
        *,
        max_depth: int,
        max_counts_per_span: int,
        sub_scales: Sequence[Sequence[Pivot]] = (),
        lower_verifier: LegVerifier | None = None,
        allow_root_triangle: bool = False,
        wicks: Wicks | None = None,
    ) -> None:
        """Prepare the scales of the chain; arguments as for ``RecursiveParser``.

        Args:
            variants: At least one; all of one pivot sequence (``limit_tie_variants``), without
                outside bars (``without_outside_bars``).
        """
        self.attempted_groupings = 0
        self._size = len(variants)
        self._all = (1 << self._size) - 1
        self._lower = lower_verifier
        self._max_depth = max_depth
        self._max_counts = max_counts_per_span
        self._rejections = _Rejections()
        self._levels = [_Level(list(variants), frozenset())]
        for scale in sub_scales:
            coarser = self._levels[-1].pivots
            self._levels.append(
                _Level(_sanitized(tuple(scale), coarser), same_bar_high_low_bars(scale))
            )
        self._rules = [
            _LevelRules(
                self._rejecter(level),
                max_depth=max_depth,
                max_counts_per_span=max_counts_per_span,
                allow_root_triangle=allow_root_triangle and level == 0,
                wicks=wicks,
            )
            for level in range(len(self._levels))
        ]
        self._by_bar: dict[tuple[int, int], dict[int, Pivot]] = {}
        # Memos: the variants already searched, and what was found for them.
        self._spans: dict[_SpanKey, tuple[int, _Found]] = {}
        self._legs: dict[_SpanKey, tuple[int, _FoundLeg]] = {}
        self._tails: dict[
            tuple[_FamilyKey, int, int, int], tuple[int, list[_Suffix], _Planes]
        ] = {}
        self._count_scale_spans: _Found = []  # in the order they were completed

    # --- results --------------------------------------------------------------------------------

    @property
    def rejected_by_rule(self) -> tuple[RuleRejectionStat, ...]:
        """Rejections per rule over all variants and scales."""
        return self._rejections.by_rule()

    def roots(
        self,
        mode: Literal["recent", "full"],
        position: WavePosition | None,
        span: CountSpan | None = None,
    ) -> list[WaveNode]:
        """Every variant's counts: variant by variant, each in the order its own parse has.

        The ranges are those of ``RecursiveParser.parse`` (``"full"``) and ``parse_recent``
        (``"recent"``, R-DEC-5). With ``span`` (P53, pivots of ``CountSpan.pin``) they are, in
        both modes, those from the first pivot to every later one, the widest first.
        """
        pivots = self._levels[0].pivots[0]
        last = len(pivots) - 1
        found: list[tuple[int, WaveNode]] = []
        if mode == "full" and span is None:
            if last > 0:
                spans = self._span(0, 0, last, self._max_depth, position, self._all)
                found = self._verified_roots(spans)
        elif len(pivots) >= FOUR_PIVOT_COUNT:
            for start, end in self._recent_ranges(last) if span is None else _from_start(pivots, span):
                # P15.4: legs whose kinds match join pivots of opposite kinds.
                if recursive.KIND_MISMATCH_PRUNING and pivots[start].kind == pivots[end].kind:
                    continue
                spans = self._span(0, start, end, self._max_depth, position, self._all)
                for mask, node in self._verified_roots(spans):
                    if end_matches_last_move(node, self._pivots_by_bar(0, low_bit(mask))):
                        found.append((mask, node))
                    else:
                        self._reject(0, mask, RuleId.R_DEC_5, COUNT_END_MESSAGE)
        # Stable: within a variant the search order stays.
        return [node for _, node in sorted(found, key=lambda item: low_bit(item[0]))]

    @staticmethod
    def _recent_ranges(last: int) -> list[tuple[int, int]]:
        """``(start, end)`` positions of the recent ranges (R-DEC-5)."""
        return [
            (start, last - offset)
            for offset in RECENT_END_OFFSETS
            for start in range(last - offset - THREE_LEG_COUNT + 1)
        ]

    def partial_counts(self) -> list[WaveNode]:
        """Verified patterns inside the searched spans that end before their variant's last pivot.

        One per structure and pivots: that of the lowest variant, as its own parse finds it.
        """
        best: dict[tuple[object, ...], tuple[int, WaveNode]] = {}
        for mask, nodes in self._count_scale_spans:
            for node in nodes:
                if len(node.pivot_indices) < FOUR_PIVOT_COUNT or not labels_verified(node):
                    continue
                ends = self._levels[0].bars[-1]
                open_ = mask & sum(m for bar, m in ends.items() if node.end_pivot_index < bar)
                if not open_:
                    continue
                key = _node_sort_key(node)
                if key not in best or low_bit(open_) < best[key][0]:
                    best[key] = (low_bit(open_), node)
        return [_redegree(node, 0, "partial") for _, node in best.values()]

    def last_variant(self) -> ParsedVariant:
        """The last variant after its parse, as the P37 search reads it."""
        return ParsedVariant(self, self._size - 1)

    # --- statistics -----------------------------------------------------------------------------

    def _rejecter(self, level: int) -> Callable[[RuleId, str], None]:
        return lambda rule_id, message: self._rejections.add(level, rule_id, message)

    def _reject(self, level: int, mask: int, rule_id: RuleId, message: str) -> None:
        self._rejections.variants = mask
        self._rejections.add(level, rule_id, message)

    # --- pivots ---------------------------------------------------------------------------------

    def _pivots_by_bar(self, level: int, variant: int) -> dict[int, Pivot]:
        """Pivots of ``variant`` on ``level`` and every finer one (the coarser one wins)."""
        pivots = self._levels[level].pivots[variant]
        found = self._by_bar.get((level, id(pivots)))
        if found is None:
            finer = level + 1 < len(self._levels)
            found = dict(self._pivots_by_bar(level + 1, variant)) if finer else {}
            # R-PIV-6: an outside bar of this scale would map to only one of its two pivots.
            outside = same_bar_high_low_bars(pivots)
            found.update({p.index: p for p in pivots if p.index not in outside})
            self._by_bar[(level, id(pivots))] = found
        return found

    # --- legs -----------------------------------------------------------------------------------

    def leg(
        self,
        level: int,
        start: int,
        end: int,
        depth: int,
        position: WavePosition | None,
        mask: int,
    ) -> _FoundLeg:
        """Verified parses of a leg, with its descent (``RecursiveParser._leg_span``)."""
        key = (level, start, end, depth, position)
        done, found = self._legs.get(key, (0, []))
        new = mask & ~done
        if new:
            for part, nodes in self._compute_leg(level, start, end, depth, position, new):
                by_structure: dict[object, WaveNode] = {}
                for node in nodes:
                    by_structure.setdefault(_option_key(node), node)
                found.append((part, nodes, tuple(by_structure.values())))
            self._legs[key] = (done | new, found)
        return [(m & mask, nodes, few) for m, nodes, few in found if m & mask]

    def _compute_leg(
        self,
        level: int,
        start: int,
        end: int,
        depth: int,
        position: WavePosition | None,
        mask: int,
    ) -> _Found:
        found = self._span(level, start, end, depth, position, mask)
        rest = _without(mask, found)
        if (
            rest
            and recursive.FINER_SCALE_DESCENT
            and end - start > ATOMIC_LEG_COUNT
            and level + 1 < len(self._levels)
        ):
            finer = self._verify_on_finer(level, start, end, depth, position, rest)
            found = [*found, *finer]
            rest = _without(rest, finer)
        if rest and self._lower is not None:
            # R-FRC-5: no R-FRC-4 scale verified the leg (or R-PIV-6 blocked it there).
            for part in self._levels[level].split((start, end), rest):
                pivots = self._levels[level].pivots[low_bit(part)]
                nodes, reason = self._lower.verify(pivots[start], pivots[end], depth, position)
                if reason is not None:
                    self._reject(level, part, reason.rule_id, reason.message)
                if nodes:
                    found = [*found, (part, nodes)]
        return found

    def _verify_on_finer(
        self,
        level: int,
        start: int,
        end: int,
        depth: int,
        position: WavePosition | None,
        mask: int,
    ) -> _Found:
        """``RecursiveParser._verify_on_finer`` of the leg ``start..end`` of ``level``."""
        found: _Found = []
        for part in self._levels[level].split((start, end), mask):
            pivots = self._levels[level].pivots[low_bit(part)]
            bars = (pivots[start].index, pivots[end].index)
            found += self._verify_bars(level, bars, depth, position, part)
        return found

    def _verify_bars(
        self,
        level: int,
        bars: tuple[int, int],
        depth: int,
        position: WavePosition | None,
        mask: int,
    ) -> _Found:
        """The leg between two bars on the scale below ``level``, or further down (R-FRC-4).

        R-PIV-6: an outside bar at an end or inside the leg blocks that scale only.
        """
        if level + 1 >= len(self._levels):
            self._reject(level, mask, RuleId.R_FRC_4, NO_INTERIOR_PIVOT_MESSAGE)
            return []
        finer = self._levels[level + 1]
        if finer.outside_bars.intersection(bars):
            self._reject(level, mask, RuleId.R_PIV_6, OUTSIDE_BAR_END_MESSAGE)
            return self._below_block(level + 1, bars, depth, position, mask)
        start, has_start = finer.position_of.get(bars[0], (0, 0))
        end, has_end = finer.position_of.get(bars[1], (0, 0))
        here = mask & has_start & has_end
        if missing := mask & ~here:
            self._reject(level, missing, RuleId.R_FRC_4, NO_INTERIOR_PIVOT_MESSAGE)
        blocked = 0
        for at, variants in finer.blocked.items():
            if start <= at <= end:
                blocked |= variants & here
        found: _Found = []
        if blocked:
            self._reject(level, blocked, RuleId.R_PIV_6, OUTSIDE_BAR_SPAN_MESSAGE)
            found += self._below_block(level + 1, bars, depth, position, blocked)
        if free := here & ~blocked:
            legs = self.leg(level + 1, start, end, depth, position, free)
            found += [(part, nodes) for part, nodes, _ in legs]
        return found

    def _below_block(
        self,
        level: int,
        bars: tuple[int, int],
        depth: int,
        position: WavePosition | None,
        mask: int,
    ) -> _Found:
        if not recursive.FINER_SCALE_DESCENT:
            return []
        return self._verify_bars(level, bars, depth, position, mask)

    # --- spans ----------------------------------------------------------------------------------

    def _span(
        self,
        level: int,
        start: int,
        end: int,
        depth: int,
        position: WavePosition | None,
        mask: int,
    ) -> _Found:
        """All parses of ``start..end`` on ``level`` (``RecursiveParser._parse_span``)."""
        key = (level, start, end, depth, position)
        done, found = self._spans.get(key, (0, []))
        new = mask & ~done
        if new:
            computed = self._compute_span(level, start, end, depth, position, new)
            found += computed
            self._spans[key] = (done | new, found)
            if level == 0:
                self._count_scale_spans += computed
        return [(m & mask, nodes) for m, nodes in found if m & mask]

    def _compute_span(
        self,
        level: int,
        start: int,
        end: int,
        depth: int,
        position: WavePosition | None,
        mask: int,
    ) -> _Found:
        length = end - start
        if length == ATOMIC_LEG_COUNT:
            return self._verify_on_finer(level, start, end, depth, position, mask)
        rules, scale = self._rules[level], self._levels[level]
        collected: list[tuple[int, WaveNode]] = []
        if length in (THREE_LEG_COUNT, FIVE_LEG_COUNT):
            for part in scale.split(range(start, end + 1), mask):
                self._rejections.variants = part
                sequence = scale.pivots[low_bit(part)][start : end + 1]
                nodes = rules._geometric_nodes(sequence, position=position)
                collected += [(part, node) for node in nodes]
        if depth > 0:
            for leg_count, families, evaluate in (
                (FIVE_LEG_COUNT, _FIVE_FAMILIES, rules._evaluate_five_leg),
                (THREE_LEG_COUNT, _THREE_FAMILIES, rules._evaluate_three_leg),
            ):
                if length < leg_count:
                    continue
                for family, positions in families:
                    groupings, attempts = self._suffixes(
                        (level, positions, depth, end), start, 0, 0, mask
                    )
                    self.attempted_groupings += planes_total(attempts, mask)
                    for part, bounds, options in groupings:
                        variant = low_bit(part)
                        self._rejections.variants = part
                        sequence = scale.pivots[variant]
                        nodes = evaluate(
                            self._pivots_by_bar(level, variant),
                            list(options),
                            tuple(sequence[i] for i in (start, *bounds)),
                            position=position,
                            family=family,
                        )
                        collected += [(part, node) for node in nodes]
        leg = rules._is_leg(depth, position)
        return self._bounded(level, self._consistent(level, collected, leg=leg), mask)

    def _consistent(
        self, level: int, collected: list[tuple[int, WaveNode]], *, leg: bool
    ) -> list[tuple[int, WaveNode]]:
        """R-UC-5, R-FRC-1..4 and the own-leg invalidation level: the candidates that hold them."""
        rules = self._rules[level]
        kept = []
        for part, node in collected:
            self._rejections.variants = part
            by_bar = self._pivots_by_bar(level, low_bit(part))
            if (
                rules._holds_wave_ends(node, by_bar, leg=leg)
                and rules._is_valid(check_wave_fractal(wave_node_to_wave(node, by_bar)))
                and rules._holds_own_invalidation(node, by_bar)
            ):
                kept.append((part, node))
        return kept

    def _bounded(self, level: int, kept: list[tuple[int, WaveNode]], mask: int) -> _Found:
        """Sorted without duplicates, at most ``max_counts_per_span`` per structure.

        The bound applies to the list of one variant, so the set is split where lists differ.
        """
        parts: list[tuple[int, list[tuple[tuple[object, ...], WaveNode]]]] = [(mask, [])]
        for part, node in kept:
            keyed = (_node_sort_key(node), node)
            split = []
            for m, nodes in parts:
                if inside := m & part:
                    split.append((inside, [*nodes, keyed]))
                if outside := m & ~part:
                    split.append((outside, nodes))
            parts = split
        bounded = self._rules[level]._bounded
        return [(m, bounded(nodes)) for m, nodes in parts if nodes]

    def _suffixes(
        self, family: _FamilyKey, start: int, direction: int, slot: int, mask: int
    ) -> tuple[list[_Suffix], _Planes]:
        """Groupings of ``start..end`` into the legs from ``slot`` on, every leg verified.

        ``direction`` is that of the leg before ``start`` (0: none); legs alternate. The second
        value is how many groupings each variant attempted (last legs tried). Same groupings in
        the same order as ``RecursiveParser._viable_groupings``.
        """
        key = (family, start, direction, slot)
        done, found, attempts = self._tails.get(key, (0, [], []))
        new = mask & ~done
        if new:
            level, positions, depth, end = family
            scale = self._levels[level]
            last = slot == len(positions) - 1
            # Every later leg needs at least one more pivot.
            stop = end - (len(positions) - 1 - slot)
            moves = (
                [(end, *move) for move in scale.directions(start, end)]
                if last
                else scale.moves(start)
            )
            for bound, move, movers in moves:
                if bound > stop:
                    break
                active = new & movers
                if not active or move == direction:
                    continue
                if last:
                    attempts = add_planes(attempts, [active])
                legs = self.leg(level, start, bound, depth - 1, positions[slot], active)
                if last:
                    found += [(m, (end,), (few,)) for m, _, few in legs]
                    continue
                alive = 0
                for m, _, _ in legs:
                    alive |= m
                if not alive:
                    continue
                tails, tried = self._suffixes(family, bound, move, slot + 1, alive)
                attempts = add_planes(attempts, [plane & alive for plane in tried])
                found += [
                    (both, (bound, *bounds), (few, *options))
                    for m, _, few in legs
                    for t, bounds, options in tails
                    if (both := m & t)
                ]
            self._tails[key] = (done | new, found, attempts)
        return [(m & mask, bounds, opts) for m, bounds, opts in found if m & mask], attempts

    # --- roots ----------------------------------------------------------------------------------

    def _verified_roots(self, spans: _Found) -> list[tuple[int, WaveNode]]:
        """Counts whose labeled legs are all verified (R-FRC-3, R-FRC-4, R-DEC-7)."""
        kept = []
        for mask, nodes in spans:
            for node in nodes:
                if labels_verified(node):
                    kept.append((mask, _redegree(node, degree=0, label="root")))
                else:
                    self._reject(0, mask, RuleId.R_FRC_4, UNVERIFIED_LEGS_MESSAGE)
        return kept


@dataclass(frozen=True, slots=True)
class ParsedVariant:
    """One variant of a finished search: its pivots and leg parses (``LegSource``)."""

    search: VariantSearch
    variant: int

    @property
    def pivots_by_bar(self) -> dict[int, Pivot]:
        """Pivots of the variant on the count scale and every finer one, keyed by bar."""
        return dict(self.search._pivots_by_bar(0, self.variant))

    def leg_options(
        self,
        pivots: Sequence[Pivot],
        *,
        start_pos: int,
        end_pos: int,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        """Verified parses of the leg ``start_pos..end_pos`` of the variant (``pivots``)."""
        found = self.search.leg(
            0, start_pos, end_pos, remaining_depth, position, 1 << self.variant
        )
        return found[0][1] if found else ()


def select_tied_pivots(
    pivots: Sequence[Pivot],
    *,
    max_depth: int,
    max_counts_per_span: int,
    sub_scales: Sequence[Sequence[Pivot]] = (),
    lower_verifier: LegVerifier | None = None,
    wicks: Wicks | None = None,
) -> tuple[Pivot, ...]:
    """One pivot of every equal-wick group, for more than ``VARIANT_LIMIT`` choices (R-PIV-2).

    Group by group in bar order: the candle with more of its two neighbouring legs verified
    inside (R-FRC-4, R-FRC-5), the first one when equal. The leg before starts at the pivot
    already taken from the group before; the leg after ends at the first pivot of the next one.
    Pivots are never modified (R-DEC-3). Arguments as for ``VariantSearch``; ``pivots`` without
    outside bars.
    """
    verified: dict[tuple[int, int], bool] = {}

    def is_verified(start: Pivot | None, end: Pivot | None) -> bool:
        if start is None or end is None:
            return False
        bars = (start.index, end.index)
        if bars not in verified:
            verified[bars] = _leg_verified(
                start,
                end,
                max_depth=max_depth,
                max_counts_per_span=max_counts_per_span,
                sub_scales=sub_scales,
                lower_verifier=lower_verifier,
                wicks=wicks,
            )
        return verified[bars]

    runs = _tie_runs(pivots)
    chosen: list[Pivot] = []
    for position, run in enumerate(runs):
        before = chosen[-1] if chosen else None
        after = runs[position + 1][0] if position + 1 < len(runs) else None
        if len(run) == 1:
            chosen.append(run[0])
            continue
        # ``max`` keeps the first of equals, and a run is in bar order.
        chosen.append(max(run, key=lambda p: is_verified(before, p) + is_verified(p, after)))
    return tuple(chosen)


def select_tied_end(
    candidates: Sequence[Pivot],
    neighbour: Pivot | None,
    *,
    max_depth: int,
    max_counts_per_span: int = DEFAULT_MAX_COUNTS_PER_SPAN,
    sub_scales: Sequence[Sequence[Pivot]] = (),
    lower_verifier: LegVerifier | None = None,
    wicks: Wicks | None = None,
) -> Pivot:
    """The equal-wick candle a range analysis starts or ends at (P53; R-PIV-2, R-PIV-5).

    The first candle whose leg to ``neighbour`` is verified inside (R-FRC-4, R-FRC-5), else the
    first one. ``neighbour`` is the next pivot of the other kind inside the range: the leg on
    the other side is outside it and belongs to no count.
    """
    for candidate in candidates:
        if neighbour is None:
            break
        start, end = sorted((candidate, neighbour), key=lambda p: p.index)
        if _leg_verified(
            start,
            end,
            max_depth=max_depth,
            max_counts_per_span=max_counts_per_span,
            sub_scales=sub_scales,
            lower_verifier=lower_verifier,
            wicks=wicks,
        ):
            return candidate
    return candidates[0]


def _leg_verified(
    start: Pivot,
    end: Pivot,
    *,
    max_depth: int,
    max_counts_per_span: int,
    sub_scales: Sequence[Sequence[Pivot]],
    lower_verifier: LegVerifier | None,
    wicks: Wicks | None,
) -> bool:
    """True when the inner structure of the leg is verified on ``sub_scales`` or below."""
    # The leg alone as a count scale: the finer scales resolve their ties towards it.
    search = VariantSearch(
        ((start, end),),
        max_depth=max_depth,
        max_counts_per_span=max_counts_per_span,
        sub_scales=[
            [p for p in scale if start.index <= p.index <= end.index] for scale in sub_scales
        ],
        lower_verifier=lower_verifier,
        wicks=wicks,
    )
    return bool(search.leg(0, 0, 1, max_depth - 1, None, 1))


def _from_start(pivots: Sequence[Pivot], span: CountSpan) -> list[tuple[int, int]]:
    """``(start, end)`` positions of the counts of a range analysis, the widest first (P53)."""
    last = len(pivots) - 1
    if span.to_end_only:
        return [(0, last)] if span.is_end(pivots[last]) else []
    return [(0, end) for end in range(last, THREE_LEG_COUNT - 1, -1)]


def _without(mask: int, found: _Found) -> int:
    """The variants of ``mask`` that have no parse in ``found``."""
    for part, _ in found:
        mask &= ~part
    return mask


def _sanitized(
    scale: tuple[Pivot, ...], coarser: Sequence[tuple[Pivot, ...]]
) -> list[tuple[Pivot, ...]]:
    """``scale`` as each variant sees it: ties resolved towards its coarser pivots (R-PIV-2).

    Variants with the same choice share one object.
    """
    by_bars: dict[tuple[int, ...], tuple[Pivot, ...]] = {}
    shared: dict[tuple[tuple[int, str], ...], tuple[Pivot, ...]] = {}
    out = []
    for pivots in coarser:
        bars = tuple(p.index for p in pivots)
        found = by_bars.get(bars)
        if found is None:
            found = _sanitize_ties(scale, frozenset(bars))
            found = shared.setdefault(tuple((p.index, p.kind) for p in found), found)
            by_bars[bars] = found
        out.append(found)
    return out


__all__ = ["ParsedVariant", "VariantSearch", "select_tied_end", "select_tied_pivots"]
