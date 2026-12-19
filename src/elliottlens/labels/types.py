"""Types for imported hand-made label files (docs/contracts/label_format.md, schema_version 2)."""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Literal

from elliottlens.data.schema import OHLCVSeries
from elliottlens.parser.lower_tf import LowerTimeframeInput
from elliottlens.validators.types import StructureKind

PivotKind = Literal["H", "L"]

# P17.1 (human spec): a label price equals the candle's high/low within this tolerance. Since v2.4
# (P33.2) a larger difference is a note (free price), not an error.
LABEL_PRICE_TOLERANCE: float = 1e-9

# Contract "Dereceler ve gösterim": the v2 degree enum, largest to smallest. v2.3 (P32.1):
# TradingView's full Elliott degree list (three degrees above grand_supercycle, one below submicro).
WAVE_DEGREES: tuple[str, ...] = (
    "supermillennium",
    "millennium",
    "submillennium",
    "grand_supercycle",
    "supercycle",
    "cycle",
    "primary",
    "intermediate",
    "minor",
    "minute",
    "minuette",
    "subminuette",
    "micro",
    "submicro",
    "miniscule",
)

# Contract "Etiket sırası": labels per root_structure, always starting at "0".
STRUCTURE_LABELS: dict[str, tuple[str, ...]] = {
    "impulse": ("0", "1", "2", "3", "4", "5"),
    "leading_diagonal": ("0", "1", "2", "3", "4", "5"),
    "ending_diagonal": ("0", "1", "2", "3", "4", "5"),
    "diagonal": ("0", "1", "2", "3", "4", "5"),  # R-DIA-2 (old names above are aliases)
    "zigzag": ("0", "A", "B", "C"),
    "flat": ("0", "A", "B", "C"),
    "triangle": ("0", "A", "B", "C", "D", "E"),
    # v2.2 (P31.5, R-WXY-1): the four complex types.
    "double_zigzag": ("0", "W", "X", "Y"),
    "double_combo": ("0", "W", "X", "Y"),
    "triple_zigzag": ("0", "W", "X", "Y", "XX", "Z"),
    "triple_combo": ("0", "W", "X", "Y", "XX", "Z"),
    # Old names, read only: the type is open (``UNTYPED_COMPLEX_LABELS``).
    "wxy": ("0", "W", "X", "Y"),
    "wxyxz": ("0", "W", "X", "Y", "XX", "Z"),
}

# R-WXY-1 (P31): labels written before the four complex types do not say which type they are.
# They stay as written; a rule check or a comparison accepts either possible type.
UNTYPED_COMPLEX_LABELS: dict[str, tuple[StructureKind, ...]] = {
    "wxy": (StructureKind.DOUBLE_ZIGZAG, StructureKind.DOUBLE_COMBO),
    "wxyxz": (StructureKind.TRIPLE_ZIGZAG, StructureKind.TRIPLE_COMBO),
}


def label_structures(root_structure: str) -> tuple[StructureKind, ...]:
    """The structure kinds a label's ``root_structure`` may mean (R-DIA-2 aliases resolved)."""
    untyped = UNTYPED_COMPLEX_LABELS.get(root_structure)
    return (StructureKind(root_structure),) if untyped is None else untyped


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
    """A labelled pivot bound to its candle by open time; ``bar`` is the CSV row index.

    ``price`` is the normalized price every rule check reads: the candle's high (``H``) or low
    (``L``), R-MEAS-1. ``drawn_price`` (v2.4): the price in the label file, free; ``None`` for a
    pivot that comes from no file. The first/last pivot of an inner count on a smaller timeframe is
    its parent's point (P33.3): ``price`` is then the parent's and ``time``/``bar`` the candle of
    the parent's extreme; ``drawn_time`` is the candle in the file.
    """

    time: datetime
    price: float
    kind: PivotKind
    label: str
    bar: int
    drawn_price: float | None = None
    drawn_time: datetime | None = None


@dataclass(frozen=True, slots=True)
class LabelCount:
    """One hand-made count (``counts[]`` entry), always in v2 form.

    ``degree`` is a v2 degree name (``supermillennium`` … ``miniscule``, v2.3) or ``None`` when
    unknown. ``parent_id`` / ``parent_label`` (v2.3): this count is the inner count of the leg of
    count ``parent_id`` that ends at the pivot labelled ``parent_label``. ``interval`` (v2.4): the
    timeframe the count was drawn on as written, ``None`` = the file's (``LabelFile.interval_of``);
    the pivots' bars are rows of that timeframe's candles (``LabelFile.candles_of``).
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
    interval: str | None = None

    @property
    def is_complete(self) -> bool:
        """Whether every label of the structure sequence is present."""
        return len(self.pivots) == len(STRUCTURE_LABELS[self.root_structure])


@dataclass(frozen=True, slots=True)
class IntervalCandles:
    """The candles of one timeframe of a label file (v2.4, ``candles_files``).

    Attributes:
        interval: The timeframe.
        series: Its candles, with ``timeframe`` set.
        lower: R-FRC-5 lower timeframe candles of the counts drawn on it: the file's nearest
            smaller timeframe that properly divides it, or ``None``.
        candles_file: Its CSV name.
    """

    interval: str
    series: OHLCVSeries
    lower: LowerTimeframeInput | None = None
    candles_file: str | None = None


@dataclass(frozen=True, slots=True)
class LabelFile:
    """A validated label file together with its candle series.

    ``schema_version`` is the version read from disk; the counts are always v2. ``warnings``
    lists non-blocking findings: v1 → v2 conversion notes (``LBL-V1-*``) and the counts left out of
    ``counts`` because they reach past the last candle (``LBL-BEYOND-LAST``, P33.6); ``infos``
    (v2.4) the pivots drawn off their wick (``LBL-PRICE``), which is allowed. P25.4 (v2.1): the optional
    lower timeframe CSV (``lower_candles_file``, ``lower_interval``) is ``lower_series``; it is
    checked against ``series`` on import (R-FRC-5 alignment and consistency). ``other_intervals``
    (v2.4): the candles of every timeframe but ``interval``. A count is read on the candles of its
    own timeframe: ``candles_of`` and ``lower_of``, not ``series`` and ``lower``.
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
    lower_interval: str | None = None
    lower_candles_file: str | None = None
    lower_series: OHLCVSeries | None = None
    other_intervals: tuple[IntervalCandles, ...] = ()
    infos: tuple[LabelIssue, ...] = ()

    def interval_of(self, count: LabelCount) -> str:
        """The timeframe ``count`` was drawn on (v2.4; without one, the file's)."""
        return self.interval if count.interval is None else count.interval

    def _other(self, interval: str) -> IntervalCandles:
        return next(item for item in self.other_intervals if item.interval == interval)

    def candles_of(self, count: LabelCount) -> OHLCVSeries:
        """The candles ``count`` is judged on: those of its own timeframe."""
        interval = self.interval_of(count)
        return self.analysis_series() if interval == self.interval else self._other(interval).series

    def lower_of(self, count: LabelCount) -> LowerTimeframeInput | None:
        """The R-FRC-5 lower timeframe candles of ``count``'s timeframe, ``None`` without them."""
        interval = self.interval_of(count)
        return self.lower if interval == self.interval else self._other(interval).lower

    def count_candles(self) -> dict[str, tuple[OHLCVSeries, LowerTimeframeInput | None]]:
        """Count id -> ``(candles_of, lower_of)``, what ``audit_label_counts`` reads."""
        return {count.id: (self.candles_of(count), self.lower_of(count)) for count in self.counts}

    @property
    def upper_series(self) -> OHLCVSeries:
        """``series`` labelled with the file's ``interval`` (what lower alignment needs)."""
        return replace(self.series, timeframe=self.interval)

    @property
    def lower(self) -> LowerTimeframeInput | None:
        """The lower timeframe candles as R-FRC-5 input, ``None`` without them."""
        if self.lower_series is None or self.lower_interval is None:
            return None
        return LowerTimeframeInput(self.lower_series, self.lower_interval)

    def analysis_series(self) -> OHLCVSeries:
        """The candles to analyze: ``series`` itself, or ``upper_series`` with lower candles.

        Without lower candles the series is unchanged, so every existing analysis (gold
        baseline) reads exactly the same input.
        """
        return self.series if self.lower_series is None else self.upper_series


class LabelImportError(ValueError):
    """Raised when a label file violates the contract; carries every issue found."""

    def __init__(self, issues: tuple[LabelIssue, ...]) -> None:
        self.issues = issues
        lines = "\n".join(f"  - {issue}" for issue in issues)
        super().__init__(f"{len(issues)} label import error(s):\n{lines}")


__all__ = [
    "STRUCTURE_LABELS",
    "WAVE_DEGREES",
    "IntervalCandles",
    "LabelCount",
    "LabelFile",
    "LabelImportError",
    "LabelIssue",
    "LabelPivot",
    "PivotKind",
]
