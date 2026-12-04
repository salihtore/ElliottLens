"""Diagonal wave validator implementing R-DIA-1..6 and R-MEAS-1."""

from __future__ import annotations

from typing import Literal

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import Result, StructureKind, Wave, WavePosition

DiagonalKind = Literal["leading", "ending"]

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
ALLOWED_ZIGZAG_DERIVATIVES: frozenset[StructureKind] = frozenset(
    {
        StructureKind.ZIGZAG,
        StructureKind.WXY,
        StructureKind.CORRECTIVE,
    }
)
ALLOWED_ENDING_POSITIONS: frozenset[WavePosition] = frozenset(
    {
        WavePosition.WAVE_1,  # R-DIA-5: ending diagonal can also be Wave 1
        WavePosition.WAVE_5,
        WavePosition.WAVE_C,
    }
)
ALLOWED_LEADING_POSITIONS: frozenset[WavePosition] = frozenset(
    {
        WavePosition.WAVE_1,
        WavePosition.WAVE_A,
    }
)


def _resolve_kind(wave: Wave, kind: DiagonalKind | None) -> DiagonalKind:
    if kind is not None:
        return kind
    if wave.structure is StructureKind.LEADING_DIAGONAL:
        return "leading"
    return "ending"


def is_diagonal(wave: Wave, *, kind: DiagonalKind | None = None) -> Result:
    """Validate whether a candidate 5-leg wave satisfies Elliott diagonal rules.

    Implements:
        - ``R-MEAS-1``: Exact wick comparisons, zero tolerance; exact equality is not a violation.
        - ``R-DIA-1``: Wave 4 may overlap Wave 1; Wave 3 cannot be the shortest of Waves 1, 3, 5.
        - ``R-DIA-2``: Ending diagonal has 3-3-3-3-3 internal structure and forms a
          contracting or expanding wedge (non-parallel progressive trendlines).
        - ``R-DIA-3``: Leading diagonal has 5-3-5-3-5 or 3-3-3-3-3 internal structure.
        - ``R-DIA-4``: Waves 2 and 4 cannot be FLAT (must be zigzag or zigzag derivative).
        - ``R-DIA-5``: Ending diagonal is allowed as Wave 1 (as well as Wave 5 or C).
        - ``R-DIA-6``: Wave 2 cannot exceed Wave 1 start.

    Args:
        wave: Candidate ``Wave`` to validate.
        kind: Explicit ``"leading"`` or ``"ending"``. If omitted, inferred from
            ``wave.structure`` (defaulting to ``"ending"``).

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    resolved = _resolve_kind(wave, kind)
    violations: list[Violation] = []

    if len(wave) != DIAGONAL_LEG_COUNT:
        rule = RuleId.R_DIA_2 if resolved == "ending" else RuleId.R_DIA_3
        violations.append(
            Violation(
                rule,
                f"{resolved.capitalize()} diagonal requires {DIAGONAL_LEG_COUNT} legs, "
                f"got {len(wave)}",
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

    # Wedge geometry check (trendlines 1->3 and 2->4 must progress in trend direction
    # and be non-parallel: contracting or expanding).
    slope_13 = (w3.end.price - w1.end.price) / (w3.end.index - w1.end.index)
    slope_24 = (w4.end.price - w2.end.price) / (w4.end.index - w2.end.index)
    progressive = (slope_13 > 0 and slope_24 > 0) if is_up else (slope_13 < 0 and slope_24 < 0)
    is_wedge = progressive and slope_13 != slope_24

    if resolved == "ending":
        # R-DIA-2: Ending diagonal must be 3-3-3-3-3 and form a contracting/expanding wedge.
        for label, leg in (("1", w1), ("3", w3), ("5", w5)):
            if not leg.is_corrective_structure:
                violations.append(
                    Violation(
                        RuleId.R_DIA_2,
                        f"Ending diagonal Wave {label} must be corrective (3-wave), "
                        f"got {leg.structure.value}",
                    )
                )
        if not is_wedge:
            violations.append(
                Violation(
                    RuleId.R_DIA_2,
                    f"Ending diagonal trendlines must form a contracting or expanding wedge "
                    f"(slope_13={slope_13:.6f}, slope_24={slope_24:.6f})",
                )
            )
        # R-DIA-5: Ending diagonal allowed in Wave 1, Wave 5, or Wave C.
        if wave.position is not None and wave.position not in ALLOWED_ENDING_POSITIONS:
            violations.append(
                Violation(
                    RuleId.R_DIA_5,
                    f"Ending diagonal is not allowed in position {wave.position.value}",
                )
            )
    else:
        # R-DIA-3: Leading diagonal must be 5-3-5-3-5 or 3-3-3-3-3.
        actionary = (w1, w3, w5)
        all_motive = all(leg.is_motive_structure for leg in actionary)
        all_corrective = all(leg.is_corrective_structure for leg in actionary)
        if not (all_motive or all_corrective):
            got = ", ".join(leg.structure.value for leg in actionary)
            violations.append(
                Violation(
                    RuleId.R_DIA_3,
                    f"Leading diagonal Waves 1, 3, 5 must be all 5-wave or all 3-wave, got ({got})",
                )
            )
        if not is_wedge:
            violations.append(
                Violation(
                    RuleId.R_DIA_3,
                    f"Leading diagonal trendlines must form a contracting or expanding wedge "
                    f"(slope_13={slope_13:.6f}, slope_24={slope_24:.6f})",
                )
            )
        if wave.position is not None and wave.position not in ALLOWED_LEADING_POSITIONS:
            violations.append(
                Violation(
                    RuleId.R_DIA_3,
                    f"Leading diagonal is not allowed in position {wave.position.value}",
                )
            )

    return Result.from_violations(violations)


__all__ = ["APPLIED_RULES", "DIAGONAL_LEG_COUNT", "DiagonalKind", "is_diagonal"]
