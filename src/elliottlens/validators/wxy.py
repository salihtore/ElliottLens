"""Double/triple corrective combination validator implementing R-WXY-1..3 and R-MEAS-1."""

from __future__ import annotations

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import Result, StructureKind, Wave

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_WXY_1,
    RuleId.R_WXY_2,
    RuleId.R_WXY_3,
)

DOUBLE_COMBINATION_LEG_COUNT: int = 3
TRIPLE_COMBINATION_LEG_COUNT: int = 5
VALID_WXY_LEG_COUNTS: frozenset[int] = frozenset(
    {
        DOUBLE_COMBINATION_LEG_COUNT,
        TRIPLE_COMBINATION_LEG_COUNT,
    }
)
SIMPLE_CORRECTIONS: frozenset[StructureKind] = frozenset(
    {
        StructureKind.ZIGZAG,
        StructureKind.FLAT,
    }
)
# R-WXY-2 / R-TRI-2: only the final component (Y of W-X-Y, Z of W-X-Y-X-Z) may be a triangle.
FINAL_COMPONENT_CORRECTIONS: frozenset[StructureKind] = SIMPLE_CORRECTIONS | {
    StructureKind.TRIANGLE
}


def is_wxy(wave: Wave) -> Result:
    """Validate whether a candidate 3-leg (W-X-Y) or 5-leg (W-X-Y-X-Z) wave is a WXY combination.

    Implements:
        - ``R-WXY-1``: Double (W-X-Y) or triple (W-X-Y-X-Z) combination where every
          connector X wave is a corrective (3-wave) structure.
        - ``R-WXY-2``: W, Y (and Z for triple) must be simple corrections (zigzag, flat);
          a triangle is allowed only as the final component (Y of W-X-Y, Z of W-X-Y-X-Z).
        - ``R-WXY-3``: No connector X moves beyond the start of W (X retraces W by less than
          100%; exact equality is not a violation per ``R-MEAS-1``). W, Y (and Z) share
          one direction.

    Args:
        wave: Candidate ``Wave`` to validate.

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    violations: list[Violation] = []

    if len(wave) not in VALID_WXY_LEG_COUNTS:
        violations.append(
            Violation(
                RuleId.R_WXY_1,
                f"WXY combination requires {DOUBLE_COMBINATION_LEG_COUNT} (W-X-Y) or "
                f"{TRIPLE_COMBINATION_LEG_COUNT} (W-X-Y-X-Z) legs, got {len(wave)}",
            )
        )
        return Result.from_violations(violations)

    labels = ("W", "X", "Y") if len(wave) == DOUBLE_COMBINATION_LEG_COUNT else (
        "W",
        "X1",
        "Y",
        "X2",
        "Z",
    )

    for idx, (label, leg) in enumerate(zip(labels, wave.legs, strict=True)):
        if idx % 2 == 1:
            # Connector wave X (R-WXY-1)
            if not leg.is_corrective_structure:
                violations.append(
                    Violation(
                        RuleId.R_WXY_1,
                        f"Connector wave {label} must be corrective (3-wave), "
                        f"got {leg.structure.value}",
                    )
                )
        else:
            # Actionary corrective wave W, Y, or Z (R-WXY-2)
            final = idx == len(wave) - 1
            allowed = FINAL_COMPONENT_CORRECTIONS if final else SIMPLE_CORRECTIONS
            if leg.structure not in allowed:
                kinds = "zigzag, flat, or triangle" if final else "zigzag or flat"
                violations.append(
                    Violation(
                        RuleId.R_WXY_2,
                        f"Wave {label} must be a simple correction ({kinds}), "
                        f"got {leg.structure.value}",
                    )
                )

    # R-WXY-3: price relation, not only labels.
    w_leg = wave.legs[0]
    w_up = w_leg.direction == "up"
    w_start = w_leg.start.price
    for idx, (label, leg) in enumerate(zip(labels, wave.legs, strict=True)):
        if idx % 2 == 1:
            beyond = leg.end.price < w_start if w_up else leg.end.price > w_start
            if beyond:
                violations.append(
                    Violation(
                        RuleId.R_WXY_3,
                        f"Connector wave {label} end ({leg.end.price}) moved beyond "
                        f"Wave W start ({w_start})",
                    )
                )
        elif leg.direction != w_leg.direction:
            violations.append(
                Violation(
                    RuleId.R_WXY_3,
                    f"Wave {label} must move in Wave W's direction ({w_leg.direction})",
                )
            )

    return Result.from_violations(violations)


__all__ = [
    "APPLIED_RULES",
    "DOUBLE_COMBINATION_LEG_COUNT",
    "FINAL_COMPONENT_CORRECTIONS",
    "SIMPLE_CORRECTIONS",
    "TRIPLE_COMBINATION_LEG_COUNT",
    "is_wxy",
]
