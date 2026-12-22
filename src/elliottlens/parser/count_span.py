"""The fixed ends of the counts of a range analysis (P53; R-PIV-5)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from elliottlens.parser.candidates import _tie_runs
from elliottlens.pivots.types import Pivot, PivotKind


@dataclass(frozen=True, slots=True)
class CountSpan:
    """Every count starts at ``start_bar``; those of the range's lists end at ``end_bar``.

    Attributes:
        start_bar: Bar of the start pivot.
        end_bar: Bar of the end pivot.
        start_kind: ``"L"`` when the range rises, ``"H"`` when it falls.
        to_end_only: Only counts that reach the end are searched (the R-DEC-8 fallback); else
            those ending at an earlier pivot too.
    """

    start_bar: int
    end_bar: int
    start_kind: PivotKind
    to_end_only: bool = False

    @classmethod
    def nowhere(cls) -> CountSpan:
        """The span of a selection without real ends: no pivot is its start, nothing is counted."""
        return cls(-1, -1, "L")

    def _is_start(self, pivot: Pivot) -> bool:
        return pivot.index == self.start_bar and pivot.kind == self.start_kind

    def is_end(self, pivot: Pivot) -> bool:
        """True for the pivot the range ends at."""
        return pivot.index == self.end_bar and pivot.kind != self.start_kind

    def pin(self, pivots: Sequence[Pivot]) -> tuple[Pivot, ...]:
        """``pivots`` with the equal-wick partners of the two ends dropped (R-PIV-2).

        Empty when the start is no pivot there: that scale has no count. Pivots are never
        modified (R-DEC-3).
        """
        runs = _tie_runs(pivots)
        if not runs or not any(map(self._is_start, runs[0])):
            return ()
        out: list[Pivot] = []
        for run in runs:
            ends = [p for p in run if self._is_start(p) or self.is_end(p)]
            out += ends or run
        return tuple(out)


__all__ = ["CountSpan"]
