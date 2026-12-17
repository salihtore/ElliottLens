"""Diagonal wave validator implementing R-DIA-1..7, R-DIA-9 and R-MEAS-1/2.

R-DIA-2: leading and ending diagonals are one structure, ``diagonal``, without a wedge
condition (the shape is only a guideline, G-DIA-2). Its internal structure is 5-3-5-3-5 or
3-3-3-3-3, never mixed (R-DIA-3), kept as information (``diagonal_535`` / ``diagonal_333``).
It may be wave 1, 5, A or C, never wave 3 (R-DIA-5). R-DIA-8 concerns the price after a count
(``parser.invalidation.is_possible_diagonal_wave_1``).
"""

from __future__ import annotations

from typing import Literal

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import (
    COMPLEX_STRUCTURES,
    Leg,
    Result,
    StructureKind,
    Wave,
    WavePosition,
)

DiagonalVariant = Literal["diagonal_535", "diagonal_333"]

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_MEAS_2,
    RuleId.R_DIA_1,
    RuleId.R_DIA_2,
    RuleId.R_DIA_3,
    RuleId.R_DIA_4,
    RuleId.R_DIA_5,
    RuleId.R_DIA_6,
    RuleId.R_DIA_7,
    RuleId.R_DIA_9,
)

DIAGONAL_LEG_COUNT: int = 5
# R-DIA-3: information kept for the internal structure of a valid diagonal.
DIAGONAL_535: DiagonalVariant = "diagonal_535"
DIAGONAL_333: DiagonalVariant = "diagonal_333"
# R-DIA-4: waves 2 and 4 (a leg only known to be corrective is not excluded, R-FRC-2).
ALLOWED_WAVE_2_4_STRUCTURES: frozenset[StructureKind] = COMPLEX_STRUCTURES | {
    StructureKind.ZIGZAG,
    StructureKind.CORRECTIVE,
}
# R-DIA-5: a diagonal may be wave 1, 5, A or C (never wave 3); an unknown root is not checked.
ALLOWED_DIAGONAL_POSITIONS: frozenset[WavePosition] = frozenset(
    {
        WavePosition.WAVE_1,
        WavePosition.WAVE_5,
        WavePosition.WAVE_A,
        WavePosition.WAVE_C,
    }
)


def _actionary_variant(legs: tuple[Leg, Leg, Leg]) -> DiagonalVariant | None:
    if all(leg.is_motive_structure for leg in legs):
        return DIAGONAL_535
    if all(leg.is_corrective_structure for leg in legs):
        return DIAGONAL_333
    return None


def diagonal_variant(wave: Wave) -> DiagonalVariant | None:
    """R-DIA-3: ``diagonal_535`` or ``diagonal_333`` from waves 1, 3, 5; ``None`` if mixed.

    Only the internal structure labels are read; the other diagonal rules are checked by
    ``is_diagonal``.
    """
    if len(wave) != DIAGONAL_LEG_COUNT:
        return None
    w1, _, w3, _, w5 = wave.legs
    return _actionary_variant((w1, w3, w5))


def _structure_violations(wave: Wave) -> list[Violation]:
    """R-DIA-3 (variant), R-DIA-4 (corrective legs) and R-DIA-5 (wave 3 of a 5-3-5-3-5)."""
    found: list[Violation] = []
    w1, w2, w3, w4, w5 = wave.legs
    for label, leg in (("2", w2), ("4", w4)):
        if leg.structure not in ALLOWED_WAVE_2_4_STRUCTURES or leg.is_triangle_like:
            found.append(
                Violation(
                    RuleId.R_DIA_4,
                    f"Wave {label} of a diagonal must be a zigzag, multiple zigzag or combo "
                    f"(no flat, triangle or triangle-ended combo), got {leg.structure.value}",
                )
            )

    actionary = (("1", w1), ("3", w3), ("5", w5))
    variant = _actionary_variant((w1, w3, w5))
    if variant is None:
        got = ", ".join(leg.structure.value for _, leg in actionary)
        found.append(
            Violation(
                RuleId.R_DIA_3,
                f"Diagonal Waves 1, 3, 5 must be all 5-wave or all 3-wave, got ({got})",
            )
        )
    elif variant == DIAGONAL_333:
        found.extend(
            Violation(
                RuleId.R_DIA_4,
                f"Wave {label} of a 3-3-3-3-3 diagonal may not be a triangle or a "
                f"triangle-ended combo, got {leg.structure.value}",
            )
            for label, leg in actionary
            if leg.is_triangle_like
        )
    elif w3.structure is not StructureKind.IMPULSE:
        found.append(
            Violation(
                RuleId.R_DIA_5,
                f"Wave 3 of a 5-3-5-3-5 diagonal must be an impulse, got {w3.structure.value}",
            )
        )
    return found


def _price_violations(wave: Wave) -> list[Violation]:
    """R-DIA-1, R-DIA-6, R-DIA-7 and R-DIA-9 on the end pivots (R-MEAS-1, R-MEAS-2)."""
    found: list[Violation] = []
    w1, w2, w3, w4, w5 = wave.legs
    up = w1.direction == "up"

    def _below(price: float, limit: float) -> bool:
        """``price`` lies strictly behind ``limit``, seen in the diagonal's direction."""
        return price < limit if up else price > limit

    if w3.length < w1.length and w3.length < w5.length:
        found.append(
            Violation(
                RuleId.R_DIA_1,
                f"Wave 3 length ({w3.length}) is shorter than both "
                f"Wave 1 ({w1.length}) and Wave 5 ({w5.length})",
            )
        )
    if _below(w2.end.price, w1.start.price):
        found.append(
            Violation(
                RuleId.R_DIA_6,
                f"Wave 2 end ({w2.end.price}) exceeded Wave 1 start ({w1.start.price})",
            )
        )
    # R-DIA-7: an exact touch of wave 1's end counts as entered.
    if _below(w1.end.price, w4.end.price):
        found.append(
            Violation(
                RuleId.R_DIA_7,
                f"Wave 4 end ({w4.end.price}) did not enter Wave 1's price territory "
                f"(Wave 1 end {w1.end.price})",
            )
        )
    if _below(w3.end.price, w1.end.price):
        found.append(
            Violation(
                RuleId.R_DIA_9,
                f"Wave 3 end ({w3.end.price}) did not pass Wave 1 end ({w1.end.price})",
            )
        )
    if _below(w4.end.price, w2.end.price):
        found.append(
            Violation(
                RuleId.R_DIA_9,
                f"Wave 4 end ({w4.end.price}) moved beyond Wave 2 end ({w2.end.price})",
            )
        )
    return found


def is_diagonal(wave: Wave) -> Result:
    """Validate whether a candidate 5-leg wave satisfies the Elliott diagonal rules.

    Implements:
        - ``R-MEAS-1``/``R-MEAS-2``: END pivot prices, zero tolerance; equality is no violation.
        - ``R-DIA-1``: Wave 3 cannot be the shortest of Waves 1, 3, 5.
        - ``R-DIA-2``: One ``diagonal`` structure of 5 legs; no wedge condition.
        - ``R-DIA-3``: Internal structure 5-3-5-3-5 or 3-3-3-3-3, never mixed.
        - ``R-DIA-4``: Waves 2 and 4 are a zigzag, multiple zigzag or combo; Waves 1, 3, 5 of a
          3-3-3-3-3 may also be a flat; no leg is a triangle or a triangle-ended combo.
        - ``R-DIA-5``: Allowed as Wave 1, 5, A or C, never Wave 3; Wave 3 of a 5-3-5-3-5 is an
          impulse.
        - ``R-DIA-6``: Wave 2 cannot exceed Wave 1 start.
        - ``R-DIA-7``: Wave 4 enters Wave 1's price territory (an exact touch counts).
        - ``R-DIA-9``: Wave 3 passes Wave 1 end; Wave 4 does not pass Wave 2 end.

    Args:
        wave: Candidate ``Wave`` to validate.

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    if len(wave) != DIAGONAL_LEG_COUNT:
        return Result.fail(
            Violation(
                RuleId.R_DIA_2,
                f"Diagonal requires {DIAGONAL_LEG_COUNT} legs, got {len(wave)}",
            )
        )
    violations = [*_price_violations(wave), *_structure_violations(wave)]
    if wave.position is not None and wave.position not in ALLOWED_DIAGONAL_POSITIONS:
        violations.append(
            Violation(
                RuleId.R_DIA_5,
                f"Diagonal is not allowed in position {wave.position.value}",
            )
        )
    return Result.from_violations(violations)


__all__ = [
    "ALLOWED_DIAGONAL_POSITIONS",
    "APPLIED_RULES",
    "DIAGONAL_333",
    "DIAGONAL_535",
    "DIAGONAL_LEG_COUNT",
    "DiagonalVariant",
    "diagonal_variant",
    "is_diagonal",
]
