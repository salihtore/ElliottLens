"""Audit hand-made gold counts with the existing rules (P17.3).

Each gold count is turned into an ElliottLens pattern on its own candles and checked with
the existing validators (R-IMP, R-DIA, R-ZZ, R-FLT, R-TRI, R-WXY) and the fractal
verification (R-FRC-3, R-FRC-4 descent). Rules are never changed; pivots are never moved
(R-DEC-3): when a hand-made pivot is no pivot of any scale, that is reported, not fixed.

Scales: the analysis levels of the base scale N (R-PIV-5 automatic N unless given): count
scales N, 2N, 4N and the R-FRC-4 fine scales N/2, N/4 (``analysis_levels``), as the tool sees
them. The count is evaluated on the coarsest scale that holds all its pivots.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

from elliottlens.api.service import analysis_levels
from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.goldset import GoldSet
from elliottlens.labels.types import LabelCount, LabelPivot, label_structures
from elliottlens.parser.lower_tf import LowerTimeframeInput, LowerTimeframeVerifier
from elliottlens.parser.near_miss import (
    LegDiagnosis,
    NearMissViolation,
    diagnose_leg,
    evaluate_pattern,
    evaluate_prices,
)
from elliottlens.parser.recursive import WaveNode, same_bar_high_low_bars
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import WavePosition

# Parser depth budget of an analysis (``AnalyzeRequest.max_depth`` default).
DEFAULT_MAX_DEPTH: int = 2
# Scale tag of hand-made pivots in price-only evaluation (they belong to no detector scale).
LABEL_PIVOT_SCALE: int = 0


class AuditStatus(StrEnum):
    """Outcome of auditing one gold count."""

    VALID = "valid"  # every rule holds on the count scale, every leg verified
    INVALID = "invalid"  # at least one rule violation on the count scale
    NOT_ON_SCALE = "not_on_scale"  # some pivot is no pivot of any scale: cannot be valid
    INCOMPLETE = "incomplete"  # not all labels present: root rules not applied


class Frc3Cause(StrEnum):
    """Why a leg is not verified (R-FRC-3), for reporting only (P18.5; rules unchanged).

    The first three are the report categories; P28.2 adds (d); the last two keep the rest
    apart. (d) replaces the R-FRC-4 cause of a leg the lower candles were tried on (they
    cover every bar of the leg, R-FRC-5) and did not verify either.
    """

    RESOLUTION_LIMIT = "resolution_limit"  # (a) atomic down to the finest R-FRC-4 scale
    OUTSIDE_BAR = "outside_bar"  # (b) R-PIV-6: a scale was blocked by an outside bar
    STRUCTURE_MISMATCH = "structure_mismatch"  # (c) interior pivots, no verified 3/5 count
    LOWER_UNVERIFIED = "lower_unverified"  # (d) R-FRC-5 tried on the lower data, not verified
    NO_ENDPOINT_SCALE = "no_endpoint_scale"  # the endpoints are pivots of no common scale
    OTHER = "other"  # missing endpoint below, depth budget or search bound


# ``LegScaleStatus`` values of ``diagnose_leg`` (R-FRC-4 descent) used by the classification.
_SEARCHED = "searched"
_ATOMIC = "atomic"
_OUTSIDE_BAR = "outside_bar"



# R-WXY-1: XX is the second connecting X wave of a triple structure; it holds an X position
# (as in the parser's W-X-Y-XX-Z slot positions), so position rules (R-TRI-2) treat it as X.
SECOND_X_LABEL: str = "XX"


def wave_position_for_label(label: str) -> WavePosition:
    """Wave position of a hand-made leg label (``XX`` -> ``X``, R-WXY-1)."""
    return WavePosition.WAVE_X if label == SECOND_X_LABEL else WavePosition(label)

@dataclass(frozen=True, slots=True)
class AuditViolation:
    """One violated rule of a gold count (rule id, leg label or ``None``, message)."""

    rule_id: RuleId
    leg: str | None
    message: str

    def __str__(self) -> str:
        leg = f" [{self.leg}]" if self.leg is not None else ""
        return f"{self.rule_id.value}{leg}: {self.message}"


@dataclass(frozen=True, slots=True)
class PivotPresence:
    """Scales on which a hand-made pivot is a detector pivot of the same kind."""

    label: str
    bar: int
    kind: str
    scales: tuple[int, ...]


@dataclass(frozen=True, slots=True)
class LegLevel:
    """One scale of a leg's R-FRC-4 verification (see ``LegScaleDiagnosis``)."""

    scale: int
    status: str
    sub_leg_count: int | None
    used_by_parser: bool
    verified: bool
    best: str | None  # best candidate and its violated rules when not verified


@dataclass(frozen=True, slots=True)
class LowerLegAudit:
    """P28.2: why the lower candles did not verify a leg either (cause (d); reporting only).

    Attributes:
        interval: Lower interval.
        rule_id: The reason of R-FRC-5 verification: R-FRC-3 (no verified 3/5 parse on any
            lower scale), R-PIV-6 (outside bar order) or R-PIV-3 (every scale has a pivot
            beyond an end, P28).
        end_beyond_scales: Lower scales left out for a pivot beyond an end (R-PIV-3, P28).
        levels: The leg on the other lower scales (``diagnose_leg``, lower candle units),
            coarsest first, with the best candidate's violated rules.
    """

    interval: str
    rule_id: RuleId
    end_beyond_scales: tuple[int, ...]
    levels: tuple[LegLevel, ...]


@dataclass(frozen=True, slots=True)
class LegAudit:
    """R-FRC-3/4 verification of one leg of a gold count.

    Attributes:
        label: Leg label (the label of its end pivot, e.g. ``"3"``).
        start_bar: Start bar.
        end_bar: End bar.
        endpoint_scale: Coarsest scale where both endpoints are pivots; ``None`` = none.
        verified_scale: Scale the leg is verified on (R-FRC-4), ``None`` = not verified.
        verified_structures: Structures of the violation-free candidates there.
        levels: The leg on each scale at or below ``endpoint_scale``, coarsest first.
        frc3_cause: Why the leg is not verified (``None`` when verified), see ``Frc3Cause``.
        verified_timeframe: R-FRC-5 (P25.4): the lower interval that verified the leg when no
            R-FRC-4 scale did (``verified_scale`` is then in lower candle units); else ``None``.
        lower: P28.2: for cause (d), why the lower candles did not verify the leg either.
    """

    label: str
    start_bar: int
    end_bar: int
    endpoint_scale: int | None
    verified_scale: int | None
    verified_structures: tuple[str, ...]
    levels: tuple[LegLevel, ...]
    frc3_cause: Frc3Cause | None = None
    verified_timeframe: str | None = None
    lower: LowerLegAudit | None = None


@dataclass(frozen=True, slots=True)
class CountAudit:
    """Rule audit of one gold count.

    Attributes:
        key: Gold count key ``{json stem}#{count id}``.
        root_structure: Hand-made root structure.
        complete: Whether all labels of the structure are present.
        base_scale: Base scale N of the analysis levels.
        base_scale_auto: True when N came from R-PIV-5.
        scales: All scales of the levels (count and fine), ascending.
        count_scale: Scale the count was evaluated on, ``None`` if no scale holds it.
        status: See ``AuditStatus``.
        violations: All violations (on ``count_scale``; otherwise price rules plus one
            R-FRC-3 per unverified leg).
        price_violations: Validator violations judged on the hand-made prices only.
        legs: Per-leg R-FRC-3/4 verification.
        pivots: Per-pivot scale presence.
        candle_count: Number of candles (a pivot closer than N bars to the end cannot be
            a confirmed pivot of scale N, R-PIV-1).
    """

    key: str
    root_structure: str
    complete: bool
    base_scale: int
    base_scale_auto: bool
    scales: tuple[int, ...]
    count_scale: int | None
    status: AuditStatus
    violations: tuple[AuditViolation, ...]
    price_violations: tuple[AuditViolation, ...]
    legs: tuple[LegAudit, ...]
    pivots: tuple[PivotPresence, ...]
    candle_count: int

    @property
    def valid(self) -> bool | None:
        """``True``/``False``; ``None`` for an incomplete count (root rules not applied)."""
        if self.status is AuditStatus.INCOMPLETE:
            return None
        return self.status is AuditStatus.VALID


def _violation(item: NearMissViolation) -> AuditViolation:
    return AuditViolation(item.rule_id, item.leg, item.message)


def _has(levels: Mapping[int, Sequence[Pivot]], scale: int, bar: int, kind: str) -> bool:
    return any(p.index == bar and p.kind == kind for p in levels[scale])


def _leg_levels(diagnosis: LegDiagnosis) -> tuple[LegLevel, ...]:
    out: list[LegLevel] = []
    for level in diagnosis.levels:
        best: str | None = None
        if level.candidates and not level.verified:
            top = level.candidates[0]
            rules = ", ".join(
                f"{v.rule_id.value}" + (f"({v.leg})" if v.leg else "") for v in top.violations
            )
            best = f"{top.structure.value}: {rules}"
        out.append(
            LegLevel(
                scale=level.scale,
                status=level.status.value,
                sub_leg_count=level.sub_leg_count,
                used_by_parser=level.used_by_parser,
                verified=level.verified,
                best=best,
            )
        )
    return tuple(out)


def classify_frc3_cause(
    endpoint_scale: int | None, levels: Sequence[LegLevel]
) -> Frc3Cause | None:
    """R-FRC-3 cause of a leg from its R-FRC-4 descent (``diagnose_leg`` levels).

    Precedence: a verified level -> ``None``; no common endpoint scale -> no endpoint scale;
    any searched (non-atomic, unblocked) level without a verified sub-count -> (c) structure
    mismatch (the interior was inspected and is no 3/5); else any R-PIV-6 block -> (b)
    outside bar; else atomic on every scale down to the finest one -> (a) resolution limit;
    anything else (missing endpoint on a finer scale, depth budget, search bound) -> other.
    Reporting only: no rule, count or pivot changes.
    """
    if any(level.verified for level in levels):
        return None
    if endpoint_scale is None:
        return Frc3Cause.NO_ENDPOINT_SCALE
    statuses = [level.status for level in levels]
    if _SEARCHED in statuses:
        return Frc3Cause.STRUCTURE_MISMATCH
    if _OUTSIDE_BAR in statuses:
        return Frc3Cause.OUTSIDE_BAR
    if statuses and all(status == _ATOMIC for status in statuses):
        return Frc3Cause.RESOLUTION_LIMIT
    return Frc3Cause.OTHER


def _lower_verified(
    label: str,
    start_bar: int,
    end_bar: int,
    endpoint_scale: int | None,
    levels: tuple[LegLevel, ...],
    nodes: Sequence[WaveNode],
) -> LegAudit:
    """A leg verified by R-FRC-5 (lifted lower parses ``nodes``, all of one timeframe)."""
    return LegAudit(
        label,
        start_bar,
        end_bar,
        endpoint_scale,
        nodes[0].verification_scale,
        tuple(dict.fromkeys(node.structure.value for node in nodes)),
        levels,
        None,
        nodes[0].verified_timeframe,
    )


def _label_leg(a: LabelPivot, b: LabelPivot) -> tuple[Pivot, Pivot]:
    """The hand-made leg ``a -> b`` as pivots (no detector scale)."""
    return (
        Pivot(a.bar, a.time, a.price, a.kind, LABEL_PIVOT_SCALE),
        Pivot(b.bar, b.time, b.price, b.kind, LABEL_PIVOT_SCALE),
    )


def _lower_audit(
    verifier: LowerTimeframeVerifier | None, a: LabelPivot, b: LabelPivot, max_depth: int
) -> LowerLegAudit | None:
    """P28.2: an unverified leg the lower candles were tried on and did not verify, or ``None``.

    ``None`` without lower data, when the lower candles do not cover every bar of the leg
    (R-FRC-5 was not tried) or when they verify it. Reporting only.
    """
    if verifier is None:
        return None
    found = verifier.diagnose(*_label_leg(a, b), max_depth - 1, wave_position_for_label(b.label))
    if found.verified or not found.tried or found.reason is None:
        return None
    return LowerLegAudit(
        interval=found.interval,
        rule_id=found.reason.rule_id,
        end_beyond_scales=found.end_beyond_scales,
        levels=() if found.diagnosis is None else _leg_levels(found.diagnosis),
    )


def frc3_cause_counts(audits: Sequence[CountAudit]) -> dict[Frc3Cause, int]:
    """Unverified legs of ``audits`` per R-FRC-3 cause (P18.5).

    Every cause is listed, except (d) ``LOWER_UNVERIFIED`` (P28.2) when no leg has it: sets
    without lower data (the frozen P18/P19 reports) keep their table.
    """
    counts = dict.fromkeys(Frc3Cause, 0)
    for audit in audits:
        for leg in audit.legs:
            if leg.frc3_cause is not None:
                counts[leg.frc3_cause] += 1
    if counts[Frc3Cause.LOWER_UNVERIFIED] == 0:
        del counts[Frc3Cause.LOWER_UNVERIFIED]
    return counts


def audit_count(
    series: OHLCVSeries,
    count: LabelCount,
    *,
    key: str,
    base_scale: int | None = None,
    max_depth: int = DEFAULT_MAX_DEPTH,
    count_scale: int | None = None,
    lower: LowerTimeframeInput | None = None,
) -> CountAudit:
    """Audit one gold count; pure and deterministic.

    Args:
        series: The count's candles (with ``timeframe`` set when ``lower`` is given).
        count: The hand-made count (pivots bound to bars).
        key: Gold count key used in reports.
        base_scale: Base scale N; ``None`` = R-PIV-5 automatic N.
        max_depth: Parser depth budget (legs get ``max_depth - 1``).
        count_scale: Evaluate the count on this scale only (P19.2 N_label); ``None`` = the
            coarsest scale of the levels holding every pivot. A scale that does not hold the
            count (missing pivot, R-PIV-6 outside bar) gives ``NOT_ON_SCALE``.
        lower: R-FRC-5 lower timeframe candles of the label file (v2.1); a leg no R-FRC-4
            scale verifies is then verified on them, as in ``run_analysis``.

    Returns:
        The audit (status, violations with rule id and leg, per-leg verification scale).
    """
    auto = base_scale is None
    n = select_pivot_scale(series) if base_scale is None else base_scale
    analysis = analysis_levels(series, n, lower=lower)
    levels = analysis.pivots_by_scale
    lower_verifier = analysis.lower_verifier(max_depth)
    scales = tuple(sorted(levels))
    # An untyped ``wxy``/``wxyxz`` label is judged as the type that breaks fewest rules.
    structures = label_structures(count.root_structure)

    presence = tuple(
        PivotPresence(
            p.label, p.bar, p.kind, tuple(s for s in scales if _has(levels, s, p.bar, p.kind))
        )
        for p in count.pivots
    )

    legs: list[LegAudit] = []
    for a, b in pairwise(count.pivots):
        endpoint_scale = next(
            (
                s
                for s in reversed(scales)
                if _has(levels, s, a.bar, a.kind) and _has(levels, s, b.bar, b.kind)
            ),
            None,
        )
        lower_nodes: tuple[WaveNode, ...] = ()
        if lower_verifier is not None:
            # R-FRC-5 is tried only when no R-FRC-4 scale verifies the leg (checked below).
            lower_nodes, _ = lower_verifier.verify(
                *_label_leg(a, b), max_depth - 1, wave_position_for_label(b.label)
            )
        if endpoint_scale is None:
            if lower_nodes:
                legs.append(_lower_verified(b.label, a.bar, b.bar, None, (), lower_nodes))
                continue
            lower_audit = _lower_audit(lower_verifier, a, b, max_depth)
            legs.append(
                LegAudit(
                    b.label,
                    a.bar,
                    b.bar,
                    None,
                    None,
                    (),
                    (),
                    Frc3Cause.NO_ENDPOINT_SCALE
                    if lower_audit is None
                    else Frc3Cause.LOWER_UNVERIFIED,
                    lower=lower_audit,
                )
            )
            continue
        diagnosis = diagnose_leg(
            levels,
            start_bar=a.bar,
            end_bar=b.bar,
            scale=endpoint_scale,
            remaining_depth=max_depth - 1,
            wave_position=wave_position_for_label(b.label),
        )
        verified_structures: tuple[str, ...] = ()
        if diagnosis.verified_scale is not None:
            level = next(lv for lv in diagnosis.levels if lv.scale == diagnosis.verified_scale)
            verified_structures = tuple(
                dict.fromkeys(c.structure.value for c in level.candidates if not c.violations)
            )
        leg_levels = _leg_levels(diagnosis)
        if diagnosis.verified_scale is None and lower_nodes:
            legs.append(
                _lower_verified(b.label, a.bar, b.bar, endpoint_scale, leg_levels, lower_nodes)
            )
            continue
        cause = (
            None
            if diagnosis.verified_scale is not None
            else classify_frc3_cause(endpoint_scale, leg_levels)
        )
        lower_audit = None if cause is None else _lower_audit(lower_verifier, a, b, max_depth)
        legs.append(
            LegAudit(
                b.label,
                a.bar,
                b.bar,
                endpoint_scale,
                diagnosis.verified_scale,
                verified_structures,
                leg_levels,
                Frc3Cause.LOWER_UNVERIFIED if lower_audit is not None else cause,
                lower=lower_audit,
            )
        )

    unverified = tuple(
        AuditViolation(
            RuleId.R_FRC_3,
            leg.label,
            f"Bacak {leg.label} ({leg.start_bar}->{leg.end_bar}): iç yapısı hiçbir alt ölçekte "
            "doğrulanamadı (R-FRC-3, R-FRC-4)"
            + ("" if leg.endpoint_scale is not None else "; uç pivotları hiçbir ölçekte yok"),
        )
        for leg in legs
        if leg.verified_scale is None
    )

    def result(
        status: AuditStatus,
        count_scale: int | None,
        violations: tuple[AuditViolation, ...],
        price: tuple[AuditViolation, ...],
    ) -> CountAudit:
        return CountAudit(
            key=key,
            root_structure=count.root_structure,
            complete=count.is_complete,
            base_scale=n,
            base_scale_auto=auto,
            scales=scales,
            count_scale=count_scale,
            status=status,
            violations=violations,
            price_violations=price,
            legs=tuple(legs),
            pivots=presence,
            candle_count=len(series),
        )

    if not count.is_complete:
        return result(AuditStatus.INCOMPLETE, None, unverified, ())

    human = tuple(Pivot(p.bar, p.time, p.price, p.kind, LABEL_PIVOT_SCALE) for p in count.pivots)
    price = min(
        (tuple(_violation(v) for v in evaluate_prices(s, human)) for s in structures), key=len
    )
    bars = tuple(p.bar for p in count.pivots)
    eligible = scales if count_scale is None else (count_scale,)
    chosen = next(
        (
            s
            for s in reversed(eligible)
            if s in levels
            and all(_has(levels, s, p.bar, p.kind) for p in count.pivots)
            and not set(bars) & same_bar_high_low_bars(levels[s])
        ),
        None,
    )
    if chosen is None:
        return result(AuditStatus.NOT_ON_SCALE, None, (*price, *unverified), price)
    evaluated = min(
        (
            evaluate_pattern(
                levels,
                scale=chosen,
                structure=structure,
                bars=bars,
                max_depth=max_depth,
                lower_verifier=lower_verifier,
            )
            for structure in structures
        ),
        key=lambda item: item.violation_count,
    )
    violations = tuple(_violation(v) for v in evaluated.violations)
    status = AuditStatus.INVALID if violations else AuditStatus.VALID
    return result(status, chosen, violations, price)


def audit_gold_set(
    gold: GoldSet,
    *,
    base_scale: int | None = None,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> tuple[CountAudit, ...]:
    """Audit every gold count of a gold set, in gold-set order."""
    return tuple(
        audit_count(
            label_file.analysis_series(),
            count,
            key=key,
            base_scale=base_scale,
            max_depth=max_depth,
            lower=label_file.lower,
        )
        for key, label_file, count in gold.gold_counts()
    )


def audit_gold_set_at_scales(
    gold: GoldSet,
    scales: Mapping[str, int | None],
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> dict[str, CountAudit]:
    """P19.2: audit each gold count with base scale and count scale ``scales[key]`` (N_label).

    Counts whose scale is ``None`` (no N_label) are left out; gold-set order.
    """
    out: dict[str, CountAudit] = {}
    for key, label_file, count in gold.gold_counts():
        n = scales.get(key)
        if n is None:
            continue
        out[key] = audit_count(
            label_file.analysis_series(),
            count,
            key=key,
            base_scale=n,
            max_depth=max_depth,
            count_scale=n,
            lower=label_file.lower,
        )
    return out


__all__ = [
    "DEFAULT_MAX_DEPTH",
    "SECOND_X_LABEL",
    "AuditStatus",
    "AuditViolation",
    "CountAudit",
    "Frc3Cause",
    "LegAudit",
    "LegLevel",
    "LowerLegAudit",
    "PivotPresence",
    "audit_count",
    "audit_gold_set",
    "audit_gold_set_at_scales",
    "classify_frc3_cause",
    "frc3_cause_counts",
    "wave_position_for_label",
]
