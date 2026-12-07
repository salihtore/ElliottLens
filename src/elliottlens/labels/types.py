"""Types for imported hand-made label files (docs/contracts/label_format.md, schema_version 2)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from elliottlens.data.schema import OHLCVSeries

PivotKind = Literal["H", "L"]

# Contract "Etiket sırası": labels per root_structure, always starting at "0".
STRUCTURE_LABELS: dict[str, tuple[str, ...]] = {
    "impulse": ("0", "1", "2", "3", "4", "5"),
    "leading_diagonal": ("0", "1", "2", "3", "4", "5"),
    "ending_diagonal": ("0", "1", "2", "3", "4", "5"),
    "diagonal": ("0", "1", "2", "3", "4", "5"),  # R-DIA-2 (old names above are aliases)
    "zigzag": ("0", "A", "B", "C"),
    "flat": ("0", "A", "B", "C"),
    "triangle": ("0", "A", "B", "C", "D", "E"),
    "wxy": ("0", "W", "X", "Y"),
    "wxyxz": ("0", "W", "X", "Y", "XX", "Z"),  # R-WXY-5
}


@dataclass(frozen=True, slots=True)
class LabelIssue:
    """One import error, located by file, count and pivot.

    ``code`` is a contract check id (``LBL-*``), not an Elliott rule id: these checks only
    enforce the label file contract, never ``docs/elliott_rules.md``.
    """

    file: str
    code: str
    message: str
    count_id: str | None = None
    pivot_index: int | None = None
    label: str | None = None

    def __str__(self) -> str:
        where = [self.file]
        if self.count_id is not None:
            where.append(f"count {self.count_id}")
        if self.pivot_index is not None:
            pivot = f"pivot #{self.pivot_index}"
            if self.label is not None:
                pivot += f" (label {self.label})"
            where.append(pivot)
        return f"{', '.join(where)}: {self.code}: {self.message}"


@dataclass(frozen=True, slots=True)
class LabelPivot:
    """A labelled pivot bound to its candle by open time; ``bar`` is the CSV row index."""

    time: datetime
    price: float
    kind: PivotKind
    label: str
    bar: int


@dataclass(frozen=True, slots=True)
class LabelCount:
    """One hand-made count (``counts[]`` entry), always in v2 form.

    ``degree`` is a v2 degree name (``grand_supercycle`` … ``submicro``) or ``None`` when unknown.
    """

    id: str
    root_structure: str
    degree: str | None
    confidence: str
    is_primary: bool
    parent_id: str | None
    parent_label: str | None
    pivots: tuple[LabelPivot, ...]
    note: str

    @property
    def is_complete(self) -> bool:
        """Whether every label of the structure sequence is present."""
        return len(self.pivots) == len(STRUCTURE_LABELS[self.root_structure])


@dataclass(frozen=True, slots=True)
class LabelFile:
    """A validated label file together with its candle series.

    ``schema_version`` is the version read from disk; the counts are always v2. ``warnings``
    lists non-blocking v1 → v2 conversion notes (``LBL-V1-*``).
    """

    path: Path
    symbol: str
    interval: str
    candles_file: str
    labeler: str
    created_at: datetime
    counts: tuple[LabelCount, ...]
    series: OHLCVSeries
    schema_version: int = 2
    warnings: tuple[LabelIssue, ...] = ()


class LabelImportError(ValueError):
    """Raised when a label file violates the contract; carries every issue found."""

    def __init__(self, issues: tuple[LabelIssue, ...]) -> None:
        self.issues = issues
        lines = "\n".join(f"  - {issue}" for issue in issues)
        super().__init__(f"{len(issues)} label import error(s):\n{lines}")


__all__ = [
    "STRUCTURE_LABELS",
    "LabelCount",
    "LabelFile",
    "LabelImportError",
    "LabelIssue",
    "LabelPivot",
    "PivotKind",
]
