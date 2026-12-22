"""Top-down recursive Elliott Wave parser with memoization (P4.2) and fractal verification (P11.6).

Fractal verification (R-FRC-1..4):
    - A leg with no interior pivot at the lowest available scale is *base degree, unverified*
      (``verified=False``, label ``BASE_UNVERIFIED_LABEL``). It is never an IMPULSE/ZIGZAG leaf.
    - A leg whose interior (on the same or the next finer pivot scale) shows 3 sub-legs is
      corrective (R-FRC-2, R-FRC-4); 5 sub-legs are verified as a 5-wave only when the motive
      price rules (R-IMP-1..3 or the diagonal rules) hold for them (R-FRC-4).
    - Every candidate node must pass ``check_wave_fractal`` or it is discarded (R-FRC-1..3).
    - A returned count only labels verified legs: every child of a root count is verified
      (R-FRC-3, R-FRC-4, R-DEC-7). Unverifiable spans yield no count (R-DEC-2).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from itertools import pairwise, product
from typing import Protocol

from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.validators.complex import APPLIED_RULES as COMPLEX_RULES
from elliottlens.validators.complex import (
    DOUBLE_LABELS,
    TRIPLE_LABELS,
    complex_structure,
    is_complex,
)
from elliottlens.validators.diagonal import (
    APPLIED_RULES as DIAGONAL_RULES,
)
from elliottlens.validators.diagonal import (
    diagonal_variant,
    is_diagonal,
)
from elliottlens.validators.flat import APPLIED_RULES as FLAT_RULES
from elliottlens.validators.flat import is_flat
from elliottlens.validators.fractal import check_wave_fractal
from elliottlens.validators.impulse import APPLIED_RULES as IMPULSE_RULES
from elliottlens.validators.impulse import is_impulse
from elliottlens.validators.triangle import APPLIED_RULES as TRIANGLE_RULES
from elliottlens.validators.triangle import is_triangle
from elliottlens.validators.types import (
    COMBO_STRUCTURES,
    MOTIVE_STRUCTURES,
    Leg,
    Result,
    StructureKind,
    Wave,
    WavePosition,
)
from elliottlens.validators.wave_ends import (
    WaveEndBreach,
    WaveEndWarning,
    Wicks,
    wave_end_breaches,
)
from elliottlens.validators.zigzag import APPLIED_RULES as ZIGZAG_RULES
from elliottlens.validators.zigzag import is_zigzag

DEFAULT_MAX_DEPTH: int = 2
DEFAULT_MAX_COUNTS_PER_SPAN: int = 32
FIVE_LEG_COUNT: int = 5
THREE_LEG_COUNT: int = 3
FOUR_PIVOT_COUNT: int = THREE_LEG_COUNT + 1
ATOMIC_LEG_COUNT: int = 1
# R-DEC-5: in recent mode a count may end at the last pivot (offset 0) or at the one before it
# (offset 1); the swing after its end is the unlabeled ``in_progress`` tail.
RECENT_END_OFFSETS: tuple[int, ...] = (0, 1)

# R-FRC-4: label of a base-degree leg (no interior pivots at the lowest scale); never drawn.
BASE_UNVERIFIED_LABEL: str = "base_unverified"
BASE_LEAF_RULES: tuple[RuleId, ...] = (RuleId.R_FRC_3, RuleId.R_FRC_4)
# R-FRC-2 + R-FRC-4: 3 sub-legs on the verifying scale -> corrective.
GEOMETRIC_THREE_RULES: tuple[RuleId, ...] = (RuleId.R_FRC_2, RuleId.R_FRC_4)
# R-FRC-4: 5 sub-legs verified as a 5-wave; only price rules apply at base degree.
GEOMETRIC_IMPULSE_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_MEAS_2,
    RuleId.R_IMP_1,
    RuleId.R_IMP_2,
    RuleId.R_IMP_3,
    RuleId.R_FRC_4,
)
GEOMETRIC_DIAGONAL_RULES: tuple[RuleId, ...] = (*DIAGONAL_RULES, RuleId.R_FRC_4)
# Hypothetical sub-structures used to evaluate *price-only* geometry of 5 base-degree legs.
_PRICE_ONLY_IMPULSE_LEGS: tuple[StructureKind, ...] = (
    StructureKind.IMPULSE,
    StructureKind.CORRECTIVE,
    StructureKind.IMPULSE,
    StructureKind.CORRECTIVE,
    StructureKind.IMPULSE,
)
_PRICE_ONLY_DIAGONAL_LEGS: tuple[StructureKind, ...] = (StructureKind.CORRECTIVE,) * 5

# Pattern families evaluated per child-position set: children receive the positions of
# their parent type (R-TRI-2: e.g. X or the last Y/Z of a combo may be a triangle, W and
# wave 2 may not; a non-final Y triangle is rejected by is_complex, R-CMB-2).
MOTIVE_FAMILY: str = "motive"
TRIANGLE_FAMILY: str = "triangle"
ABC_FAMILY: str = "abc"
COMPLEX_FAMILY: str = "complex"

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
# R-WXY-1: a double structure is labeled W-X-Y, a triple one W-X-Y-XX-Z.
DOUBLE_POSITIONS: tuple[WavePosition, ...] = (
    WavePosition.WAVE_W,
    WavePosition.WAVE_X,
    WavePosition.WAVE_Y,
)
TRIPLE_POSITIONS: tuple[WavePosition, ...] = (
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
        verified: False only for base-degree legs without interior pivots (R-FRC-4); such
            legs are never labeled or drawn as waves (R-DEC-7).
        verification_scale: Pivot scale ``N`` whose pivots verified this node's internal
            structure (the scale of its children's boundary pivots); ``None`` when unverified.
        diagonal_variant: R-DIA-3 information for a ``diagonal`` node: ``"diagonal_535"`` or
            ``"diagonal_333"`` from its verified waves 1, 3, 5; ``None`` for other structures
            and for a base-degree (geometric) diagonal whose sub-legs are not verified.
        verified_timeframe: R-FRC-5: interval of the lower timeframe candles that verified
            this leg (``verification_scale`` is then in lower candle units); ``None`` when the
            leg was verified on the analyzed candles or is unverified.
        lower_subwave_count: R-FRC-5: number of sub-waves verified on the lower timeframe.
            Such a leg has no ``children`` (its sub-waves are in the lower candles' index
            space); degree and labels are unchanged.
        triangle_ended: R-CMB-4: such a childless leg is a combo whose last component is a
            triangle (``is_triangle_ended`` reads both this flag and the children).
        lower_b_start: R-UC-5: such a childless leg is a flat or three unnamed waves: the
            analyzed bar its wave B starts in (its children stay in the lower candles). Not
            serialized.
        lower_wave_ends: R-DEC-8: R-UC-5 breaches inside such a childless leg, kept only by the
            fallback search (elsewhere a leg with one is not verified). Not serialized.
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
    verified: bool = True
    verification_scale: int | None = None
    diagonal_variant: str | None = None
    verified_timeframe: str | None = None
    lower_subwave_count: int = 0
    triangle_ended: bool = False
    lower_b_start: int | None = field(default=None, compare=False)
    lower_wave_ends: tuple[WaveEndWarning, ...] = field(default=(), compare=False)

    @property
    def is_triangle_ended(self) -> bool:
        """R-CMB-4: a combo whose last component (Y or Z) is a triangle."""
        if self.structure not in COMBO_STRUCTURES:
            return False
        if self.children:
            return self.children[-1].structure is StructureKind.TRIANGLE
        return self.triangle_ended

    @property
    def verified_scale(self) -> int | None:
        """R-FRC-4: scale the node was verified on (after any descent); ``None`` if unverified."""
        return self.verification_scale if self.verified else None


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
    StructureKind.DIAGONAL: 3,
    StructureKind.TRIANGLE: 5,
    StructureKind.DOUBLE_ZIGZAG: 6,
    StructureKind.DOUBLE_COMBO: 7,
    StructureKind.TRIPLE_ZIGZAG: 8,
    StructureKind.TRIPLE_COMBO: 9,
    StructureKind.CORRECTIVE: 10,
    StructureKind.UNKNOWN: 11,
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


def _node_to_full_leg(node: WaveNode, pivots_by_bar: dict[int, Pivot]) -> Leg:
    """Convert ``node`` into a ``Leg`` carrying its complete sub-leg tree (R-FRC-1)."""
    sub_legs = tuple(_node_to_full_leg(child, pivots_by_bar) for child in node.children)
    return Leg(
        start=pivots_by_bar[node.start_pivot_index],
        end=pivots_by_bar[node.end_pivot_index],
        structure=node.structure,
        subwaves=sub_legs,
        geometric_three=(
            node.structure is StructureKind.CORRECTIVE
            and not sub_legs
            and not node.lower_subwave_count
        ),
        lower_subwave_count=node.lower_subwave_count,
        triangle_ended=node.is_triangle_ended,
    )


def _option_key(node: WaveNode) -> tuple[StructureKind, bool]:
    """What a parent's rules distinguish in a leg: its structure and R-CMB-4's triangle end."""
    return node.structure, node.is_triangle_ended


def wave_node_to_wave(
    node: WaveNode,
    pivots_by_bar: dict[int, Pivot],
    *,
    position: WavePosition | None = None,
) -> Wave:
    """Convert a ``WaveNode`` with children into a ``Wave`` whose legs keep full sub-leg trees.

    Used to run ``check_wave_fractal`` (R-FRC-1..4) over a parsed count tree.

    Raises:
        ValueError: If ``node`` has no children (an atomic leg is not a wave).
    """
    if not node.children:
        raise ValueError("wave_node_to_wave requires a node with children")
    legs = tuple(_node_to_full_leg(child, pivots_by_bar) for child in node.children)
    return Wave(legs=legs, structure=node.structure, position=position)


def labels_verified(node: WaveNode) -> bool:
    """True when ``node`` has children and every child label is verified (R-FRC-3, R-FRC-4)."""
    return bool(node.children) and all(child.verified for child in node.children)


def leg_kinds_match(start: Pivot, end: Pivot) -> bool:
    """True for an up leg L -> H or a down leg H -> L (wick prices, R-MEAS-1).

    Search pruning (P15.4, not a rule): a leg whose endpoint kinds oppose its move (e.g. a
    down leg H -> H) is never verified on any scale, since its last atomic sub-leg ends on its
    end pivot moving against the leg (R-FRC-1, R-FRC-4). Such candidates are not generated.
    """
    if end.price > start.price:
        return (start.kind, end.kind) == ("L", "H")
    if end.price < start.price:
        return (start.kind, end.kind) == ("H", "L")
    return False


def end_matches_last_move(node: WaveNode, pivots_by_bar: dict[int, Pivot]) -> bool:
    """R-DEC-5: the end pivot's kind matches the count's last move (down -> L, up -> H).

    The last move is the last child leg (start price -> end price, wicks, R-MEAS-1); a node
    without children is its own last move. A flat last move matches no kind.
    """
    last = node.children[-1] if node.children else node
    start_price = pivots_by_bar[last.start_pivot_index].price
    end_pivot = pivots_by_bar[last.end_pivot_index]
    if end_pivot.price == start_price:
        return False
    return end_pivot.kind == ("H" if end_pivot.price > start_price else "L")


# R-UC-5: legs that need a five by the rules of their structure (R-IMP-4, R-ZZ-1, R-FLT-1). A
# diagonal's waves 1, 3, 5 may all be threes (R-DIA-3), so an unverified one needs no five.
FIVE_WAVE_SLOTS: dict[StructureKind, tuple[int, ...]] = {
    StructureKind.IMPULSE: (0, 2, 4),
    StructureKind.ZIGZAG: (0, 2),
    StructureKind.FLAT: (2,),
}


def flat_fourth_stretch(
    node: WaveNode, pivots_by_bar: Mapping[int, Pivot]
) -> tuple[int, int] | None:
    """R-UC-5 exception: the bars of an impulse that may go beyond its end, or ``None``.

    They run from the start of wave B of a flat wave 4 to the end of that wave 4 (its wave C
    starts at B's end). Only when wave 4 is seen to be a flat and wave 5 passes wave 3's end
    (equality does not pass it).
    """
    if node.structure is not StructureKind.IMPULSE or len(node.children) != FIVE_LEG_COUNT:
        return None
    third, fourth = node.children[2], node.children[3]
    if fourth.structure is not StructureKind.FLAT:
        return None
    b_start = fourth.pivot_indices[1] if fourth.children else fourth.lower_b_start
    if b_start is None:
        return None
    start, third_end, end = (
        pivots_by_bar[bar].price
        for bar in (node.start_pivot_index, third.end_pivot_index, node.end_pivot_index)
    )
    passes = end > third_end if end > start else end < third_end
    return (b_start, fourth.end_pivot_index) if passes else None


def flat_b_stretch(node: WaveNode) -> tuple[int, int] | None:
    """R-UC-5 exception (range analysis): the bars of a leg that may go beyond its start.

    From the start of a flat's wave B to the flat's end (its wave C starts at B's end). The flat
    is the leg itself or the wave it opens with, which has the same start. Three unnamed waves
    (R-FRC-2) count as one: only a flat's second wave may pass the start (R-ZZ-2, R-MZZ-2,
    R-CMB-3). ``None`` when no flat is seen there.
    """
    opening = flat_b_stretch(node.children[0]) if node.children else None
    if node.structure in (StructureKind.FLAT, StructureKind.CORRECTIVE):
        inner = node.pivot_indices
        b_start = inner[1] if len(inner) > ATOMIC_LEG_COUNT + 1 else node.lower_b_start
        if b_start is not None:
            return (b_start if opening is None else opening[0]), node.end_pivot_index
    return opening


def triangle_stretch(node: WaveNode) -> tuple[int, int] | None:
    """R-UC-5 exception (range analysis): the bars of a leg that may go beyond its end.

    Those of a triangle: the leg itself or the wave it closes with, which has the same end.
    """
    if node.structure is StructureKind.TRIANGLE:
        return node.start_pivot_index, node.end_pivot_index
    return triangle_stretch(node.children[-1]) if node.children else None


def wave_end_breaches_of(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
    wicks: Wicks,
    five_slots: Sequence[int] | None = None,
    *,
    leg: bool = False,
) -> tuple[tuple[int | None, WaveEndBreach], ...]:
    """R-UC-5 breaches of ``node`` as a five-wave leg and of its unverified five-wave legs.

    Each with the index of the leg it is about, ``None`` for ``node`` itself. A verified child
    is a node of its own and was judged as one. ``five_slots``: the legs that need a five;
    default ``FIVE_WAVE_SLOTS`` of the structure. With ``wicks.every_leg`` (range analysis) every
    unverified leg is judged, and ``node`` as a three-wave leg too when it is one (``leg``; the
    count itself is none).
    """

    def ends(
        part: WaveNode,
        exempt: tuple[int, int] | None = None,
        exempt_start: tuple[int, int] | None = None,
    ) -> tuple[WaveEndBreach, ...]:
        a, b = part.start_pivot_index, part.end_pivot_index
        return wave_end_breaches(
            wicks,
            (a, pivots_by_bar[a].price),
            (b, pivots_by_bar[b].price),
            exempt=exempt,
            exempt_start=exempt_start,
        )

    found: list[tuple[int | None, WaveEndBreach]] = []
    if node.structure in MOTIVE_STRUCTURES:
        if wicks.seen_fives:
            found += [(None, x) for x in ends(node, flat_fourth_stretch(node, pivots_by_bar))]
    elif leg and wicks.every_leg and node.structure is not StructureKind.UNKNOWN:
        found += [(None, x) for x in ends(node, triangle_stretch(node), flat_b_stretch(node))]
    slots = FIVE_WAVE_SLOTS.get(node.structure, ()) if five_slots is None else five_slots
    if wicks.every_leg:
        slots = range(len(node.children))
    for index in slots if node.children else ():
        if node.children[index].structure is StructureKind.UNKNOWN:
            found += [(index, x) for x in ends(node.children[index])]
    return tuple(found)


def wave_end_violations(
    node: WaveNode, pivots_by_bar: Mapping[int, Pivot], wicks: Wicks, *, leg: bool = False
) -> tuple[Violation, ...]:
    """``wave_end_breaches_of`` as rule violations."""
    whole = "five-wave leg" if node.structure in MOTIVE_STRUCTURES else "three-wave leg"
    return tuple(
        Violation(
            RuleId.R_UC_5,
            f"R-UC-5: {whole if index is None else f'leg {index + 1}'} of "
            f"{node.structure.value} {node.start_pivot_index}->{node.end_pivot_index} does not "
            f"{'end' if breach.end else 'start'} at its extreme: bar {breach.bar} reaches "
            f"{breach.price}",
        )
        for index, breach in wave_end_breaches_of(node, pivots_by_bar, wicks, leg=leg)
    )


def _base_leaf(start: Pivot, end: Pivot) -> WaveNode:
    """Base-degree leg without interior pivots: unverified and unlabeled (R-FRC-4)."""
    return WaveNode(
        structure=StructureKind.UNKNOWN,
        degree=0,
        label=BASE_UNVERIFIED_LABEL,
        start_pivot_index=start.index,
        end_pivot_index=end.index,
        pivot_indices=(start.index, end.index),
        rules_used=BASE_LEAF_RULES,
        verified=False,
        verification_scale=None,
    )


def same_bar_high_low_bars(pivots: Sequence[Pivot]) -> frozenset[int]:
    """Bars that carry both a high and a low pivot on one scale (outside bars).

    The intra-bar order of such a bar's high and low is unknown from OHLC, so a leg that
    starts or ends at it is not verified on that scale (R-PIV-6, R-MEAS-1, R-FRC-3).
    """
    kinds_by_bar: dict[int, set[str]] = {}
    for pivot in pivots:
        kinds_by_bar.setdefault(pivot.index, set()).add(pivot.kind)
    return frozenset(bar for bar, kinds in kinds_by_bar.items() if len(kinds) > 1)


def without_outside_bars(pivots: Sequence[Pivot]) -> tuple[Pivot, ...]:
    """Count-scale pivots usable as count boundaries: outside bars dropped (R-PIV-6).

    A bar carrying both a high and a low pivot has an unknown intra-bar order, so no leg of
    this scale starts or ends at it (the same rule the near-miss search and the R-DEC-7
    deepening apply). The pivots themselves are never changed (R-DEC-3); only the boundary
    candidates of this scale exclude them. Bar -> pivot maps never hold such a bar, so a
    bar index always resolves to the one pivot (and kind) the count used.
    """
    outside = same_bar_high_low_bars(pivots)
    if not outside:
        return tuple(pivots)
    return tuple(p for p in pivots if p.index not in outside)


def _sanitize_ties(pivots: Sequence[Pivot], keep: frozenset[int]) -> tuple[Pivot, ...]:
    """Collapse consecutive same-kind tie runs (R-PIV-2) of a verifying scale.

    The member referenced by the coarser scale (``keep``) wins, otherwise the first one,
    so that the finer sequence strictly alternates (deterministic, pivots unchanged; R-DEC-3).
    """
    runs: list[list[Pivot]] = []
    for pivot in pivots:
        if runs and runs[-1][0].kind == pivot.kind:
            runs[-1].append(pivot)
        else:
            runs.append([pivot])
    chosen: list[Pivot] = []
    for run in runs:
        kept = [p for p in run if p.index in keep]
        chosen.append(kept[0] if kept else run[0])
    return tuple(chosen)


# R-FRC-4 descent (P15.3) is always on; ``False`` only reproduces the pre-P15.3 parser for the
# impact report (which legs and counts exist only thanks to the descent).
FINER_SCALE_DESCENT: bool = True
# P15.4 search pruning (not a rule) of kind-mismatched legs; ``False`` only reproduces the
# unpruned search for the before/after equality proof.
KIND_MISMATCH_PRUNING: bool = True
# P15.4 pruning: required start/end pivot kind of an up (+1) or down (-1) leg.
_START_KIND: dict[int, str] = {1: "L", -1: "H"}
_END_KIND: dict[int, str] = {1: "H", -1: "L"}

# Remaining boundary positions and child options of a partial leg grouping (memoized suffix).
_Suffix = tuple[tuple[int, ...], tuple[tuple["WaveNode", ...], ...]]

# Messages of the rejections the search itself records (``VariantSearch`` reports the same ones).
NO_INTERIOR_PIVOT_MESSAGE: str = (
    "Leg has no interior pivots on the lowest scale (base degree, unverified)"
)
OUTSIDE_BAR_END_MESSAGE: str = (
    "R-PIV-6: Leg starts or ends at a bar that is both a high and a low pivot on "
    "the verifying scale (intra-bar order unknown, unverified there)"
)
OUTSIDE_BAR_SPAN_MESSAGE: str = (
    "R-PIV-6: Leg spans a bar that is both a high and a low pivot on the verifying "
    "scale (intra-bar order unknown, unverified there)"
)
UNVERIFIED_LEGS_MESSAGE: str = (
    "Count rejected: its legs are base degree without verified internal pivots"
)
COUNT_END_MESSAGE: str = (
    "R-DEC-5: count end pivot kind does not match its last move "
    "(down must end at L, up at H)"
)


class LegVerifier(Protocol):
    """R-FRC-5: verifies a leg the R-FRC-4 scales could not verify (lower timeframe)."""

    def verify(
        self,
        start: Pivot,
        end: Pivot,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[tuple[WaveNode, ...], Violation | None]:
        """Verified parses of ``start -> end`` and, when there is none, the reason."""
        ...


class LegSource(Protocol):
    """A parsed pivot sequence whose leg verifications can be read again (P37)."""

    @property
    def pivots_by_bar(self) -> dict[int, Pivot]:
        """Pivots of the sequence's scale and every finer verifying scale, keyed by bar."""
        ...

    def leg_options(
        self,
        pivots: Sequence[Pivot],
        *,
        start_pos: int,
        end_pos: int,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        """Verified parses of the leg ``start_pos..end_pos`` of the sequence ``pivots``."""
        ...


class RecursiveParser:
    """Deterministic top-down recursive Elliott Wave parser with span memoization."""

    def __init__(
        self,
        *,
        max_depth: int = DEFAULT_MAX_DEPTH,
        max_counts_per_span: int = DEFAULT_MAX_COUNTS_PER_SPAN,
        sub_scales: Sequence[Sequence[Pivot]] = (),
        lower_verifier: LegVerifier | None = None,
        allow_root_triangle: bool = False,
        wicks: Wicks | None = None,
    ) -> None:
        """Create a parser.

        Args:
            max_depth: Maximum recursive parsing depth (>= 1).
            max_counts_per_span: Upper bound on retained counts per structure per span.
            sub_scales: Finer pivot scales used to verify atomic legs (R-FRC-4), ordered from
                the next finer scale down to the finest one.
            lower_verifier: R-FRC-5: verifies, on the lower timeframe, a leg that none of the
                R-FRC-4 scales verified (shared by the finer scales). ``None`` (no lower
                candles) keeps the R-FRC-4 behaviour unchanged.
            allow_root_triangle: R-TRI-2 range analysis exception (P36): a root (unknown
                position) may be a triangle. Legs always have a position and are unaffected.
            wicks: R-UC-5: wicks of the candles the pivots' bars count. ``None``: no candles, so
                R-UC-5 cannot be judged and is not applied (label audits, pivot-only parses).
        """
        if max_depth < 1:
            raise ValueError(f"max_depth must be >= 1, got {max_depth}")
        if max_counts_per_span < 1:
            raise ValueError(f"max_counts_per_span must be >= 1, got {max_counts_per_span}")
        self.max_depth = max_depth
        self.max_counts_per_span = max_counts_per_span
        self._raw_sub_scales: tuple[tuple[Pivot, ...], ...] = tuple(tuple(s) for s in sub_scales)
        self._lower = lower_verifier
        self._allow_root_triangle = allow_root_triangle
        self._wicks = wicks
        self._finer: RecursiveParser | None = None
        self._finer_pivots: tuple[Pivot, ...] = ()
        self._finer_pos: dict[int, int] = {}
        self._finer_outside_bars: frozenset[int] = frozenset()
        self._all_by_bar: dict[int, Pivot] = {}
        self._cache_hits = 0
        self._cache_misses = 0
        self._attempted_groupings = 0
        self._rejections_by_rule: dict[RuleId, tuple[int, str]] = {}
        self._memo: dict[
            tuple[int, int, int, WavePosition | None], tuple[WaveNode, ...]
        ] = {}
        self._leg_memo: dict[
            tuple[int, int, int, WavePosition | None], tuple[WaveNode, ...]
        ] = {}
        self._child_memo: dict[
            tuple[int, int, int, WavePosition | None], tuple[WaveNode, ...]
        ] = {}
        self._suffix_memo: dict[tuple[object, ...], tuple[list[_Suffix], int]] = {}

    @property
    def stats(self) -> ParseStats:
        """Return memoization statistics from the most recent parse (finer scales included)."""
        hits, misses, entries, attempted = self._own_counters()
        rejections: dict[RuleId, tuple[int, str]] = {}
        parser: RecursiveParser | None = self
        while parser is not None:
            for rule_id, (count, message) in parser._rejections_by_rule.items():
                prev_count, prev_message = rejections.get(rule_id, (0, message))
                rejections[rule_id] = (prev_count + count, prev_message)
            parser = parser._finer
        return ParseStats(
            cache_hits=hits,
            cache_misses=misses,
            memo_entries=entries,
            attempted_groupings=attempted,
            rejected_by_rule=tuple(
                RuleRejectionStat(rule_id, count, message)
                for rule_id, (count, message) in sorted(
                    rejections.items(), key=lambda item: item[0].value
                )
            ),
        )

    def _own_counters(self) -> tuple[int, int, int, int]:
        hits, misses, entries, attempted = (
            self._cache_hits,
            self._cache_misses,
            len(self._memo),
            self._attempted_groupings,
        )
        if self._finer is not None:
            f_hits, f_misses, f_entries, f_attempted = self._finer._own_counters()
            hits, misses = hits + f_hits, misses + f_misses
            entries, attempted = entries + f_entries, attempted + f_attempted
        return hits, misses, entries, attempted

    def _reset(self, pivots: tuple[Pivot, ...]) -> None:
        """Clear memo/statistics and (re)build the finer-scale verification chain (R-FRC-4)."""
        self._memo.clear()
        self._leg_memo.clear()
        self._child_memo.clear()
        self._suffix_memo.clear()
        self._cache_hits = 0
        self._cache_misses = 0
        self._attempted_groupings = 0
        self._rejections_by_rule.clear()
        if self._raw_sub_scales:
            keep = frozenset(p.index for p in pivots)
            finer_pivots = _sanitize_ties(self._raw_sub_scales[0], keep)
            self._finer = RecursiveParser(
                max_depth=self.max_depth,
                max_counts_per_span=self.max_counts_per_span,
                sub_scales=self._raw_sub_scales[1:],
                lower_verifier=self._lower,
                wicks=self._wicks,
            )
            self._finer._reset(finer_pivots)
            self._finer_pivots = finer_pivots
            # R-PIV-6 is judged on the raw scale: an equal-wick tie resolution (R-PIV-2) never
            # hides that a bar carries both a high and a low pivot.
            self._finer_outside_bars = same_bar_high_low_bars(self._raw_sub_scales[0])
            self._finer_pos = {
                p.index: i
                for i, p in enumerate(finer_pivots)
                if p.index not in self._finer_outside_bars
            }
            self._all_by_bar = {**self._finer._all_by_bar}
        else:
            self._finer = None
            self._finer_pivots = ()
            self._finer_pos = {}
            self._finer_outside_bars = frozenset()
            self._all_by_bar = {}
        # R-PIV-6: an outside bar of this scale would map to only one of its two pivots.
        own_outside = same_bar_high_low_bars(pivots)
        self._all_by_bar.update({p.index: p for p in pivots if p.index not in own_outside})

    def _verified_roots(self, raw: tuple[WaveNode, ...]) -> tuple[WaveNode, ...]:
        """Keep only counts whose labeled legs are all verified (R-FRC-3, R-FRC-4, R-DEC-7)."""
        kept: list[WaveNode] = []
        for node in raw:
            if labels_verified(node):
                kept.append(_redegree(node, degree=0, label="root"))
            else:
                self._record(RuleId.R_FRC_4, UNVERIFIED_LEGS_MESSAGE)
        return tuple(kept)

    def parse(
        self,
        pivots: Sequence[Pivot],
        *,
        position: WavePosition | None = None,
    ) -> tuple[WaveNode, ...]:
        """Parse ``pivots`` top-down into all valid deterministic ``WaveNode`` trees.

        R-PIV-6: outside bars of this scale are never count boundaries (``without_outside_bars``).
        """
        pivot_tuple = without_outside_bars(pivots)
        self._reset(pivot_tuple)
        if len(pivot_tuple) < 2:
            return ()

        raw = self._parse_span(
            pivot_tuple,
            self._all_by_bar,
            start_pos=0,
            end_pos=len(pivot_tuple) - 1,
            remaining_depth=self.max_depth,
            position=position,
        )
        return self._verified_roots(raw)

    def parse_recent(
        self,
        pivots: Sequence[Pivot],
        *,
        position: WavePosition | None = None,
    ) -> tuple[WaveNode, ...]:
        """Return counts for every valid range ending at the last or previous pivot.

        R-DEC-5: a count ends at the last pivot or at the one before it, and only when the end
        pivot's kind matches its last move (down -> L, up -> H); the swing after its end is the
        ``in_progress`` tail and never part of the tree. R-DEC-6: wider ranges come first;
        shorter valid sub-ranges stay as alternatives. R-PIV-6: outside bars of this scale are
        never count boundaries (``without_outside_bars``).
        """
        pivot_tuple = without_outside_bars(pivots)
        self._reset(pivot_tuple)
        if len(pivot_tuple) < FOUR_PIVOT_COUNT:
            return ()

        last_pos = len(pivot_tuple) - 1
        found: list[WaveNode] = []
        for offset in RECENT_END_OFFSETS:
            end_pos = last_pos - offset
            for start_pos in range(end_pos - THREE_LEG_COUNT + 1):
                # P15.4: 3 or 5 kind-matched legs always run between pivots of opposite kinds.
                # Their prices may still oppose the first leg: B/A has no upper limit in a
                # flat (R-FLT-3), so its C may end before A's start.
                if (
                    KIND_MISMATCH_PRUNING
                    and pivot_tuple[start_pos].kind == pivot_tuple[end_pos].kind
                ):
                    continue
                raw = self._parse_span(
                    pivot_tuple,
                    self._all_by_bar,
                    start_pos=start_pos,
                    end_pos=end_pos,
                    remaining_depth=self.max_depth,
                    position=position,
                )
                for root in self._verified_roots(raw):
                    if end_matches_last_move(root, self._all_by_bar):
                        found.append(root)
                    else:
                        self._record(RuleId.R_DEC_5, COUNT_END_MESSAGE)
        return tuple(found)

    def prepare(self, pivots: Sequence[Pivot]) -> None:
        """Reset memo/statistics for ``pivots`` without parsing (used by diagnostics)."""
        self._reset(tuple(pivots))

    @property
    def pivots_by_bar(self) -> dict[int, Pivot]:
        """Pivots of the prepared scale and every finer verifying scale, keyed by bar."""
        return dict(self._all_by_bar)

    def leg_options(
        self,
        pivots: Sequence[Pivot],
        *,
        start_pos: int,
        end_pos: int,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        """Verified parses of one leg ``start_pos..end_pos`` of the prepared ``pivots``.

        Same memoized search the parser uses for a child leg (R-FRC-1..4, including the
        R-FRC-4 descent to finer scales); empty when the leg cannot be verified. Call
        ``prepare(pivots)`` first.
        """
        return self._leg_span(
            tuple(pivots),
            start_pos=start_pos,
            end_pos=end_pos,
            remaining_depth=remaining_depth,
            position=position,
        )

    def _leg_span(
        self,
        pivots: tuple[Pivot, ...],
        *,
        start_pos: int,
        end_pos: int,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        """Verified parses of a leg, descending to the next finer scale on failure (R-FRC-4).

        The leg is parsed on this scale; when it is not atomic here and cannot be verified,
        it is tried on the next finer scale of the chain, and so on down to the finest
        scale (never below it). Atomic legs descend inside ``_verify_atomic_leg``. Roots are
        never descended: the finer scales only verify legs; the count degree is unchanged.
        """
        key = (start_pos, end_pos, remaining_depth, position)
        if key in self._leg_memo:
            self._cache_hits += 1
            return self._leg_memo[key]
        result = self._parse_span(
            pivots,
            self._all_by_bar,
            start_pos=start_pos,
            end_pos=end_pos,
            remaining_depth=remaining_depth,
            position=position,
        )
        if (
            not result
            and FINER_SCALE_DESCENT
            and end_pos - start_pos > ATOMIC_LEG_COUNT
            and self._finer is not None
        ):
            result = self._verify_on_finer(
                pivots[start_pos], pivots[end_pos], remaining_depth, position
            )
        if not result and self._lower is not None:
            # R-FRC-5: no R-FRC-4 scale verified the leg (or R-PIV-6 blocked it there).
            result, reason = self._lower.verify(
                pivots[start_pos], pivots[end_pos], remaining_depth, position
            )
            if reason is not None:
                self._record(reason.rule_id, reason.message)
        self._leg_memo[key] = result
        return result

    def verify_leg(
        self,
        start: Pivot,
        end: Pivot,
        *,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        """Verify ``start -> end`` on this parser's finer scales only (R-FRC-4 descent).

        The leg itself is not parsed on its own scale; this is the entry the R-FRC-5 lower
        timeframe verification uses with the lower candles' scales as ``sub_scales``. Call
        ``prepare((start, end))`` first; the memo then serves every depth and position.
        """
        return self._verify_on_finer(start, end, remaining_depth, position)

    @property
    def verified_substructures(self) -> tuple[WaveNode, ...]:
        """Return validated multi-leg patterns (all labels verified) found inside attempted spans."""
        unique: dict[tuple[object, ...], WaveNode] = {}
        for nodes in self._memo.values():
            for node in nodes:
                if len(node.pivot_indices) < FOUR_PIVOT_COUNT or not labels_verified(node):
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
        result = self._compute_span(
            pivots,
            pivots_by_bar,
            start_pos=start_pos,
            end_pos=end_pos,
            remaining_depth=remaining_depth,
            position=position,
        )
        self._memo[key] = result
        return result

    def _compute_span(
        self,
        pivots: tuple[Pivot, ...],
        pivots_by_bar: dict[int, Pivot],
        *,
        start_pos: int,
        end_pos: int,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        """``_parse_span`` without its memo."""
        span_len = end_pos - start_pos

        # Atomic leg on this scale: only a finer scale can verify it (R-FRC-4). Without one it
        # is base degree, unverified, and can never fill a labeled wave slot (R-FRC-3).
        if span_len == ATOMIC_LEG_COUNT:
            return self._verify_atomic_leg(
                pivots[start_pos], pivots[end_pos], remaining_depth, position
            )

        collected: list[WaveNode] = []
        if span_len in (THREE_LEG_COUNT, FIVE_LEG_COUNT):
            collected.extend(
                self._geometric_nodes(pivots[start_pos : end_pos + 1], position=position)
            )

        if remaining_depth > 0:
            # 5-leg patterns: IMPULSE, DIAGONAL, TRIANGLE, triple zigzag and triple combo.
            # Children get the positions of the parent type (R-TRI-2, R-DIA-5).
            if span_len >= FIVE_LEG_COUNT:
                for family, child_positions in (
                    (MOTIVE_FAMILY, IMPULSE_POSITIONS),
                    (TRIANGLE_FAMILY, TRIANGLE_POSITIONS),
                    (COMPLEX_FAMILY, TRIPLE_POSITIONS),
                ):
                    for boundaries, child_opts in self._viable_groupings(
                        pivots,
                        pivots_by_bar,
                        start_pos=start_pos,
                        end_pos=end_pos,
                        positions=child_positions,
                        remaining_depth=remaining_depth,
                    ):
                        collected.extend(
                            self._evaluate_five_leg(
                                pivots_by_bar,
                                child_opts,
                                tuple(pivots[i] for i in boundaries),
                                position=position,
                                family=family,
                            )
                        )

            # 3-leg patterns: ZIGZAG, FLAT (children A-B-C), double zigzag/combo (W-X-Y)
            if span_len >= THREE_LEG_COUNT:
                for family, child_positions in (
                    (ABC_FAMILY, ABC_POSITIONS),
                    (COMPLEX_FAMILY, DOUBLE_POSITIONS),
                ):
                    for boundaries, child_opts in self._viable_groupings(
                        pivots,
                        pivots_by_bar,
                        start_pos=start_pos,
                        end_pos=end_pos,
                        positions=child_positions,
                        remaining_depth=remaining_depth,
                    ):
                        collected.extend(
                            self._evaluate_three_leg(
                                pivots_by_bar,
                                child_opts,
                                tuple(pivots[i] for i in boundaries),
                                position=position,
                                family=family,
                            )
                        )

        # R-FRC-1..4: every candidate must be fractally consistent, otherwise it is discarded.
        leg = self._is_leg(remaining_depth, position)
        consistent = [
            node
            for node in collected
            if self._holds_wave_ends(node, pivots_by_bar, leg=leg)
            and self._is_valid(check_wave_fractal(wave_node_to_wave(node, pivots_by_bar)))
            and self._holds_own_invalidation(node, pivots_by_bar)
        ]
        return self._bounded((_node_sort_key(node), node) for node in consistent)

    def _bounded(
        self, keyed: Iterable[tuple[tuple[object, ...], WaveNode]]
    ) -> tuple[WaveNode, ...]:
        """The parses a span keeps of its consistent ones (given with their sort keys).

        Deduplicates and sorts deterministically, capping per StructureKind so no pattern
        type (e.g. IMPULSE) is starved by alphabetically earlier types (e.g. DIAGONAL).
        """
        unique_by_key: dict[tuple[object, ...], WaveNode] = {}
        for sort_key, node in keyed:
            unique_by_key.setdefault(sort_key, node)

        per_kind_count: dict[tuple[StructureKind, bool], int] = {}
        bounded: list[WaveNode] = []
        for sort_key in sorted(unique_by_key.keys()):
            node = unique_by_key[sort_key]
            seen = per_kind_count.get(_option_key(node), 0)
            if seen < self.max_counts_per_span:
                bounded.append(node)
                per_kind_count[_option_key(node)] = seen + 1

        return tuple(bounded)

    def _viable_groupings(
        self,
        pivots: tuple[Pivot, ...],
        pivots_by_bar: dict[int, Pivot],
        *,
        start_pos: int,
        end_pos: int,
        positions: tuple[WavePosition, ...],
        remaining_depth: int,
    ) -> list[tuple[tuple[int, ...], list[tuple[WaveNode, ...]]]]:
        """Leg groupings of ``start_pos..end_pos`` whose every leg has a verified parse.

        Same boundaries and order as ``generate_leg_groupings`` (alternating, non-zero legs,
        lexicographic), but a boundary is only extended when the leg it closes parses
        (memoized), so dead groupings are never enumerated. Child options keep one
        representative per structure (a triangle-ended combo counts as its own, R-CMB-4) to
        avoid combinatorial blow-up.
        """
        leg_count = len(positions)
        prices = [p.price for p in pivots]
        kinds = [p.kind for p in pivots]
        prune = KIND_MISMATCH_PRUNING
        # Completions and last-leg attempts per (prev, prev_dir, slot) towards ``end_pos``,
        # memoized on the parser (they do not depend on ``start_pos``). Same groupings in the
        # same lexicographic order as a plain depth-first search, and the same attempted-
        # grouping count, without re-expanding shared suffixes.
        memo = self._suffix_memo
        family_key = (positions, remaining_depth, end_pos)

        def _child(a: int, b: int, slot: int) -> tuple[WaveNode, ...]:
            key = (a, b, remaining_depth - 1, positions[slot])
            cached = self._child_memo.get(key)
            if cached is not None:
                self._cache_hits += 1
                return cached
            # R-FRC-4: a child leg that fails here is tried on the next finer scale.
            opts = self._leg_span(
                pivots,
                start_pos=a,
                end_pos=b,
                remaining_depth=remaining_depth - 1,
                position=positions[slot],
            )
            by_struct: dict[tuple[StructureKind, bool], WaveNode] = {}
            for opt in opts:
                by_struct.setdefault(_option_key(opt), opt)
            reduced = tuple(by_struct.values())
            self._child_memo[key] = reduced
            return reduced

        def _suffixes(prev: int, prev_dir: int, slot: int) -> tuple[list[_Suffix], int]:
            state = (family_key, prev, prev_dir, slot)
            cached = memo.get(state)
            if cached is not None:
                self._cache_hits += 1
                return cached
            memo[state] = _expand(prev, prev_dir, slot)
            return memo[state]

        def _expand(prev: int, prev_dir: int, slot: int) -> tuple[list[_Suffix], int]:
            last = slot == leg_count - 1
            candidates = (end_pos,) if last else range(prev + 1, end_pos - (leg_count - slot) + 2)
            result: list[_Suffix] = []
            attempts = 0
            for nxt in candidates:
                if nxt <= prev:
                    continue
                delta = prices[nxt] - prices[prev]
                direction = 1 if delta > 0 else (-1 if delta < 0 else 0)
                if direction == 0 or (prev_dir != 0 and direction == prev_dir):
                    continue
                # P15.4: legs whose endpoint kinds oppose their move are never generated.
                if prune and (
                    kinds[prev] != _START_KIND[direction] or kinds[nxt] != _END_KIND[direction]
                ):
                    continue
                attempts += int(last)
                child = _child(prev, nxt, slot)
                if not child:
                    continue
                if last:
                    result.append(((nxt,), (child,)))
                    continue
                tails, tail_attempts = _suffixes(nxt, direction, slot + 1)
                attempts += tail_attempts
                result.extend(((nxt, *bounds), (child, *opts)) for bounds, opts in tails)
            return result, attempts

        suffixes, attempted = _suffixes(start_pos, 0, 0)
        self._attempted_groupings += attempted
        return [((start_pos, *bounds), list(opts)) for bounds, opts in suffixes]

    def _verify_atomic_leg(
        self,
        start: Pivot,
        end: Pivot,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        """Verify an atomic leg with the finer scales' interior pivots (R-FRC-4)."""
        return self._verify_on_finer(start, end, remaining_depth, position)

    def _verify_on_finer(
        self,
        start: Pivot,
        end: Pivot,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[WaveNode, ...]:
        """Verify the leg ``start -> end`` on the next finer scale, descending further.

        R-FRC-4: the leg is parsed on the next finer scale; if it is atomic there too, or
        cannot be verified there, or meets an R-PIV-6 block there, the following finer scale
        is tried, down to the lowest scale of the chain ("küme dışına inilmez").

        R-PIV-6: a bar carrying both a high and a low pivot on the verifying scale has an
        unknown intra-bar order. A leg starting, ending at or spanning it is not verified on
        that scale (its sub-leg count through that bar depends on the unknown order, R-FRC-3);
        another scale may verify it. Pivots are never changed.
        """
        finer = self._finer
        if finer is None:
            self._record(RuleId.R_FRC_4, NO_INTERIOR_PIVOT_MESSAGE)
            return ()
        if start.index in self._finer_outside_bars or end.index in self._finer_outside_bars:
            self._record(RuleId.R_PIV_6, OUTSIDE_BAR_END_MESSAGE)
            if not FINER_SCALE_DESCENT:
                return ()
            return finer._verify_on_finer(start, end, remaining_depth, position)
        a = self._finer_pos.get(start.index)
        b = self._finer_pos.get(end.index)
        if a is None or b is None:
            self._record(RuleId.R_FRC_4, NO_INTERIOR_PIVOT_MESSAGE)
            return ()
        if any(p.index in self._finer_outside_bars for p in self._finer_pivots[a : b + 1]):
            self._record(RuleId.R_PIV_6, OUTSIDE_BAR_SPAN_MESSAGE)
            if not FINER_SCALE_DESCENT:
                return ()
            return finer._verify_on_finer(start, end, remaining_depth, position)
        return finer._leg_span(
            self._finer_pivots,
            start_pos=a,
            end_pos=b,
            remaining_depth=remaining_depth,
            position=position,
        )

    def _geometric_nodes(
        self,
        span: tuple[Pivot, ...],
        *,
        position: WavePosition | None,
    ) -> list[WaveNode]:
        """Classify a 3- or 5-leg span of base-degree legs (R-FRC-2, R-FRC-4).

        3 sub-legs -> corrective. 5 sub-legs -> verified 5-wave (impulse or diagonal) only when
        the motive *price* rules hold; internal-structure rules (R-IMP-4, R-DIA-2/3/4) cannot be
        checked on base-degree legs, so they are evaluated against a hypothetical 5-3-5-3-5
        (or 3-3-3-3-3) labeling. Sub-legs stay unverified and unlabeled (R-DEC-7).
        """
        first_up = span[1].price > span[0].price
        net_up = span[-1].price > span[0].price
        if span[-1].price == span[0].price or first_up != net_up:
            self._record(
                RuleId.R_FRC_1,
                "Sub-legs do not form a leg in the direction of their first sub-leg",
            )
            return []
        # A pivot sequence alternates in kind, not always in price (e.g. a high below the
        # previous low). Such sub-legs do not alternate direction, so they form no wave; the
        # span is rejected like ``_viable_groupings`` rejects these legs (pivots unchanged).
        moves = [b.price - a.price for a, b in pairwise(span)]
        if any(m == 0 for m in moves) or any((a > 0) == (b > 0) for a, b in pairwise(moves)):
            self._record(
                RuleId.R_FRC_1,
                "Sub-legs do not alternate direction (a pivot moves against its kind)",
            )
            return []

        leaves = tuple(_base_leaf(a, b) for a, b in pairwise(span))
        scale = span[0].scale
        bars = tuple(p.index for p in span)

        def _node(structure: StructureKind, rules: tuple[RuleId, ...]) -> WaveNode:
            return WaveNode(
                structure=structure,
                degree=0,
                label=structure.value,
                start_pivot_index=bars[0],
                end_pivot_index=bars[-1],
                pivot_indices=bars,
                rules_used=rules,
                children=leaves,
                verified=True,
                verification_scale=scale,
            )

        if len(leaves) == THREE_LEG_COUNT:
            return [_node(StructureKind.CORRECTIVE, GEOMETRIC_THREE_RULES)]

        def _wave(kinds: tuple[StructureKind, ...]) -> Wave:
            legs = tuple(
                Leg(start=a, end=b, structure=kind)
                for (a, b), kind in zip(pairwise(span), kinds, strict=True)
            )
            return Wave(legs=legs, position=position)

        found: list[WaveNode] = []
        if self._is_valid(is_impulse(_wave(_PRICE_ONLY_IMPULSE_LEGS))):
            found.append(_node(StructureKind.IMPULSE, GEOMETRIC_IMPULSE_RULES))
        # R-DIA-2: one diagonal; its base-degree sub-legs leave the R-DIA-3 variant unknown.
        if self._is_valid(is_diagonal(_wave(_PRICE_ONLY_DIAGONAL_LEGS))):
            found.append(_node(StructureKind.DIAGONAL, GEOMETRIC_DIAGONAL_RULES))
        return found

    def _is_leg(self, remaining_depth: int, position: WavePosition | None) -> bool:
        """Is the span a leg of a wider wave? The count itself has the whole depth budget."""
        return position is not None or remaining_depth < self.max_depth

    def _holds_wave_ends(
        self, node: WaveNode, pivots_by_bar: dict[int, Pivot], *, leg: bool
    ) -> bool:
        """R-UC-5 for ``node`` and its unverified five-wave legs (``wave_end_violations``)."""
        if self._wicks is None:
            return True
        found = wave_end_violations(node, pivots_by_bar, self._wicks, leg=leg)
        for violation in found:
            self._record(violation.rule_id, violation.message)
        return not found

    def _holds_own_invalidation(self, node: WaveNode, pivots_by_bar: dict[int, Pivot]) -> bool:
        """Reject a node whose own legs already broke its invalidation level (P11.7).

        Leg END pivots only: an extreme inside a leg is no violation (R-MEAS-2); equality is
        allowed (R-MEAS-1).
        """
        level = invalidation_breached_by_own_legs(node, pivots_by_bar)
        if level is None:
            return True
        self._record(
            level.rule_id,
            f"{node.structure.value} rejected: its own legs already broke the invalidation "
            f"level {level.price}",
        )
        return False

    def _record(self, rule_id: RuleId, message: str) -> None:
        count, first_message = self._rejections_by_rule.get(rule_id, (0, message))
        self._rejections_by_rule[rule_id] = (count + 1, first_message)

    def _is_valid(self, result: Result) -> bool:
        """Record each validation failure while preserving the validator result."""
        if result.valid:
            return True
        for violation in result.violations:
            self._record(violation.rule_id, violation.message)
        return False

    def _evaluate_five_leg(
        self,
        pivots_by_bar: dict[int, Pivot],
        child_options: list[tuple[WaveNode, ...]],
        boundary_pivots: tuple[Pivot, ...],
        *,
        position: WavePosition | None,
        family: str,
    ) -> list[WaveNode]:
        boundary_bars = tuple(p.index for p in boundary_pivots)
        found: list[WaveNode] = []

        for combo in product(*child_options):
            legs = tuple(_node_to_full_leg(combo[i], pivots_by_bar) for i in range(FIVE_LEG_COUNT))
            wave = Wave(legs=legs, position=position)

            if family == MOTIVE_FAMILY and self._is_valid(is_impulse(wave)):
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
                        verification_scale=boundary_pivots[0].scale,
                    )
                )

            # R-DIA-2/3: one diagonal node; its 5-3-5-3-5 / 3-3-3-3-3 form is kept as info.
            if family == MOTIVE_FAMILY and self._is_valid(is_diagonal(wave)):
                children = tuple(
                    _redegree(combo[i], degree=1, label=IMPULSE_LABELS[i])
                    for i in range(FIVE_LEG_COUNT)
                )
                found.append(
                    WaveNode(
                        structure=StructureKind.DIAGONAL,
                        degree=0,
                        label="diagonal",
                        start_pivot_index=boundary_bars[0],
                        end_pivot_index=boundary_bars[-1],
                        pivot_indices=boundary_bars,
                        rules_used=DIAGONAL_RULES,
                        children=children,
                        verification_scale=boundary_pivots[0].scale,
                        diagonal_variant=diagonal_variant(wave),
                    )
                )

            if family == TRIANGLE_FAMILY and self._is_valid(
                is_triangle(wave, position=position, allow_root=self._allow_root_triangle)
            ):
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
                        verification_scale=boundary_pivots[0].scale,
                    )
                )

            if family == COMPLEX_FAMILY and self._is_valid(is_complex(wave)):
                found.append(_complex_node(wave, combo, boundary_pivots, TRIPLE_LABELS))

        return found

    def _evaluate_three_leg(
        self,
        pivots_by_bar: dict[int, Pivot],
        child_options: list[tuple[WaveNode, ...]],
        boundary_pivots: tuple[Pivot, ...],
        *,
        position: WavePosition | None,
        family: str,
    ) -> list[WaveNode]:
        boundary_bars = tuple(p.index for p in boundary_pivots)
        found: list[WaveNode] = []

        for combo in product(*child_options):
            legs = tuple(
                _node_to_full_leg(combo[i], pivots_by_bar) for i in range(THREE_LEG_COUNT)
            )
            wave = Wave(legs=legs, position=position)

            if family == ABC_FAMILY and self._is_valid(is_zigzag(wave)):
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
                        verification_scale=boundary_pivots[0].scale,
                    )
                )

            if family == ABC_FAMILY and self._is_valid(is_flat(wave)):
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
                        verification_scale=boundary_pivots[0].scale,
                    )
                )

            if family == COMPLEX_FAMILY and self._is_valid(is_complex(wave)):
                found.append(_complex_node(wave, combo, boundary_pivots, DOUBLE_LABELS))

        return found


def _complex_node(
    wave: Wave,
    children: tuple[WaveNode, ...],
    boundary_pivots: tuple[Pivot, ...],
    labels: tuple[str, ...],
) -> WaveNode:
    """Node of a validated complex correction, typed by its components (R-WXY-1)."""
    structure = complex_structure(wave)
    assert structure is not None  # validated: 3 or 5 legs
    bars = tuple(p.index for p in boundary_pivots)
    return WaveNode(
        structure=structure,
        degree=0,
        label=structure.value,
        start_pivot_index=bars[0],
        end_pivot_index=bars[-1],
        pivot_indices=bars,
        rules_used=COMPLEX_RULES[structure],
        children=tuple(
            _redegree(child, degree=1, label=label)
            for child, label in zip(children, labels, strict=True)
        ),
        verification_scale=boundary_pivots[0].scale,
    )


def parse_pivots(
    pivots: Sequence[Pivot],
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
    max_counts_per_span: int = DEFAULT_MAX_COUNTS_PER_SPAN,
    position: WavePosition | None = None,
    sub_scales: Sequence[Sequence[Pivot]] = (),
) -> tuple[WaveNode, ...]:
    """Parse a pivot sequence top-down into valid Elliott Wave count trees (deterministic)."""
    parser = RecursiveParser(
        max_depth=max_depth,
        max_counts_per_span=max_counts_per_span,
        sub_scales=sub_scales,
    )
    return parser.parse(pivots, position=position)


__all__ = [
    "BASE_UNVERIFIED_LABEL",
    "DEFAULT_MAX_COUNTS_PER_SPAN",
    "DEFAULT_MAX_DEPTH",
    "FINER_SCALE_DESCENT",
    "FIVE_WAVE_SLOTS",
    "KIND_MISMATCH_PRUNING",
    "RECENT_END_OFFSETS",
    "LegSource",
    "LegVerifier",
    "ParseStats",
    "RecursiveParser",
    "RuleRejectionStat",
    "WaveNode",
    "end_matches_last_move",
    "labels_verified",
    "leg_kinds_match",
    "parse_pivots",
    "wave_end_breaches_of",
    "wave_end_violations",
    "wave_node_to_wave",
    "without_outside_bars",
]
