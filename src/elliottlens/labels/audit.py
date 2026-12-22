"""Audit hand-made gold counts with the existing rules (P17.3).

P35.1 (human decision): the user is trusted on the inner structure of the legs. A leg without a
primary inner count is not searched (source ``user``, no R-FRC-3 finding); price rules are
checked on the hand-made pivots, and a rule that reads a leg's type only on legs whose inner
count names it (``evaluate_trusted``). The scales are then information only. ``strict=True`` is
the audit before P35, described below; reports made before P35 use it.

Strict: each gold count is turned into an ElliottLens pattern on its own candles and checked with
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
from typing import Literal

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
    evaluate_trusted,
)
from elliottlens.parser.recursive import WaveNode, same_bar_high_low_bars
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import COMBO_STRUCTURES, StructureKind, WavePosition

LegSource = Literal["engine", "label", "user"]
#: P35.1: a leg without an inner count; its inner structure is trusted, not checked.
USER_SOURCE: LegSource = "user"
#: P32.3: a leg whose inner structure comes from the engine (R-FRC-3/4/5); strict audits only.
ENGINE_SOURCE: LegSource = "engine"
#: P32.3: a leg whose inner structure comes from its primary inner count (label format v2.3).
LABEL_SOURCE: LegSource = "label"

# Parser depth budget of an analysis (``AnalyzeRequest.max_depth`` default).
DEFAULT_MAX_DEPTH: int = 2
# Scale tag of hand-made pivots in price-only evaluation (they belong to no detector scale).
LABEL_PIVOT_SCALE: int = 0


class AuditStatus(StrEnum):
    """Outcome of auditing one gold count."""

    VALID = "valid"  # every rule holds (strict: on the count scale, every leg verified)
    INVALID = "invalid"  # at least one rule violation (strict: on the count scale)
    NOT_ON_SCALE = "not_on_scale"  # strict only: some pivot is no pivot of any scale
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
        source: P32.3, P35.1: who decides the leg's inner structure: ``"user"`` (trusted, not
            checked), ``"label"`` (the leg's primary inner count) or, in a strict audit,
            ``"engine"`` (R-FRC-3/4/5, the fields above; empty for the other sources).
        inner: P32.3: the audit of that inner count when ``source`` is ``"label"``.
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
    source: LegSource = "engine"
    inner: CountAudit | None = None

    @property
    def verified(self) -> bool:
        """Whether the leg is accepted: engine: verified on some scale; label: the inner count is
        valid (P32.3); user: always, it is trusted without a check (P35.1)."""
        if self.source == USER_SOURCE:
            return True
        if self.source == LABEL_SOURCE:
            return self.inner is not None and self.inner.status is AuditStatus.VALID
        return self.verified_scale is not None

    @property
    def inner_count_id(self) -> str | None:
        """Id of the inner count that labels this leg (``None`` for an engine leg)."""
        return None if self.inner is None else self.inner.key.rpartition("#")[2]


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
        structure: P32.3: the structure the count was judged as (an untyped ``wxy``/``wxyxz``
            label: the type breaking fewest rules); what a parent leg reads from it.
        wave_position: P32.3: position the count was judged in (an inner count's leg in its
            parent); ``None`` for a root.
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
    structure: str | None = None
    wave_position: WavePosition | None = None

    @property
    def triangle_ended(self) -> bool:
        """R-CMB-4: a combo whose last leg is labelled a triangle by its inner count (P32.3)."""
        if self.structure not in {s.value for s in COMBO_STRUCTURES} or not self.legs:
            return False
        last = self.legs[-1]
        return last.inner is not None and last.inner.structure == StructureKind.TRIANGLE.value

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


def label_pivots(count: LabelCount) -> tuple[Pivot, ...]:
    """The hand-made pivots of ``count`` at their normalized prices (no detector scale)."""
    return tuple(Pivot(p.bar, p.time, p.price, p.kind, LABEL_PIVOT_SCALE) for p in count.pivots)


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
    wave_position: WavePosition | None = None,
    inner: Mapping[str, CountAudit] | None = None,
    strict: bool = False,
) -> CountAudit:
    """Audit one gold count; pure and deterministic.

    Default (P35.1): price rules on the hand-made pivots, the user trusted on every leg without
    an inner count; ``max_depth`` and ``lower`` are not read and ``count_scale`` only names the
    scale reported. ``strict``: the engine verifies those legs (R-FRC-3/4/5) and the count is
    evaluated on its scale; the arguments below describe that audit.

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
        wave_position: P32.3: the count's position in its parent (an inner count), for the
            position rules; ``None`` for a root.
        inner: P32.3: leg label -> audit of that leg's primary inner count (label format
            v2.3). Such a leg is not searched by the engine: a valid inner count verifies it
            with its structure (source ``label``), an invalid one leaves it unverified
            (R-FRC-3). ``None``: no leg has an inner count (strict: as before P32).
        strict: P35.1: the audit before P35 (see above).

    Returns:
        The audit (status, violations with rule id and leg, per-leg verification scale).
    """
    auto = base_scale is None
    n = select_pivot_scale(series) if base_scale is None else base_scale
    # R-UC-5 is judged when a label is checked (``labels/wave_ends.py``), not in the audit: the
    # audits of stored labels and the frozen reports keep their results.
    analysis = analysis_levels(series, n, lower=lower if strict else None, wave_ends=False)
    levels = analysis.pivots_by_scale
    lower_verifier = analysis.lower_verifier(max_depth) if strict else None
    scales = tuple(sorted(levels))
    # An untyped ``wxy``/``wxyxz`` label is judged as the type that breaks fewest rules.
    structures = label_structures(count.root_structure)

    presence = tuple(
        PivotPresence(
            p.label, p.bar, p.kind, tuple(s for s in scales if _has(levels, s, p.bar, p.kind))
        )
        for p in count.pivots
    )

    labelled = {} if inner is None else inner
    legs: list[LegAudit] = []
    for a, b in pairwise(count.pivots):
        if b.label in labelled:
            legs.append(
                LegAudit(
                    b.label, a.bar, b.bar, None, None, (), (), source=LABEL_SOURCE,
                    inner=labelled[b.label],
                )
            )
            continue
        if not strict:
            legs.append(
                LegAudit(b.label, a.bar, b.bar, None, None, (), (), source=USER_SOURCE)
            )
            continue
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

    unverified = tuple(_unverified(leg) for leg in legs if not leg.verified)

    def result(
        status: AuditStatus,
        count_scale: int | None,
        violations: tuple[AuditViolation, ...],
        price: tuple[AuditViolation, ...],
        structure: StructureKind = structures[0],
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
            structure=structure.value,
            wave_position=wave_position,
        )

    if not count.is_complete:
        return result(AuditStatus.INCOMPLETE, None, unverified, ())

    human = label_pivots(count)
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
    if not strict:
        known = {i: _label_node(leg) for i, leg in enumerate(legs) if leg.inner and leg.verified}
        judged, found = min(
            ((s, evaluate_trusted(s, human, known, wave_position)) for s in structures),
            key=lambda item: len(item[1]),
        )
        price = tuple(
            _violation(v) for v in evaluate_trusted(judged, human, {}, wave_position)
        )
        violations = (*unverified, *(_violation(v) for v in found))
        status = AuditStatus.INVALID if violations else AuditStatus.VALID
        return result(status, chosen, violations, price, judged)
    price = min(
        (
            tuple(_violation(v) for v in evaluate_prices(s, human, wave_position))
            for s in structures
        ),
        key=len,
    )
    if chosen is None:
        return result(AuditStatus.NOT_ON_SCALE, None, (*price, *unverified), price)
    fixed = {
        index: _label_node(leg) if leg.verified else None
        for index, leg in enumerate(legs)
        if leg.source == LABEL_SOURCE
    }
    evaluated = min(
        (
            evaluate_pattern(
                levels,
                scale=chosen,
                structure=structure,
                bars=bars,
                max_depth=max_depth,
                wave_position=wave_position,
                lower_verifier=lower_verifier,
                fixed_legs=fixed or None,
            )
            for structure in structures
        ),
        key=lambda item: item.violation_count,
    )
    by_label = {leg.label: leg for leg in legs}
    violations = tuple(
        _unverified(by_label[v.leg])
        if v.rule_id is RuleId.R_FRC_3 and v.leg in by_label and by_label[v.leg].inner
        else _violation(v)
        for v in evaluated.violations
    )
    status = AuditStatus.INVALID if violations else AuditStatus.VALID
    return result(status, chosen, violations, price, evaluated.structure)


def _unverified(leg: LegAudit) -> AuditViolation:
    """R-FRC-3 for a leg without a verified inner structure (engine) or a valid inner count."""
    span = f"Bacak {leg.label} ({leg.start_bar}->{leg.end_bar})"
    if leg.inner is not None:
        inner_id = leg.inner_count_id
        rules = ", ".join(dict.fromkeys(v.rule_id.value for v in leg.inner.violations))
        return AuditViolation(
            RuleId.R_FRC_3,
            leg.label,
            f"{span}: iç sayımı {inner_id} geçersiz ({leg.inner.status.value}"
            + (f"; {rules}" if rules else "")
            + "); bacak doğrulanamadı (R-FRC-3), ihlaller iç sayımda",
        )
    return AuditViolation(
        RuleId.R_FRC_3,
        leg.label,
        f"{span}: iç yapısı hiçbir alt ölçekte doğrulanamadı (R-FRC-3, R-FRC-4)"
        + ("" if leg.endpoint_scale is not None else "; uç pivotları hiçbir ölçekte yok"),
    )


def _label_node(leg: LegAudit) -> WaveNode:
    """P32.3: a leg verified by its valid inner count, as the parser's node of that leg.

    Like a leg verified on the lower timeframe (R-FRC-5), it carries no children, only the
    number of its sub-waves (R-FRC-1 still compares it with the structure) and whether it is a
    triangle-ended combo (R-CMB-4).
    """
    assert leg.inner is not None and leg.inner.structure is not None
    return WaveNode(
        structure=StructureKind(leg.inner.structure),
        degree=1,
        label=leg.label,
        start_pivot_index=leg.start_bar,
        end_pivot_index=leg.end_bar,
        pivot_indices=(leg.start_bar, leg.end_bar),
        rules_used=(),
        verification_scale=LABEL_PIVOT_SCALE,
        lower_subwave_count=len(leg.inner.legs),
        triangle_ended=leg.inner.triangle_ended,
    )


def primary_inner_counts(counts: Sequence[LabelCount]) -> dict[tuple[str, str], LabelCount]:
    """``(parent id, leg label) -> the leg's primary inner count`` (P32 decision 2).

    The importer allows one primary inner count per leg (``LBL-INNER-DUPLICATE``); the first
    one in file order is taken. Alternative inner counts (``is_primary: false``) verify nothing.
    """
    out: dict[tuple[str, str], LabelCount] = {}
    for count in counts:
        if count.parent_id is not None and count.parent_label is not None and count.is_primary:
            out.setdefault((count.parent_id, count.parent_label), count)
    return out


def audit_label_counts(
    series: OHLCVSeries,
    counts: Sequence[LabelCount],
    *,
    key_prefix: str,
    base_scale: int | None = None,
    count_scales: Mapping[str, int | None] | None = None,
    max_depth: int = DEFAULT_MAX_DEPTH,
    lower: LowerTimeframeInput | None = None,
    candles: Mapping[str, tuple[OHLCVSeries, LowerTimeframeInput | None]] | None = None,
    strict: bool = False,
) -> dict[str, CountAudit]:
    """P32.3: audit every count of one label file, inner counts first (recursive).

    A leg with a primary inner count is judged by that count's audit (``audit_count`` with
    ``inner``); the user is trusted on every other leg (P35.1; ``strict``: the engine). An inner count is judged in its position in the
    parent (``parent_label``), with the same rules. Nesting depth is unlimited (the importer
    rejects cycles).

    Args:
        series: The file's candles (``LabelFile.analysis_series()``).
        counts: Every count of the file (imported, so the links are sound).
        key_prefix: ``{json stem}``; keys are ``{key_prefix}#{count id}``.
        base_scale: Base scale N of every count; ``None`` = R-PIV-5 automatic N.
        count_scales: N_label mode (P19.2): count id -> its scale, used as base and count scale
            (``audit_gold_set_at_scales``). A count missing here or ``None`` uses ``base_scale``
            and the coarsest scale holding it.
        max_depth: Parser depth budget.
        lower: R-FRC-5 lower timeframe candles of the file.
        candles: P33.4 (label format v2.4): count id -> its own candles and lower candles
            (``LabelFile.count_candles()``), read instead of ``series`` and ``lower``. Each count
            is audited on its own timeframe; a leg with an inner count reads only that audit.
        strict: P35.1: the engine verifies the legs without an inner count (R-FRC-3/4/5).

    Returns:
        count id -> audit, for every count.
    """
    inner_of = primary_inner_counts(counts)
    children: dict[str, dict[str, LabelCount]] = {}
    for (parent_id, label), child in inner_of.items():
        children.setdefault(parent_id, {})[label] = child
    audits: dict[str, CountAudit] = {}

    def run(count: LabelCount) -> CountAudit:
        if count.id in audits:
            return audits[count.id]
        inner = {label: run(child) for label, child in children.get(count.id, {}).items()}
        position = (
            None if count.parent_label is None else wave_position_for_label(count.parent_label)
        )
        n = None if count_scales is None else count_scales.get(count.id)
        own_series, own_lower = (series, lower) if candles is None else candles[count.id]
        audits[count.id] = audit_count(
            own_series,
            count,
            key=f"{key_prefix}#{count.id}",
            base_scale=base_scale if n is None else n,
            max_depth=max_depth,
            count_scale=n,
            lower=own_lower,
            wave_position=position,
            inner=inner,
            strict=strict,
        )
        return audits[count.id]

    for count in counts:
        run(count)
    return audits


def audit_gold_set(
    gold: GoldSet,
    *,
    base_scale: int | None = None,
    max_depth: int = DEFAULT_MAX_DEPTH,
    inner: bool = False,
    strict: bool = False,
) -> tuple[CountAudit, ...]:
    """Audit every gold count of a gold set, in gold-set order.

    Default (P35.1): the user is trusted on every leg without an inner count; inner counts are
    always read. ``strict``: the engine verifies the legs; ``inner`` (P32.3, strict only) then
    says whether legs with an inner count are judged by it (``audit_label_counts``).
    ``strict`` without ``inner`` is the engine-only audit every report before P32 was made with
    (P32 decision 4: condition pinning).
    """
    if inner or not strict:
        return tuple(
            _tree_audits(
                gold, base_scale=base_scale, max_depth=max_depth, strict=strict
            ).values()
        )
    return tuple(
        audit_count(
            label_file.candles_of(count),
            count,
            key=key,
            base_scale=base_scale,
            max_depth=max_depth,
            lower=label_file.lower_of(count),
            strict=True,
        )
        for key, label_file, count in gold.gold_counts()
    )


def _tree_audits(
    gold: GoldSet,
    *,
    base_scale: int | None = None,
    count_scales: Mapping[str, int | None] | None = None,
    max_depth: int = DEFAULT_MAX_DEPTH,
    strict: bool = False,
) -> dict[str, CountAudit]:
    """``audit_label_counts`` of every file of ``gold``: gold key -> audit, gold-set order."""
    out: dict[str, CountAudit] = {}
    for entry in gold.entries:
        label_file = entry.label_file
        if label_file is None:  # same files as ``GoldSet.gold_counts``
            continue
        stem = entry.json_path.stem
        scales = (
            None
            if count_scales is None
            else {c.id: count_scales.get(f"{stem}#{c.id}") for c in label_file.counts}
        )
        audits = audit_label_counts(
            label_file.analysis_series(),
            label_file.counts,
            key_prefix=stem,
            base_scale=base_scale,
            count_scales=scales,
            max_depth=max_depth,
            candles=label_file.count_candles(),
            strict=strict,
        )
        out.update({f"{stem}#{c.id}": audits[c.id] for c in label_file.counts})
    return out


def audit_gold_set_at_scales(
    gold: GoldSet,
    scales: Mapping[str, int | None],
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
    inner: bool = False,
    strict: bool = False,
) -> dict[str, CountAudit]:
    """P19.2: audit each gold count with base scale and count scale ``scales[key]`` (N_label).

    Counts whose scale is ``None`` (no N_label) are left out; gold-set order. ``strict`` and
    ``inner`` as in ``audit_gold_set``. ``inner`` (P32.3): legs with an inner count are judged by it; the inner count at its own N_label, or
    without one at the automatic N on the coarsest scale holding it.
    """
    if inner or not strict:
        tree = _tree_audits(gold, count_scales=scales, max_depth=max_depth, strict=strict)
        return {key: audit for key, audit in tree.items() if scales.get(key) is not None}
    out: dict[str, CountAudit] = {}
    for key, label_file, count in gold.gold_counts():
        n = scales.get(key)
        if n is None:
            continue
        out[key] = audit_count(
            label_file.candles_of(count),
            count,
            key=key,
            base_scale=n,
            max_depth=max_depth,
            count_scale=n,
            lower=label_file.lower_of(count),
            strict=True,
        )
    return out


__all__ = [
    "DEFAULT_MAX_DEPTH",
    "ENGINE_SOURCE",
    "LABEL_SOURCE",
    "SECOND_X_LABEL",
    "USER_SOURCE",
    "AuditStatus",
    "AuditViolation",
    "CountAudit",
    "Frc3Cause",
    "LegAudit",
    "LegLevel",
    "LegSource",
    "LowerLegAudit",
    "PivotPresence",
    "audit_count",
    "audit_gold_set",
    "audit_gold_set_at_scales",
    "audit_label_counts",
    "classify_frc3_cause",
    "frc3_cause_counts",
    "label_pivots",
    "primary_inner_counts",
    "wave_position_for_label",
]
