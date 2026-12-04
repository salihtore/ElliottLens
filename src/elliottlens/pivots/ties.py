"""Equal-wick double top/bottom tie-group marking (R-PIV-2, R-MEAS-1)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_MEAS_1, RuleId.R_PIV_2)
MIN_TIE_GROUP_SIZE: int = 2
FIRST_TIE_GROUP_ID: int = 1


def mark_tie_groups(pivots: Sequence[Pivot]) -> tuple[Pivot, ...]:
    """Assign deterministic ``tie_group`` IDs to exact equal-wick double tops/bottoms.

    Implements:
        - ``R-MEAS-1``: Exact float wick equality with zero tolerance.
        - ``R-PIV-2``: Consecutive same-kind pivots (either immediately adjacent or
          separated only by opposite-kind pivots, i.e., adjacent within the ``"H"``
          or ``"L"`` subsequence) that share the exact same wick price are tagged
          with a common integer ``tie_group`` ID so the counting layer can choose
          between them.

    The function is pure, deterministic, and idempotent: non-tied pivots receive
    ``tie_group=None``, and tie groups are numbered sequentially starting from 1
    in order of each group's first occurrence.

    Args:
        pivots: Ordered sequence of ``Pivot`` objects.

    Returns:
        Tuple of ``Pivot`` objects with ``tie_group`` populated for tied extrema.
    """
    if not pivots:
        return ()

    candidate_groups: list[tuple[int, list[int]]] = []
    for kind in ("H", "L"):
        same_kind: list[tuple[int, Pivot]] = [
            (pos, pivot) for pos, pivot in enumerate(pivots) if pivot.kind == kind
        ]
        run_positions: list[int] = []
        run_price: float | None = None

        for pos, pivot in same_kind:
            if run_price is not None and pivot.price == run_price:
                run_positions.append(pos)
            else:
                if len(run_positions) >= MIN_TIE_GROUP_SIZE:
                    candidate_groups.append((run_positions[0], list(run_positions)))
                run_positions = [pos]
                run_price = pivot.price

        if len(run_positions) >= MIN_TIE_GROUP_SIZE:
            candidate_groups.append((run_positions[0], list(run_positions)))

    candidate_groups.sort(key=lambda item: item[0])

    group_by_pos: dict[int, int] = {}
    for offset, (_, positions) in enumerate(candidate_groups):
        group_id = FIRST_TIE_GROUP_ID + offset
        for pos in positions:
            group_by_pos[pos] = group_id

    return tuple(
        replace(pivot, tie_group=group_by_pos.get(pos)) for pos, pivot in enumerate(pivots)
    )


def tie_groups_map(pivots: Sequence[Pivot]) -> dict[int, tuple[Pivot, ...]]:
    """Group tied pivots by their ``tie_group`` identifier in deterministic order."""
    grouped: dict[int, list[Pivot]] = {}
    for pivot in pivots:
        if pivot.tie_group is not None:
            grouped.setdefault(pivot.tie_group, []).append(pivot)
    return {group_id: tuple(items) for group_id, items in sorted(grouped.items())}


__all__ = ["APPLIED_RULES", "mark_tie_groups", "tie_groups_map"]
