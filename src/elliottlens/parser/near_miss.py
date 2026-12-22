"""Near-miss diagnostics (P13.2; R-DEC-2): the best rejected candidates and ALL their violations.

When no valid count exists, the structure is corrective/uncertain (R-DEC-2) and nothing is
forced into an impulse. For explanation only, this module re-examines candidate patterns on
the count scales and, unlike the parser (which drops a candidate at its first failed check),
collects every violation of each candidate:

* one ``R-FRC-3`` violation per leg whose internal structure cannot be verified (on any lower
  scale, R-FRC-4); such a leg is then evaluated only on its prices;
* every violation of the pattern's validator (R-IMP, R-DIA, R-ZZ, R-FLT, R-TRI, R-WXY,
  R-MZZ, R-CMB);
* when every leg is verified: every ``check_wave_fractal`` violation (R-FRC-1..3) and an
  own-leg invalidation breach (P11.7).

Candidates are ranked by fewest violations, then widest coverage (R-DEC-6), then a fixed
structure order. Pure and deterministic; nothing here feeds the counts, score or ranking.
"""

from __future__ import annotations

import re
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from functools import partial
from itertools import pairwise, product
from typing import Literal

from elliottlens.parser import recursive
from elliottlens.parser.count_span import CountSpan
from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.parser.recursive import (
    _PRICE_ONLY_DIAGONAL_LEGS,
    _PRICE_ONLY_IMPULSE_LEGS,
    ABC_LABELS,
    ABC_POSITIONS,
    ATOMIC_LEG_COUNT,
    DOUBLE_POSITIONS,
    FIVE_LEG_COUNT,
    IMPULSE_LABELS,
    IMPULSE_POSITIONS,
    THREE_LEG_COUNT,
    TRIANGLE_LABELS,
    TRIANGLE_POSITIONS,
    TRIPLE_POSITIONS,
    LegSource,
    LegVerifier,
    RecursiveParser,
    WaveNode,
    _base_leaf,
    _option_key,
    _sanitize_ties,
    leg_kinds_match,
    same_bar_high_low_bars,
    wave_end_breaches_of,
    wave_node_to_wave,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.validators.complex import (
    DOUBLE_LABELS,
    SINGLE_PATTERNS,
    TRIPLE_LABELS,
    is_double_combo,
    is_double_zigzag,
    is_triple_combo,
    is_triple_zigzag,
)
from elliottlens.validators.diagonal import is_diagonal
from elliottlens.validators.flat import is_flat
from elliottlens.validators.fractal import check_wave_fractal
from elliottlens.validators.impulse import is_impulse
from elliottlens.validators.triangle import is_triangle
from elliottlens.validators.types import (
    COMBO_STRUCTURES,
    COMPLEX_STRUCTURES,
    CORRECTIVE_STRUCTURES,
    MOTIVE_STRUCTURES,
    Leg,
    Result,
    StructureKind,
    Wave,
    WavePosition,
)
from elliottlens.validators.wave_ends import Wicks
from elliottlens.validators.zigzag import MOTIVE_SUBWAVE_COUNT, is_zigzag

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_DEC_2, RuleId.R_FRC_3, RuleId.R_FRC_4)

# Number of near misses returned to the user (P13.2: "en iyi 3 aday").
MAX_NEAR_MISSES: int = 3
# Search bound (not a rule threshold): ranges with more pivots on a scale are skipped there;
# a coarser count scale covers them with fewer pivots (P14.2: 24 -> 40).
MAX_NEAR_MISS_PIVOTS: int = 40
MIN_RANGE_PIVOTS: int = 4
# P15.5 (search bound, not a rule): deterministic step budget of one near-miss search, in
# evaluated candidates. When exceeded the candidates found so far are returned with
# ``truncated=True`` (reason ``"step_budget"``), identically on every machine. Real XRP 5m
# needs at most ~54k steps (N=5 recent).
NEAR_MISS_STEP_BUDGET: int = 250_000
# Wall-clock safety ceiling in seconds; only a guard against pathological inputs. When hit,
# the result is ``truncated`` with reason ``"clock_ceiling"`` (machine-dependent).
NEAR_MISS_CLOCK_CEILING_S: float = 60.0
# Clock reads are amortized over this many evaluated candidates.
_BUDGET_CHECK_EVERY: int = 64

_MOTIVE: str = "M"
_CORRECTIVE: str = "C"
_WAVE_LABEL_RE = re.compile(r"\b[Ww]ave ([1-5]|[A-E]|XX|[WXYZ])\b")
_FRACTAL_LEG_RE = re.compile(r"^Leg (\d+)")


@dataclass(frozen=True, slots=True)
class NearMissViolation:
    """One violated rule of a near-miss candidate.

    Attributes:
        rule_id: Violated rule.
        message: Human-readable reason.
        leg: Label of the leg the violation is about (e.g. ``"3"``, ``"B"``); ``None`` when it
            concerns the whole pattern (e.g. trendlines, position).
    """

    rule_id: RuleId
    message: str
    leg: str | None


@dataclass(frozen=True, slots=True)
class NearMissLeg:
    """One leg of a near-miss candidate."""

    label: str
    start_bar: int
    end_bar: int
    verified: bool
    structure: StructureKind


@dataclass(frozen=True, slots=True)
class NearMiss:
    """A rejected candidate pattern with every rule it violates.

    ``variant_count`` is the number of candidates with the same structure and bar range
    (different interior pivots) merged into this one, the best of them (P14.2).
    """

    structure: StructureKind
    scale: int
    start_bar: int
    end_bar: int
    pivot_indices: tuple[int, ...]
    legs: tuple[NearMissLeg, ...]
    violations: tuple[NearMissViolation, ...]
    variant_count: int = 1

    @property
    def violation_count(self) -> int:
        """Number of violated rules (all of them, not only the first)."""
        return len(self.violations)


@dataclass(frozen=True, slots=True)
class _Family:
    structure: StructureKind
    labels: tuple[str, ...]
    positions: tuple[WavePosition, ...]
    slots: tuple[str, ...]
    validate: Callable[[Wave], Result]


_FAMILIES: tuple[_Family, ...] = (
    _Family(StructureKind.IMPULSE, IMPULSE_LABELS, IMPULSE_POSITIONS, ("M", "C", "M", "C", "M"),
            is_impulse),
    # R-DIA-2/3: one diagonal, internal 5-3-5-3-5 or 3-3-3-3-3 (two slot families).
    _Family(StructureKind.DIAGONAL, IMPULSE_LABELS, IMPULSE_POSITIONS,
            ("M", "C", "M", "C", "M"), is_diagonal),
    _Family(StructureKind.DIAGONAL, IMPULSE_LABELS, IMPULSE_POSITIONS, ("C",) * 5, is_diagonal),
    _Family(StructureKind.TRIANGLE, TRIANGLE_LABELS, TRIANGLE_POSITIONS, ("C",) * 5, is_triangle),
    # R-WXY-1: the four complex types.
    _Family(StructureKind.TRIPLE_ZIGZAG, TRIPLE_LABELS, TRIPLE_POSITIONS, ("C",) * 5,
            is_triple_zigzag),
    _Family(StructureKind.TRIPLE_COMBO, TRIPLE_LABELS, TRIPLE_POSITIONS, ("C",) * 5,
            is_triple_combo),
    _Family(StructureKind.ZIGZAG, ABC_LABELS, ABC_POSITIONS, ("M", "C", "M"), is_zigzag),
    _Family(StructureKind.FLAT, ABC_LABELS, ABC_POSITIONS, ("C", "C", "M"), is_flat),
    _Family(StructureKind.DOUBLE_ZIGZAG, DOUBLE_LABELS, DOUBLE_POSITIONS, ("C",) * 3,
            is_double_zigzag),
    _Family(StructureKind.DOUBLE_COMBO, DOUBLE_LABELS, DOUBLE_POSITIONS, ("C",) * 3,
            is_double_combo),
)


def _families(allow_root_triangle: bool) -> tuple[_Family, ...]:
    """``_FAMILIES``; R-TRI-2 exceptions (P36): a triangle of unknown position is allowed."""
    if not allow_root_triangle:
        return _FAMILIES
    return tuple(
        replace(f, validate=partial(is_triangle, allow_root=True))
        if f.structure is StructureKind.TRIANGLE
        else f
        for f in _FAMILIES
    )


_FAMILY_ORDER: dict[StructureKind, int] = {
    StructureKind.IMPULSE: 0,
    StructureKind.DIAGONAL: 1,
    StructureKind.ZIGZAG: 3,
    StructureKind.FLAT: 4,
    StructureKind.TRIANGLE: 5,
    StructureKind.DOUBLE_ZIGZAG: 6,
    StructureKind.DOUBLE_COMBO: 7,
    StructureKind.TRIPLE_ZIGZAG: 8,
    StructureKind.TRIPLE_COMBO: 9,
    StructureKind.CORRECTIVE: 10,  # geometric 3 sub-legs (leg diagnosis only, P14.1)
}
# Hypothetical structure of an unverified leg, so only its prices are judged.
_HYPOTHETICAL: dict[str, StructureKind] = {
    _MOTIVE: StructureKind.IMPULSE,
    _CORRECTIVE: StructureKind.ZIGZAG,
}


# W, Y, Z of a combo are not all zigzags (R-CMB-1, R-CMB-2), so an unverified one may also be
# judged as a flat.
_HYPOTHETICAL_COMBO_COMPONENTS: tuple[StructureKind, ...] = (
    StructureKind.ZIGZAG,
    StructureKind.FLAT,
)


@dataclass(frozen=True, slots=True)
class _LegChoice:
    """One candidate reading of a leg: a verified parse, or a hypothetical structure."""

    structure: StructureKind
    node: WaveNode | None = None

    def leg(self, start: Pivot, end: Pivot) -> Leg:
        ended = self.node is not None and self.node.is_triangle_ended
        return Leg(start=start, end=end, structure=self.structure, triangle_ended=ended)


def _choices(options: Sequence[WaveNode], family: _Family, index: int) -> tuple[_LegChoice, ...]:
    """Readings of leg ``index``: the verified options fitting the slot, the first preferred.

    Only what the family's rules distinguish is kept (structure, triangle-ended combo). An
    option of the other kind is used only when none fits; without any verified option the leg
    is hypothetical, so only its prices are judged. W, Y, Z of a complex correction keep their
    single patterns (R-WXY-2); its X waves need one reading, not triangle-like if possible
    (no other reading of X can break a rule, R-WXY-1, R-WXY-7).
    """
    slot = family.slots[index]
    is_complex = family.structure in COMPLEX_STRUCTURES
    component = is_complex and index % 2 == 0
    if not options:
        if component and family.structure in COMBO_STRUCTURES:
            return tuple(_LegChoice(kind) for kind in _HYPOTHETICAL_COMBO_COMPONENTS)
        return (_LegChoice(_HYPOTHETICAL[slot]),)
    wanted = MOTIVE_STRUCTURES if slot == _MOTIVE else CORRECTIVE_STRUCTURES
    unique: dict[tuple[StructureKind, bool], WaveNode] = {}
    for node in options:
        if node.structure in wanted:
            unique.setdefault(_option_key(node), node)
    fitting = list(unique.values())
    if component:
        fitting = [n for n in fitting if n.structure in SINGLE_PATTERNS] or fitting[:1]
    elif is_complex:
        plain = [
            n
            for n in fitting
            if n.structure is not StructureKind.TRIANGLE and not n.is_triangle_ended
        ]
        fitting = (plain or fitting)[:1]
    return tuple(_LegChoice(n.structure, n) for n in fitting or options[:1])


def _select(
    family: _Family,
    endpoints: Sequence[tuple[Pivot, Pivot]],
    choices: Sequence[tuple[_LegChoice, ...]],
    position: WavePosition | None,
) -> tuple[tuple[_LegChoice, ...], Result]:
    """The readings with the fewest validator violations (the first ones on equality).

    The structure rules of the simple patterns look at each leg alone, so legs are improved
    one after another; the rules of a complex correction relate W, Y and Z (R-MZZ-1,
    R-CMB-1/2), so all their combinations are tried.
    """

    def _validate(selected: tuple[_LegChoice, ...]) -> Result:
        legs = tuple(
            choice.leg(start, end)
            for choice, (start, end) in zip(selected, endpoints, strict=True)
        )
        return family.validate(Wave(legs=legs, position=position))

    best = tuple(options[0] for options in choices)
    result = _validate(best)
    if result.valid or all(len(options) == 1 for options in choices):
        return best, result
    if family.structure in COMPLEX_STRUCTURES:
        for trial in product(*choices):
            found = _validate(trial)
            if len(found.violations) < len(result.violations):
                best, result = trial, found
        return best, result
    for index, options in enumerate(choices):
        for option in options[1:]:
            trial = (*best[:index], option, *best[index + 1 :])
            found = _validate(trial)
            if len(found.violations) < len(result.violations):
                best, result = trial, found
    return best, result


def _groupings(
    pivots: tuple[Pivot, ...], start: int, end: int, leg_count: int
) -> Iterator[tuple[int, ...]]:
    """Boundary positions splitting ``start..end`` into alternating, non-flat legs."""

    def direction(a: int, b: int) -> int:
        delta = pivots[b].price - pivots[a].price
        return (delta > 0) - (delta < 0)

    def walk(chosen: tuple[int, ...], prev_dir: int) -> Iterator[tuple[int, ...]]:
        slot = len(chosen) - 1
        prev = chosen[-1]
        last = slot == leg_count - 1
        candidates = (end,) if last else range(prev + 1, end - (leg_count - slot) + 2)
        for nxt in candidates:
            if nxt <= prev:
                continue
            d = direction(prev, nxt)
            if d == 0 or (prev_dir != 0 and d == prev_dir):
                continue
            # P15.4: legs whose endpoint kinds oppose their move are never candidates.
            if recursive.KIND_MISMATCH_PRUNING and not leg_kinds_match(
                pivots[prev], pivots[nxt]
            ):
                continue
            if last:
                yield (*chosen, nxt)
            else:
                yield from walk((*chosen, nxt), d)

    yield from walk((start,), 0)


def _leg_of(message: str, labels: tuple[str, ...]) -> str | None:
    fractal = _FRACTAL_LEG_RE.match(message)
    if fractal:
        index = int(fractal.group(1)) - 1
        return labels[index] if 0 <= index < len(labels) else None
    match = _WAVE_LABEL_RE.search(message)
    if match and match.group(1) in labels:
        return match.group(1)
    return None


class _ScaleSearch:
    def __init__(
        self,
        scale: int,
        pivots: tuple[Pivot, ...],
        finer: tuple[tuple[Pivot, ...], ...],
        max_depth: int,
        lower_verifier: LegVerifier | None = None,
        allow_root_triangle: bool = False,
        parser: LegSource | None = None,
        wicks: Wicks | None = None,
    ) -> None:
        """``parser`` (P37): one that already parsed ``pivots`` (its memo is reused).

        ``wicks``: R-UC-5 is judged on them; ``None``: it is not judged.
        """
        self.families = _families(allow_root_triangle)
        self.wicks = wicks
        self.scale = scale
        self.pivots = pivots
        self.max_depth = max_depth
        if parser is None:
            own = RecursiveParser(
                max_depth=max_depth,
                sub_scales=finer,
                lower_verifier=lower_verifier,
                wicks=wicks,
            )
            own.prepare(pivots)
            parser = own
        self.parser: LegSource = parser
        self.by_bar = self.parser.pivots_by_bar
        self.by_bar.update({p.index: p for p in pivots})

    def candidates(
        self, start: int, end: int, wave_position: WavePosition | None = None
    ) -> Iterator[NearMiss]:
        for family in self.families:
            for bounds in _groupings(self.pivots, start, end, len(family.labels)):
                yield self._evaluate(family, bounds, wave_position)

    def _evaluate(
        self,
        family: _Family,
        bounds: tuple[int, ...],
        wave_position: WavePosition | None = None,
        fixed_legs: Mapping[int, WaveNode | None] | None = None,
    ) -> NearMiss:
        return self.evaluate(family, bounds, wave_position, fixed_legs)[0]

    def evaluate(
        self,
        family: _Family,
        bounds: tuple[int, ...],
        wave_position: WavePosition | None = None,
        fixed_legs: Mapping[int, WaveNode | None] | None = None,
    ) -> tuple[NearMiss, tuple[WaveNode, ...]]:
        """One candidate with every violation, and the node of each leg as it was judged (an
        unverified leg is a base leaf)."""
        violations: list[NearMissViolation] = []
        children: list[WaveNode] = []
        out_legs: list[NearMissLeg] = []
        fixed = {} if fixed_legs is None else fixed_legs

        def leg_choices(index: int, a: int, b: int, position: WavePosition) -> tuple[_LegChoice, ...]:
            # P32.3: a leg labelled by an inner count is read from it, never searched: its node
            # (verified by the inner count) or, for an invalid inner count, no verified option.
            if index in fixed:
                node = fixed[index]
                return _choices(() if node is None else (node,), family, index)
            options = self.parser.leg_options(
                self.pivots,
                start_pos=a,
                end_pos=b,
                remaining_depth=self.max_depth - 1,
                position=position,
            )
            return _choices(options, family, index)

        choices = [
            leg_choices(index, a, b, position)
            for index, ((a, b), position) in enumerate(
                zip(pairwise(bounds), family.positions, strict=True)
            )
        ]
        endpoints = [(self.pivots[a], self.pivots[b]) for a, b in pairwise(bounds)]
        selected, validated = _select(family, endpoints, choices, wave_position)
        breaches = self._wave_ends(family, endpoints, selected)
        if breaches and family.structure is StructureKind.IMPULSE:
            # R-UC-5 exception: another verified reading of wave 4 may be the flat it needs.
            for flat in (c for c in choices[3] if c.structure is StructureKind.FLAT and c.node):
                trial = (*selected[:3], flat, selected[4])
                found = self._wave_ends(family, endpoints, trial)
                if len(found) < len(breaches):
                    readings = [(c,) for c in trial]
                    selected, validated = _select(family, endpoints, readings, wave_position)
                    breaches = found
        violations.extend(breaches)
        for (start, end), label, choice in zip(endpoints, family.labels, selected, strict=True):
            if choice.node is None:
                violations.append(
                    NearMissViolation(
                        RuleId.R_FRC_3,
                        f"Bacak {label} ({start.index}->{end.index}): iç yapısı hiçbir alt "
                        "ölçekte doğrulanamadı (R-FRC-3, R-FRC-4)",
                        label,
                    )
                )
                children.append(_base_leaf(start, end))
            else:
                children.append(choice.node)
            out_legs.append(
                NearMissLeg(
                    label, start.index, end.index, choice.node is not None, choice.structure
                )
            )

        violations.extend(self._from_result(validated, family.labels))
        bars = tuple(self.pivots[i].index for i in bounds)
        if all(leg.verified for leg in out_legs):
            node = WaveNode(
                structure=family.structure,
                degree=0,
                label="near_miss",
                start_pivot_index=bars[0],
                end_pivot_index=bars[-1],
                pivot_indices=bars,
                rules_used=(),
                children=tuple(children),
            )
            violations.extend(
                self._from_result(
                    check_wave_fractal(wave_node_to_wave(node, self.by_bar)), family.labels
                )
            )
            breach = invalidation_breached_by_own_legs(node, self.by_bar)
            if breach is not None:
                violations.append(
                    NearMissViolation(
                        breach.rule_id,
                        f"Kendi bacakları geçersizleşme seviyesini ({breach.price}) aştı",
                        None,
                    )
                )
        unique: dict[tuple[RuleId, str | None, str], NearMissViolation] = {}
        for violation in violations:
            unique.setdefault((violation.rule_id, violation.leg, violation.message), violation)
        item = NearMiss(
            structure=family.structure,
            scale=self.scale,
            start_bar=bars[0],
            end_bar=bars[-1],
            pivot_indices=bars,
            legs=tuple(out_legs),
            violations=tuple(unique.values()),
        )
        return item, tuple(children)

    def _wave_ends(
        self,
        family: _Family,
        endpoints: Sequence[tuple[Pivot, Pivot]],
        selected: Sequence[_LegChoice],
    ) -> list[NearMissViolation]:
        """R-UC-5 of the pattern (when it is a five) and of its unverified legs in a five's slot."""
        if self.wicks is None:
            return []
        bars = (*(start.index for start, _ in endpoints), endpoints[-1][1].index)
        node = WaveNode(
            structure=family.structure,
            degree=0,
            label="near_miss",
            start_pivot_index=bars[0],
            end_pivot_index=bars[-1],
            pivot_indices=bars,
            rules_used=(),
            children=tuple(
                _base_leaf(start, end) if choice.node is None else choice.node
                for (start, end), choice in zip(endpoints, selected, strict=True)
            ),
        )
        slots = [i for i, slot in enumerate(family.slots) if slot == _MOTIVE]
        out = []
        for index, breach in wave_end_breaches_of(node, self.by_bar, self.wicks, slots):
            label = None if index is None else family.labels[index]
            leg = "5 dalgalı yapı" if label is None else f"Bacak {label}"
            out.append(
                NearMissViolation(
                    RuleId.R_UC_5,
                    f"{leg} uçta {'bitmiyor' if breach.end else 'başlamıyor'}: "
                    f"{breach.bar}. mum {breach.price} fiyatına ulaşıyor (R-UC-5)",
                    label,
                )
            )
        return out

    @staticmethod
    def _from_result(result: Result, labels: tuple[str, ...]) -> list[NearMissViolation]:
        return [
            NearMissViolation(v.rule_id, v.message, _leg_of(v.message, labels))
            for v in result.violations
            if isinstance(v, Violation)
        ]


def _sort_key(item: NearMiss) -> tuple[object, ...]:
    return (
        item.violation_count,
        -(item.end_bar - item.start_bar),
        -item.scale,
        _FAMILY_ORDER[item.structure],
        item.pivot_indices,
        tuple((leg.label, leg.structure.value) for leg in item.legs),
    )


@dataclass(frozen=True, slots=True)
class NearMissSearch:
    """Result of a near-miss search.

    Attributes:
        candidates: Ranked candidates (fewest violations, widest, coarsest scale first).
        truncated: True when a budget ran out before every range was searched; the
            candidates are then the best of the ranges searched so far.
        truncated_reason: ``"step_budget"`` (deterministic), ``"clock_ceiling"`` (safety
            ceiling, machine-dependent) or ``None`` when the search completed.
    """

    candidates: tuple[NearMiss, ...]
    truncated: bool
    truncated_reason: TruncatedReason | None = None


TruncatedReason = Literal["step_budget", "clock_ceiling"]


class _BudgetExceeded(Exception):
    def __init__(self, reason: TruncatedReason) -> None:
        super().__init__(reason)
        self.reason: TruncatedReason = reason


def search_near_misses(
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    max_depth: int,
    count_scales: Sequence[int] | None = None,
    start_bars: Sequence[int] | None = None,
    limit: int | None = MAX_NEAR_MISSES,
    step_budget: int | None = NEAR_MISS_STEP_BUDGET,
    clock_ceiling_s: float | None = NEAR_MISS_CLOCK_CEILING_S,
    clock: Callable[[], float] = time.perf_counter,
    max_range_pivots: int = MAX_NEAR_MISS_PIVOTS,
    allow_root_triangle: bool = False,
    wicks: Wicks | None = None,
    span: CountSpan | None = None,
) -> NearMissSearch:
    """Return the best rejected candidates ending at each count scale's last pivot.

    Candidates with the same structure and bar range are merged into one (the best; P14.2).
    Scales are searched coarsest first and, on each scale, widest ranges first, so a
    truncated search keeps the widest ranges. The ranking of a complete search does not
    depend on that order.

    Args:
        pivots_by_scale: Pivots keyed by scale; count scales and finer verifying scales
            (R-FRC-4) together.
        max_depth: Parser depth budget of the analysis.
        count_scales: Scales whose pivots form candidate boundaries (default: every scale).
        start_bars: Only ranges starting at these bars (default: every start). On each scale
            only ranges of ``MIN_RANGE_PIVOTS..MAX_NEAR_MISS_PIVOTS`` pivots are searched.
        limit: Number of candidates returned (``None`` = all).
        step_budget: Most candidates evaluated (deterministic; ``None`` = unbounded, P15.5).
        clock_ceiling_s: Wall-clock safety ceiling in seconds (``None`` = none). Under it the
            output never depends on machine speed.
        clock: Monotonic clock in seconds (injectable for tests).
        max_range_pivots: Largest range searched on one scale (search bound).
        allow_root_triangle: R-TRI-2 range analysis exception (P36): a triangle candidate's
            unknown position is no violation.
        wicks: R-UC-5: wicks of the candles the pivots count; ``None``: not judged.
        span: R-PIV-5 range analysis (P53): only candidates from its start to its end
            (``start_bars`` is not read then).

    Returns:
        Candidates with at least one violation, and whether the budget truncated the search.
    """
    started = clock()
    evaluated = 0

    def _check_budget() -> None:
        if clock_ceiling_s is not None and clock() - started > clock_ceiling_s:
            raise _BudgetExceeded("clock_ceiling")

    scales = sorted(pivots_by_scale)
    best: dict[tuple[StructureKind, int, int], NearMiss] = {}
    variants: dict[tuple[StructureKind, int, int], set[tuple[int, ...]]] = {}
    truncated = False
    truncated_reason: TruncatedReason | None = None
    try:
        for scale in sorted(count_scales if count_scales is not None else scales, reverse=True):
            _check_budget()
            raw = tuple(pivots_by_scale[scale])
            # R-PIV-6: no candidate leg starts or ends at an outside bar of this scale.
            outside = same_bar_high_low_bars(raw)
            inside = tuple(p for p in raw if p.index not in outside)
            if span is not None:
                inside = span.pin(inside)
            pivots = _sanitize_ties(inside, frozenset())
            if len(pivots) < MIN_RANGE_PIVOTS:
                continue
            if span is not None and not span.is_end(pivots[-1]):
                continue
            finer = tuple(tuple(pivots_by_scale[s]) for s in reversed(scales) if s < scale)
            search = _ScaleSearch(
                scale,
                pivots,
                finer,
                max_depth,
                allow_root_triangle=allow_root_triangle,
                wicks=wicks,
            )
            end = len(pivots) - 1
            wanted = None if start_bars is None else set(start_bars)
            if span is not None:
                wanted = {span.start_bar}
            starts = [
                i
                for i in range(end)
                if MIN_RANGE_PIVOTS <= end - i + 1 <= max_range_pivots
                and (wanted is None or pivots[i].index in wanted)
                # P15.4: a range whose endpoint kinds oppose its move is never a candidate.
                and (
                    not recursive.KIND_MISMATCH_PRUNING or leg_kinds_match(pivots[i], pivots[end])
                )
            ]
            for start in starts:
                for item in search.candidates(start, end):
                    evaluated += 1
                    if step_budget is not None and evaluated > step_budget:
                        raise _BudgetExceeded("step_budget")
                    if evaluated % _BUDGET_CHECK_EVERY == 0:
                        _check_budget()
                    if not item.violations:
                        continue
                    key = (item.structure, item.start_bar, item.end_bar)
                    variants.setdefault(key, set()).add(item.pivot_indices)
                    if key not in best or _sort_key(item) < _sort_key(best[key]):
                        best[key] = item
    except _BudgetExceeded as exceeded:
        truncated = True
        truncated_reason = exceeded.reason
    merged = [replace(item, variant_count=len(variants[key])) for key, item in best.items()]
    ranked = sorted(merged, key=_sort_key)
    return NearMissSearch(
        candidates=tuple(ranked if limit is None else ranked[:limit]),
        truncated=truncated,
        truncated_reason=truncated_reason,
    )


def find_near_misses(
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    max_depth: int,
    count_scales: Sequence[int] | None = None,
    start_bars: Sequence[int] | None = None,
    limit: int | None = MAX_NEAR_MISSES,
) -> tuple[NearMiss, ...]:
    """Complete (unbudgeted) ``search_near_misses``; returns only the ranked candidates."""
    return search_near_misses(
        pivots_by_scale,
        max_depth=max_depth,
        count_scales=count_scales,
        start_bars=start_bars,
        limit=limit,
        step_budget=None,
        clock_ceiling_s=None,
    ).candidates


def _label_families(structure: StructureKind, leg_count: int) -> list[_Family]:
    """Families of a hand-made count (label audit).

    R-TRI-2 label audit exception (P36): the user's triangle of unknown position is allowed.
    """
    families = [
        f
        for f in _families(allow_root_triangle=True)
        if f.structure is structure and len(f.labels) == leg_count
    ]
    if not families:
        raise ValueError(f"no {structure.value} family with {leg_count} legs")
    return families


def evaluate_pattern(
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    scale: int,
    structure: StructureKind,
    bars: Sequence[int],
    max_depth: int,
    wave_position: WavePosition | None = None,
    lower_verifier: LegVerifier | None = None,
    fixed_legs: Mapping[int, WaveNode | None] | None = None,
) -> NearMiss:
    """Evaluate one given pattern (e.g. a hand-made count, P17.3) with ALL its violations.

    The same evaluation as a near-miss candidate: R-FRC-3 per leg whose internal structure is
    not verified on any finer scale (R-FRC-4), every violation of the structure's validator
    and, when every leg is verified, ``check_wave_fractal`` and the own-leg invalidation. For
    structures with several leg-slot families (diagonal: 5-3-5-3-5 or 3-3-3-3-3) the
    family with the fewest violations is returned. Pivots are never moved (R-DEC-3).

    Args:
        pivots_by_scale: Count scales and finer verifying scales together.
        scale: Scale whose pivots carry ``bars``.
        structure: Pattern structure (a ``_FAMILIES`` structure).
        bars: Boundary bars, chronological; ``len(bars) - 1`` legs.
        max_depth: Parser depth budget.
        wave_position: Position of the pattern in a parent, for position rules.
        lower_verifier: R-FRC-5 lower timeframe verifier (P25.4 label audit); ``None`` = none.
        fixed_legs: P32.3 (label audit only): leg index -> the node of a leg labelled by a
            valid inner count (taken as its only reading), or ``None`` for an invalid inner
            count (the leg is unverified, R-FRC-3). These legs are not searched. ``None`` (the
            default, every analysis) searches every leg.

    Returns:
        The evaluated pattern; ``violations`` is empty when every rule holds.

    Raises:
        ValueError: A bar is not a pivot of ``scale``, is an R-PIV-6 outside bar there, or no
            family of ``structure`` has ``len(bars) - 1`` legs.
    """
    raw = tuple(pivots_by_scale[scale])
    outside = same_bar_high_low_bars(raw)
    blocked = sorted(set(bars) & outside)
    if blocked:
        raise ValueError(f"R-PIV-6: bars {blocked} are outside bars on scale {scale}")
    pivots = _sanitize_ties(tuple(p for p in raw if p.index not in outside), frozenset(bars))
    positions = {p.index: i for i, p in enumerate(pivots)}
    missing = [bar for bar in bars if bar not in positions]
    if missing:
        raise ValueError(f"bars {missing} are not pivots on scale {scale}")
    families = _label_families(structure, len(bars) - 1)
    scales = sorted(pivots_by_scale)
    finer = tuple(tuple(pivots_by_scale[s]) for s in reversed(scales) if s < scale)
    search = _ScaleSearch(scale, pivots, finer, max_depth, lower_verifier)
    bounds = tuple(positions[bar] for bar in bars)
    evaluated = [
        search._evaluate(family, bounds, wave_position, fixed_legs) for family in families
    ]
    return min(evaluated, key=_sort_key)


def evaluate_prices(
    structure: StructureKind,
    pivots: Sequence[Pivot],
    wave_position: WavePosition | None = None,
) -> tuple[NearMissViolation, ...]:
    """Violations of the structure's validator judged on the boundary prices only (P17.3).

    Every leg gets the hypothetical structure of its slot (motive -> impulse, corrective ->
    zigzag; W, Y, Z of a combo zigzag or flat), exactly as an unverified leg in ``evaluate_pattern``, so no fractal rule fires;
    the pivots need not belong to any scale. With several families (diagonal) the
    family with the fewest violations is returned.

    Raises:
        ValueError: No family of ``structure`` has ``len(pivots) - 1`` legs.
    """
    families = _label_families(structure, len(pivots) - 1)
    best: tuple[NearMissViolation, ...] | None = None
    for family in families:
        choices = [_choices((), family, index) for index in range(len(family.labels))]
        _, result = _select(family, tuple(pairwise(pivots)), choices, wave_position)
        found = tuple(_ScaleSearch._from_result(result, family.labels))
        if best is None or len(found) < len(best):
            best = found
    assert best is not None
    return best


def _trusted_leg(
    family: _Family, index: int, start: Pivot, end: Pivot, node: WaveNode | None
) -> Leg:
    """Leg ``index`` with its known structure, or with one that breaks no type rule.

    The stand-in of an unknown leg: five verified sub-waves in a motive slot (R-ZZ-3 reads them
    for a truncated C), a flat as W, Y or Z of a combo (R-CMB-1/2 count zigzags) and a zigzag in
    every other corrective slot.
    """
    if node is not None:
        return Leg(
            start=start,
            end=end,
            structure=node.structure,
            lower_subwave_count=node.lower_subwave_count,
            triangle_ended=node.is_triangle_ended,
        )
    if family.slots[index] == _MOTIVE:
        return Leg(
            start=start,
            end=end,
            structure=StructureKind.IMPULSE,
            lower_subwave_count=MOTIVE_SUBWAVE_COUNT,
        )
    component = family.structure in COMBO_STRUCTURES and index % 2 == 0
    return Leg(
        start=start, end=end, structure=StructureKind.FLAT if component else StructureKind.ZIGZAG
    )


def evaluate_trusted(
    structure: StructureKind,
    pivots: Sequence[Pivot],
    known_legs: Mapping[int, WaveNode],
    wave_position: WavePosition | None = None,
) -> tuple[NearMissViolation, ...]:
    """P35.1 (label audit only): rule violations of a count whose legs the user is trusted on.

    The structure's validator on the boundary prices, plus a triangle's own-leg invalidation
    level (R-TRI-1, R-MEAS-2). A rule that reads a leg's type (R-IMP-4, R-DIA-3/4/5, R-ZZ-1, R-ZZ-3, R-FLT-1,
    R-TRI-1, R-WXY-1/2/7, R-MZZ-1, R-CMB-1/2/4) is applied only to the legs of ``known_legs``
    (leg index -> node of its valid inner count). No inner structure is searched and no pivot
    scale is read. With several families (diagonal) the one fitting most known legs is used,
    then the one with the fewest violations.

    Raises:
        ValueError: No family of ``structure`` has ``len(pivots) - 1`` legs.
    """
    families = _label_families(structure, len(pivots) - 1)
    ends = tuple(pairwise(pivots))

    def evaluate(family: _Family) -> tuple[int, tuple[NearMissViolation, ...]]:
        legs = tuple(
            _trusted_leg(family, i, a, b, known_legs.get(i)) for i, (a, b) in enumerate(ends)
        )
        misfits = sum(
            legs[i].is_motive_structure != (family.slots[i] == _MOTIVE) for i in known_legs
        )
        result = family.validate(Wave(legs=legs, position=wave_position))
        return misfits, tuple(_ScaleSearch._from_result(result, family.labels))

    evaluated = [evaluate(family) for family in families]
    _, violations = min(evaluated, key=lambda item: (item[0], len(item[1])))
    labels = families[0].labels
    if structure is StructureKind.DIAGONAL:
        # R-DIA-3 lists waves 1, 3 and 5: name only the known ones.
        got = ", ".join(
            f"{labels[i]}: {known_legs[i].structure.value}" for i in (0, 2, 4) if i in known_legs
        )
        violations = tuple(
            replace(
                v,
                message=f"Diagonal Waves 1, 3, 5 must be all 5-wave or all 3-wave, got ({got})",
            )
            if v.rule_id is RuleId.R_DIA_3
            else v
            for v in violations
        )
    if structure is StructureKind.TRIANGLE:
        # The other validators check their invalidation level themselves; a triangle's does not.
        bars = tuple(p.index for p in pivots)
        node = WaveNode(
            structure=structure,
            degree=0,
            label="label",
            start_pivot_index=bars[0],
            end_pivot_index=bars[-1],
            pivot_indices=bars,
            rules_used=(),
            children=tuple(_base_leaf(a, b) for a, b in ends),
        )
        breach = invalidation_breached_by_own_legs(node, {p.index: p for p in pivots})
        if breach is not None:
            message = f"Kendi bacakları geçersizleşme seviyesini ({breach.price}) aştı"
            violations = (*violations, NearMissViolation(breach.rule_id, message, None))
    return violations


# --- P14.1: recursive near-miss of one leg rejected by R-FRC-3 ---------------------------------

# Sub-count candidates shown per scale (P14.1: "her ince ölçekte en iyi 3 alt sayım adayı").
MAX_LEG_DIAGNOSIS_CANDIDATES: int = 3


class LegScaleStatus(StrEnum):
    """What the verification of a leg can do on one scale (R-FRC-4, R-PIV-6)."""

    SEARCHED = "searched"  # sub-count candidates were evaluated
    ATOMIC = "atomic"  # no interior pivot here: verification descends to a finer scale
    OUTSIDE_BAR = "outside_bar"  # R-PIV-6: span touches a bar that is both high and low
    MISSING_ENDPOINT = "missing_endpoint"  # a leg endpoint is not a pivot of this scale
    DEPTH_BUDGET = "depth_budget"  # no depth left and the span is not 3/5 sub-legs
    SEARCH_BOUND = "search_bound"  # more than MAX_NEAR_MISS_PIVOTS pivots (search bound)


@dataclass(frozen=True, slots=True)
class LegScaleDiagnosis:
    """The leg seen on one scale.

    Attributes:
        scale: Pivot scale.
        sub_leg_count: Number of atomic sub-legs the leg spans here (``None`` if an endpoint
            is missing on this scale).
        status: See ``LegScaleStatus``.
        used_by_parser: True for every scale the parser tries the leg on: the first scale,
            from the leg's own scale downwards, where the leg is not atomic, and each finer
            scale it descends to while the leg stays unverified or R-PIV-6 blocks it (R-FRC-4).
        verified: True when some candidate here has no violation.
        candidates: Best sub-count candidates (fewest violations first), each with every
            violated rule and the sub-leg it concerns.
        rule_id: Rule behind a non-searched status (e.g. R-PIV-6), else ``None``.
    """

    scale: int
    sub_leg_count: int | None
    status: LegScaleStatus
    used_by_parser: bool
    verified: bool
    candidates: tuple[NearMiss, ...]
    rule_id: RuleId | None = None


@dataclass(frozen=True, slots=True)
class LegDiagnosis:
    """Why one leg can or cannot be verified, scale by scale (R-FRC-3, R-FRC-4).

    Attributes:
        start_bar: Bar of the leg's start pivot.
        end_bar: Bar of the leg's end pivot.
        scale: Scale the leg belongs to.
        remaining_depth: Parser depth budget left for the leg.
        direction: ``"up"`` or ``"down"`` (wick prices, R-MEAS-1).
        start_kind: ``"H"``/``"L"`` of the start pivot on ``scale``.
        end_kind: ``"H"``/``"L"`` of the end pivot on ``scale``.
        endpoints_match_direction: True for L->H up legs and H->L down legs. A verified leg
            always has matching endpoints: its last atomic sub-leg ends on its end pivot and
            must move in the leg's direction (R-FRC-1, R-FRC-4).
        levels: The leg on its own scale and on every finer scale, coarsest first.
        verified_scale: Scale the leg is verified on after the R-FRC-4 descent, or ``None``.
    """

    start_bar: int
    end_bar: int
    scale: int
    remaining_depth: int
    direction: Literal["up", "down"]
    start_kind: str
    end_kind: str
    endpoints_match_direction: bool
    levels: tuple[LegScaleDiagnosis, ...]
    verified_scale: int | None = None


def _geometric_candidates(
    span: tuple[Pivot, ...], scale: int, wave_position: WavePosition | None
) -> list[NearMiss]:
    """Mirror of the parser's classification of 3/5 base-degree sub-legs (R-FRC-2, R-FRC-4).

    3 sub-legs -> corrective; 5 sub-legs -> impulse or diagonal judged on prices only. A span
    whose net move opposes its first sub-leg is rejected (R-FRC-1).
    """
    bars = tuple(p.index for p in span)
    leg_count = len(span) - 1

    def _build(
        structure: StructureKind,
        labels: tuple[str, ...],
        kinds: tuple[StructureKind, ...],
        violations: list[NearMissViolation],
    ) -> NearMiss:
        return NearMiss(
            structure=structure,
            scale=scale,
            start_bar=bars[0],
            end_bar=bars[-1],
            pivot_indices=bars,
            legs=tuple(
                NearMissLeg(label, a.index, b.index, False, kind)
                for (a, b), label, kind in zip(pairwise(span), labels, kinds, strict=True)
            ),
            violations=tuple(violations),
        )

    first_up = span[1].price > span[0].price
    net_up = span[-1].price > span[0].price
    direction_ok = span[-1].price != span[0].price and first_up == net_up
    frc_1 = NearMissViolation(
        RuleId.R_FRC_1,
        "R-FRC-1: alt bacaklar ilk alt bacağın yönünde bir bacak oluşturmuyor",
        None,
    )
    if leg_count == THREE_LEG_COUNT:
        kinds = (StructureKind.UNKNOWN,) * THREE_LEG_COUNT
        return [
            _build(StructureKind.CORRECTIVE, ABC_LABELS, kinds, [] if direction_ok else [frc_1])
        ]

    def _wave(kinds: tuple[StructureKind, ...]) -> Wave:
        return Wave(
            legs=tuple(
                Leg(start=a, end=b, structure=kind)
                for (a, b), kind in zip(pairwise(span), kinds, strict=True)
            ),
            position=wave_position,
        )

    found: list[NearMiss] = []
    for structure, kinds, validate in (
        (StructureKind.IMPULSE, _PRICE_ONLY_IMPULSE_LEGS, is_impulse),
        (StructureKind.DIAGONAL, _PRICE_ONLY_DIAGONAL_LEGS, is_diagonal),
    ):
        violations = [] if direction_ok else [frc_1]
        violations.extend(
            _ScaleSearch._from_result(validate(_wave(kinds)), IMPULSE_LABELS)
        )
        found.append(_build(structure, IMPULSE_LABELS, kinds, violations))
    return found


def _scale_level(
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    scale: int,
    start_bar: int,
    end_bar: int,
    remaining_depth: int,
    wave_position: WavePosition | None,
    used_by_parser: bool,
    limit: int,
) -> LegScaleDiagnosis:
    raw = tuple(pivots_by_scale[scale])
    outside = same_bar_high_low_bars(raw)

    def _level(
        status: LegScaleStatus,
        count: int | None,
        candidates: tuple[NearMiss, ...] = (),
        rule_id: RuleId | None = None,
    ) -> LegScaleDiagnosis:
        return LegScaleDiagnosis(
            scale=scale,
            sub_leg_count=count,
            status=status,
            used_by_parser=used_by_parser,
            verified=any(not c.violations for c in candidates),
            candidates=candidates,
            rule_id=rule_id,
        )

    bars = [p.index for p in raw]
    if start_bar not in bars or end_bar not in bars:
        return _level(LegScaleStatus.MISSING_ENDPOINT, None)
    raw_span = tuple(p for p in raw if start_bar <= p.index <= end_bar)
    # R-PIV-6: no verification on this scale through a bar with unknown intra-bar order.
    if any(p.index in outside for p in raw_span):
        return _level(LegScaleStatus.OUTSIDE_BAR, None, rule_id=RuleId.R_PIV_6)
    pivots = _sanitize_ties(
        tuple(p for p in raw if p.index not in outside), frozenset({start_bar, end_bar})
    )
    positions = {p.index: i for i, p in enumerate(pivots)}
    start, end = positions[start_bar], positions[end_bar]
    count = end - start
    if count == ATOMIC_LEG_COUNT:
        return _level(LegScaleStatus.ATOMIC, count)
    if count + 1 > MAX_NEAR_MISS_PIVOTS:
        return _level(LegScaleStatus.SEARCH_BOUND, count)
    span = pivots[start : end + 1]
    found: list[NearMiss] = []
    if count in (THREE_LEG_COUNT, FIVE_LEG_COUNT):
        found.extend(_geometric_candidates(span, scale, wave_position))
    if remaining_depth > 0:
        finer = tuple(
            tuple(pivots_by_scale[s]) for s in sorted(pivots_by_scale, reverse=True) if s < scale
        )
        search = _ScaleSearch(scale, pivots, finer, remaining_depth)
        found.extend(search.candidates(start, end, wave_position))
    elif not found:
        return _level(LegScaleStatus.DEPTH_BUDGET, count)
    best: dict[tuple[StructureKind, tuple[int, ...]], NearMiss] = {}
    for item in found:
        key = (item.structure, item.pivot_indices)
        if key not in best or _sort_key(item) < _sort_key(best[key]):
            best[key] = item
    ranked = sorted(best.values(), key=_sort_key)
    return _level(LegScaleStatus.SEARCHED, count, tuple(ranked[:limit]))


def diagnose_leg(
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    start_bar: int,
    end_bar: int,
    scale: int,
    remaining_depth: int,
    wave_position: WavePosition | None = None,
    limit: int = MAX_LEG_DIAGNOSIS_CANDIDATES,
) -> LegDiagnosis:
    """Explain, scale by scale, why the leg ``start_bar -> end_bar`` is (not) verified.

    Mirrors the parser (R-FRC-4): on the leg's own scale and on each finer scale it reports
    the number of sub-legs, whether verification would descend (atomic), stop (R-PIV-6
    outside bar, missing endpoint, depth budget, search bound) or search sub-counts. Searched
    scales list the best ``limit`` sub-count candidates with ALL their violations (rule +
    sub-leg), including the parser's geometric 3/5 classification. Pure, deterministic and
    explanatory only: nothing here changes counts, pivots or rules (R-DEC-2).

    Args:
        pivots_by_scale: Count scales and finer verifying scales together.
        start_bar: Bar of the leg's start pivot on ``scale``.
        end_bar: Bar of the leg's end pivot on ``scale``.
        scale: Scale the leg belongs to.
        remaining_depth: Parser depth budget left for this leg (a root's child has
            ``max_depth - 1``).
        wave_position: Position of the leg in its parent (e.g. wave 5), for position rules.
        limit: Candidates kept per scale.

    Returns:
        The leg's diagnosis, coarsest scale first.
    """
    own = {p.index: p for p in pivots_by_scale[scale]}
    start, end = own[start_bar], own[end_bar]
    direction: Literal["up", "down"] = "up" if end.price > start.price else "down"
    matches = (start.kind, end.kind) == (("L", "H") if direction == "up" else ("H", "L"))
    levels: list[LegScaleDiagnosis] = []
    # R-FRC-4 descent (P15.3), mirroring the parser: atomic scales are skipped; from the first
    # non-atomic scale the leg is tried scale by scale until it is verified; an R-PIV-6 block
    # or a failed verification moves on to the next finer scale. A missing endpoint stops it.
    descending = True
    verified_scale: int | None = None
    for s in sorted((s for s in pivots_by_scale if s <= scale), reverse=True):
        level = _scale_level(
            pivots_by_scale,
            scale=s,
            start_bar=start_bar,
            end_bar=end_bar,
            remaining_depth=remaining_depth,
            wave_position=wave_position,
            used_by_parser=False,
            limit=limit,
        )
        if level.status is LegScaleStatus.MISSING_ENDPOINT:
            descending = False
        elif descending and level.status is not LegScaleStatus.ATOMIC:
            level = replace(level, used_by_parser=True)
            if level.verified:
                verified_scale = s
                descending = False
        levels.append(level)
    return LegDiagnosis(
        start_bar=start_bar,
        end_bar=end_bar,
        scale=scale,
        remaining_depth=remaining_depth,
        direction=direction,
        start_kind=start.kind,
        end_kind=end.kind,
        endpoints_match_direction=matches,
        levels=tuple(levels),
        verified_scale=verified_scale,
    )


__all__ = [
    "APPLIED_RULES",
    "MAX_LEG_DIAGNOSIS_CANDIDATES",
    "MAX_NEAR_MISSES",
    "MAX_NEAR_MISS_PIVOTS",
    "MIN_RANGE_PIVOTS",
    "NEAR_MISS_CLOCK_CEILING_S",
    "NEAR_MISS_STEP_BUDGET",
    "LegDiagnosis",
    "LegScaleDiagnosis",
    "LegScaleStatus",
    "NearMiss",
    "NearMissLeg",
    "NearMissSearch",
    "NearMissViolation",
    "TruncatedReason",
    "diagnose_leg",
    "evaluate_pattern",
    "evaluate_prices",
    "evaluate_trusted",
    "find_near_misses",
    "search_near_misses",
]
