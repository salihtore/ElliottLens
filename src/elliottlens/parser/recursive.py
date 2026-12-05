"""Top-down recursive Elliott Wave parser with memoization (P4.2)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, replace
from itertools import product

from elliottlens.parser.candidates import generate_leg_groupings
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.diagonal import (
    APPLIED_RULES as DIAGONAL_RULES,
)
from elliottlens.validators.diagonal import (
    is_diagonal,
)
from elliottlens.validators.flat import APPLIED_RULES as FLAT_RULES
from elliottlens.validators.flat import is_flat
from elliottlens.validators.impulse import APPLIED_RULES as IMPULSE_RULES
from elliottlens.validators.impulse import is_impulse
from elliottlens.validators.triangle import APPLIED_RULES as TRIANGLE_RULES
from elliottlens.validators.triangle import is_triangle
from elliottlens.validators.types import Leg, Result, StructureKind, Wave, WavePosition
from elliottlens.validators.wxy import APPLIED_RULES as WXY_RULES
from elliottlens.validators.wxy import is_wxy
from elliottlens.validators.zigzag import APPLIED_RULES as ZIGZAG_RULES
from elliottlens.validators.zigzag import is_zigzag

DEFAULT_MAX_DEPTH: int = 2
DEFAULT_MAX_COUNTS_PER_SPAN: int = 32
FIVE_LEG_COUNT: int = 5
THREE_LEG_COUNT: int = 3
FOUR_PIVOT_COUNT: int = THREE_LEG_COUNT + 1

IMPULSE_LABELS: tuple[str, ...] = ("1", "2", "3", "4", "5")
IMPULSE_POSITIONS: tuple[WavePosition, ...] = (
    WavePosition.WAVE_1,
    WavePosition.WAVE_2,
    WavePosition.WAVE_3,
    WavePosition.WAVE_4,
    WavePosition.WAVE_5,
)
ABC_LABELS: tuple[str, ...] = ("A", "B", "C")
ABC_POSITIONS: tuple[WavePosition, ...] = (
    WavePosition.WAVE_A,
    WavePosition.WAVE_B,
    WavePosition.WAVE_C,
)
TRIANGLE_LABELS: tuple[str, ...] = ("A", "B", "C", "D", "E")
TRIANGLE_POSITIONS: tuple[WavePosition, ...] = (
    WavePosition.WAVE_A,
    WavePosition.WAVE_B,
    WavePosition.WAVE_C,
    WavePosition.WAVE_D,
    WavePosition.WAVE_E,
)
WXY_3_LABELS: tuple[str, ...] = ("W", "X", "Y")
WXY_3_POSITIONS: tuple[WavePosition, ...] = (
    WavePosition.WAVE_W,
    WavePosition.WAVE_X,
    WavePosition.WAVE_Y,
)
WXY_5_LABELS: tuple[str, ...] = ("W", "X1", "Y", "X2", "Z")
WXY_5_POSITIONS: tuple[WavePosition, ...] = (
    WavePosition.WAVE_W,
    WavePosition.WAVE_X,
    WavePosition.WAVE_Y,
    WavePosition.WAVE_X,
    WavePosition.WAVE_Z,
)


@dataclass(frozen=True, slots=True)
class WaveNode:
    """Single node in a parsed Elliott Wave count tree.

    Attributes:
        structure: Validated ``StructureKind`` for this node.
        degree: Nesting depth (``0`` = root wave, ``1`` = subwave, ...).
        label: Wave label (e.g. ``"root"``, ``"1"``..``"5"``, ``"A"``..``"E"``, ``"W"``..``"Z"``).
        start_pivot_index: Bar index of the start pivot.
        end_pivot_index: Bar index of the end pivot.
        pivot_indices: Boundary pivot bar indices from start to end.
        rules_used: Canonical ``RuleId`` tuple validated for this node.
        children: Parsed child ``WaveNode`` tuple (empty for atomic leaves).
        tentative: True when marked "olası" due to truncated leading data (R-DEC-4).
    """

    structure: StructureKind
    degree: int
    label: str
    start_pivot_index: int
    end_pivot_index: int
    pivot_indices: tuple[int, ...]
    rules_used: tuple[RuleId, ...]
    children: tuple[WaveNode, ...] = ()
    tentative: bool = False


@dataclass(frozen=True, slots=True)
class RuleRejectionStat:
    """Count and first human-readable message for one rejected rule."""

    rule_id: RuleId
    count: int
    message: str


@dataclass(frozen=True, slots=True)
class ParseStats:
    """Diagnostic statistics for a recursive parse run."""

    cache_hits: int
    cache_misses: int
    memo_entries: int
    attempted_groupings: int = 0
    rejected_by_rule: tuple[RuleRejectionStat, ...] = ()


def _redegree(node: WaveNode, degree: int, label: str) -> WaveNode:
    """Return a copy of ``node`` with updated ``degree``, ``label``, and recursive child degrees."""
    updated_children = tuple(
        _redegree(child, degree + 1, child.label) for child in node.children
    )
    return replace(node, degree=degree, label=label, children=updated_children)


_STRUCTURE_PRIORITY: dict[StructureKind, int] = {
    StructureKind.IMPULSE: 0,
    StructureKind.ZIGZAG: 1,
    StructureKind.FLAT: 2,
    StructureKind.LEADING_DIAGONAL: 3,
    StructureKind.ENDING_DIAGONAL: 4,
    StructureKind.TRIANGLE: 5,
    StructureKind.WXY: 6,
    StructureKind.CORRECTIVE: 7,
    StructureKind.UNKNOWN: 8,
}


def _node_sort_key(node: WaveNode) -> tuple[object, ...]:
    return (
        _STRUCTURE_PRIORITY[node.structure],
        node.pivot_indices,
        tuple(
            (c.label, _STRUCTURE_PRIORITY[c.structure], c.pivot_indices)
            for c in node.children
        ),
    )


def _node_to_leg(
    node: WaveNode,
    start_pivot: Pivot,
    end_pivot: Pivot,
    pivots_by_bar: dict[int, Pivot],
) -> Leg:
    sub_legs = tuple(
        Leg(
            start=pivots_by_bar[child.start_pivot_index],
            end=pivots_by_bar[child.end_pivot_index],
            structure=child.structure,
        )
        for child in node.children
    )
    return Leg(
        start=start_pivot,
        end=end_pivot,
        structure=node.structure,
        subwaves=sub_legs,
        geometric_three=(node.structure is StructureKind.CORRECTIVE and not sub_legs),
    )


class RecursiveParser:
    """Deterministic top-down recursive Elliott Wave parser with span memoization."""

    def __init__(
        self,
        *,
        max_depth: int = DEFAULT_MAX_DEPTH,
        max_counts_per_span: int = DEFAULT_MAX_COUNTS_PER_SPAN,
        allow_atomic_leaves: bool = True,
    ) -> None:
        if max_depth < 1:
            raise ValueError(f"max_depth must be >= 1, got {max_depth}")
        if max_counts_per_span < 1:
            raise ValueError(f"max_counts_per_span must be >= 1, got {max_counts_per_span}")
        self.max_depth = max_depth
        self.max_counts_per_span = max_counts_per_span
        self.allow_atomic_leaves = allow_atomic_leaves
        self._cache_hits = 0
        self._cache_misses = 0
        self._attempted_groupings = 0
        self._rejections_by_rule: dict[RuleId, tuple[int, str]] = {}
        self._memo: dict[
            tuple[int, int, int, WavePosition | None], tuple[WaveNode, ...]
        ] = {}

    @property
    def stats(self) -> ParseStats:
        """Return memoization statistics from the most recent ``parse`` call."""
        return ParseStats(
            cache_hits=self._cache_hits,
            cache_misses=self._cache_misses,
            memo_entries=len(self._memo),
            attempted_groupings=self._attempted_groupings,
            rejected_by_rule=tuple(
                RuleRejectionStat(rule_id, count, message)
                for rule_id, (count, message) in sorted(
                    self._rejections_by_rule.items(), key=lambda item: item[0].value
                )
            ),
        )

    def parse(
        self,
        pivots: Sequence[Pivot],
        *,
        position: WavePosition | None = None,
    ) -> tuple[WaveNode, ...]:
        """Parse ``pivots`` top-down into all valid deterministic ``WaveNode`` trees."""
        self._memo.clear()
        self._cache_hits = 0
        self._cache_misses = 0
        self._attempted_groupings = 0
        self._rejections_by_rule.clear()

        if len(pivots) < 2:
            return ()

        pivot_tuple = tuple(pivots)
        pivots_by_bar = {p.index: p for p in pivot_tuple}
        raw = self._parse_span(
            pivot_tuple,
            pivots_by_bar,
            start_pos=0,
            end_pos=len(pivot_tuple) - 1,
            remaining_depth=self.max_depth,
            position=position,
        )
        return tuple(_redegree(node, degree=0, label="root") for node in raw)

    def parse_recent(
        self,
        pivots: Sequence[Pivot],
        *,
        position: WavePosition | None = None,
    ) -> tuple[WaveNode, ...]:
        """Return counts for the shortest valid suffix ending at the last pivot."""
        self._memo.clear()
        self._cache_hits = 0
        self._cache_misses = 0
        self._attempted_groupings = 0
        self._rejections_by_rule.clear()

        if len(pivots) < FOUR_PIVOT_COUNT:
            return ()

        pivot_tuple = tuple(pivots)
        pivots_by_bar = {pivot.index: pivot for pivot in pivot_tuple}
        end_pos = len(pivot_tuple) - 1
        for start_pos in range(end_pos - THREE_LEG_COUNT, -1, -1):
            raw = self._parse_span(
                pivot_tuple,
                pivots_by_bar,
                start_pos=start_pos,
                end_pos=end_pos,
                remaining_depth=self.max_depth,
                position=position,
            )
            if raw:
                return tuple(_redegree(node, degree=0, label="root") for node in raw)
        return ()

    @property
    def verified_substructures(self) -> tuple[WaveNode, ...]:
        """Return validated multi-leg patterns discovered inside attempted spans."""
        unique: dict[tuple[object, ...], WaveNode] = {}
        for nodes in self._memo.values():
            for node in nodes:
                if len(node.pivot_indices) < FOUR_PIVOT_COUNT:
                    continue
                unique.setdefault(_node_sort_key(node), _redegree(node, 0, "partial"))
        return tuple(
            sorted(
                unique.values(),
                key=lambda node: (
                    -node.end_pivot_index,
                    node.start_pivot_index,
                    _node_sort_key(node),
                ),
            )
        )

    def _parse_span(
        self,
        pivots: tuple[Pivot, ...],
        pivots_by_bar: dict[int, Pivot],
        *,
        start_pos: int,
        end_pos: int,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        key = (start_pos, end_pos, remaining_depth, position)
        if key in self._memo:
            self._cache_hits += 1
            return self._memo[key]

        self._cache_misses += 1
        span_len = end_pos - start_pos
        start_p = pivots[start_pos]
        end_p = pivots[end_pos]

        # Base case: atomic 1-leg span (no interior pivots available).
        if span_len == 1:
            if not self.allow_atomic_leaves:
                result: tuple[WaveNode, ...] = ()
            else:
                result = (
                    WaveNode(
                        structure=StructureKind.IMPULSE,
                        degree=0,
                        label="leaf",
                        start_pivot_index=start_p.index,
                        end_pivot_index=end_p.index,
                        pivot_indices=(start_p.index, end_p.index),
                        rules_used=(RuleId.R_MEAS_1,),
                    ),
                    WaveNode(
                        structure=StructureKind.ZIGZAG,
                        degree=0,
                        label="leaf",
                        start_pivot_index=start_p.index,
                        end_pivot_index=end_p.index,
                        pivot_indices=(start_p.index, end_p.index),
                        rules_used=(RuleId.R_MEAS_1,),
                    ),
                )
            self._memo[key] = result
            return result

        # Depth exhausted with interior pivots remaining:
        # R-FRC-2: geometric 3-leg span may only be treated as corrective; never 5-wave motive.
        if remaining_depth == 0:
            if span_len == THREE_LEG_COUNT:
                result = (
                    WaveNode(
                        structure=StructureKind.CORRECTIVE,
                        degree=0,
                        label="leaf",
                        start_pivot_index=start_p.index,
                        end_pivot_index=end_p.index,
                        pivot_indices=(start_p.index, end_p.index),
                        rules_used=(RuleId.R_FRC_2,),
                    ),
                )
            else:
                result = ()
            self._memo[key] = result
            return result

        sub_slice = pivots[start_pos : end_pos + 1]
        collected: list[WaveNode] = []

        # 5-leg patterns: IMPULSE, LEADING_DIAGONAL, ENDING_DIAGONAL, TRIANGLE, triple WXY
        if span_len >= FIVE_LEG_COUNT:
            for grouping in generate_leg_groupings(sub_slice, leg_count=FIVE_LEG_COUNT):
                self._attempted_groupings += 1
                abs_spans = tuple((start_pos + a, start_pos + b) for a, b in grouping.spans)
                collected.extend(
                    self._evaluate_five_leg(
                        pivots,
                        pivots_by_bar,
                        abs_spans,
                        grouping.pivots,
                        remaining_depth=remaining_depth,
                        position=position,
                    )
                )

        # 3-leg patterns: ZIGZAG, FLAT, double WXY
        if span_len >= THREE_LEG_COUNT:
            for grouping in generate_leg_groupings(sub_slice, leg_count=THREE_LEG_COUNT):
                self._attempted_groupings += 1
                abs_spans = tuple((start_pos + a, start_pos + b) for a, b in grouping.spans)
                collected.extend(
                    self._evaluate_three_leg(
                        pivots,
                        pivots_by_bar,
                        abs_spans,
                        grouping.pivots,
                        remaining_depth=remaining_depth,
                    )
                )

        # Deduplicate and sort deterministically, capping per StructureKind so no pattern
        # type (e.g. IMPULSE) is starved by alphabetically earlier types (e.g. ENDING_DIAGONAL).
        unique_by_key: dict[tuple[object, ...], WaveNode] = {}
        for node in collected:
            sort_key = _node_sort_key(node)
            if sort_key not in unique_by_key:
                unique_by_key[sort_key] = node

        per_kind_count: dict[StructureKind, int] = {}
        bounded: list[WaveNode] = []
        for sort_key in sorted(unique_by_key.keys()):
            node = unique_by_key[sort_key]
            seen = per_kind_count.get(node.structure, 0)
            if seen < self.max_counts_per_span:
                bounded.append(node)
                per_kind_count[node.structure] = seen + 1

        ordered = tuple(bounded)
        self._memo[key] = ordered
        return ordered

    def _is_valid(self, result: Result) -> bool:
        """Record each validation failure while preserving the validator result."""
        if result.valid:
            return True
        for violation in result.violations:
            count, _ = self._rejections_by_rule.get(violation.rule_id, (0, violation.message))
            self._rejections_by_rule[violation.rule_id] = (count + 1, violation.message)
        return False

    def _evaluate_five_leg(
        self,
        pivots: tuple[Pivot, ...],
        pivots_by_bar: dict[int, Pivot],
        abs_spans: tuple[tuple[int, int], ...],
        boundary_pivots: tuple[Pivot, ...],
        *,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> list[WaveNode]:
        # Resolve child candidates for each of the 5 spans once.
        child_options: list[tuple[WaveNode, ...]] = []
        for idx, (a, b) in enumerate(abs_spans):
            opts = self._parse_span(
                pivots,
                pivots_by_bar,
                start_pos=a,
                end_pos=b,
                remaining_depth=remaining_depth - 1,
                position=IMPULSE_POSITIONS[idx],
            )
            if not opts:
                return []
            # Keep one representative per distinct child structure to avoid combinatorial blowup.
            by_struct: dict[StructureKind, WaveNode] = {}
            for opt in opts:
                if opt.structure not in by_struct:
                    by_struct[opt.structure] = opt
            child_options.append(tuple(by_struct.values()))

        boundary_bars = tuple(p.index for p in boundary_pivots)
        found: list[WaveNode] = []

        for combo in product(*child_options):
            legs = tuple(
                _node_to_leg(combo[i], boundary_pivots[i], boundary_pivots[i + 1], pivots_by_bar)
                for i in range(FIVE_LEG_COUNT)
            )
            wave = Wave(legs=legs, position=position)

            if self._is_valid(is_impulse(wave)):
                children = tuple(
                    _redegree(combo[i], degree=1, label=IMPULSE_LABELS[i])
                    for i in range(FIVE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.IMPULSE,
                        degree=0,
                        label="impulse",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=IMPULSE_RULES,
                        children=children,
                    )
                )

            if self._is_valid(is_diagonal(wave, kind="leading")):
                children = tuple(
                    _redegree(combo[i], degree=1, label=IMPULSE_LABELS[i])
                    for i in range(FIVE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.LEADING_DIAGONAL,
                        degree=0,
                        label="leading_diagonal",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=DIAGONAL_RULES,
                        children=children,
                    )
                )

            if self._is_valid(is_diagonal(wave, kind="ending")):
                children = tuple(
                    _redegree(combo[i], degree=1, label=IMPULSE_LABELS[i])
                    for i in range(FIVE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.ENDING_DIAGONAL,
                        degree=0,
                        label="ending_diagonal",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=DIAGONAL_RULES,
                        children=children,
                    )
                )

            if self._is_valid(is_triangle(wave, position=position)):
                children = tuple(
                    _redegree(combo[i], degree=1, label=TRIANGLE_LABELS[i])
                    for i in range(FIVE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.TRIANGLE,
                        degree=0,
                        label="triangle",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=TRIANGLE_RULES,
                        children=children,
                    )
                )

            if self._is_valid(is_wxy(wave)):
                children = tuple(
                    _redegree(combo[i], degree=1, label=WXY_5_LABELS[i])
                    for i in range(FIVE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.WXY,
                        degree=0,
                        label="wxy",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=WXY_RULES,
                        children=children,
                    )
                )

        return found

    def _evaluate_three_leg(
        self,
        pivots: tuple[Pivot, ...],
        pivots_by_bar: dict[int, Pivot],
        abs_spans: tuple[tuple[int, int], ...],
        boundary_pivots: tuple[Pivot, ...],
        *,
        remaining_depth: int,
    ) -> list[WaveNode]:
        child_options: list[tuple[WaveNode, ...]] = []
        for idx, (a, b) in enumerate(abs_spans):
            opts = self._parse_span(
                pivots,
                pivots_by_bar,
                start_pos=a,
                end_pos=b,
                remaining_depth=remaining_depth - 1,
                position=ABC_POSITIONS[idx],
            )
            if not opts:
                return []
            by_struct: dict[StructureKind, WaveNode] = {}
            for opt in opts:
                if opt.structure not in by_struct:
                    by_struct[opt.structure] = opt
            child_options.append(tuple(by_struct.values()))

        boundary_bars = tuple(p.index for p in boundary_pivots)
        found: list[WaveNode] = []

        for combo in product(*child_options):
            legs = tuple(
                _node_to_leg(combo[i], boundary_pivots[i], boundary_pivots[i + 1], pivots_by_bar)
                for i in range(THREE_LEG_COUNT)
            )
            wave = Wave(legs=legs)

            if self._is_valid(is_zigzag(wave)):
                children = tuple(
                    _redegree(combo[i], degree=1, label=ABC_LABELS[i])
                    for i in range(THREE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.ZIGZAG,
                        degree=0,
                        label="zigzag",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=ZIGZAG_RULES,
                        children=children,
                    )
                )

            if self._is_valid(is_flat(wave)):
                children = tuple(
                    _redegree(combo[i], degree=1, label=ABC_LABELS[i])
                    for i in range(THREE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.FLAT,
                        degree=0,
                        label="flat",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=FLAT_RULES,
                        children=children,
                    )
                )

            if self._is_valid(is_wxy(wave)):
                children = tuple(
                    _redegree(combo[i], degree=1, label=WXY_3_LABELS[i])
                    for i in range(THREE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.WXY,
                        degree=0,
                        label="wxy",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=WXY_RULES,
                        children=children,
                    )
                )

        return found


def parse_pivots(
    pivots: Sequence[Pivot],
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
    max_counts_per_span: int = DEFAULT_MAX_COUNTS_PER_SPAN,
    allow_atomic_leaves: bool = True,
    position: WavePosition | None = None,
) -> tuple[WaveNode, ...]:
    """Parse a pivot sequence top-down into valid Elliott Wave count trees (deterministic)."""
    parser = RecursiveParser(
        max_depth=max_depth,
        max_counts_per_span=max_counts_per_span,
        allow_atomic_leaves=allow_atomic_leaves,
    )
    return parser.parse(pivots, position=position)


__all__ = [
    "DEFAULT_MAX_COUNTS_PER_SPAN",
    "DEFAULT_MAX_DEPTH",
    "ParseStats",
    "RecursiveParser",
    "RuleRejectionStat",
    "WaveNode",
    "parse_pivots",
]
