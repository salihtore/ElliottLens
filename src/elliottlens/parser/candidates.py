"""Candidate leg grouping generator over immutable pivot sequences (R-DEC-3, R-PIV-2)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from itertools import pairwise, product

from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_DEC_3, RuleId.R_PIV_2)
MIN_LEG_COUNT: int = 1
DEFAULT_LEG_COUNTS: tuple[int, ...] = (3, 5)


@dataclass(frozen=True, slots=True)
class LegGrouping:
    """A partition of a pivot sequence into ``k`` contiguous alternating legs.

    Attributes:
        boundary_indices: Strictly increasing indices into the source pivot sequence,
            starting at ``0`` and ending at ``len(pivots) - 1`` (length ``k + 1``).
        pivots: The ``k + 1`` boundary ``Pivot`` objects at ``boundary_indices``.
        spans: For each leg, its inclusive ``(start_pos, end_pos)`` slice into the
            source pivot sequence (used for recursive sub-wave parsing).
    """

    boundary_indices: tuple[int, ...]
    pivots: tuple[Pivot, ...]
    spans: tuple[tuple[int, int], ...]

    @property
    def leg_count(self) -> int:
        """Number of legs in this grouping."""
        return len(self.spans)


def resolve_tie_variants(pivots: Sequence[Pivot]) -> tuple[tuple[Pivot, ...], ...]:
    """Expand consecutive same-kind tied pivots (R-PIV-2) into alternating candidate sequences.

    Each contiguous run of consecutive same-kind pivots (sharing equal extreme wicks)
    contributes one candidate choice per branch via deterministic Cartesian product.
    Pivots are never modified or synthesized (R-DEC-3).
    """
    if not pivots:
        return ()
    return tuple(tuple(choice) for choice in product(*_tie_runs(pivots)))


def _tie_runs(pivots: Sequence[Pivot]) -> list[list[Pivot]]:
    """Contiguous runs of consecutive same-kind pivots (R-PIV-2 equal-wick groups), in bar order."""
    runs: list[list[Pivot]] = []
    for pivot in pivots:
        if runs and pivot.kind == runs[-1][0].kind:
            runs[-1].append(pivot)
        else:
            runs.append([pivot])
    return runs


def variant_count_exceeds(run_lengths: Iterable[int], limit: int) -> bool:
    """True when the product of ``run_lengths`` exceeds ``limit`` (R-PIV-2 variant limit).

    Reads the lengths only until the running product passes ``limit``: the full product of a
    long equal-wick sequence is never formed.
    """
    total = 1
    for length in run_lengths:
        total *= length
        if total > limit:
            return True
    return False


def limit_tie_variants(
    pivots: Sequence[Pivot], limit: int
) -> tuple[tuple[tuple[Pivot, ...], ...], bool]:
    """The equal-wick variants of ``pivots`` under the R-PIV-2 limit, and whether it cut them.

    At most ``limit`` choices: every choice, exactly ``resolve_tie_variants``. More: one variant
    made of the first (earliest) pivot of every tie run, and ``True``; ``analyze_pivots`` then
    replaces it with ``select_tied_pivots``. Pivots are never modified (R-DEC-3).
    """
    runs = _tie_runs(pivots)
    if not variant_count_exceeds((len(run) for run in runs), limit):
        return resolve_tie_variants(pivots), False
    return (tuple(run[0] for run in runs),), True


def _leg_direction(start: Pivot, end: Pivot) -> int:
    if end.price > start.price:
        return 1
    if end.price < start.price:
        return -1
    return 0


def generate_leg_groupings(
    pivots: Sequence[Pivot],
    leg_count: int,
) -> tuple[LegGrouping, ...]:
    """Generate all valid ``leg_count``-leg groupings spanning ``pivots[0]`` to ``pivots[-1]``.

    A grouping is valid iff:
        - Boundaries start at index ``0`` and end at ``len(pivots) - 1``.
        - Every leg has strictly positive bar span and non-zero price movement.
        - Consecutive legs strictly alternate price direction (up/down/up/...).
        - Boundary pivots are drawn unchanged from ``pivots`` (``R-DEC-3``).

    Args:
        pivots: Ordered sequence of ``Pivot`` objects.
        leg_count: Desired number of legs (must be >= 1).

    Returns:
        Deterministic tuple of ``LegGrouping`` objects in lexicographic boundary order.

    Raises:
        ValueError: If ``leg_count < 1``.
    """
    if isinstance(leg_count, bool) or not isinstance(leg_count, int) or leg_count < MIN_LEG_COUNT:
        raise ValueError(f"leg_count must be an integer >= {MIN_LEG_COUNT}, got {leg_count!r}")

    total = len(pivots)
    if total < leg_count + 1:
        return ()

    results: list[LegGrouping] = []
    chosen: list[int] = [0]

    def _backtrack(prev_idx: int, prev_dir: int, remaining_legs: int) -> None:
        if remaining_legs == 1:
            end_idx = total - 1
            if end_idx <= prev_idx:
                return
            direction = _leg_direction(pivots[prev_idx], pivots[end_idx])
            if direction == 0:
                return
            if prev_dir != 0 and direction == prev_dir:
                return
            boundaries = (*chosen, end_idx)
            boundary_pivots = tuple(pivots[i] for i in boundaries)
            spans = tuple(pairwise(boundaries))
            results.append(
                LegGrouping(
                    boundary_indices=boundaries,
                    pivots=boundary_pivots,
                    spans=spans,
                )
            )
            return

        max_next = total - remaining_legs
        for next_idx in range(prev_idx + 1, max_next + 1):
            direction = _leg_direction(pivots[prev_idx], pivots[next_idx])
            if direction == 0:
                continue
            if prev_dir != 0 and direction == prev_dir:
                continue
            chosen.append(next_idx)
            _backtrack(next_idx, direction, remaining_legs - 1)
            chosen.pop()

    _backtrack(prev_idx=0, prev_dir=0, remaining_legs=leg_count)
    return tuple(results)


def generate_candidate_groupings(
    pivots: Sequence[Pivot],
    leg_counts: Sequence[int] = DEFAULT_LEG_COUNTS,
) -> tuple[LegGrouping, ...]:
    """Generate all valid candidate groupings across multiple target leg counts."""
    collected: list[LegGrouping] = []
    for count in leg_counts:
        collected.extend(generate_leg_groupings(pivots, leg_count=count))
    return tuple(collected)


__all__ = [
    "APPLIED_RULES",
    "DEFAULT_LEG_COUNTS",
    "LegGrouping",
    "generate_candidate_groupings",
    "generate_leg_groupings",
    "limit_tie_variants",
    "resolve_tie_variants",
    "variant_count_exceeds",
]
