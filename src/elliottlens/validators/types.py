"""Common immutable domain types for Elliott Wave rule validators."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise
from typing import Literal

from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation

Direction = Literal["up", "down"]
MIN_WAVE_LEGS: int = 1
MIN_WAVE_PIVOTS: int = 2


# R-DIA-2: the former leading/ending diagonal names are aliases of the single ``diagonal``.
STRUCTURE_ALIASES: dict[str, str] = {
    "leading_diagonal": "diagonal",
    "ending_diagonal": "diagonal",
}


class StructureKind(StrEnum):
    """Canonical internal or top-level Elliott Wave structure classifications.

    ``DIAGONAL`` is the single diagonal structure (R-DIA-2; 5-3-5-3-5 or 3-3-3-3-3, R-DIA-3).
    Complex corrections have four types (R-WXY-1): double (W-X-Y) and triple (W-X-Y-XX-Z)
    zigzags (R-MZZ) and combos (R-CMB). Old names in ``STRUCTURE_ALIASES`` resolve to their canonical member.
    """

    IMPULSE = "impulse"
    DIAGONAL = "diagonal"
    ZIGZAG = "zigzag"
    FLAT = "flat"
    TRIANGLE = "triangle"
    DOUBLE_ZIGZAG = "double_zigzag"
    TRIPLE_ZIGZAG = "triple_zigzag"
    DOUBLE_COMBO = "double_combo"
    TRIPLE_COMBO = "triple_combo"
    CORRECTIVE = "corrective"
    UNKNOWN = "unknown"

    @classmethod
    def _missing_(cls, value: object) -> StructureKind | None:
        canonical = STRUCTURE_ALIASES.get(str(value))
        return cls(canonical) if canonical is not None else None


MOTIVE_STRUCTURES: frozenset[StructureKind] = frozenset(
    {
        StructureKind.IMPULSE,
        StructureKind.DIAGONAL,
    }
)

# R-WXY-1: the four complex correction types.
MULTIPLE_ZIGZAG_STRUCTURES: frozenset[StructureKind] = frozenset(
    {StructureKind.DOUBLE_ZIGZAG, StructureKind.TRIPLE_ZIGZAG}
)
COMBO_STRUCTURES: frozenset[StructureKind] = frozenset(
    {StructureKind.DOUBLE_COMBO, StructureKind.TRIPLE_COMBO}
)
DOUBLE_STRUCTURES: frozenset[StructureKind] = frozenset(
    {StructureKind.DOUBLE_ZIGZAG, StructureKind.DOUBLE_COMBO}
)
TRIPLE_STRUCTURES: frozenset[StructureKind] = frozenset(
    {StructureKind.TRIPLE_ZIGZAG, StructureKind.TRIPLE_COMBO}
)
COMPLEX_STRUCTURES: frozenset[StructureKind] = DOUBLE_STRUCTURES | TRIPLE_STRUCTURES

# G-ALT-1 classes: sharp = zigzag types, sideways = flat, triangle and combos.
SHARP_STRUCTURES: frozenset[StructureKind] = MULTIPLE_ZIGZAG_STRUCTURES | {StructureKind.ZIGZAG}
SIDEWAYS_STRUCTURES: frozenset[StructureKind] = COMBO_STRUCTURES | {
    StructureKind.FLAT,
    StructureKind.TRIANGLE,
}


def structures_alternate(first: StructureKind, second: StructureKind) -> bool:
    """G-ALT-1: one of the two corrections is sharp and the other is sideways."""
    return (first in SHARP_STRUCTURES and second in SIDEWAYS_STRUCTURES) or (
        first in SIDEWAYS_STRUCTURES and second in SHARP_STRUCTURES
    )


CORRECTIVE_STRUCTURES: frozenset[StructureKind] = COMPLEX_STRUCTURES | frozenset(
    {
        StructureKind.ZIGZAG,
        StructureKind.FLAT,
        StructureKind.TRIANGLE,
        StructureKind.CORRECTIVE,
    }
)


class WavePosition(StrEnum):
    """Contextual wave slot used by position-dependent rules (e.g. R-TRI-2, R-DIA-5)."""

    WAVE_1 = "1"
    WAVE_2 = "2"
    WAVE_3 = "3"
    WAVE_4 = "4"
    WAVE_5 = "5"
    WAVE_A = "A"
    WAVE_B = "B"
    WAVE_C = "C"
    WAVE_D = "D"
    WAVE_E = "E"
    WAVE_W = "W"
    WAVE_X = "X"
    WAVE_Y = "Y"
    WAVE_Z = "Z"


@dataclass(frozen=True, slots=True)
class Leg:
    """Single directional price leg connecting two pivots.

    Attributes:
        start: Starting pivot (exact wick per R-MEAS-1).
        end: Ending pivot (must strictly follow ``start`` in index and differ in price).
        structure: Verified internal wave structure (defaults to ``UNKNOWN`` per R-FRC-3).
        subwaves: Optional child legs for fractal verification (R-FRC-*).
        geometric_three: True when internal detail is unclear but leg is clearly a
            geometric 3-wave move (R-FRC-2).
        lower_subwave_count: R-FRC-5: number of sub-waves verified on the lower timeframe
            (5 or 3; ``0`` = not verified there). Those sub-waves live in the lower candles'
            index space, so they are not ``subwaves``; the lower parse already checked them
            (R-FRC-1..4 on the lower candles).
        triangle_ended: R-CMB-4: the leg is a combo whose last component is a triangle, for a
            leg without ``subwaves`` (read ``is_triangle_ended_combo``, which checks both).
    """

    start: Pivot
    end: Pivot
    structure: StructureKind = StructureKind.UNKNOWN
    subwaves: tuple[Leg, ...] = ()
    geometric_three: bool = False
    lower_subwave_count: int = 0
    triangle_ended: bool = False

    def __post_init__(self) -> None:
        if self.end.index <= self.start.index:
            raise ValueError(
                f"Leg end.index ({self.end.index}) must be > start.index ({self.start.index})"
            )
        if self.end.price == self.start.price:
            raise ValueError(f"Leg must have non-zero price movement (both {self.start.price})")

    @property
    def direction(self) -> Direction:
        """Price direction of the leg: ``'up'`` if rising, ``'down'`` if falling."""
        return "up" if self.end.price > self.start.price else "down"

    @property
    def length(self) -> float:
        """Absolute wick-to-wick price magnitude of the leg."""
        return abs(self.end.price - self.start.price)

    @property
    def signed_change(self) -> float:
        """Signed price change ``end.price - start.price``."""
        return self.end.price - self.start.price

    @property
    def duration(self) -> int:
        """Bar duration ``end.index - start.index``."""
        return self.end.index - self.start.index

    @property
    def high(self) -> float:
        """Higher endpoint wick price of the leg."""
        return max(self.start.price, self.end.price)

    @property
    def low(self) -> float:
        """Lower endpoint wick price of the leg."""
        return min(self.start.price, self.end.price)

    @property
    def is_motive_structure(self) -> bool:
        """Return True if ``structure`` is a 5-wave motive classification."""
        return self.structure in MOTIVE_STRUCTURES

    @property
    def is_corrective_structure(self) -> bool:
        """Return True if ``structure`` is a corrective classification."""
        return self.structure in CORRECTIVE_STRUCTURES

    @property
    def is_triangle_ended_combo(self) -> bool:
        """R-CMB-4: a combo whose last component (Y or Z) is a triangle."""
        if self.structure not in COMBO_STRUCTURES:
            return False
        if self.subwaves:
            return self.subwaves[-1].structure is StructureKind.TRIANGLE
        return self.triangle_ended

    @property
    def is_triangle_like(self) -> bool:
        """A triangle or a triangle-ended combo: the same places are closed to both (R-CMB-4)."""
        return self.structure is StructureKind.TRIANGLE or self.is_triangle_ended_combo


@dataclass(frozen=True, slots=True)
class Wave:
    """Ordered, continuous sequence of alternating legs representing a candidate pattern.

    Attributes:
        legs: One or more contiguous alternating ``Leg`` objects.
        label: Optional human-readable wave label (e.g. ``"1"``, ``"(A)"``).
        structure: Pattern classification of the wave as a whole.
        position: Optional parent wave position slot (for R-TRI-2, R-DIA-5).
    """

    legs: tuple[Leg, ...]
    label: str | None = None
    structure: StructureKind = StructureKind.UNKNOWN
    position: WavePosition | None = None

    def __post_init__(self) -> None:
        if len(self.legs) < MIN_WAVE_LEGS:
            raise ValueError(f"Wave must contain at least {MIN_WAVE_LEGS} leg")
        for prev, curr in pairwise(self.legs):
            if prev.end != curr.start:
                raise ValueError(
                    f"Wave legs must be continuous: leg end {prev.end} != next start {curr.start}"
                )
            if prev.direction == curr.direction:
                raise ValueError(
                    f"Consecutive wave legs must alternate direction around index {prev.end.index}"
                )

    def __len__(self) -> int:
        return len(self.legs)

    @property
    def start(self) -> Pivot:
        """First pivot of the wave."""
        return self.legs[0].start

    @property
    def end(self) -> Pivot:
        """Last pivot of the wave."""
        return self.legs[-1].end

    @property
    def direction(self) -> Direction:
        """Primary trend direction defined by the first leg."""
        return self.legs[0].direction

    @property
    def pivots(self) -> tuple[Pivot, ...]:
        """All boundary pivots of the wave in chronological order."""
        return (self.legs[0].start, *(leg.end for leg in self.legs))

    @property
    def net_length(self) -> float:
        """Absolute net price distance from wave start to wave end."""
        return abs(self.end.price - self.start.price)

    @property
    def duration(self) -> int:
        """Total bar duration from wave start to wave end."""
        return self.end.index - self.start.index

    @classmethod
    def from_pivots(
        cls,
        pivots: Sequence[Pivot],
        *,
        label: str | None = None,
        structure: StructureKind = StructureKind.UNKNOWN,
        position: WavePosition | None = None,
    ) -> Wave:
        """Construct a ``Wave`` from an alternating sequence of pivots."""
        if len(pivots) < MIN_WAVE_PIVOTS:
            raise ValueError(f"Wave.from_pivots requires at least {MIN_WAVE_PIVOTS} pivots")
        legs = tuple(Leg(start=a, end=b) for a, b in pairwise(pivots))
        return cls(legs=legs, label=label, structure=structure, position=position)


@dataclass(frozen=True, slots=True)
class Result:
    """Outcome of an Elliott Wave rule validator.

    Enforces the invariant that ``valid`` is ``True`` if and only if
    ``violations`` is empty. Every invalid result carries at least one
    ``Violation`` with its canonical ``RuleId`` and human-readable message.
    """

    valid: bool
    violations: tuple[Violation, ...] = ()

    def __post_init__(self) -> None:
        if self.valid and self.violations:
            raise ValueError("Result cannot have valid=True with non-empty violations")
        if not self.valid and not self.violations:
            raise ValueError("Result cannot have valid=False without at least one Violation")

    @property
    def rule_ids(self) -> tuple[RuleId, ...]:
        """Return the tuple of violated ``RuleId`` values."""
        return tuple(v.rule_id for v in self.violations)

    @classmethod
    def ok(cls) -> Result:
        """Create a valid ``Result`` with no violations."""
        return cls(valid=True, violations=())

    @classmethod
    def fail(cls, *violations: Violation) -> Result:
        """Create an invalid ``Result`` from one or more violations."""
        if not violations:
            raise ValueError("Result.fail requires at least one Violation")
        return cls(valid=False, violations=tuple(violations))

    @classmethod
    def from_violations(cls, violations: Sequence[Violation]) -> Result:
        """Create ``Result.ok()`` if ``violations`` is empty, else ``Result.fail(...)``."""
        items = tuple(violations)
        if not items:
            return cls.ok()
        return cls(valid=False, violations=items)


__all__ = [
    "COMBO_STRUCTURES",
    "COMPLEX_STRUCTURES",
    "CORRECTIVE_STRUCTURES",
    "DOUBLE_STRUCTURES",
    "MOTIVE_STRUCTURES",
    "MULTIPLE_ZIGZAG_STRUCTURES",
    "SHARP_STRUCTURES",
    "SIDEWAYS_STRUCTURES",
    "STRUCTURE_ALIASES",
    "TRIPLE_STRUCTURES",
    "Direction",
    "Leg",
    "Result",
    "StructureKind",
    "Wave",
    "WavePosition",
    "structures_alternate",
]
