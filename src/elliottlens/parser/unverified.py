"""Counts whose only obstacle is an unverified inner structure (P37; R-FRC-3, R-FRC-4).

Opt-in and separate from the counts: such a candidate is no count (R-DEC-2), it is listed as
"inner structure not verified" and never enters the count list, its scores or its order.

A candidate obeys every rule of its pattern that can be judged without the inner structure of
its unverified legs. Two things therefore keep a pattern out of the list:

* any violation other than R-FRC-3, judged by ``_ScaleSearch._evaluate`` exactly as for a near
  miss, plus the own-leg invalidation level (R-MEAS-2), which is read from prices;
* a leg that IS verified, but only as the other kind (e.g. a verified 3 where a 5 is needed):
  that is a contradiction, not a missing verification.

The boundary ends are those of the recent/full parse (R-DEC-5) on every count scale. The number
of interior boundary sets grows with the fourth power of the pivots, so the search walks the
price rules first and stops at ``UNVERIFIED_STEP_BUDGET`` steps: deterministic, and the widest
ranges are searched first (R-DEC-6). Pure; nothing here feeds the counts.
"""

from __future__ import annotations

from bisect import bisect_right
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from elliottlens.parser.count_span import CountSpan
from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.parser.lower_tf import LowerTimeframeVerifier
from elliottlens.parser.near_miss import _MOTIVE, NearMiss, _Family, _ScaleSearch
from elliottlens.parser.recursive import (
    FIVE_LEG_COUNT,
    RECENT_END_OFFSETS,
    THREE_LEG_COUNT,
    LegSource,
    WaveNode,
    _redegree,
    leg_kinds_match,
    same_bar_high_low_bars,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import (
    CORRECTIVE_STRUCTURES,
    MOTIVE_STRUCTURES,
    TRIPLE_STRUCTURES,
    StructureKind,
)
from elliottlens.validators.wave_ends import Wicks

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_FRC_3, RuleId.R_FRC_4, RuleId.R_MEAS_2)

# Search bound (not a rule): boundary sets examined over all ranges of one analysis. When it
# runs out the candidates found so far are returned with ``truncated=True``.
UNVERIFIED_STEP_BUDGET: int = 2_000_000
# Search bound (not a rule): steps one validator evaluation of a boundary set costs, so the budget
# also bounds the evaluations (at most UNVERIFIED_STEP_BUDGET / this many).
UNVERIFIED_EVALUATION_STEPS: int = 100
# Three sub-legs need four pivots, hence four candles: a leg with fewer can hold no inner count
# on the finest candles it has (arithmetic of R-FRC-1, not a threshold of its own).
MIN_INNER_COUNT_CANDLES: int = THREE_LEG_COUNT + 1

UnverifiedReason = Literal[
    "LEG_TOO_SHORT", "NO_INNER_PIVOT", "OUTSIDE_BAR", "INNER_COUNT_NOT_VERIFIED"
]


class _LegState(StrEnum):
    """What the verified parses of a leg say about a slot that needs a 5 or a 3."""

    UNVERIFIED = "unverified"
    FITS = "fits"
    CONTRADICTS = "contradicts"


@dataclass(frozen=True, slots=True)
class UnverifiedLeg:
    """Why one leg of an unverified count is not verified.

    Attributes:
        label: Leg label (``"3"``, ``"B"`` ...).
        start_bar: Bar of the leg's start pivot.
        end_bar: Bar of the leg's end pivot.
        wanted: Inner structure the pattern needs: ``"motive"`` (5) or ``"corrective"`` (3).
        reason: ``LEG_TOO_SHORT`` (fewer than four candles on the finest timeframe),
            ``NO_INNER_PIVOT`` (no scale has a pivot inside the leg), ``OUTSIDE_BAR`` (R-PIV-6
            blocks every scale that has one) or ``INNER_COUNT_NOT_VERIFIED`` (some scale shows
            sub-legs, none verifies).
        rule_id: Rule behind the reason.
        message: Human-readable reason.
    """

    label: str
    start_bar: int
    end_bar: int
    wanted: Literal["motive", "corrective"]
    reason: UnverifiedReason
    rule_id: RuleId
    message: str


@dataclass(frozen=True, slots=True)
class UnverifiedCount:
    """One candidate: its tree (unverified legs are unlabeled base leaves) and its scale."""

    node: WaveNode
    candidate: NearMiss

    @property
    def scale(self) -> int:
        """Count scale the boundaries belong to."""
        return self.candidate.scale

    @property
    def unverified_legs(self) -> int:
        """Number of legs without a verified inner structure (at least one)."""
        return sum(not leg.verified for leg in self.candidate.legs)


@dataclass(frozen=True, slots=True)
class UnverifiedSearch:
    """Every candidate found, and whether the step budget ended the search early."""

    candidates: tuple[UnverifiedCount, ...]
    truncated: bool


@dataclass(frozen=True, slots=True)
class ParsedScale:
    """One count scale after its parse: the last equal-wick variant and its leg verifications.

    The memo of ``parser`` already holds most leg verifications the search reads.
    """

    scale: int
    pivots: tuple[Pivot, ...]
    parser: LegSource


class _BudgetExceeded(Exception):
    """The step budget ran out."""


class _Range:
    """Boundary sets of one ``start..end`` range that pass the price rules of some family.

    ``q`` are the prices seen in the direction of the first leg, so every pattern "rises". The
    conditions repeat price rules only to skip hopeless sets early; whatever passes is judged by
    the validators. ``five``/``three`` yield ``(bounds, structures left)``.
    """

    def __init__(self, pivots: Sequence[Pivot], start: int, end: int, spend: _Spend) -> None:
        sign = 1.0 if pivots[start].kind == "L" else -1.0
        self.q = [sign * p.price for p in pivots]
        self.bar = [p.index for p in pivots]
        self.start, self.end, self.spend = start, end, spend
        inner = range(start + 1, end)
        # Interior ends of the rising legs (the other kind than the start) and the falling ones.
        self.tops = [i for i in inner if pivots[i].kind != pivots[start].kind]
        self.lows = [i for i in inner if pivots[i].kind == pivots[start].kind]

    def three(self) -> list[tuple[int, int, int, int]]:
        """Every W-X-Y / A-B-C set (the second leg may pass the start in a flat only)."""
        q, s, e = self.q, self.start, self.end
        found = []
        for a in self.tops:
            if q[a] <= q[s]:
                continue
            lows = self.lows[bisect_right(self.lows, a) :]
            self.spend.steps(len(lows))
            found.extend((s, a, b, e) for b in lows if q[b] < q[a] and q[b] < q[e])
        return found

    def five(self) -> list[tuple[tuple[int, ...], frozenset[StructureKind]]]:
        """Every five-leg set left by R-IMP-1..3, R-DIA-1/6/7/9, R-TRI-1, R-MZZ-2/R-CMB-3/R-WXY-6."""
        q, bar, s, e = self.q, self.bar, self.start, self.end
        origin, last = q[s], q[e]
        # R-MEAS-2: no leg of a five-leg pattern ends beyond its start.
        tops = [i for i in self.tops if q[i] > origin]
        lows = [i for i in self.lows if q[i] >= origin]
        fourth = [i for i in lows if q[i] < last]
        found = []
        for a in tops:
            q1 = q[a]
            for b in lows[bisect_right(lows, a) :]:
                q2 = q[b]
                if q2 >= q1:
                    continue
                for c in tops[bisect_right(tops, b) :]:
                    q3 = q[c]
                    if q3 <= q2:
                        continue
                    ends = fourth[bisect_right(fourth, c) :]
                    self.spend.steps(len(ends))
                    for d in ends:
                        q4 = q[d]
                        if q4 >= q3:
                            continue
                        kinds = self._five_kinds(
                            (origin, q1, q2, q3, q4, last), (bar[a], bar[b], bar[c], bar[d])
                        )
                        if kinds:
                            found.append(((s, a, b, c, d, e), kinds))
        return found

    @staticmethod
    def _five_kinds(
        q: tuple[float, ...], bars: tuple[int, int, int, int]
    ) -> frozenset[StructureKind]:
        q0, q1, q2, q3, q4, q5 = q
        kinds: set[StructureKind] = set()
        third = q3 - q2
        shortest = third < q1 - q0 and third < q5 - q4
        if not shortest and q4 >= q1:
            kinds.add(StructureKind.IMPULSE)
        if not shortest and q3 >= q1 and q2 <= q4 <= q1:
            kinds.add(StructureKind.DIAGONAL)
        if q4 >= q2:
            kinds |= TRIPLE_STRUCTURES
        a, b, c, d = bars
        if q5 <= q3 and (q3 - q1) / (c - a) < (q4 - q2) / (d - b):
            kinds.add(StructureKind.TRIANGLE)
        return frozenset(kinds)


class _Spend:
    """Counts steps against the budget."""

    def __init__(self, budget: int | None) -> None:
        self.left = budget

    def steps(self, count: int) -> None:
        if self.left is None:
            return
        self.left -= count
        if self.left < 0:
            raise _BudgetExceeded


class _Scale:
    """The candidates of one count scale."""

    def __init__(
        self,
        parsed: ParsedScale,
        max_depth: int,
        allow_root_triangle: bool,
        spend: _Spend,
        wicks: Wicks | None = None,
    ) -> None:
        self.pivots = parsed.pivots
        self.spend = spend
        self.max_depth = max_depth
        self.search = _ScaleSearch(
            parsed.scale,
            parsed.pivots,
            (),
            max_depth,
            allow_root_triangle=allow_root_triangle,
            parser=parsed.parser,
            wicks=wicks,
        )
        self._states: dict[tuple[object, ...], _LegState] = {}

    def ranges(
        self, mode: Literal["recent", "full"], span: CountSpan | None = None
    ) -> list[tuple[int, int]]:
        """``(start, end)`` positions a count may span (R-DEC-5), as in the parse.

        With ``span`` (P53) only the one from the range's start to its end.
        """
        last = len(self.pivots) - 1
        if last < THREE_LEG_COUNT:
            return []
        if span is not None:
            pairs = [(0, last)] if span.is_end(self.pivots[last]) else []
        elif mode == "full":
            pairs = [(0, last)]
        else:
            pairs = [(s, last - o) for o in RECENT_END_OFFSETS for s in range(last - o)]
        return [
            (s, e)
            for s, e in pairs
            # Three or five alternating legs join pivots of opposite kinds.
            if e - s >= THREE_LEG_COUNT and self.pivots[s].kind != self.pivots[e].kind
        ]

    def candidates(self, start: int, end: int) -> list[UnverifiedCount]:
        """Unverified counts spanning ``start..end``."""
        sets = _Range(self.pivots, start, end, self.spend)
        found: list[UnverifiedCount] = []
        three = sets.three()
        five = sets.five() if end - start >= FIVE_LEG_COUNT else []
        for family in self.search.families:
            groups: list[tuple[int, ...]] = (
                list(three)
                if len(family.labels) == THREE_LEG_COUNT
                else [bounds for bounds, kinds in five if family.structure in kinds]
            )
            for bounds in groups:
                item = self._candidate(family, bounds)
                if item is not None:
                    found.append(item)
        return found

    def _state(self, family: _Family, index: int, a: int, b: int) -> _LegState:
        position, slot = family.positions[index], family.slots[index]
        key = (a, b, position, slot)
        found = self._states.get(key)
        if found is not None:
            return found
        if not leg_kinds_match(self.pivots[a], self.pivots[b]):
            found = _LegState.CONTRADICTS
        else:
            options = self.search.parser.leg_options(
                self.pivots,
                start_pos=a,
                end_pos=b,
                remaining_depth=self.max_depth - 1,
                position=position,
            )
            wanted = MOTIVE_STRUCTURES if slot == _MOTIVE else CORRECTIVE_STRUCTURES
            if not options:
                found = _LegState.UNVERIFIED
            elif any(node.structure in wanted for node in options):
                found = _LegState.FITS
            else:
                found = _LegState.CONTRADICTS
        self._states[key] = found
        return found

    def _candidate(self, family: _Family, bounds: Sequence[int]) -> UnverifiedCount | None:
        unverified = False
        for index in range(len(family.labels)):
            state = self._state(family, index, bounds[index], bounds[index + 1])
            if state is _LegState.CONTRADICTS:
                return None
            unverified = unverified or state is _LegState.UNVERIFIED
        if not unverified:  # every leg verified: a count, or rejected by another rule
            return None
        self.spend.steps(UNVERIFIED_EVALUATION_STEPS)
        item, nodes = self.search.evaluate(family, tuple(bounds))
        if any(v.rule_id is not RuleId.R_FRC_3 for v in item.violations):
            return None
        bars = item.pivot_indices
        node = WaveNode(
            structure=family.structure,
            degree=0,
            label="unverified",
            start_pivot_index=bars[0],
            end_pivot_index=bars[-1],
            pivot_indices=bars,
            rules_used=APPLIED_RULES,
            children=tuple(
                _redegree(child, 1, label) if child.verified else child
                for child, label in zip(nodes, family.labels, strict=True)
            ),
            verified=False,
            # The scale the boundaries were found on (R-DIA-8 reads its pivots).
            verification_scale=item.scale,
        )
        if invalidation_breached_by_own_legs(node, self.search.by_bar) is not None:
            return None
        return UnverifiedCount(node, item)


def search_unverified(
    parsed: Sequence[ParsedScale],
    *,
    mode: Literal["recent", "full"],
    max_depth: int,
    allow_root_triangle: bool = False,
    known: Sequence[WaveNode] = (),
    step_budget: int | None = UNVERIFIED_STEP_BUDGET,
    wicks: Wicks | None = None,
    span: CountSpan | None = None,
) -> UnverifiedSearch:
    """Every pattern on the count scales whose only violation is R-FRC-3.

    Args:
        parsed: The parsers of the count scales after their parse.
        mode: Range mode of the analysis (R-DEC-5 ends in ``"recent"``).
        max_depth: Parser depth budget of the analysis.
        allow_root_triangle: R-TRI-2 range analysis exception (P36).
        known: The valid counts: a pattern verified on another scale is not listed again.
        step_budget: Most boundary sets examined; ``None`` = all.
        wicks: R-UC-5: wicks of the candles the pivots count; ``None``: not judged.
        span: R-PIV-5 range analysis (P53): only candidates from its start to its end;
            ``parsed`` then comes from a parse with the same span.

    Returns:
        The candidates without duplicates: the same structure and pivots found twice keeps the
        one with fewer unverified legs (then the coarser scale). Widest range first.
    """
    spend = _Spend(step_budget)
    scales = [_Scale(p, max_depth, allow_root_triangle, spend, wicks) for p in parsed]
    ranges = [(scale, s, e) for scale in scales for s, e in scale.ranges(mode, span)]
    ranges.sort(
        key=lambda r: (
            r[0].pivots[r[1]].index - r[0].pivots[r[2]].index,
            -r[0].search.scale,
            r[0].pivots[r[1]].index,
        )
    )
    counted = {(node.structure, node.pivot_indices) for node in known}
    best: dict[tuple[StructureKind, tuple[int, ...]], UnverifiedCount] = {}
    truncated = False
    try:
        for scale, start, end in ranges:
            for item in scale.candidates(start, end):
                key = (item.node.structure, item.node.pivot_indices)
                if key in counted:
                    continue
                if key not in best or item.unverified_legs < best[key].unverified_legs:
                    best[key] = item
    except _BudgetExceeded:
        truncated = True
    return UnverifiedSearch(tuple(best.values()), truncated)


# --- Reasons of the unverified legs -------------------------------------------------------------


def explain_legs(
    item: UnverifiedCount,
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    lower_verifier: LowerTimeframeVerifier | None = None,
) -> tuple[UnverifiedLeg, ...]:
    """The unverified legs of ``item`` with the reason of each.

    Reads what the verification reads: the leg's own and finer scales (R-FRC-4) and, when their
    candles cover the leg, the lower timeframe's scales (R-FRC-5).
    """
    own = {p.index: p for p in pivots_by_scale[item.scale]}
    scales = sorted((s for s in pivots_by_scale if s <= item.scale), reverse=True)
    out = []
    for leg in item.candidate.legs:
        if leg.verified:
            continue
        start, end = own[leg.start_bar], own[leg.end_bar]
        shown: list[Sequence[Pivot]] = []
        for scale in scales:
            span = [p for p in pivots_by_scale[scale] if start.index <= p.index <= end.index]
            if {start.index, end.index} <= {p.index for p in span}:
                shown.append(span)
        candles = end.index - start.index + 1
        interval = None
        blocked: Violation | None = None
        if lower_verifier is not None:
            inner = lower_verifier.inner_levels(start, end)
            if isinstance(inner, Violation):
                blocked = inner if inner.rule_id is not RuleId.R_FRC_5 else None
            else:
                interval, candles = lower_verifier.lower.interval, inner[0]
                shown.extend(inner[1])
        reason, rule_id, message = _reason(shown, candles, interval, blocked)
        out.append(
            UnverifiedLeg(
                label=leg.label,
                start_bar=leg.start_bar,
                end_bar=leg.end_bar,
                wanted="motive" if leg.structure in MOTIVE_STRUCTURES else "corrective",
                reason=reason,
                rule_id=rule_id,
                message=f"Bacak {leg.label} ({leg.start_bar}->{leg.end_bar}): {message}",
            )
        )
    return tuple(out)


def _reason(
    levels: Sequence[Sequence[Pivot]],
    candles: int,
    interval: str | None,
    blocked: Violation | None,
) -> tuple[UnverifiedReason, RuleId, str]:
    """The reason of one leg from the pivots every verifying scale shows on it."""
    where = "" if interval is None else f" {interval}"
    if candles < MIN_INNER_COUNT_CANDLES and blocked is None:
        return (
            "LEG_TOO_SHORT",
            RuleId.R_FRC_4,
            f"{candles}{where} mum; üç alt dalga için en az {MIN_INNER_COUNT_CANDLES} gerekir",
        )
    outside = [bool(same_bar_high_low_bars(level)) for level in levels]
    inner = [len({p.index for p in level}) > 2 for level in levels]
    if any(has and not out for has, out in zip(inner, outside, strict=True)):
        return (
            "INNER_COUNT_NOT_VERIFIED",
            RuleId.R_FRC_3,
            "içinde pivot var, ama hiçbir ölçekte iç sayımı doğrulanmadı",
        )
    if any(outside) or (blocked is not None and blocked.rule_id is RuleId.R_PIV_6):
        return (
            "OUTSIDE_BAR",
            RuleId.R_PIV_6,
            "hem tepe hem dip olan mumun iç sırası bilinmiyor",
        )
    if blocked is not None:  # R-PIV-3: a lower pivot goes beyond the leg's end
        return "INNER_COUNT_NOT_VERIFIED", blocked.rule_id, blocked.message
    return "NO_INNER_PIVOT", RuleId.R_FRC_4, "hiçbir ölçekte içinde pivot yok"


__all__ = [
    "APPLIED_RULES",
    "MIN_INNER_COUNT_CANDLES",
    "UNVERIFIED_EVALUATION_STEPS",
    "UNVERIFIED_STEP_BUDGET",
    "ParsedScale",
    "UnverifiedCount",
    "UnverifiedLeg",
    "UnverifiedReason",
    "UnverifiedSearch",
    "explain_legs",
    "search_unverified",
]
