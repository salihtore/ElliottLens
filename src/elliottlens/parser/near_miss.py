"""Near-miss diagnostics (P13.2; R-DEC-2): the best rejected candidates and ALL their violations.

When no valid count exists, the structure is corrective/uncertain (R-DEC-2) and nothing is
forced into an impulse. For explanation only, this module re-examines candidate patterns on
the count scales and, unlike the parser (which drops a candidate at its first failed check),
collects every violation of each candidate:

* one ``R-FRC-3`` violation per leg whose internal structure cannot be verified (on any lower
  scale, R-FRC-4); such a leg is then evaluated only on its prices;
* every violation of the pattern's validator (R-IMP, R-DIA, R-ZZ, R-FLT, R-TRI, R-WXY);
* when every leg is verified: every ``check_wave_fractal`` violation (R-FRC-1..3) and an
  own-leg invalidation breach (P11.7).

Candidates are ranked by fewest violations, then widest coverage (R-DEC-6), then a fixed
structure order. Pure and deterministic; nothing here feeds the counts, score or ranking.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from itertools import pairwise

from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.parser.recursive import (
    ABC_LABELS,
    ABC_POSITIONS,
    IMPULSE_LABELS,
    IMPULSE_POSITIONS,
    TRIANGLE_LABELS,
    TRIANGLE_POSITIONS,
    WXY_3_LABELS,
    WXY_3_POSITIONS,
    WXY_5_LABELS,
    WXY_5_POSITIONS,
    RecursiveParser,
    WaveNode,
    _base_leaf,
    _sanitize_ties,
    same_bar_high_low_bars,
    wave_node_to_wave,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.validators.diagonal import is_diagonal
from elliottlens.validators.flat import is_flat
from elliottlens.validators.fractal import check_wave_fractal
from elliottlens.validators.impulse import is_impulse
from elliottlens.validators.triangle import is_triangle
from elliottlens.validators.types import (
    CORRECTIVE_STRUCTURES,
    MOTIVE_STRUCTURES,
    Leg,
    Result,
    StructureKind,
    Wave,
    WavePosition,
)
from elliottlens.validators.wxy import is_wxy
from elliottlens.validators.zigzag import is_zigzag

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_DEC_2, RuleId.R_FRC_3, RuleId.R_FRC_4)

# Number of near misses returned to the user (P13.2: "en iyi 3 aday").
MAX_NEAR_MISSES: int = 3
# Search bound (not a rule threshold): ranges with more pivots on a scale are skipped there;
# a coarser count scale covers them with fewer pivots.
MAX_NEAR_MISS_PIVOTS: int = 24
MIN_RANGE_PIVOTS: int = 4

_MOTIVE: str = "M"
_CORRECTIVE: str = "C"
_WAVE_LABEL_RE = re.compile(r"\b[Ww]ave ([1-5]|[A-E]|X[12]|[WXYZ])\b")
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
    """A rejected candidate pattern with every rule it violates."""

    structure: StructureKind
    scale: int
    start_bar: int
    end_bar: int
    pivot_indices: tuple[int, ...]
    legs: tuple[NearMissLeg, ...]
    violations: tuple[NearMissViolation, ...]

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
    _Family(StructureKind.LEADING_DIAGONAL, IMPULSE_LABELS, IMPULSE_POSITIONS,
            ("M", "C", "M", "C", "M"), lambda w: is_diagonal(w, kind="leading")),
    _Family(StructureKind.LEADING_DIAGONAL, IMPULSE_LABELS, IMPULSE_POSITIONS, ("C",) * 5,
            lambda w: is_diagonal(w, kind="leading")),
    _Family(StructureKind.ENDING_DIAGONAL, IMPULSE_LABELS, IMPULSE_POSITIONS, ("C",) * 5,
            lambda w: is_diagonal(w, kind="ending")),
    _Family(StructureKind.TRIANGLE, TRIANGLE_LABELS, TRIANGLE_POSITIONS, ("C",) * 5, is_triangle),
    _Family(StructureKind.WXY, WXY_5_LABELS, WXY_5_POSITIONS, ("C",) * 5, is_wxy),
    _Family(StructureKind.ZIGZAG, ABC_LABELS, ABC_POSITIONS, ("M", "C", "M"), is_zigzag),
    _Family(StructureKind.FLAT, ABC_LABELS, ABC_POSITIONS, ("C", "C", "M"), is_flat),
    _Family(StructureKind.WXY, WXY_3_LABELS, WXY_3_POSITIONS, ("C",) * 3, is_wxy),
)
_FAMILY_ORDER: dict[StructureKind, int] = {
    StructureKind.IMPULSE: 0,
    StructureKind.LEADING_DIAGONAL: 1,
    StructureKind.ENDING_DIAGONAL: 2,
    StructureKind.ZIGZAG: 3,
    StructureKind.FLAT: 4,
    StructureKind.TRIANGLE: 5,
    StructureKind.WXY: 6,
}
# Hypothetical structure of an unverified leg, so only its prices are judged.
_HYPOTHETICAL: dict[str, StructureKind] = {
    _MOTIVE: StructureKind.IMPULSE,
    _CORRECTIVE: StructureKind.ZIGZAG,
}


def _pick(options: tuple[WaveNode, ...], slot: str) -> WaveNode | None:
    """Option fitting the slot (motive or corrective) first, else any verified option."""
    wanted = MOTIVE_STRUCTURES if slot == _MOTIVE else CORRECTIVE_STRUCTURES
    for node in options:
        if node.structure in wanted:
            return node
    return options[0] if options else None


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
    ) -> None:
        self.scale = scale
        self.pivots = pivots
        self.max_depth = max_depth
        self.parser = RecursiveParser(max_depth=max_depth, sub_scales=finer)
        self.parser.prepare(pivots)
        self.by_bar = self.parser.pivots_by_bar
        self.by_bar.update({p.index: p for p in pivots})

    def candidates(self, start: int, end: int) -> Iterator[NearMiss]:
        for family in _FAMILIES:
            for bounds in _groupings(self.pivots, start, end, len(family.labels)):
                yield self._evaluate(family, bounds)

    def _evaluate(self, family: _Family, bounds: tuple[int, ...]) -> NearMiss:
        violations: list[NearMissViolation] = []
        children: list[WaveNode] = []
        legs: list[Leg] = []
        out_legs: list[NearMissLeg] = []
        for (a, b), label, position, slot in zip(
            pairwise(bounds), family.labels, family.positions, family.slots, strict=True
        ):
            start, end = self.pivots[a], self.pivots[b]
            chosen = _pick(
                self.parser.leg_options(
                    self.pivots,
                    start_pos=a,
                    end_pos=b,
                    remaining_depth=self.max_depth - 1,
                    position=position,
                ),
                slot,
            )
            if chosen is None:
                violations.append(
                    NearMissViolation(
                        RuleId.R_FRC_3,
                        f"Bacak {label} ({start.index}->{end.index}): iç yapısı hiçbir alt "
                        "ölçekte doğrulanamadı (R-FRC-3, R-FRC-4)",
                        label,
                    )
                )
                structure = _HYPOTHETICAL[slot]
                children.append(_base_leaf(start, end))
            else:
                structure = chosen.structure
                children.append(chosen)
            legs.append(Leg(start=start, end=end, structure=structure))
            out_legs.append(
                NearMissLeg(label, start.index, end.index, chosen is not None, structure)
            )

        wave = Wave(legs=tuple(legs), position=None)
        violations.extend(self._from_result(family.validate(wave), family.labels))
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
        return NearMiss(
            structure=family.structure,
            scale=self.scale,
            start_bar=bars[0],
            end_bar=bars[-1],
            pivot_indices=bars,
            legs=tuple(out_legs),
            violations=tuple(unique.values()),
        )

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


def find_near_misses(
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    max_depth: int,
    count_scales: Sequence[int] | None = None,
    start_bars: Sequence[int] | None = None,
    limit: int | None = MAX_NEAR_MISSES,
) -> tuple[NearMiss, ...]:
    """Return the best rejected candidates ending at each count scale's last pivot.

    Args:
        pivots_by_scale: Pivots keyed by scale; count scales and finer verifying scales
            (R-FRC-4) together.
        max_depth: Parser depth budget of the analysis.
        count_scales: Scales whose pivots form candidate boundaries (default: every scale).
        start_bars: Only ranges starting at these bars (default: every start). On each scale
            only ranges of ``MIN_RANGE_PIVOTS..MAX_NEAR_MISS_PIVOTS`` pivots are searched.
        limit: Number of candidates returned (``None`` = all).

    Returns:
        Candidates with at least one violation, fewest violations first, then widest.
    """
    scales = sorted(pivots_by_scale)
    best: dict[tuple[StructureKind, tuple[int, ...]], NearMiss] = {}
    for scale in sorted(count_scales if count_scales is not None else scales):
        raw = tuple(pivots_by_scale[scale])
        # R-PIV-6: no candidate leg starts or ends at an outside bar of this scale.
        outside = same_bar_high_low_bars(raw)
        pivots = _sanitize_ties(tuple(p for p in raw if p.index not in outside), frozenset())
        if len(pivots) < MIN_RANGE_PIVOTS:
            continue
        finer = tuple(tuple(pivots_by_scale[s]) for s in reversed(scales) if s < scale)
        search = _ScaleSearch(scale, pivots, finer, max_depth)
        end = len(pivots) - 1
        wanted = None if start_bars is None else set(start_bars)
        starts = [
            i
            for i in range(end)
            if MIN_RANGE_PIVOTS <= end - i + 1 <= MAX_NEAR_MISS_PIVOTS
            and (wanted is None or pivots[i].index in wanted)
        ]
        for start in starts:
            for item in search.candidates(start, end):
                if not item.violations:
                    continue
                key = (item.structure, item.pivot_indices)
                if key not in best or _sort_key(item) < _sort_key(best[key]):
                    best[key] = item
    ranked = sorted(best.values(), key=_sort_key)
    return tuple(ranked if limit is None else ranked[:limit])


__all__ = [
    "APPLIED_RULES",
    "MAX_NEAR_MISSES",
    "MAX_NEAR_MISS_PIVOTS",
    "MIN_RANGE_PIVOTS",
    "NearMiss",
    "NearMissLeg",
    "NearMissViolation",
    "find_near_misses",
]
