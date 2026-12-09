"""Fractal consistency checker implementing R-FRC-1..3."""

from __future__ import annotations

from itertools import pairwise
from typing import Literal

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import Leg, Result, StructureKind, Wave

FractalClass = Literal["motive", "corrective", "uncertain"]

APPLIED_RULES: tuple[RuleId, ...] = (RuleId.R_FRC_1, RuleId.R_FRC_2, RuleId.R_FRC_3)

MOTIVE_SUBWAVE_COUNT: int = 5
CORRECTIVE_THREE_COUNT: int = 3
TRIANGLE_SUBWAVE_COUNT: int = 5
# R-WXY-1 / R-WXY-5: W-X-Y has 3 components, W-X-Y-XX-Z has 5.
WXY_SUBWAVE_COUNTS: frozenset[int] = frozenset({3})
WXYXZ_SUBWAVE_COUNTS: frozenset[int] = frozenset({5})


def _subwaves_span_leg(leg: Leg) -> bool:
    if not leg.subwaves:
        return False
    if leg.subwaves[0].start != leg.start or leg.subwaves[-1].end != leg.end:
        return False
    for prev, curr in pairwise(leg.subwaves):
        if prev.end != curr.start or prev.direction == curr.direction:
            return False
    return True


def _expected_corrective_counts(structure: StructureKind) -> frozenset[int]:
    if structure is StructureKind.TRIANGLE:
        return frozenset({TRIANGLE_SUBWAVE_COUNT})
    if structure is StructureKind.WXY:
        return WXY_SUBWAVE_COUNTS
    if structure is StructureKind.WXYXZ:
        return WXYXZ_SUBWAVE_COUNTS
    return frozenset({CORRECTIVE_THREE_COUNT})


def classify_leg_fractal(leg: Leg) -> FractalClass:
    """Classify a leg as ``'motive'``, ``'corrective'``, or ``'uncertain'`` from internal structure.

    Implements:
        - ``R-FRC-1``: 5 verified subwaves -> motive (unless explicitly a 5-leg triangle/WXYXZ
          corrective pattern); 3 verified subwaves -> corrective.
        - ``R-FRC-2``: When subwaves are unavailable but ``geometric_three`` is True -> corrective.
        - ``R-FRC-3``: When internal structure is unverified and not geometrically 3-wave ->
          ``'uncertain'`` (never promoted to motive).
        - ``R-FRC-5``: sub-waves verified on the lower timeframe (``lower_subwave_count``)
          count like verified ``subwaves``.

    Args:
        leg: Candidate ``Leg`` to classify.

    Returns:
        ``'motive'``, ``'corrective'``, or ``'uncertain'``.
    """
    if leg.subwaves or leg.lower_subwave_count:
        if leg.subwaves and not _subwaves_span_leg(leg):
            return "uncertain"
        count = len(leg.subwaves) or leg.lower_subwave_count
        if count == CORRECTIVE_THREE_COUNT:
            return "corrective"
        if count == MOTIVE_SUBWAVE_COUNT:
            if leg.structure in (StructureKind.TRIANGLE, StructureKind.WXYXZ):
                return "corrective"
            return "motive"
        return "uncertain"

    if leg.geometric_three:
        return "corrective"
    return "uncertain"


def check_leg_fractal(leg: Leg) -> Result:
    """Verify that a leg's claimed ``structure`` is fractally consistent with its internal count.

    Implements:
        - ``R-FRC-1``: Motive leg must subdivide into 5 subwaves; simple corrective leg into 3
          (triangle into 5, WXY into 3, WXYXZ into 5). Catches labeling a 3-wave leg as 5-wave motive.
        - ``R-FRC-2``: Geometrically 3-wave legs with unclear subwaves are corrective and
          cannot be labeled motive.
        - ``R-FRC-3``: Legs without verified internal structure cannot be labeled as 5-wave
          motive (must remain ``UNKNOWN`` / uncertain).

    Args:
        leg: Candidate ``Leg`` to check.

    Returns:
        ``Result.ok()`` if fractally consistent, else ``Result.fail(...)`` with every violation.
    """
    violations: list[Violation] = []

    if leg.structure is StructureKind.UNKNOWN:
        return Result.ok()

    if leg.lower_subwave_count and not leg.subwaves:
        # R-FRC-5: the lower timeframe parse verified (and fractally checked) the sub-waves;
        # their number must still match the claimed structure (R-FRC-1).
        expected = (
            frozenset({MOTIVE_SUBWAVE_COUNT})
            if leg.is_motive_structure
            else _expected_corrective_counts(leg.structure)
        )
        if leg.lower_subwave_count in expected:
            return Result.ok()
        return Result.from_violations(
            [
                Violation(
                    RuleId.R_FRC_1,
                    f"Leg ({leg.structure.value}) verified on the lower timeframe (R-FRC-5) "
                    f"has {leg.lower_subwave_count} subwaves, expected "
                    f"{' or '.join(str(c) for c in sorted(expected))}",
                )
            ]
        )

    if leg.is_motive_structure:
        if not leg.subwaves:
            if leg.geometric_three:
                violations.append(
                    Violation(
                        RuleId.R_FRC_2,
                        f"Leg is geometrically 3-wave and must be corrective, "
                        f"cannot be labeled {leg.structure.value}",
                    )
                )
            else:
                violations.append(
                    Violation(
                        RuleId.R_FRC_3,
                        f"Leg lacks verified internal subwaves and cannot be labeled "
                        f"5-wave ({leg.structure.value}); result is uncertain",
                    )
                )
            return Result.from_violations(violations)

        if len(leg.subwaves) != MOTIVE_SUBWAVE_COUNT:
            violations.append(
                Violation(
                    RuleId.R_FRC_1,
                    f"Motive leg ({leg.structure.value}) requires {MOTIVE_SUBWAVE_COUNT} "
                    f"subwaves, got {len(leg.subwaves)}",
                )
            )
        if not _subwaves_span_leg(leg):
            violations.append(
                Violation(
                    RuleId.R_FRC_1,
                    "Subwaves do not continuously span the parent leg's start and end pivots",
                )
            )
        return Result.from_violations(violations)

    # Corrective structure checks
    if not leg.subwaves:
        if leg.geometric_three:
            return Result.ok()
        violations.append(
            Violation(
                RuleId.R_FRC_3,
                f"Corrective leg ({leg.structure.value}) has neither verified subwaves "
                f"nor geometric_three confirmation",
            )
        )
        return Result.from_violations(violations)

    expected = _expected_corrective_counts(leg.structure)
    if len(leg.subwaves) not in expected:
        allowed_text = " or ".join(str(c) for c in sorted(expected))
        violations.append(
            Violation(
                RuleId.R_FRC_1,
                f"Corrective leg ({leg.structure.value}) requires {allowed_text} subwaves, "
                f"got {len(leg.subwaves)}",
            )
        )
    if not _subwaves_span_leg(leg):
        violations.append(
            Violation(
                RuleId.R_FRC_1,
                "Subwaves do not continuously span the parent leg's start and end pivots",
            )
        )
    return Result.from_violations(violations)


def check_wave_fractal(wave: Wave) -> Result:
    """Recursively verify fractal consistency for every leg in a ``Wave``."""
    violations: list[Violation] = []

    def _inspect_leg(leg: Leg, path: str) -> None:
        leg_result = check_leg_fractal(leg)
        for violation in leg_result.violations:
            violations.append(
                Violation(
                    violation.rule_id,
                    f"Leg {path}: {violation.message}",
                )
            )
        for sub_idx, sub_leg in enumerate(leg.subwaves, start=1):
            if sub_leg.structure is not StructureKind.UNKNOWN or sub_leg.subwaves:
                _inspect_leg(sub_leg, f"{path}.{sub_idx}")

    for idx, leg in enumerate(wave.legs, start=1):
        _inspect_leg(leg, str(idx))

    return Result.from_violations(violations)


__all__ = [
    "APPLIED_RULES",
    "FractalClass",
    "check_leg_fractal",
    "check_wave_fractal",
    "classify_leg_fractal",
]
