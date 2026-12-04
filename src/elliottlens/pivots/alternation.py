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


def enforce_alternation(
    pivots: Sequence[Pivot],
    *,
    preserve_ties: bool = False,
) -> tuple[Pivot, ...]:
    """Enforce High/Low alternation by keeping the extreme pivot in same-kind runs.

    Implements:
        - ``R-PIV-3``: Pivots alternate High/Low; among consecutive same-kind pivots,
          only the most extreme one (highest ``high`` for ``"H"``, lowest ``low`` for
          ``"L"``) is retained.
        - ``R-MEAS-1``: Exact wick price comparison with zero tolerance.
        - ``R-PIV-2`` (when ``preserve_ties=True``): Consecutive same-kind pivots
          tied at the exact run extremum are all kept as candidates.

    Args:
        pivots: Ordered sequence of candidate ``Pivot`` objects (non-decreasing indices).
        preserve_ties: If ``False`` (default), keeps only the first extreme pivot in
            each same-kind run so strictly no adjacent same-kind pivots remain. If
            ``True``, keeps all pivots tied at the exact extreme wick price in a run.

    Returns:
        Tuple of alternating ``Pivot`` objects (plus exact-wick tied extrema when
        ``preserve_ties=True``).

    Raises:
        ValueError: If input pivot indices decrease.
    """
    if not pivots:
        return ()

    result: list[Pivot] = []
    run_extremes: list[Pivot] = [pivots[0]]
    prev_index = pivots[0].index

    for pivot in pivots[1:]:
        if pivot.index < prev_index:
            raise ValueError(
                f"Pivots must be ordered by non-decreasing index "
                f"(got {prev_index} followed by {pivot.index})"
            )
        prev_index = pivot.index

        incumbent = run_extremes[0]
        if pivot.kind != incumbent.kind:
            result.extend(run_extremes)
            run_extremes = [pivot]
        elif _is_more_extreme(pivot, incumbent):
            run_extremes = [pivot]
        elif preserve_ties and pivot.price == incumbent.price:
            run_extremes.append(pivot)

    result.extend(run_extremes)
    return tuple(result)


__all__ = ["APPLIED_RULES", "enforce_alternation"]
