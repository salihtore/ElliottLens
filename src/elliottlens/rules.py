"""Rule and guideline identifier contract and violation type aligned with docs/elliott_rules.md."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class RuleId(StrEnum):
    """Canonical Elliott Wave rule identifiers from docs/elliott_rules.md."""

    # 1. Measurement and pivots
    R_MEAS_1 = "R-MEAS-1"
    R_MEAS_2 = "R-MEAS-2"
    R_UC_5 = "R-UC-5"
    R_PIV_1 = "R-PIV-1"
    R_PIV_2 = "R-PIV-2"
    R_PIV_3 = "R-PIV-3"
    R_PIV_4 = "R-PIV-4"
    R_PIV_5 = "R-PIV-5"
    R_PIV_6 = "R-PIV-6"

    # 2. Impulse
    R_IMP_1 = "R-IMP-1"
    R_IMP_2 = "R-IMP-2"
    R_IMP_3 = "R-IMP-3"
    R_IMP_4 = "R-IMP-4"

    # 3. Diagonal
    R_DIA_1 = "R-DIA-1"
    R_DIA_2 = "R-DIA-2"
    R_DIA_3 = "R-DIA-3"
    R_DIA_4 = "R-DIA-4"
    R_DIA_5 = "R-DIA-5"
    R_DIA_6 = "R-DIA-6"
    R_DIA_7 = "R-DIA-7"
    R_DIA_8 = "R-DIA-8"
    R_DIA_9 = "R-DIA-9"

    # 4. Corrections
    R_ZZ_1 = "R-ZZ-1"
    R_ZZ_2 = "R-ZZ-2"
    R_ZZ_3 = "R-ZZ-3"
    R_FLT_1 = "R-FLT-1"
    R_FLT_2 = "R-FLT-2"
    R_FLT_3 = "R-FLT-3"
    R_FLT_4 = "R-FLT-4"
    R_TRI_1 = "R-TRI-1"
    R_TRI_2 = "R-TRI-2"
    R_WXY_1 = "R-WXY-1"
    R_WXY_2 = "R-WXY-2"
    R_WXY_3 = "R-WXY-3"
    R_WXY_4 = "R-WXY-4"
    R_WXY_6 = "R-WXY-6"
    R_WXY_7 = "R-WXY-7"
    R_MZZ_1 = "R-MZZ-1"
    R_MZZ_2 = "R-MZZ-2"
    R_CMB_1 = "R-CMB-1"
    R_CMB_2 = "R-CMB-2"
    R_CMB_3 = "R-CMB-3"
    R_CMB_4 = "R-CMB-4"

    # 5. Fractal consistency
    R_FRC_1 = "R-FRC-1"
    R_FRC_2 = "R-FRC-2"
    R_FRC_3 = "R-FRC-3"
    R_FRC_4 = "R-FRC-4"
    R_FRC_5 = "R-FRC-5"

    # 6. Decision procedure
    R_DEC_1 = "R-DEC-1"
    R_DEC_2 = "R-DEC-2"
    R_DEC_3 = "R-DEC-3"
    R_DEC_4 = "R-DEC-4"
    R_DEC_5 = "R-DEC-5"
    R_DEC_6 = "R-DEC-6"
    R_DEC_7 = "R-DEC-7"
    R_DEC_8 = "R-DEC-8"


class GuidelineId(StrEnum):
    """Scoring guideline identifiers (section 7 of docs/elliott_rules.md; never violations)."""

    G_ALT_1 = "G-ALT-1"
    G_FIB_1 = "G-FIB-1"
    G_FIB_2 = "G-FIB-2"
    G_TIME_1 = "G-TIME-1"
    G_DIA_2 = "G-DIA-2"
    G_FLT_1 = "G-FLT-1"
    G_FLT_2 = "G-FLT-2"
    G_FLT_3 = "G-FLT-3"
    G_FLT_4 = "G-FLT-4"
    G_HRM_1 = "G-HRM-1"


@dataclass(frozen=True, slots=True)
class Violation:
    """A single rule violation produced by a validator.

    Attributes:
        rule_id: Canonical rule identifier from ``RuleId``.
        message: Human-readable explanation of why the rule was violated.
    """

    rule_id: RuleId
    message: str

    def __post_init__(self) -> None:
        if not isinstance(self.rule_id, RuleId):
            raise TypeError(f"rule_id must be a RuleId instance, got {type(self.rule_id).__name__}")
        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError("Violation message must be a non-empty string")

    def __str__(self) -> str:
        return f"{self.rule_id}: {self.message}"


__all__ = ["GuidelineId", "RuleId", "Violation"]
