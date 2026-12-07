"""Quality reporting (P11.4): golden agreement, leg verification ratio, range diagnostics."""

from __future__ import annotations

from elliottlens.quality.report import (
    GoldenCaseResult,
    RangeDiagnostic,
    VerificationSummary,
    diagnose_range,
    diagnose_recent_ranges,
    evaluate_golden_case,
    evaluate_golden_cases,
    golden_pivots,
    pivot_agreement,
    render_golden_section,
    verification_summary,
    verified_ratio,
)

__all__ = [
    "GoldenCaseResult",
    "RangeDiagnostic",
    "VerificationSummary",
    "diagnose_range",
    "diagnose_recent_ranges",
    "evaluate_golden_case",
    "evaluate_golden_cases",
    "golden_pivots",
    "pivot_agreement",
    "render_golden_section",
    "verification_summary",
    "verified_ratio",
]
