"""Zigzag corrective wave validator implementing R-ZZ-1..3 and R-MEAS-1."""

from __future__ import annotations

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import Result, StructureKind, Wave

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_ZZ_1,
    RuleId.R_ZZ_2,
    RuleId.R_ZZ_3,
)

ZIGZAG_LEG_COUNT: int = 3
MOTIVE_SUBWAVE_COUNT: int = 5
ALLOWED_A_STRUCTURES: frozenset[StructureKind] = frozenset(
    {
        StructureKind.IMPULSE,
        StructureKind.LEADING_DIAGONAL,
        StructureKind.ENDING_DIAGONAL,
    }
)
ALLOWED_C_STRUCTURES: frozenset[StructureKind] = frozenset(
    {
        StructureKind.IMPULSE,
        StructureKind.ENDING_DIAGONAL,
    }
)


def is_zigzag(wave: Wave) -> Result:
    """Validate whether a candidate 3-leg wave satisfies Elliott zigzag rules.

    Implements:
        - ``R-MEAS-1``: Exact wick comparisons, zero tolerance; exact equality is not a violation.
        - ``R-ZZ-1``: 5-3-5 internal structure (A and C motive/diagonal, B corrective).
        - ``R-ZZ-2``: Wave B cannot move beyond the start of Wave A.
        - ``R-ZZ-3``: Wave C moves beyond (or touches) Wave A end; a truncated C that
          falls short of Wave A end is accepted only when its internal 5-wave motive
          subwave count is explicitly present and verified.

    Args:
        wave: Candidate ``Wave`` to validate.

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    violations: list[Violation] = []

    if len(wave) != ZIGZAG_LEG_COUNT:
        violations.append(
            Violation(
                RuleId.R_ZZ_1,
                f"Zigzag requires exactly {ZIGZAG_LEG_COUNT} legs (A-B-C), got {len(wave)}",
            )
        )
        return Result.from_violations(violations)

    wa, wb, wc = wave.legs
    is_up = wa.direction == "up"

    # R-ZZ-1: 5-3-5 structure.
    if wa.structure not in ALLOWED_A_STRUCTURES:
        violations.append(
            Violation(
                RuleId.R_ZZ_1,
                f"Zigzag Wave A must be impulse or diagonal, got {wa.structure.value}",
            )
        )
    if not wb.is_corrective_structure:
        violations.append(
            Violation(
                RuleId.R_ZZ_1,
                f"Zigzag Wave B must be corrective (3-wave), got {wb.structure.value}",
            )
        )
    if wc.structure not in ALLOWED_C_STRUCTURES:
        violations.append(
            Violation(
                RuleId.R_ZZ_1,
                f"Zigzag Wave C must be impulse or ending diagonal, got {wc.structure.value}",
            )
        )

    # R-ZZ-2: Wave B cannot exceed Wave A start (exact equality allowed per R-MEAS-1).
    if (is_up and wb.end.price < wa.start.price) or (not is_up and wb.end.price > wa.start.price):
        violations.append(
            Violation(
                RuleId.R_ZZ_2,
                f"Zigzag Wave B end ({wb.end.price}) exceeded Wave A start ({wa.start.price})",
            )
        )

    # R-ZZ-3: Wave C should reach/exceed Wave A end; truncated C allowed only with verified
    # 5-wave internal subwaves (user rule decision).
    c_truncated = (
        (is_up and wc.end.price < wa.end.price) or (not is_up and wc.end.price > wa.end.price)
    )
    if c_truncated:
        has_verified_five = (
            wc.structure in ALLOWED_C_STRUCTURES and len(wc.subwaves) == MOTIVE_SUBWAVE_COUNT
        )
        if not has_verified_five:
            violations.append(
                Violation(
                    RuleId.R_ZZ_3,
                    f"Truncated Zigzag Wave C end ({wc.end.price}) did not reach Wave A end "
                    f"({wa.end.price}) and lacks verified 5-wave internal count",
                )
            )

    return Result.from_violations(violations)


__all__ = ["APPLIED_RULES", "ZIGZAG_LEG_COUNT", "is_zigzag"]
