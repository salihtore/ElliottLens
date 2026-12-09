"""Structured check of one label file (P25.3): ``POST /labels/check`` and ``check_label.py``.

Errors are label contract findings (``LBL-*``, ``docs/contracts/label_format.md``): import
errors (the file is not imported) and, for an imported file, ``LBL-SHORT-LEG`` (P25.4, a
labeling guideline, not an Elliott rule: a leg below ``SHORT_LEG_MIN_CANDLES`` candles without
enough lower timeframe candles). Warnings never block: v1 conversion notes (``LBL-V1-*``) and
Elliott rule findings of the audit (``R-*`` ids of ``docs/elliott_rules.md``) at the automatic
N (R-PIV-5) and at N_label (P19.2), with the file's lower timeframe candles (R-FRC-5) when it
has them. Every finding is placed by count id, pivot label and leg index: the 0-based leg of
the count ending at that pivot (the first leg for the count's first pivot). The tool
comparison of ``check_label.py`` (ranks of the analysis) is not part of it.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from elliottlens.labels.audit import CountAudit, audit_count
from elliottlens.labels.goldset import label_set_of_file
from elliottlens.labels.label_scale import label_scales
from elliottlens.labels.short_leg import LBL_SHORT_LEG, SHORT_LEG_MIN_CANDLES, short_legs
from elliottlens.labels.types import LabelCount, LabelIssue

Severity = Literal["error", "warning"]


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


@dataclass(frozen=True, slots=True)
class LabelCheck:
    """Findings of one label file; ``ok`` = no error (imports, no ``LBL-SHORT-LEG``).

    ``short_leg_min_candles`` is the ``LBL-SHORT-LEG`` threshold the check used (clients read
    it from here, P25.4).
    """

    ok: bool
    schema_version: int | None
    items: tuple[CheckItem, ...]
    short_leg_min_candles: int = SHORT_LEG_MIN_CANDLES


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


def check_label_file(json_path: str | Path) -> LabelCheck:
    """Findings of the label file ``json_path`` (its CSV next to it); deterministic."""
    gold = label_set_of_file(json_path)
    entry = gold.entries[0]
    if not entry.ok or entry.label_file is None:
        return LabelCheck(False, None, tuple(_issue_item(i, "error") for i in entry.issues))
    # P25.4: the checks below read the file's lower timeframe candles when it has them.
    label_file = entry.label_file
    items = [_issue_item(w, "warning") for w in label_file.warnings]
    scales = label_scales(gold)
    series, lower = label_file.analysis_series(), label_file.lower
    for key, _, count in gold.gold_counts():
        items.extend(
            CheckItem(
                severity="error",
                code=LBL_SHORT_LEG,
                message=leg.message,
                count_id=count.id,
                label=leg.label,
                leg_index=leg.leg_index,
            )
            for leg in short_legs(label_file, count)
        )
        items.extend(_audit_items(count, audit_count(series, count, key=key, lower=lower)))
        n = scales[key].n
        if n is not None:
            fit = audit_count(series, count, key=key, base_scale=n, count_scale=n, lower=lower)
            items.extend(_audit_items(count, fit))
    return LabelCheck(not errors(items), label_file.schema_version, tuple(items))


def errors(items: Sequence[CheckItem]) -> tuple[CheckItem, ...]:
    """The blocking findings of ``items``."""
    return tuple(i for i in items if i.severity == "error")


__all__ = ["CheckItem", "LabelCheck", "Severity", "check_label_file", "errors", "leg_index_of"]
