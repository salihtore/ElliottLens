"""Impulse wave validator implementing R-IMP-1..4 and R-MEAS-1/2."""

from __future__ import annotations

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import Result, StructureKind, Wave

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_MEAS_2,
    RuleId.R_IMP_1,
    RuleId.R_IMP_2,
    RuleId.R_IMP_3,
    RuleId.R_IMP_4,
    RuleId.R_DIA_5,
)

IMPULSE_LEG_COUNT: int = 5
# R-DIA-5: a diagonal may be wave 1 or 5, never wave 3.
ALLOWED_WAVE1_STRUCTURES: frozenset[StructureKind] = frozenset(
    {
        StructureKind.IMPULSE,
        StructureKind.DIAGONAL,
    }
)
ALLOWED_WAVE3_STRUCTURES: frozenset[StructureKind] = frozenset({StructureKind.IMPULSE})
ALLOWED_WAVE5_STRUCTURES: frozenset[StructureKind] = frozenset(
    {
        StructureKind.IMPULSE,
        StructureKind.DIAGONAL,
    }
)


def is_impulse(wave: Wave) -> Result:
    """Validate whether a candidate 5-leg wave satisfies all Elliott impulse rules.

    Implements:
        - ``R-MEAS-1``: Exact wick comparisons, zero tolerance; exact equality is not a violation.
        - ``R-IMP-1``: Wave 2 cannot move beyond the start of Wave 1.
        - ``R-IMP-2``: Wave 3 cannot be strictly the shortest among Waves 1, 3, and 5.
        - ``R-IMP-3``: Wave 4 cannot enter the price territory of Wave 1 (no overlap).
        - ``R-IMP-4``: Waves 1, 3, 5 must have verified 5-wave motive structures (Waves 1 and 5
          may be a diagonal, Wave 3 never, per ``R-DIA-5``); Waves 2 and 4 must be corrective;
          Wave 2 is no triangle and no triangle-ended combo.
        - ``R-MEAS-2``: every price check reads the END pivots of the legs.

    Args:
        wave: Candidate ``Wave`` to validate.

    Returns:
        ``Result.ok()`` if all rules pass, otherwise ``Result.fail(...)`` listing every violation.
    """
    violations: list[Violation] = []

    if len(wave) != IMPULSE_LEG_COUNT:
        violations.append(
            Violation(
                RuleId.R_IMP_4,
                f"Impulse requires exactly {IMPULSE_LEG_COUNT} legs, got {len(wave)}",
            )
        )
        return Result.from_violations(violations)

    w1, w2, w3, w4, w5 = wave.legs
    is_up = w1.direction == "up"

    # R-IMP-1: Wave 2 cannot exceed Wave 1 start (exact equality allowed per R-MEAS-1).
    if (is_up and w2.end.price < w1.start.price) or (not is_up and w2.end.price > w1.start.price):
        violations.append(
            Violation(
                RuleId.R_IMP_1,
                f"Wave 2 end ({w2.end.price}) exceeded Wave 1 start ({w1.start.price})",
            )
        )

    # R-IMP-2: Wave 3 cannot be strictly the shortest among Waves 1, 3, and 5.
    if w3.length < w1.length and w3.length < w5.length:
        violations.append(
            Violation(
                RuleId.R_IMP_2,
                f"Wave 3 length ({w3.length}) is shorter than both "
                f"Wave 1 ({w1.length}) and Wave 5 ({w5.length})",
            )
        )

    # R-IMP-3: Wave 4 cannot enter Wave 1 price territory (exact touch allowed per R-MEAS-1).
    if (is_up and w4.end.price < w1.end.price) or (not is_up and w4.end.price > w1.end.price):
        violations.append(
            Violation(
                RuleId.R_IMP_3,
                f"Wave 4 end ({w4.end.price}) overlapped Wave 1 end ({w1.end.price})",
            )
        )

    # R-IMP-4: Internal structures (5-3-5-3-5).
    if w1.structure not in ALLOWED_WAVE1_STRUCTURES:
        violations.append(
            Violation(
                RuleId.R_IMP_4,
                f"Wave 1 must be a verified 5-wave motive structure, got {w1.structure.value}",
            )
        )
    if not w2.is_corrective_structure:
        violations.append(
            Violation(
                RuleId.R_IMP_4,
                f"Wave 2 must be corrective, got {w2.structure.value}",
            )
        )
    elif w2.is_triangle_like:
        violations.append(
            Violation(
                RuleId.R_IMP_4,
                f"Wave 2 may not be a triangle or a triangle-ended combo, "
                f"got {w2.structure.value}",
            )
        )
    if w3.structure not in ALLOWED_WAVE3_STRUCTURES:
        violations.append(
            Violation(
                RuleId.R_IMP_4,
                f"Wave 3 must be an impulse, got {w3.structure.value}",
            )
        )
    if not w4.is_corrective_structure:
        violations.append(
            Violation(
                RuleId.R_IMP_4,
                f"Wave 4 must be corrective, got {w4.structure.value}",
            )
        )
    if w5.structure not in ALLOWED_WAVE5_STRUCTURES:
        violations.append(
            Violation(
                RuleId.R_IMP_4,
                f"Wave 5 must be an impulse or diagonal, got {w5.structure.value}",
            )
        )

    return Result.from_violations(violations)


__all__ = ["APPLIED_RULES", "IMPULSE_LEG_COUNT", "is_impulse"]
