"""Strict High/Low pivot alternation enforcement (R-PIV-3, R-MEAS-1)."""

from __future__ import annotations

from collections.abc import Sequence

from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_MEAS_1, RuleId.R_PIV_3)


def _is_more_extreme(candidate: Pivot, incumbent: Pivot) -> bool:
    if candidate.kind == "H":
        return candidate.price > incumbent.price
    return candidate.price < incumbent.price


def enforce_alternation(pivots: Sequence[Pivot]) -> tuple[Pivot, ...]:
    """Enforce strict H/L alternation by keeping the extreme pivot in same-kind runs.

    Implements:
        - ``R-PIV-3``: Pivots alternate High/Low; among consecutive same-kind pivots,
          only the most extreme one (highest ``high`` for ``"H"``, lowest ``low`` for
          ``"L"``) is retained.
        - ``R-MEAS-1``: Exact wick price comparison with zero tolerance.

    When consecutive same-kind pivots share the exact same extreme price, the
    first occurrence is retained deterministically so no adjacent duplicates remain.

    Args:
        pivots: Ordered sequence of candidate ``Pivot`` objects (non-decreasing indices).

    Returns:
        Tuple of strictly alternating ``Pivot`` objects.

    Raises:
        ValueError: If input pivot indices decrease.
    """
    if not pivots:
        return ()

    alternating: list[Pivot] = [pivots[0]]
    prev_index = pivots[0].index

    for pivot in pivots[1:]:
        if pivot.index < prev_index:
            raise ValueError(
                f"Pivots must be ordered by non-decreasing index "
                f"(got {prev_index} followed by {pivot.index})"
            )
        prev_index = pivot.index

        last = alternating[-1]
        if pivot.kind != last.kind:
            alternating.append(pivot)
        elif _is_more_extreme(pivot, last):
            alternating[-1] = pivot

    return tuple(alternating)


__all__ = ["APPLIED_RULES", "enforce_alternation"]
