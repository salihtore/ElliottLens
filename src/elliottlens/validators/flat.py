"""Flat corrective wave validator implementing R-FLT-1..3 and R-MEAS-1."""

from __future__ import annotations

from typing import Literal

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import Result, StructureKind, Wave

FlatKind = Literal["regular", "expanded", "running"]

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_FLT_1,
    RuleId.R_FLT_2,
    RuleId.R_FLT_3,
)

FLAT_LEG_COUNT: int = 3
# Confirmed by user in PROGRESS.md > Kural soruları:
REGULAR_FLAT_MIN_B_RETRACEMENT: float = 0.80  # R-FLT-2 (%80)
REGULAR_FLAT_MAX_B_RETRACEMENT: float = 1.00  # R-FLT-2 (up to Wave A start)
FLAT_MAX_B_RETRACEMENT: float = 1.38  # R-FLT-3 (%138)

ALLOWED_C_STRUCTURES: frozenset[StructureKind] = frozenset(
    {
        StructureKind.IMPULSE,
        StructureKind.DIAGONAL,  # R-DIA-5: a diagonal may be wave C
    }
)


def is_flat(wave: Wave, *, kind: FlatKind | None = None) -> Result:
    """Validate whether a candidate 3-leg wave satisfies Elliott flat rules.

    Implements:
        - ``R-MEAS-1``: Exact wick comparisons, zero tolerance; exact equality is not a violation.
        - ``R-FLT-1``: 3-3-5 internal structure (A corrective, B corrective, C 5-wave motive).
        - ``R-FLT-2``: Regular flat has Wave B retracing at least 80% of Wave A (up to 100%).
        - ``R-FLT-3``: Expanded flat (B > A start, C > A end) and Running flat
          (B > A start, C does not reach A end), with Wave B retracement <= 138% of Wave A.

    Args:
        wave: Candidate ``Wave`` to validate.
        kind: Optional flat subtype (``"regular"``, ``"expanded"``, ``"running"``).
            When omitted, any valid flat subtype passes.

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    violations: list[Violation] = []

    if len(wave) != FLAT_LEG_COUNT:
        violations.append(
            Violation(
                RuleId.R_FLT_1,
                f"Flat requires exactly {FLAT_LEG_COUNT} legs (A-B-C), got {len(wave)}",
            )
        )
        return Result.from_violations(violations)

    wa, wb, wc = wave.legs
    is_up = wa.direction == "up"

    # R-FLT-1: 3-3-5 structure.
    if not wa.is_corrective_structure:
        violations.append(
            Violation(
                RuleId.R_FLT_1,
                f"Flat Wave A must be corrective (3-wave), got {wa.structure.value}",
            )
        )
    if not wb.is_corrective_structure:
        violations.append(
            Violation(
                RuleId.R_FLT_1,
                f"Flat Wave B must be corrective (3-wave), got {wb.structure.value}",
            )
        )
    if wc.structure not in ALLOWED_C_STRUCTURES:
        violations.append(
            Violation(
                RuleId.R_FLT_1,
                f"Flat Wave C must be a 5-wave impulse or diagonal, "
                f"got {wc.structure.value}",
            )
        )

    b_ratio = wb.length / wa.length
    b_exceeds_a_start = (
        (wb.end.price < wa.start.price) if is_up else (wb.end.price > wa.start.price)
    )
    c_exceeds_a_end = (wc.end.price > wa.end.price) if is_up else (wc.end.price < wa.end.price)
    c_reaches_a_end = (wc.end.price >= wa.end.price) if is_up else (wc.end.price <= wa.end.price)

    if b_ratio < REGULAR_FLAT_MIN_B_RETRACEMENT:
        violations.append(
            Violation(
                RuleId.R_FLT_2,
                f"Flat Wave B retracement ({b_ratio:.4f}) is below minimum "
                f"{REGULAR_FLAT_MIN_B_RETRACEMENT:.2f}",
            )
        )

    if b_ratio > FLAT_MAX_B_RETRACEMENT:
        violations.append(
            Violation(
                RuleId.R_FLT_3,
                f"Flat Wave B retracement ({b_ratio:.4f}) exceeds maximum "
                f"{FLAT_MAX_B_RETRACEMENT:.2f}",
            )
        )

    if kind == "regular":
        if b_exceeds_a_start:
            violations.append(
                Violation(
                    RuleId.R_FLT_2,
                    f"Regular flat Wave B ({wb.end.price}) cannot exceed Wave A start "
                    f"({wa.start.price})",
                )
            )
    elif kind == "expanded":
        if not b_exceeds_a_start:
            violations.append(
                Violation(
                    RuleId.R_FLT_3,
                    f"Expanded flat Wave B ({wb.end.price}) must exceed Wave A start "
                    f"({wa.start.price})",
                )
            )
        if not c_exceeds_a_end:
            violations.append(
                Violation(
                    RuleId.R_FLT_3,
                    f"Expanded flat Wave C ({wc.end.price}) must exceed Wave A end "
                    f"({wa.end.price})",
                )
            )
    elif kind == "running":
        if not b_exceeds_a_start:
            violations.append(
                Violation(
                    RuleId.R_FLT_3,
                    f"Running flat Wave B ({wb.end.price}) must exceed Wave A start "
                    f"({wa.start.price})",
                )
            )
        if c_reaches_a_end:
            violations.append(
                Violation(
                    RuleId.R_FLT_3,
                    f"Running flat Wave C ({wc.end.price}) must stop short of Wave A end "
                    f"({wa.end.price})",
                )
            )

    return Result.from_violations(violations)


def classify_flat(wave: Wave) -> FlatKind | None:
    """Classify a valid flat wave as ``'regular'``, ``'expanded'``, or ``'running'``.

    Returns ``None`` if the wave is not a valid flat.
    """
    if not is_flat(wave).valid:
        return None

    wa, wb, wc = wave.legs
    is_up = wa.direction == "up"
    b_exceeds_a_start = (
        (wb.end.price < wa.start.price) if is_up else (wb.end.price > wa.start.price)
    )
    if not b_exceeds_a_start:
        return "regular"

    c_reaches_a_end = (wc.end.price >= wa.end.price) if is_up else (wc.end.price <= wa.end.price)
    return "expanded" if c_reaches_a_end else "running"


__all__ = [
    "APPLIED_RULES",
    "FLAT_LEG_COUNT",
    "FLAT_MAX_B_RETRACEMENT",
    "REGULAR_FLAT_MAX_B_RETRACEMENT",
    "REGULAR_FLAT_MIN_B_RETRACEMENT",
    "FlatKind",
    "classify_flat",
    "is_flat",
]
