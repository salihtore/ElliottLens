"""Hierarchical deepening of a selected count (P11.2; R-DEC-7, R-FRC-3, R-FRC-4).

A count found within the parser's depth budget may contain *geometric* legs: legs recognized
only as "3 sub-legs" (corrective) or "5 sub-legs meeting the motive price rules" whose own
sub-legs are base degree and unlabeled. ``deepen_count`` re-parses each such leg on its own
pivot scale (with every finer scale for R-FRC-4 verification). A deeper verified count replaces
the leg only when the parent still satisfies its own validator, ``check_wave_fractal`` and the
own-leg invalidation check; otherwise the leg stays as it was (unlabeled below, R-DEC-7).
Pivots are never changed (R-DEC-3); the result is deterministic.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import replace
from functools import partial

from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.parser.recursive import (
    ABC_POSITIONS,
    DOUBLE_POSITIONS,
    IMPULSE_POSITIONS,
    TRIANGLE_POSITIONS,
    TRIPLE_POSITIONS,
    RecursiveParser,
    WaveNode,
    _redegree,
    _sanitize_ties,
    same_bar_high_low_bars,
    wave_node_to_wave,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.complex import (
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
    CORRECTIVE_STRUCTURES,
    DOUBLE_STRUCTURES,
    TRIPLE_STRUCTURES,
    Result,
    StructureKind,
    Wave,
    WavePosition,
)
from elliottlens.validators.wave_ends import Wicks
from elliottlens.validators.zigzag import is_zigzag

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_DEC_7, RuleId.R_FRC_3, RuleId.R_FRC_4)

# A generic geometric three may become any named correction, provided the parent still holds.
CORRECTIVE_KINDS: frozenset[StructureKind] = CORRECTIVE_STRUCTURES - {StructureKind.CORRECTIVE}
FIVE_LEG_COUNT: int = 5

_VALIDATORS: dict[StructureKind, Callable[[Wave], Result]] = {
    StructureKind.IMPULSE: is_impulse,
    StructureKind.DIAGONAL: is_diagonal,
    StructureKind.ZIGZAG: is_zigzag,
    StructureKind.FLAT: is_flat,
    # R-TRI-2 (P36): a triangle of unknown position reaches this module only when the parser
    # allowed it (range analysis); every other position is judged as usual.
    StructureKind.TRIANGLE: partial(is_triangle, allow_root=True),
    StructureKind.DOUBLE_ZIGZAG: is_double_zigzag,
    StructureKind.TRIPLE_ZIGZAG: is_triple_zigzag,
    StructureKind.DOUBLE_COMBO: is_double_combo,
    StructureKind.TRIPLE_COMBO: is_triple_combo,
}


def _child_positions(node: WaveNode) -> tuple[WavePosition | None, ...]:
    """Positions the parser assigns to children of ``node`` (R-TRI-2, R-DIA-5)."""
    count = len(node.children)
    if node.structure in (StructureKind.IMPULSE, StructureKind.DIAGONAL):
        return IMPULSE_POSITIONS
    if node.structure in (StructureKind.ZIGZAG, StructureKind.FLAT):
        return ABC_POSITIONS
    if node.structure is StructureKind.TRIANGLE:
        return TRIANGLE_POSITIONS
    if node.structure in TRIPLE_STRUCTURES:
        return TRIPLE_POSITIONS
    if node.structure in DOUBLE_STRUCTURES:
        return DOUBLE_POSITIONS
    return (None,) * count


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _is_geometric(node: WaveNode) -> bool:
    """A verified leg whose sub-legs are all base degree and unlabeled (R-FRC-4)."""
    return node.verified and bool(node.children) and not any(c.verified for c in node.children)


def _parent_holds(
    parent: WaveNode,
    position: WavePosition | None,
    by_bar: Mapping[int, Pivot],
) -> bool:
    validator = _VALIDATORS.get(parent.structure)
    if validator is None:
        return False
    wave = wave_node_to_wave(parent, dict(by_bar), position=position)
    return (
        validator(wave).valid
        and check_wave_fractal(wave).valid
        and invalidation_breached_by_own_legs(parent, by_bar) is None
    )


class _Deepener:
    def __init__(
        self,
        pivots_by_scale: Mapping[int, Sequence[Pivot]],
        max_depth: int,
        wicks: Wicks | None = None,
    ) -> None:
        self._scales = {scale: tuple(p) for scale, p in pivots_by_scale.items()}
        self._max_depth = max_depth
        self._wicks = wicks
        self._outside_bars = {
            scale: same_bar_high_low_bars(pivots) for scale, pivots in self._scales.items()
        }
        # Finest first so a coarser scale's pivot wins on a shared bar.
        self._by_bar: dict[int, Pivot] = {}
        for scale in sorted(self._scales):
            self._by_bar.update(
                {p.index: p for p in self._scales[scale] if p.index not in self._outside_bars[scale]}
            )

    @property
    def by_bar(self) -> dict[int, Pivot]:
        return self._by_bar

    def _candidates(self, leg: WaveNode, position: WavePosition | None) -> tuple[WaveNode, ...]:
        scale = leg.verification_scale
        if scale is None or scale not in self._scales:
            return ()
        pivots = self._scales[scale]
        bars = [p.index for p in pivots]
        if leg.start_pivot_index not in bars or leg.end_pivot_index not in bars:
            return ()
        raw_span = pivots[bars.index(leg.start_pivot_index) : bars.index(leg.end_pivot_index) + 1]
        # A bar that is both a high and a low pivot has no known intra-bar order (R-PIV-6).
        if any(p.index in self._outside_bars[scale] for p in raw_span):
            return ()
        # R-PIV-2: collapse equal-wick tie runs deterministically, keeping the leg's boundaries.
        span = _sanitize_ties(raw_span, frozenset({leg.start_pivot_index, leg.end_pivot_index}))
        if (span[0].index, span[-1].index) != (leg.start_pivot_index, leg.end_pivot_index):
            return ()
        finer = tuple(self._scales[s] for s in sorted(self._scales, reverse=True) if s < scale)
        parser = RecursiveParser(
            max_depth=self._max_depth, sub_scales=finer, wicks=self._wicks
        )
        allowed = (
            CORRECTIVE_KINDS
            if leg.structure is StructureKind.CORRECTIVE
            else frozenset({leg.structure})
        )
        return tuple(
            node
            for node in parser.parse(span, position=position)
            if node.structure in allowed
            and (node.start_pivot_index, node.end_pivot_index)
            == (leg.start_pivot_index, leg.end_pivot_index)
        )

    def deepen(self, node: WaveNode, position: WavePosition | None) -> WaveNode:
        if not node.children or _is_geometric(node):
            return node
        children = list(node.children)
        for i, (child, child_pos) in enumerate(
            zip(node.children, _child_positions(node), strict=True)
        ):
            if not child.verified:
                continue
            if not _is_geometric(child):
                children[i] = self.deepen(child, child_pos)
                continue
            for cand in self._candidates(child, child_pos):
                labeled = replace(
                    _redegree(cand, child.degree, child.label), tentative=child.tentative
                )
                deeper = self.deepen(labeled, child_pos)
                trial = replace(node, children=(*children[:i], deeper, *children[i + 1 :]))
                if _parent_holds(trial, position, self._by_bar):
                    children[i] = deeper
                    break
        return replace(node, children=tuple(children))


def deepen_count(
    node: WaveNode,
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    max_depth: int,
    position: WavePosition | None = None,
    wicks: Wicks | None = None,
) -> WaveNode:
    """Return ``node`` with each geometric leg replaced by its verified lower-degree count.

    Args:
        node: A validated count (root) from the parser.
        pivots_by_scale: Pivot sequences keyed by scale ``N``; coarser pivots are a subset of
            finer ones (multi-scale hierarchy).
        max_depth: Depth budget for re-parsing each leg.
        position: Position of ``node`` itself (``None`` for an unanchored root).
        wicks: R-UC-5 for the re-parsed legs (``RecursiveParser``); a leg keeps its ends and
            structure class, so the count itself needs no second check.

    Returns:
        The deepened count, or ``node`` unchanged when nothing deeper can be verified.
    """
    deepener = _Deepener(pivots_by_scale, max_depth, wicks)
    deep = deepener.deepen(node, position)
    if deep == node:
        return node
    # Final guard: the whole deepened tree must stay fractally consistent (R-FRC-1..4) and no
    # node's invalidation level may be broken by its (now deeper) own legs.
    if node.structure in _VALIDATORS and not _parent_holds(deep, position, deepener.by_bar):
        return node
    if any(
        invalidation_breached_by_own_legs(sub, deepener.by_bar) is not None
        for sub in _walk(deep)
        if sub.structure in _VALIDATORS
    ):
        return node
    return deep


__all__ = ["APPLIED_RULES", "deepen_count"]
