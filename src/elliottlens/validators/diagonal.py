"""Diagonal wave validator implementing R-DIA-1..6 and R-MEAS-1.

R-DIA-2 (P18.2): leading and ending diagonals are one structure, ``diagonal``. Its internal
structure is 5-3-5-3-5 or 3-3-3-3-3, never mixed (R-DIA-3), kept as information
(``diagonal_535`` / ``diagonal_333``). It may be wave 1, 5, A or C, never wave 3 (R-DIA-5).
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
    RuleId.R_DIA_1,
    RuleId.R_DIA_2,
    RuleId.R_DIA_3,
    RuleId.R_DIA_4,
    RuleId.R_DIA_5,
    RuleId.R_DIA_6,
)

DIAGONAL_LEG_COUNT: int = 5
# R-DIA-3: information kept for the internal structure of a valid diagonal.
DIAGONAL_535: DiagonalVariant = "diagonal_535"
DIAGONAL_333: DiagonalVariant = "diagonal_333"
ALLOWED_ZIGZAG_DERIVATIVES: frozenset[StructureKind] = COMPLEX_STRUCTURES | frozenset(
    {
        StructureKind.ZIGZAG,
        StructureKind.CORRECTIVE,
    }
)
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


def is_diagonal(wave: Wave) -> Result:
    """Validate whether a candidate 5-leg wave satisfies the Elliott diagonal rules.

    Implements:
        - ``R-MEAS-1``: Exact wick comparisons, zero tolerance; exact equality is not a violation.
        - ``R-DIA-1``: Wave 4 may overlap Wave 1; Wave 3 cannot be the shortest of Waves 1, 3, 5.
        - ``R-DIA-2``: One ``diagonal`` structure of 5 legs whose trendlines form a
          contracting or expanding wedge (non-parallel, progressive).
        - ``R-DIA-3``: Internal structure 5-3-5-3-5 or 3-3-3-3-3, never mixed.
        - ``R-DIA-4``: Waves 2 and 4 cannot be FLAT (must be zigzag or zigzag derivative).
        - ``R-DIA-5``: Allowed as Wave 1, 5, A or C; never Wave 3.
        - ``R-DIA-6``: Wave 2 cannot exceed Wave 1 start.

    Args:
        wave: Candidate ``Wave`` to validate.

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    violations: list[Violation] = []

    if len(wave) != DIAGONAL_LEG_COUNT:
        violations.append(
            Violation(
                RuleId.R_DIA_2,
                f"Diagonal requires {DIAGONAL_LEG_COUNT} legs, got {len(wave)}",
            )
        )
        return Result.from_violations(violations)

    w1, w2, w3, w4, w5 = wave.legs
    is_up = w1.direction == "up"

    # R-DIA-1: Wave 4 overlap is allowed; Wave 3 cannot be strictly the shortest.
    if w3.length < w1.length and w3.length < w5.length:
        violations.append(
            Violation(
                RuleId.R_DIA_1,
                f"Wave 3 length ({w3.length}) is shorter than both "
                f"Wave 1 ({w1.length}) and Wave 5 ({w5.length})",
            )
        )

    # R-DIA-6: Wave 2 cannot exceed Wave 1 start (exact equality allowed per R-MEAS-1).
    if (is_up and w2.end.price < w1.start.price) or (not is_up and w2.end.price > w1.start.price):
        violations.append(
            Violation(
                RuleId.R_DIA_6,
                f"Wave 2 end ({w2.end.price}) exceeded Wave 1 start ({w1.start.price})",
            )
        )

    # R-DIA-4: Waves 2 and 4 cannot be flat (must be zigzag or zigzag derivative).
    for label, leg in (("2", w2), ("4", w4)):
        if leg.structure is StructureKind.FLAT:
            violations.append(
                Violation(
                    RuleId.R_DIA_4,
                    f"Wave {label} in a diagonal cannot be a flat",
                )
            )
        elif leg.structure not in ALLOWED_ZIGZAG_DERIVATIVES:
            violations.append(
                Violation(
                    RuleId.R_DIA_4,
                    f"Wave {label} in a diagonal must be a zigzag or zigzag derivative, "
                    f"got {leg.structure.value}",
                )
            )

    # R-DIA-3: Waves 1, 3, 5 all 5-wave (5-3-5-3-5) or all 3-wave (3-3-3-3-3).
    if _actionary_variant((w1, w3, w5)) is None:
        got = ", ".join(leg.structure.value for leg in (w1, w3, w5))
        violations.append(
            Violation(
                RuleId.R_DIA_3,
                f"Diagonal Waves 1, 3, 5 must be all 5-wave or all 3-wave, got ({got})",
            )
        )

    # R-DIA-2: trendlines 1->3 and 2->4 progress in the trend direction and are non-parallel
    # (contracting or expanding wedge).
    slope_13 = (w3.end.price - w1.end.price) / (w3.end.index - w1.end.index)
    slope_24 = (w4.end.price - w2.end.price) / (w4.end.index - w2.end.index)
    progressive = (slope_13 > 0 and slope_24 > 0) if is_up else (slope_13 < 0 and slope_24 < 0)
    if not (progressive and slope_13 != slope_24):
        violations.append(
            Violation(
                RuleId.R_DIA_2,
                f"Diagonal trendlines must form a contracting or expanding wedge "
                f"(slope_13={slope_13:.6f}, slope_24={slope_24:.6f})",
            )
        )

    # R-DIA-5: wave 1, 5, A or C; never wave 3.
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
