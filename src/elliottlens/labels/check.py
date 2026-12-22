"""Structured check of one label file (P25.3): ``POST /labels/check`` and ``check_label.py``.

Errors are the import errors of the label contract (``LBL-*``,
``docs/contracts/label_format.md``): the file is not imported. P47 (human decision): ``R-UC-5``
is an error too, so a drawing whose five-wave leg does not start and end at its extremes is not
saved; files stored before the rule still import. Warnings never block: v1
conversion notes (``LBL-V1-*``), the counts left out because they reach past the last candle
(``LBL-BEYOND-LAST``, P33.6), ``LBL-SHORT-LEG`` (P25.4, a labeling guideline, not an Elliott
rule: a leg below ``SHORT_LEG_MIN_CANDLES`` candles without enough lower timeframe candles; an
error until the P35 gate), ``LBL-PIVOT-SCALE`` (P35 gate: a pivot on none of the tool's scales
at the automatic N) and Elliott rule findings of the audit (``R-*`` ids of
``docs/elliott_rules.md``) at the automatic N (R-PIV-5) and at N_label (P19.2), with the file's lower timeframe candles (R-FRC-5) when it
has them. P32.3 (label format v2.3): a leg with a primary inner count is judged by that inner
count (recursively, source ``label``). P35 (human decision): the user is trusted on the inner
structure of every other leg (source ``user``, no R-FRC-3); ``strict`` has the engine verify it
instead (source ``engine``, R-FRC-3/4/5, the check before P35). ``LabelCheck.legs`` lists each
leg's source, ``leg_summary`` counts them. P33.4 (v2.4): every count is judged on the candles
of its own timeframe, at its normalized pivots (``LabelCheck.counts``). Every finding is placed
by count id, pivot label and leg index: the 0-based leg of the count ending at that pivot (the
first leg for the count's first pivot). The tool comparison of ``check_label.py`` (ranks of the
analysis) is not part of it.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

from elliottlens.labels.audit import (
    ENGINE_SOURCE,
    LABEL_SOURCE,
    USER_SOURCE,
    CountAudit,
    LegSource,
    audit_label_counts,
)
from elliottlens.labels.goldset import label_set_of_file
from elliottlens.labels.label_scale import label_scales
from elliottlens.labels.short_leg import LBL_SHORT_LEG, SHORT_LEG_MIN_CANDLES, short_legs
from elliottlens.labels.types import LabelCount, LabelFile, LabelIssue, PivotKind
from elliottlens.labels.wave_ends import label_wave_ends
from elliottlens.pivots.multiscale import MIN_FINE_SCALE
from elliottlens.rules import RuleId

#: P35 gate (human decision): a hand-made pivot that is no detector pivot on any of the tool's
#: scales. Information about the tool, no rule: the count's result does not depend on it.
LBL_PIVOT_SCALE = "LBL-PIVOT-SCALE"
#: ``info`` (v2.4): nothing to fix, e.g. ``LBL-PRICE``, a pivot drawn off its candle's wick.
Severity = Literal["error", "warning", "info"]


@dataclass(frozen=True, slots=True)
class CheckItem:
    """One finding of a label check (see the module docstring)."""

    severity: Severity
    code: str
    message: str
    count_id: str | None = None
    label: str | None = None
    leg_index: int | None = None
    base_scale: int | None = None


AuditMode = Literal["auto", "n_label"]


@dataclass(frozen=True, slots=True)
class CheckLeg:
    """P32.3: how one leg of a count was judged in one audit (auto N or N_label).

    ``source`` is ``"label"`` when the leg's primary inner count decides it (label format
    v2.3; ``inner_count_id`` names it; ``verified`` = the inner count is valid). Otherwise it is
    ``"user"`` (P35: trusted, ``verified`` is always true and means accepted, not checked) or, in
    a strict check, ``"engine"`` (R-FRC-3/4/5).
    """

    count_id: str
    label: str
    leg_index: int
    source: LegSource
    verified: bool
    audit: AuditMode
    base_scale: int
    inner_count_id: str | None = None


@dataclass(frozen=True, slots=True)
class CheckLegSummary:
    """P35.2: legs per source, each leg counted once (automatic N audit).

    ``rejected``: legs of any source with ``verified`` false (an invalid inner count; strict:
    also a leg the engine did not verify).
    """

    user: int = 0
    label: int = 0
    engine: int = 0
    rejected: int = 0


def leg_summary(audits: Iterable[CountAudit]) -> CheckLegSummary:
    """``CheckLegSummary`` of the legs of ``audits`` (one audit per count)."""
    legs = [leg for audit in audits for leg in audit.legs]
    sources = Counter(leg.source for leg in legs)
    return CheckLegSummary(
        user=sources[USER_SOURCE],
        label=sources[LABEL_SOURCE],
        engine=sources[ENGINE_SOURCE],
        rejected=sum(not leg.verified for leg in legs),
    )


@dataclass(frozen=True, slots=True)
class CheckPivot:
    """P33.4: a pivot as drawn (``time``, ``price``) and as the audit reads it (normalized)."""

    label: str
    kind: PivotKind
    time: datetime
    price: float
    normalized_time: datetime
    normalized_price: float


@dataclass(frozen=True, slots=True)
class CheckCount:
    """P33.4: the timeframe a count was judged on and its pivots."""

    count_id: str
    interval: str
    pivots: tuple[CheckPivot, ...]


@dataclass(frozen=True, slots=True)
class LabelCheck:
    """Findings of one label file; ``ok`` = no error: the file imports and may be saved.

    ``short_leg_min_candles`` is the ``LBL-SHORT-LEG`` threshold the check used (clients read
    it from here, P25.4). ``legs`` (P32.3): every leg's source in each audit. ``counts`` (P33.4):
    every count's timeframe and normalized pivots. Both are empty when the file does not import.
    ``strict`` (P35): the condition of the check; ``leg_summary``: legs per source.
    """

    ok: bool
    schema_version: int | None
    items: tuple[CheckItem, ...]
    short_leg_min_candles: int = SHORT_LEG_MIN_CANDLES
    legs: tuple[CheckLeg, ...] = ()
    counts: tuple[CheckCount, ...] = ()
    strict: bool = False
    leg_summary: CheckLegSummary = CheckLegSummary()


def leg_index_of(pivot_index: int | None) -> int | None:
    """Leg of a count ending at pivot ``pivot_index`` (pivot 0 -> leg 0)."""
    if pivot_index is None:
        return None
    return max(pivot_index - 1, 0)


def _issue_item(issue: LabelIssue, severity: Severity) -> CheckItem:
    return CheckItem(
        severity=severity,
        code=issue.code,
        message=issue.message,
        count_id=issue.count_id,
        label=issue.label,
        leg_index=leg_index_of(issue.pivot_index),
    )


def _audit_items(count: LabelCount, audit: CountAudit) -> list[CheckItem]:
    labels = [p.label for p in count.pivots]
    items: list[CheckItem] = []
    for violation in audit.violations:
        leg = violation.leg
        index = labels.index(leg) if leg in labels else None
        items.append(
            CheckItem(
                severity="warning",
                code=violation.rule_id.value,
                message=violation.message,
                count_id=count.id,
                label=leg,
                leg_index=leg_index_of(index),
                base_scale=audit.base_scale,
            )
        )
    return items


def pivot_scale_items(count: LabelCount, audit: CountAudit) -> tuple[CheckItem, ...]:
    """``LBL-PIVOT-SCALE``: the pivots of ``count`` on none of the scales of ``audit``.

    ``audit`` is the automatic N audit (R-PIV-5), i.e. the scales the tool itself analyzes. A
    pivot with fewer than ``MIN_FINE_SCALE`` candles after it cannot be one yet (R-PIV-1); the
    message says so.
    """
    scales = ", ".join(map(str, audit.scales))
    items: list[CheckItem] = []
    for index, (pivot, found) in enumerate(zip(count.pivots, audit.pivots, strict=True)):
        if found.scales:
            continue
        time = pivot.time if pivot.drawn_time is None else pivot.drawn_time
        message = (
            f"pivot {pivot.label} ({time:%Y-%m-%dT%H:%M:%SZ}, {pivot.kind}) aracın hiçbir "
            f"ölçeğinde ({scales}) pivot değil"
        )
        after = audit.candle_count - 1 - found.bar
        if after < MIN_FINE_SCALE:
            message += f"; veri sonuna {after} mum var"
        items.append(
            CheckItem(
                severity="warning",
                code=LBL_PIVOT_SCALE,
                message=message,
                count_id=count.id,
                label=pivot.label,
                leg_index=leg_index_of(index),
            )
        )
    return tuple(items)


def wave_end_items(label_file: LabelFile) -> tuple[CheckItem, ...]:
    """R-UC-5 (P47, human decision): a five-wave leg not at its extremes is an error."""
    return tuple(
        CheckItem(
            severity="error",
            code=RuleId.R_UC_5.value,
            message=found.message,
            count_id=found.count_id,
            label=found.label,
            leg_index=leg_index_of(found.pivot_index),
        )
        for found in label_wave_ends(label_file)
    )


def check_label_file(json_path: str | Path, *, strict: bool = False) -> LabelCheck:
    """Findings of the label file ``json_path`` (its CSV next to it); deterministic.

    ``strict`` (P35): the engine verifies the legs without an inner count (R-FRC-3/4/5);
    default: the user is trusted on them.
    """
    gold = label_set_of_file(json_path)
    entry = gold.entries[0]
    if not entry.ok or entry.label_file is None:
        issues = tuple(_issue_item(i, "error") for i in entry.issues)
        return LabelCheck(False, None, issues, strict=strict)
    # P25.4: the checks below read the file's lower timeframe candles when it has them.
    label_file = entry.label_file
    items = [_issue_item(w, "warning") for w in label_file.warnings]
    items.extend(_issue_item(i, "info") for i in label_file.infos)
    items.extend(wave_end_items(label_file))
    scales = label_scales(gold)
    stem = entry.json_path.stem
    # P32.3: a leg with a primary inner count is judged by it, in both audits. P33.4: every
    # count on the candles of its own timeframe.
    series, candles = label_file.analysis_series(), label_file.count_candles()
    auto = audit_label_counts(
        series, label_file.counts, key_prefix=stem, candles=candles, strict=strict
    )
    n_label = {count.id: scales[f"{stem}#{count.id}"].n for count in label_file.counts}
    fitted = audit_label_counts(
        series,
        label_file.counts,
        key_prefix=stem,
        count_scales=n_label,
        candles=candles,
        strict=strict,
    )
    legs: list[CheckLeg] = []
    for _, _, count in gold.gold_counts():
        items.extend(
            CheckItem(
                severity="warning",
                code=LBL_SHORT_LEG,
                message=leg.message,
                count_id=count.id,
                label=leg.label,
                leg_index=leg.leg_index,
            )
            for leg in short_legs(label_file, count)
        )
        items.extend(pivot_scale_items(count, auto[count.id]))
        items.extend(_audit_items(count, auto[count.id]))
        legs.extend(_check_legs(count, auto[count.id], "auto"))
        if n_label[count.id] is not None:
            items.extend(_audit_items(count, fitted[count.id]))
            legs.extend(_check_legs(count, fitted[count.id], "n_label"))
    return LabelCheck(
        not errors(items),
        label_file.schema_version,
        tuple(items),
        legs=tuple(legs),
        counts=tuple(_check_count(label_file, count) for count in label_file.counts),
        strict=strict,
        leg_summary=leg_summary(auto.values()),
    )


def _check_count(label_file: LabelFile, count: LabelCount) -> CheckCount:
    return CheckCount(
        count_id=count.id,
        interval=label_file.interval_of(count),
        pivots=tuple(
            CheckPivot(
                label=p.label,
                kind=p.kind,
                time=p.time if p.drawn_time is None else p.drawn_time,
                price=p.price if p.drawn_price is None else p.drawn_price,
                normalized_time=p.time,
                normalized_price=p.price,
            )
            for p in count.pivots
        ),
    )


def _check_legs(count: LabelCount, audit: CountAudit, mode: AuditMode) -> list[CheckLeg]:
    return [
        CheckLeg(
            count_id=count.id,
            label=leg.label,
            leg_index=index,
            source=leg.source,
            verified=leg.verified,
            audit=mode,
            base_scale=audit.base_scale,
            inner_count_id=leg.inner_count_id,
        )
        for index, leg in enumerate(audit.legs)
    ]


def errors(items: Sequence[CheckItem]) -> tuple[CheckItem, ...]:
    """The blocking findings of ``items``."""
    return tuple(i for i in items if i.severity == "error")


__all__ = [
    "LBL_PIVOT_SCALE",
    "AuditMode",
    "CheckCount",
    "CheckItem",
    "CheckLeg",
    "CheckLegSummary",
    "CheckPivot",
    "LabelCheck",
    "Severity",
    "check_label_file",
    "errors",
    "leg_index_of",
    "leg_summary",
    "pivot_scale_items",
    "wave_end_items",
]
