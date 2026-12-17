"""Structural invalidation levels of parsed counts (R-IMP-1, R-DIA-6, R-ZZ-2, R-FLT-3,
R-TRI-1, R-WXY-4) and the own-leg breach check used by the parser (P11.7)."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from elliottlens.data.schema import Candle
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.flat import FLAT_MAX_B_RETRACEMENT
from elliottlens.validators.types import TRIPLE_STRUCTURES, StructureKind

if TYPE_CHECKING:
    from elliottlens.parser.recursive import WaveNode

# Base-degree geometry has no rule-defined invalidation level of its own.
NO_INVALIDATION_STRUCTURES: frozenset[StructureKind] = frozenset(
    {StructureKind.CORRECTIVE, StructureKind.UNKNOWN}
)


@dataclass(frozen=True, slots=True)
class InvalidationLevel:
    """Exact price level whose breach invalidates a wave count per Elliott rules."""

    price: float
    rule_id: RuleId
    reason: str


def compute_invalidation_level(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
) -> InvalidationLevel:
    """Compute the canonical structural invalidation price for a parsed ``WaveNode``.

    Uses exact wick prices (``R-MEAS-1``) and cites the governing ``RuleId``.
    """
    origin = pivots_by_bar[node.start_pivot_index].price

    if node.structure is StructureKind.IMPULSE:
        return InvalidationLevel(
            price=origin,
            rule_id=RuleId.R_IMP_1,
            reason=f"Break beyond Wave 1 origin ({origin}) invalidates impulse count",
        )

    if node.structure is StructureKind.DIAGONAL:
        return InvalidationLevel(
            price=origin,
            rule_id=RuleId.R_DIA_6,
            reason=f"Break beyond Wave 1 origin ({origin}) invalidates diagonal count",
        )

    if node.structure is StructureKind.ZIGZAG:
        return InvalidationLevel(
            price=origin,
            rule_id=RuleId.R_ZZ_2,
            reason=f"Wave B breaking beyond Wave A origin ({origin}) invalidates zigzag",
        )

    if node.structure is StructureKind.FLAT and node.children:
        wa_end = pivots_by_bar[node.children[0].end_pivot_index].price
        limit = origin + (FLAT_MAX_B_RETRACEMENT - 1.0) * (origin - wa_end)
        return InvalidationLevel(
            price=limit,
            rule_id=RuleId.R_FLT_3,
            reason=(
                f"Break beyond {FLAT_MAX_B_RETRACEMENT * 100:.0f}% Wave A retracement "
                f"({limit}) invalidates flat"
            ),
        )

    if node.structure is StructureKind.TRIANGLE:
        return InvalidationLevel(
            price=origin,
            rule_id=RuleId.R_TRI_1,
            reason=f"Break beyond Wave A origin ({origin}) invalidates contracting triangle",
        )

    # R-WXY-4: W's start for all four complex types.
    return InvalidationLevel(
        price=origin,
        rule_id=RuleId.R_WXY_4,
        reason=f"Break beyond Wave W start ({origin}) invalidates {node.structure.value}",
    )


def _subtree_bars(node: WaveNode) -> Iterator[int]:
    yield from node.pivot_indices
    for child in node.children:
        yield from _subtree_bars(child)


def invalidation_breached_by_own_legs(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
) -> InvalidationLevel | None:
    """Return the invalidation level when a pivot of ``node``'s own subtree already broke it.

    A count may not be born invalid: for an up-starting pattern no own pivot may lie below the
    level, for a down-starting one none above it (wicks; equality is not a breach, R-MEAS-1).
    Returns ``None`` when the level holds or ``node`` has no rule-defined level.
    """
    if not node.children or node.structure in NO_INVALIDATION_STRUCTURES:
        return None
    level = compute_invalidation_level(node, pivots_by_bar)
    first_up = (
        pivots_by_bar[node.children[0].end_pivot_index].price
        > pivots_by_bar[node.start_pivot_index].price
    )
    for bar in _subtree_bars(node):
        price = pivots_by_bar[bar].price
        if (first_up and price < level.price) or (not first_up and price > level.price):
            return level
    return None


def invalidated_by_price(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
    candles: Sequence[Candle],
) -> bool:
    """True when price after the count's end has exceeded its invalidation level (R-DEC-5).

    ``candles[i]`` is bar ``i``. Only bars after ``node.end_pivot_index`` are compared, using
    wicks (low for an up-starting count, high for a down-starting one); touching the level is
    not a breach (R-MEAS-1). Counts without a rule-defined level are never flagged.
    """
    if not node.children or node.structure in NO_INVALIDATION_STRUCTURES:
        return False
    level = compute_invalidation_level(node, pivots_by_bar).price
    first_up = (
        pivots_by_bar[node.children[0].end_pivot_index].price
        > pivots_by_bar[node.start_pivot_index].price
    )
    for candle in candles[node.end_pivot_index + 1 :]:
        if (first_up and candle.low < level) or (not first_up and candle.high > level):
            return True
    return False


def end_exceeded_after(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
    candles: Sequence[Candle],
) -> bool:
    """R-DEC-5 geçici bitiş: price after the count's end passed its end pivot in its direction.

    ``candles[i]`` is bar ``i``. Down count (end below start): a later low below the end
    pivot; up count: a later high above it. Wicks, no tolerance; equality does not exceed
    (R-MEAS-1). The count stays valid: this is not an invalidation (``end_provisional``).
    """
    return _end_passed_bar(node, pivots_by_bar, candles) is not None


def _end_passed_bar(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
    candles: Sequence[Candle],
) -> int | None:
    """First bar after the count's end whose wick passes the end in the count's direction."""
    end = pivots_by_bar[node.end_pivot_index].price
    up = end > pivots_by_bar[node.start_pivot_index].price
    for bar in range(node.end_pivot_index + 1, len(candles)):
        candle = candles[bar]
        if (up and candle.high > end) or (not up and candle.low < end):
            return bar
    return None


def is_possible_diagonal_wave_1(
    node: WaveNode,
    pivots_by_bar: Mapping[int, Pivot],
    candles: Sequence[Candle],
    scale_pivots: Sequence[Pivot],
) -> bool:
    """R-DIA-8: a finished triple structure whose end price passed later is no correction.

    True when ``node`` is a triple zigzag or triple combo, a later wick passes its end in its
    own direction and, strictly between the end and that first passing bar, at least one pivot
    of the opposite kind formed on the count's scale. Without such a pivot wave Z is still
    extending and R-DEC-5's provisional end applies. The caller applies it only to the root of
    a recent count.

    Args:
        node: Root of the count.
        pivots_by_bar: Prices of the count's own pivots.
        candles: ``candles[i]`` is bar ``i``.
        scale_pivots: All pivots of the scale the count was found on.
    """
    if node.structure not in TRIPLE_STRUCTURES:
        return False
    passed = _end_passed_bar(node, pivots_by_bar, candles)
    if passed is None:
        return False
    end_bar = node.end_pivot_index
    up = pivots_by_bar[end_bar].price > pivots_by_bar[node.start_pivot_index].price
    opposite = "L" if up else "H"
    return any(p.kind == opposite and end_bar < p.index < passed for p in scale_pivots)


__all__ = [
    "InvalidationLevel",
    "compute_invalidation_level",
    "end_exceeded_after",
    "invalidated_by_price",
    "invalidation_breached_by_own_legs",
    "is_possible_diagonal_wave_1",
]
