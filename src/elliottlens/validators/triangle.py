"""Triangle corrective wave validator implementing R-TRI-1..2 and R-MEAS-1."""

from __future__ import annotations

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import Result, Wave, WavePosition

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_TRI_1,
    RuleId.R_TRI_2,
)

TRIANGLE_LEG_COUNT: int = 5
ALLOWED_TRIANGLE_POSITIONS: frozenset[WavePosition] = frozenset(
    {
        WavePosition.WAVE_4,
        WavePosition.WAVE_B,
        WavePosition.WAVE_X,
        # Last component of a combo; a non-final Y is rejected by is_complex (R-CMB-2).
        WavePosition.WAVE_Y,
        WavePosition.WAVE_Z,
    }
)


def is_triangle(wave: Wave, *, position: WavePosition | None = None) -> Result:
    """Validate whether a candidate 5-leg wave satisfies Elliott triangle rules.

    Implements:
        - ``R-MEAS-1``: Exact wick comparisons, zero tolerance; exact equality is not a violation.
        - ``R-TRI-1``: 3-3-3-3-3 (a-b-c-d-e) corrective legs with strictly converging
          A-C and B-D trendlines and Wave E contained within Wave C's boundary.
        - ``R-TRI-2``: Triangle is only allowed in Wave 4, B, X, or as the final component
          (Y/Z) of a W-X-Y(-X-Z); W may not be a triangle, and a wave whose position is unknown
          (e.g. an unanchored root) may not be a triangle. Whether a Y is the *final* component
          is checked by ``is_complex`` (R-CMB-2).

    Args:
        wave: Candidate ``Wave`` to validate.
        position: Optional override for ``wave.position``.

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    violations: list[Violation] = []

    effective_pos = position if position is not None else wave.position
    if effective_pos is None:
        violations.append(
            Violation(
                RuleId.R_TRI_2,
                "Triangle is not permitted where the wave position is unknown "
                "(only Wave 4, B, X, or final Y/Z)",
            )
        )
    elif effective_pos not in ALLOWED_TRIANGLE_POSITIONS:
        violations.append(
            Violation(
                RuleId.R_TRI_2,
                f"Triangle is only permitted in Wave 4, B, X, or final Y/Z; got position "
                f"{effective_pos.value}",
            )
        )

    if len(wave) != TRIANGLE_LEG_COUNT:
        violations.append(
            Violation(
                RuleId.R_TRI_1,
                f"Triangle requires exactly {TRIANGLE_LEG_COUNT} legs (A-B-C-D-E), got {len(wave)}",
            )
        )
        return Result.from_violations(violations)

    wa, wb, wc, wd, we = wave.legs
    labels = ("A", "B", "C", "D", "E")
    for label, leg in zip(labels, wave.legs, strict=True):
        if not leg.is_corrective_structure:
            violations.append(
                Violation(
                    RuleId.R_TRI_1,
                    f"Triangle Wave {label} must be corrective (3-wave), got {leg.structure.value}",
                )
            )

    slope_ac = (wc.end.price - wa.end.price) / (wc.end.index - wa.end.index)
    slope_bd = (wd.end.price - wb.end.price) / (wd.end.index - wb.end.index)

    if wa.direction == "down":
        # A, C, E are lows (lower trendline); B, D are highs (upper trendline).
        slope_upper = slope_bd
        slope_lower = slope_ac
        e_beyond_c = we.end.price < wc.end.price
    else:
        # A, C, E are highs (upper trendline); B, D are lows (lower trendline).
        slope_upper = slope_ac
        slope_lower = slope_bd
        e_beyond_c = we.end.price > wc.end.price

    if not (slope_upper < slope_lower):
        violations.append(
            Violation(
                RuleId.R_TRI_1,
                f"Triangle trendlines must strictly converge "
                f"(slope_upper={slope_upper:.6f}, slope_lower={slope_lower:.6f})",
            )
        )

    if e_beyond_c:
        violations.append(
            Violation(
                RuleId.R_TRI_1,
                f"Triangle Wave E end ({we.end.price}) broke beyond Wave C end ({wc.end.price})",
            )
        )

    return Result.from_violations(violations)


__all__ = ["ALLOWED_TRIANGLE_POSITIONS", "APPLIED_RULES", "TRIANGLE_LEG_COUNT", "is_triangle"]
