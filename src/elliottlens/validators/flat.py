"""Flat corrective wave validator implementing R-FLT-1..3 and R-MEAS-1/2.

The invalidation level of a flat (R-FLT-4) is computed in ``parser.invalidation``.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.measure import exact_length
from elliottlens.validators.types import Result, StructureKind, Wave

FlatKind = Literal["regular", "expanded", "running"]

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_MEAS_2,
    RuleId.R_FLT_1,
    RuleId.R_FLT_2,
    RuleId.R_FLT_3,
)

FLAT_LEG_COUNT: int = 3
# Limits are decimals compared with exact lengths, so B/A = limit is never rounded away.
MIN_B_RETRACEMENT = Decimal("0.786")  # R-FLT-2: B/A below it is no flat
REGULAR_FLAT_MAX_B_RETRACEMENT = Decimal("1.0")  # R-FLT-2: up to it regular, above it running
EXPANDED_FLAT_MIN_B_RETRACEMENT = Decimal("1.236")  # R-FLT-3: from it on expanded; no maximum

ALLOWED_C_STRUCTURES: frozenset[StructureKind] = frozenset(
    {
        StructureKind.IMPULSE,
        StructureKind.DIAGONAL,  # R-DIA-5: a diagonal may be wave C
    }
)
# Rule that defines each kind's B/A range.
_KIND_RULES: dict[FlatKind, RuleId] = {
    "regular": RuleId.R_FLT_2,
    "running": RuleId.R_FLT_3,
    "expanded": RuleId.R_FLT_3,
}


def flat_kind(a_start: float, a_end: float, b_end: float) -> FlatKind | None:
    """R-FLT-2, R-FLT-3: the flat kind named by B/A alone; ``None`` below the minimum.

    B starts at A's end. The comparison is exact on the decimal prices (R-MEAS-1).
    """
    a, b = exact_length(a_start, a_end), exact_length(a_end, b_end)
    if b < MIN_B_RETRACEMENT * a:
        return None
    if b <= REGULAR_FLAT_MAX_B_RETRACEMENT * a:
        return "regular"
    if b < EXPANDED_FLAT_MIN_B_RETRACEMENT * a:
        return "running"
    return "expanded"


def is_flat(wave: Wave, *, kind: FlatKind | None = None) -> Result:
    """Validate whether a candidate 3-leg wave satisfies Elliott flat rules.

    Implements:
        - ``R-MEAS-1``/``R-MEAS-2``: END pivot prices, zero tolerance; equality is no violation.
        - ``R-FLT-1``: 3-3-5 internal structure; A and B corrective but no triangle and no
          triangle-ended combo, C an impulse or diagonal.
        - ``R-FLT-2``: B retraces at least 0.786 of A; up to 1.0 the flat is regular. Below 0.80
          only its score drops (G-FLT-4, ``scoring.flat``).
        - ``R-FLT-3``: 1.0 < B/A < 1.236 running, B/A >= 1.236 expanded; no upper limit.

    Args:
        wave: Candidate ``Wave`` to validate.
        kind: Optional flat subtype (``"regular"``, ``"expanded"``, ``"running"``).
            When omitted, any valid flat subtype passes.

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    if len(wave) != FLAT_LEG_COUNT:
        return Result.fail(
            Violation(
                RuleId.R_FLT_1,
                f"Flat requires exactly {FLAT_LEG_COUNT} legs (A-B-C), got {len(wave)}",
            )
        )
    violations: list[Violation] = []
    wa, wb, wc = wave.legs

    for label, leg in (("A", wa), ("B", wb)):
        if not leg.is_corrective_structure:
            violations.append(
                Violation(
                    RuleId.R_FLT_1,
                    f"Flat Wave {label} must be corrective (3-wave), got {leg.structure.value}",
                )
            )
        elif leg.is_triangle_like:
            violations.append(
                Violation(
                    RuleId.R_FLT_1,
                    f"Flat Wave {label} may not be a triangle or a triangle-ended combo, "
                    f"got {leg.structure.value}",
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
    found = flat_kind(wa.start.price, wa.end.price, wb.end.price)
    if found is None:
        violations.append(
            Violation(
                RuleId.R_FLT_2,
                f"Flat Wave B retracement ({b_ratio:.4f}) is below minimum "
                f"{MIN_B_RETRACEMENT:.3f}",
            )
        )
    elif kind is not None and found != kind:
        violations.append(
            Violation(
                _KIND_RULES[kind],
                f"Flat Wave B retracement ({b_ratio:.4f}) makes the flat {found}, not {kind}",
            )
        )
    return Result.from_violations(violations)


def classify_flat(wave: Wave) -> FlatKind | None:
    """Classify a valid flat wave as ``'regular'``, ``'expanded'``, or ``'running'``.

    Returns ``None`` if the wave is not a valid flat.
    """
    if not is_flat(wave).valid:
        return None
    wa, wb, _ = wave.legs
    return flat_kind(wa.start.price, wa.end.price, wb.end.price)


__all__ = [
    "APPLIED_RULES",
    "EXPANDED_FLAT_MIN_B_RETRACEMENT",
    "FLAT_LEG_COUNT",
    "MIN_B_RETRACEMENT",
    "REGULAR_FLAT_MAX_B_RETRACEMENT",
    "FlatKind",
    "classify_flat",
    "flat_kind",
    "is_flat",
]
