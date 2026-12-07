"""Quality report building blocks (P11.4): golden #1 agreement, verification, diagnostics.

Everything here is pure and deterministic; file I/O lives in ``scripts/quality_report.py``.
Nothing in this module feeds the score or the ranking (reporting only).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from elliottlens.parser.decision import analyze_pivots
from elliottlens.parser.recursive import RuleRejectionStat, WaveNode, same_bar_high_low_bars
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.scoring.ranking import rank_counts
from elliottlens.validators.types import StructureKind, WavePosition

# R-FRC-3 / R-FRC-4: verified vs base-degree (unverified) legs; R-PIV-6: no verification
# through an outside bar; R-DEC-6: #1 is the ranked head.
APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_FRC_3,
    RuleId.R_FRC_4,
    RuleId.R_PIV_6,
    RuleId.R_DEC_6,
)

DEFAULT_TOP_REJECTIONS: int = 5
# Golden scenario layout (same as tests/test_golden_counts.py): one pivot every 5 bars.
GOLDEN_BAR_STEP: int = 5
GOLDEN_SCALE: int = 5
GOLDEN_T0: datetime = datetime(2025, 1, 1, tzinfo=UTC)
MIN_RANGE_PIVOTS: int = 4


@dataclass(frozen=True, slots=True)
class VerificationSummary:
    """Verified vs unverified legs of one count tree (every node below the root is a leg).

    P14.3: an unverified leaf is *out of budget* when its span still has interior pivots on
    some scale (no R-PIV-6 outside bar in the span there): the tree stops at it (max_depth),
    so its verification was never attempted. Such legs leave the denominator. Every other
    unverified leg failed verification ("doğrulanamadı": no interior pivot on any scale,
    R-FRC-4 base degree, or only through an outside bar, R-PIV-6).

    Attributes:
        verified_legs: Legs whose internal structure was verified (R-FRC-4).
        total_legs: All legs at every degree below the root.
        out_of_budget_legs: Unverified leaves never attempted (depth budget).
        ratio: ``verified_legs / (total_legs - out_of_budget_legs)`` (``0.0`` when empty).
        by_degree: ``(relative_depth, verified, total)`` per depth, depth 1 = root's children.
        out_of_budget_by_degree: ``(relative_depth, out_of_budget)`` per depth.
    """

    verified_legs: int
    total_legs: int
    ratio: float
    by_degree: tuple[tuple[int, int, int], ...]
    out_of_budget_legs: int = 0
    out_of_budget_by_degree: tuple[tuple[int, int], ...] = ()

    @property
    def failed_legs(self) -> int:
        """Unverified legs whose verification was attempted and failed."""
        return self.total_legs - self.verified_legs - self.out_of_budget_legs


def _has_clean_interior(
    start: int, end: int, pivots_by_scale: Mapping[int, Sequence[Pivot]]
) -> bool:
    """True when some scale has both endpoints, an interior pivot and no outside bar (R-PIV-6)."""
    lo, hi = min(start, end), max(start, end)
    for pivots in pivots_by_scale.values():
        bars = {p.index for p in pivots}
        if start not in bars or end not in bars:
            continue
        span = [p for p in pivots if lo <= p.index <= hi]
        if not any(lo < p.index < hi for p in span):
            continue
        outside = same_bar_high_low_bars(pivots)
        if any(p.index in outside for p in span):
            continue
        return True
    return False


def verification_summary(
    node: WaveNode, pivots_by_scale: Mapping[int, Sequence[Pivot]] | None = None
) -> VerificationSummary:
    """Count verified, failed and out-of-budget legs at every depth (reporting only).

    Args:
        node: Count tree root.
        pivots_by_scale: Count and verification scales. Without them no leaf can be shown to
            be out of budget and every unverified leg counts as failed.
    """
    per_depth: dict[int, list[int]] = {}
    stack: list[tuple[WaveNode, int]] = [(child, 1) for child in node.children]
    while stack:
        current, depth = stack.pop()
        bucket = per_depth.setdefault(depth, [0, 0, 0])
        bucket[1] += 1
        if current.verified:
            bucket[0] += 1
        elif (
            not current.children
            and pivots_by_scale is not None
            and _has_clean_interior(
                current.start_pivot_index, current.end_pivot_index, pivots_by_scale
            )
        ):
            bucket[2] += 1
        stack.extend((child, depth + 1) for child in current.children)
    verified = sum(v for v, _, _ in per_depth.values())
    total = sum(t for _, t, _ in per_depth.values())
    out_of_budget = sum(o for _, _, o in per_depth.values())
    attempted = total - out_of_budget
    return VerificationSummary(
        verified_legs=verified,
        total_legs=total,
        ratio=verified / attempted if attempted else 0.0,
        by_degree=tuple((d, per_depth[d][0], per_depth[d][1]) for d in sorted(per_depth)),
        out_of_budget_legs=out_of_budget,
        out_of_budget_by_degree=tuple((d, per_depth[d][2]) for d in sorted(per_depth)),
    )


def verified_ratio(
    node: WaveNode, pivots_by_scale: Mapping[int, Sequence[Pivot]] | None = None
) -> float:
    """Verified legs / attempted legs of ``node``'s tree (P14.3; not part of the score)."""
    return verification_summary(node, pivots_by_scale).ratio


def pivot_agreement(expected_bars: Sequence[int], actual_bars: Sequence[int]) -> float:
    """Jaccard agreement of two boundary-pivot bar sets (``1.0`` when both are empty)."""
    expected, actual = set(expected_bars), set(actual_bars)
    union = expected | actual
    if not union:
        return 1.0
    return len(expected & actual) / len(union)


@dataclass(frozen=True, slots=True)
class GoldenCaseResult:
    """Automatic #1 count compared with one hand-verified golden scenario."""

    case_id: str
    expected_status: str
    status: str
    required_structures: tuple[str, ...]
    top_structure: str | None
    structure_match: bool
    agreement: float
    verified_ratio: float | None


def golden_pivots(prices: Sequence[float]) -> tuple[Pivot, ...]:
    """Build the alternating pivot sequence of a golden scenario (one pivot per 5 bars)."""
    up = prices[1] > prices[0]
    first, second = ("L", "H") if up else ("H", "L")
    return tuple(
        Pivot(
            index=i * GOLDEN_BAR_STEP,
            timestamp=GOLDEN_T0 + timedelta(minutes=GOLDEN_BAR_STEP * 5 * i),
            price=float(p),
            kind=first if i % 2 == 0 else second,  # type: ignore[arg-type]
            scale=GOLDEN_SCALE,
        )
        for i, p in enumerate(prices)
    )


def _major_bars(prices: Sequence[float], majors: Sequence[float]) -> tuple[int, ...]:
    bars: list[int] = []
    pos = 0
    for major in majors:
        while prices[pos] != major:
            pos += 1
        bars.append(pos * GOLDEN_BAR_STEP)
    return tuple(bars)


def evaluate_golden_case(case: Mapping[str, Any]) -> GoldenCaseResult:
    """Run the parser + ranking on one golden scenario and compare #1 with its majors."""
    prices = [float(p) for p in case["prices"]]
    required = tuple(str(s) for s in case["required_structures"])
    pivots = golden_pivots(prices) if len(prices) >= 2 else ()
    position = WavePosition(case["position"]) if case.get("position") is not None else None
    outcome = analyze_pivots(pivots, max_depth=int(case["max_depth"]), position=position)
    ranking = rank_counts(outcome, pivots, top_k=1)
    top = ranking.ranked_counts[0].count if ranking.ranked_counts else None
    if case["expected_status"] == "counted":
        majors = _major_bars(prices, case.get("majors") or ())
        agreement = pivot_agreement(majors, top.pivot_indices) if top is not None else 0.0
        # R-DIA-2: old diagonal names in the golden file are aliases of ``diagonal``.
        match = top is not None and top.structure in {StructureKind(r) for r in required}
    else:
        agreement = 1.0 if top is None else 0.0
        match = top is None
    return GoldenCaseResult(
        case_id=str(case["id"]),
        expected_status=str(case["expected_status"]),
        status=outcome.status,
        required_structures=required,
        top_structure=top.structure.value if top is not None else None,
        structure_match=match,
        agreement=agreement,
        verified_ratio=verified_ratio(top) if top is not None else None,
    )


def evaluate_golden_cases(cases: Sequence[Mapping[str, Any]]) -> tuple[GoldenCaseResult, ...]:
    """Evaluate every golden scenario in order."""
    return tuple(evaluate_golden_case(case) for case in cases)


def render_golden_section(results: Sequence[GoldenCaseResult]) -> str:
    """Render the golden agreement table (and the P10.6 status) as Markdown."""
    lines = [
        "## Altın sayımlar: otomatik #1 uyumu (P11.4, P10.6 devri)",
        "",
        (
            "Uyum = elle doğrulanmış ana pivot barları ile #1 sayımın üst derece pivot "
            "barlarının Jaccard oranı. Sayım beklenmeyen senaryoda #1 yoksa uyum 1,0."
        ),
        "",
        "| senaryo | beklenen | #1 yapı | yapı uyumu | pivot uyumu | verified_ratio |",
        "|---|---|---|---|---|---|",
    ]
    for r in results:
        expected = ", ".join(r.required_structures) or r.expected_status
        ratio = "—" if r.verified_ratio is None else f"{r.verified_ratio:.2f}"
        lines.append(
            f"| {r.case_id} | {expected} | {r.top_structure or '—'} | "
            f"{'evet' if r.structure_match else 'HAYIR'} | {r.agreement:.2f} | {ratio} |"
        )
    mean = sum(r.agreement for r in results) / len(results) if results else 0.0
    lines += [
        "",
        f"Ortalama pivot uyumu: {mean:.2f} ({len(results)} senaryo).",
        "",
        (
            "**P10.6 (devredildi):** İnsan tarafından doğrulanmış gerçek XRP (C) 5 dk sayımı "
            "hâlâ yok (kullanıcı mevcut üç onaylı etiketi güvenilir bulmadı). Gerçek veri için "
            "altın uyum ölçülemez; yukarıdaki tablo yalnızca sentetik, elle doğrulanmış "
            "senaryoları kapsar. Gerçek bir referans sayım `tests/golden/` içine eklendiğinde "
            "aynı ölçü uygulanır."
        ),
    ]
    return "\n".join(lines)


@dataclass(frozen=True, slots=True)
class RangeDiagnostic:
    """Why one pivot range (start bar -> last pivot of a scale) did or did not count."""

    scale: int
    start_bar: int
    end_bar: int
    pivot_count: int
    attempted_groupings: int
    valid_counts: int
    top_rejections: tuple[RuleRejectionStat, ...]


def diagnose_range(
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    scale: int,
    start_bar: int,
    max_depth: int,
    top_n: int = DEFAULT_TOP_REJECTIONS,
) -> RangeDiagnostic | None:
    """Parse the range from ``start_bar`` to the last pivot of ``scale`` and explain it.

    Uses the same decision procedure as the analysis (finer scales verify atomic legs,
    R-FRC-4). Rejections are counted over every grouping attempted inside the range.

    Returns:
        ``None`` when ``start_bar`` is not a pivot of ``scale``.
    """
    pivots = tuple(pivots_by_scale[scale])
    positions = [i for i, p in enumerate(pivots) if p.index == start_bar]
    if not positions:
        return None
    span = pivots[positions[0] :]
    finer = tuple(
        tuple(pivots_by_scale[s]) for s in sorted(pivots_by_scale, reverse=True) if s < scale
    )
    outcome = analyze_pivots(span, mode="full", max_depth=max_depth, sub_scales=finer)
    top = tuple(
        sorted(outcome.rejected_by_rule, key=lambda r: (-r.count, r.rule_id.value))[:top_n]
    )
    return RangeDiagnostic(
        scale=scale,
        start_bar=start_bar,
        end_bar=span[-1].index,
        pivot_count=len(span),
        attempted_groupings=outcome.attempted_groupings,
        valid_counts=len(outcome.counts),
        top_rejections=top,
    )


def diagnose_recent_ranges(
    pivots_by_scale: Mapping[int, Sequence[Pivot]],
    *,
    max_depth: int,
    top_n: int = DEFAULT_TOP_REJECTIONS,
) -> tuple[RangeDiagnostic, ...]:
    """Diagnose every ``recent`` range (each start pivot -> last pivot) of every scale."""
    result: list[RangeDiagnostic] = []
    for scale in sorted(pivots_by_scale):
        pivots = tuple(pivots_by_scale[scale])
        for start in pivots[: max(len(pivots) - MIN_RANGE_PIVOTS + 1, 0)]:
            diag = diagnose_range(
                pivots_by_scale, scale=scale, start_bar=start.index, max_depth=max_depth,
                top_n=top_n,
            )
            if diag is not None:
                result.append(diag)
    return tuple(result)


__all__ = [
    "APPLIED_RULES",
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
