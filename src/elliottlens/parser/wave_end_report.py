"""R-UC-5 breaches of a whole count tree, for the fallback count (R-DEC-8).

The parser judges R-UC-5 node by node and drops a count at the first breach. The fallback count
is one that was dropped only for that, so every breach of its tree is listed here with the leg,
the point and the real extreme. Pure and deterministic.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace

from elliottlens.data.schema import Candle
from elliottlens.parser.recursive import (
    ABC_LABELS,
    FIVE_LEG_COUNT,
    IMPULSE_LABELS,
    TRIANGLE_LABELS,
    WaveNode,
    wave_end_breaches_of,
)
from elliottlens.pivots.types import Pivot, PivotKind
from elliottlens.validators.complex import DOUBLE_LABELS, TRIPLE_LABELS
from elliottlens.validators.types import DOUBLE_STRUCTURES, TRIPLE_STRUCTURES, StructureKind
from elliottlens.validators.wave_ends import WaveEndWarning, Wicks

ORIGIN_LABEL: str = "0"


def leg_labels(node: WaveNode) -> tuple[str, ...]:
    """The wave labels of ``node``'s legs by its structure (unverified legs carry none)."""
    if node.structure in TRIPLE_STRUCTURES:
        return TRIPLE_LABELS
    if node.structure in DOUBLE_STRUCTURES:
        return DOUBLE_LABELS
    if node.structure is StructureKind.TRIANGLE:
        return TRIANGLE_LABELS
    return IMPULSE_LABELS if len(node.children) == FIVE_LEG_COUNT else ABC_LABELS


def tree_pivots(
    node: WaveNode, candles: Sequence[Candle], start_kind: PivotKind
) -> dict[int, Pivot]:
    """Every boundary of ``node``'s tree as a pivot on the wick of its candle (R-MEAS-1).

    Highs and lows alternate from ``start_kind`` on, so a tree needs no pivot list. ``scale`` is
    that of the node the boundary belongs to (0 when unknown).
    """
    other: PivotKind = "L" if start_kind == "H" else "H"
    kinds = (start_kind, other)
    found: dict[int, Pivot] = {}
    for i, child in enumerate(node.children):
        found.update(tree_pivots(child, candles, kinds[i % 2]))
    for i, bar in enumerate(node.pivot_indices):
        candle, kind = candles[bar], kinds[i % 2]
        price = candle.high if kind == "H" else candle.low
        found[bar] = Pivot(bar, candle.timestamp, price, kind, node.verification_scale or 0)
    return found


def wave_end_warnings(
    node: WaveNode, pivots: Mapping[int, Pivot], candles: Sequence[Candle], wicks: Wicks
) -> tuple[WaveEndWarning, ...]:
    """Every R-UC-5 breach of ``node``'s tree, the wider legs first.

    ``pivots``: ``tree_pivots`` of the tree on ``candles``, whose wicks are ``wicks``. A leg
    verified on the lower timeframe brings its own (``WaveNode.lower_wave_ends``).
    """

    def walk(
        current: WaveNode, path: tuple[str, ...], points: tuple[str, str]
    ) -> list[WaveEndWarning]:
        labels = leg_labels(current)
        found = []
        # A leg verified on the lower candles was judged there, not on these.
        lower = current.verified_timeframe is not None
        for index, breach in () if lower else wave_end_breaches_of(current, pivots, wicks):
            leg = current if index is None else current.children[index]
            names = points if index is None else _points(labels, index)
            pivot = pivots[leg.end_pivot_index if breach.end else leg.start_pivot_index]
            found.append(
                WaveEndWarning(
                    path=path if index is None else (*path, labels[index]),
                    end=breach.end,
                    point=names[breach.end],
                    bar=pivot.index,
                    time=pivot.timestamp,
                    price=pivot.price,
                    extreme_bar=breach.bar,
                    extreme_time=candles[breach.bar].timestamp,
                    extreme_price=breach.price,
                )
            )
        for item in current.lower_wave_ends:
            found.append(
                replace(
                    item,
                    path=(*path, *item.path),
                    # The leg itself is named by its parent's points, as on the analyzed candles.
                    point=item.point if item.path else points[item.end],
                )
            )
        for index, child in enumerate(current.children):
            found += walk(child, (*path, labels[index]), _points(labels, index))
        return found

    return tuple(walk(node, (), (ORIGIN_LABEL, leg_labels(node)[-1])))


def _points(labels: Sequence[str], index: int) -> tuple[str, str]:
    """Labels of the start and the end point of leg ``index``."""
    return (labels[index - 1] if index else ORIGIN_LABEL, labels[index])


__all__ = ["ORIGIN_LABEL", "leg_labels", "tree_pivots", "wave_end_warnings"]
