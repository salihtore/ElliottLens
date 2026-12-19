"""Inner counts (label format v2.3, P32): which parent leg a count labels and whether it may.

A count with ``parent_id`` is the *inner count* of the parent leg that ends at ``parent_label``
(contract "İç sayım (v2.3)"). The import checks here are contract checks with ``LBL-INNER-*``
codes; the structure check reads the placement rules of ``docs/elliott_rules.md`` (R-IMP-4,
R-DIA-4/5, R-ZZ-1, R-FLT-1, R-TRI-1/2, R-WXY-1/2, R-MZZ-1, R-CMB-1/2/4) and names them in its
message. Prices and shapes are not checked here: that is the label audit (P32.3).

Human decisions (P32): the link is ``parent_id`` + ``parent_label``; a leg has at most one
primary (``is_primary``) inner count, which is the one that verifies it, while alternative inner
counts are checked on their own; a ``null`` degree on either side skips the degree check with a
warning.

Pure functions on schema-valid documents (``counts[]`` dictionaries).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from elliottlens.labels.types import STRUCTURE_LABELS, LabelIssue
from elliottlens.parser.lower_tf import interval_duration
from elliottlens.rules import RuleId
from elliottlens.validators import flat, impulse, zigzag
from elliottlens.validators.complex import SINGLE_PATTERNS, W_PATTERNS
from elliottlens.validators.types import (
    COMBO_STRUCTURES,
    COMPLEX_STRUCTURES,
    MULTIPLE_ZIGZAG_STRUCTURES,
    StructureKind,
)

#: Inner count's first/last pivot is not the parent leg's start/end: another kind, another candle
#: or (v2.4, smaller timeframe) a candle that does not open inside the parent pivot's candle.
LBL_INNER_ENDS = "LBL-INNER-ENDS"
#: v2.4: the inner count's timeframe is larger than the parent's.
LBL_INNER_INTERVAL = "LBL-INNER-INTERVAL"
#: Inner count's degree is not exactly one below the parent's degree.
LBL_INNER_DEGREE = "LBL-INNER-DEGREE"
#: Warning: the parent's or the inner count's degree is ``null``; the degree check is skipped.
LBL_INNER_DEGREE_UNKNOWN = "LBL-INNER-DEGREE-UNKNOWN"
#: A second primary inner count for the same parent leg.
LBL_INNER_DUPLICATE = "LBL-INNER-DUPLICATE"
#: The inner count's structure is not permitted in that position of the parent.
LBL_INNER_STRUCTURE = "LBL-INNER-STRUCTURE"

#: Error codes of this module (the warning is separate).
INNER_ERROR_CODES: tuple[str, ...] = (
    LBL_INNER_INTERVAL,
    LBL_INNER_ENDS,
    LBL_INNER_DEGREE,
    LBL_INNER_DUPLICATE,
    LBL_INNER_STRUCTURE,
)

_S = StructureKind
_ANY_CORRECTIVE: frozenset[StructureKind] = COMPLEX_STRUCTURES | {_S.ZIGZAG, _S.FLAT, _S.TRIANGLE}
_NO_TRIANGLE: frozenset[StructureKind] = _ANY_CORRECTIVE - {_S.TRIANGLE}
_ZIGZAG: frozenset[StructureKind] = frozenset({_S.ZIGZAG})


@dataclass(frozen=True, slots=True)
class Slot:
    """What may stand in one leg of a parent structure.

    ``structures``: permitted inner structures. ``triangle_ended``: whether a combo ending in a
    triangle may stand there (R-CMB-4). ``rules``: the rule ids that define the slot.
    """

    structures: frozenset[StructureKind]
    triangle_ended: bool
    rules: tuple[RuleId, ...]


def _slot(structures: Iterable[StructureKind], triangle_ended: bool, *rules: RuleId) -> Slot:
    return Slot(frozenset(structures), triangle_ended, rules)


_R = RuleId
# R-IMP-4 (with R-DIA-5, R-TRI-2, R-CMB-4).
_IMPULSE: dict[str, Slot] = {
    "1": _slot(impulse.ALLOWED_WAVE1_STRUCTURES, False, _R.R_IMP_4, _R.R_DIA_5),
    "2": _slot(_NO_TRIANGLE, False, _R.R_IMP_4, _R.R_CMB_4),
    "3": _slot(impulse.ALLOWED_WAVE3_STRUCTURES, False, _R.R_IMP_4, _R.R_DIA_5),
    "4": _slot(_ANY_CORRECTIVE, True, _R.R_IMP_4, _R.R_TRI_2, _R.R_CMB_4),
    "5": _slot(impulse.ALLOWED_WAVE5_STRUCTURES, False, _R.R_IMP_4, _R.R_DIA_5),
}
# R-DIA-4 / R-DIA-5. Waves 1, 3 and 5 take what either inner form allows (5-3-5-3-5: 1 and 5
# impulse or diagonal, 3 impulse; 3-3-3-3-3: zigzag, flat or complex, no triangle). Whether the
# three agree (R-DIA-3) is the audit's check, not a placement.
_DIAGONAL_THREE = _NO_TRIANGLE
_DIAGONAL: dict[str, Slot] = {
    "1": _slot(impulse.ALLOWED_WAVE1_STRUCTURES | _DIAGONAL_THREE, False, _R.R_DIA_4, _R.R_DIA_5),
    "2": _slot(COMPLEX_STRUCTURES | {_S.ZIGZAG}, False, _R.R_DIA_4, _R.R_CMB_4),
    "3": _slot(impulse.ALLOWED_WAVE3_STRUCTURES | _DIAGONAL_THREE, False, _R.R_DIA_4, _R.R_DIA_5),
    "4": _slot(COMPLEX_STRUCTURES | {_S.ZIGZAG}, False, _R.R_DIA_4, _R.R_CMB_4),
    "5": _slot(impulse.ALLOWED_WAVE5_STRUCTURES | _DIAGONAL_THREE, False, _R.R_DIA_4, _R.R_DIA_5),
}
# R-ZZ-1 (A and C with R-DIA-5; B with R-TRI-2 and R-CMB-4).
_ZIGZAG_SLOTS: dict[str, Slot] = {
    "A": _slot(zigzag.ALLOWED_A_STRUCTURES, False, _R.R_ZZ_1, _R.R_DIA_5),
    "B": _slot(_ANY_CORRECTIVE, True, _R.R_ZZ_1, _R.R_TRI_2, _R.R_CMB_4),
    "C": _slot(zigzag.ALLOWED_C_STRUCTURES, False, _R.R_ZZ_1, _R.R_DIA_5),
}
# R-FLT-1 (with R-CMB-4).
_FLAT: dict[str, Slot] = {
    "A": _slot(_NO_TRIANGLE, False, _R.R_FLT_1, _R.R_CMB_4),
    "B": _slot(_NO_TRIANGLE, False, _R.R_FLT_1, _R.R_CMB_4),
    "C": _slot(flat.ALLOWED_C_STRUCTURES, False, _R.R_FLT_1),
}
# R-TRI-1: every leg a zigzag, a double/triple zigzag or a flat.
_TRIANGLE_LEG = _slot(MULTIPLE_ZIGZAG_STRUCTURES | {_S.ZIGZAG, _S.FLAT}, False, _R.R_TRI_1)
_TRIANGLE: dict[str, Slot] = dict.fromkeys(("A", "B", "C", "D", "E"), _TRIANGLE_LEG)
# R-WXY-1: X and XX are any correction; the first X of a triple is no triangle and no
# triangle-ended combo (R-TRI-2, R-CMB-4). The X of a double and XX of a triple may be either.
_X_ANY = _slot(_ANY_CORRECTIVE, True, _R.R_WXY_1, _R.R_TRI_2, _R.R_CMB_4)
_X_FIRST_OF_THREE = _slot(_NO_TRIANGLE, False, _R.R_WXY_1, _R.R_TRI_2, _R.R_CMB_4)
# R-MZZ-1 / R-WXY-2: W, Y, Z of a multiple zigzag are zigzags.
_MZZ = _slot(_ZIGZAG, False, _R.R_MZZ_1, _R.R_WXY_2)
# R-CMB-1 / R-CMB-2 / R-WXY-2: W zigzag or flat; the last component may also be a triangle.
_DOUBLE_COMBO: dict[str, Slot] = {
    "W": _slot(W_PATTERNS, False, _R.R_CMB_1, _R.R_WXY_2),
    "X": _X_ANY,
    "Y": _slot(SINGLE_PATTERNS, False, _R.R_CMB_1, _R.R_WXY_2, _R.R_TRI_2),
}
_TRIPLE_COMBO: dict[str, Slot] = {
    "W": _slot(W_PATTERNS, False, _R.R_CMB_2, _R.R_WXY_2),
    "X": _X_FIRST_OF_THREE,
    "Y": _slot(W_PATTERNS, False, _R.R_CMB_2, _R.R_WXY_2),
    "XX": _X_ANY,
    "Z": _slot(SINGLE_PATTERNS, False, _R.R_CMB_2, _R.R_WXY_2, _R.R_TRI_2),
}
_DOUBLE_ZIGZAG: dict[str, Slot] = {"W": _MZZ, "X": _X_ANY, "Y": _MZZ}
_TRIPLE_ZIGZAG: dict[str, Slot] = {
    "W": _MZZ,
    "X": _X_FIRST_OF_THREE,
    "Y": _MZZ,
    "XX": _X_ANY,
    "Z": _MZZ,
}


def _union(*tables: Mapping[str, Slot]) -> dict[str, Slot]:
    """A slot table accepting what any of ``tables`` accepts (an untyped old complex label)."""
    out: dict[str, Slot] = {}
    for label in tables[0]:
        slots = [table[label] for table in tables]
        rules: list[RuleId] = []
        for slot in slots:
            rules.extend(r for r in slot.rules if r not in rules)
        out[label] = Slot(
            frozenset().union(*(s.structures for s in slots)),
            any(s.triangle_ended for s in slots),
            tuple(rules),
        )
    return out


#: Placement table: parent ``root_structure`` -> leg label -> slot. ``wxy`` / ``wxyxz`` (old,
#: untyped, R-WXY-1) accept what either of their two possible types accepts.
SLOTS: dict[str, dict[str, Slot]] = {
    "impulse": _IMPULSE,
    "diagonal": _DIAGONAL,
    "zigzag": _ZIGZAG_SLOTS,
    "flat": _FLAT,
    "triangle": _TRIANGLE,
    "double_zigzag": _DOUBLE_ZIGZAG,
    "double_combo": _DOUBLE_COMBO,
    "triple_zigzag": _TRIPLE_ZIGZAG,
    "triple_combo": _TRIPLE_COMBO,
    "wxy": _union(_DOUBLE_ZIGZAG, _DOUBLE_COMBO),
    "wxyxz": _union(_TRIPLE_ZIGZAG, _TRIPLE_COMBO),
}
for _alias in ("leading_diagonal", "ending_diagonal"):  # R-DIA-2 aliases
    SLOTS[_alias] = _DIAGONAL

#: Root structures that are (or may be) combos, for "triangle-ended" (R-CMB-4).
_COMBO_ROOTS = frozenset({s.value for s in COMBO_STRUCTURES} | {"wxy", "wxyxz"})


def label_structure_kinds(root_structure: str) -> frozenset[StructureKind]:
    """The structure kinds a ``root_structure`` may mean (old ``wxy``/``wxyxz``: two each)."""
    if root_structure == "wxy":
        return frozenset({_S.DOUBLE_ZIGZAG, _S.DOUBLE_COMBO})
    if root_structure == "wxyxz":
        return frozenset({_S.TRIPLE_ZIGZAG, _S.TRIPLE_COMBO})
    return frozenset({StructureKind(root_structure)})


def leg_bounds(parent_structure: str, parent_label: str) -> tuple[int, int] | None:
    """Pivot indexes ``(start, end)`` of the leg ending at ``parent_label``, or ``None``."""
    sequence = STRUCTURE_LABELS.get(parent_structure, ())
    if parent_label not in sequence[1:]:
        return None
    end = sequence.index(parent_label)
    return end - 1, end


def end_pairs(
    count: Mapping[str, Any], parent: Mapping[str, Any]
) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """``(inner pivot, parent pivot)`` indexes of the leg's start and of its end.

    ``None`` when ``count`` is not linked to an existing leg of ``parent`` (``LBL-PARENT``).
    """
    label = count["parent_label"]
    bounds = None if label is None else leg_bounds(parent["root_structure"], label)
    if bounds is None or bounds[1] >= len(parent["pivots"]) or not count["pivots"]:
        return None
    return (0, bounds[0]), (len(count["pivots"]) - 1, bounds[1])


def same_point(
    inner_time: datetime, parent_time: datetime, parent_step: timedelta
) -> bool:
    """v2.4: whether the inner candle opens inside the parent's, ``[t, t + parent_step)``."""
    return parent_time <= inner_time < parent_time + parent_step


def primary_inner_counts(
    counts: Sequence[Mapping[str, Any]],
) -> dict[tuple[str, str], Mapping[str, Any]]:
    """``(parent_id, parent_label) -> first primary inner count`` (P32 decision 2)."""
    out: dict[tuple[str, str], Mapping[str, Any]] = {}
    for count in counts:
        parent_id, label = count["parent_id"], count["parent_label"]
        if parent_id is None or label is None or not count["is_primary"]:
            continue
        out.setdefault((parent_id, label), count)
    return out


def is_triangle_ended(
    count: Mapping[str, Any], inner: Mapping[tuple[str, str], Mapping[str, Any]]
) -> bool:
    """R-CMB-4: a combo whose last component (Y, or Z) is labelled a triangle by its inner count."""
    if count["root_structure"] not in _COMBO_ROOTS:
        return False
    last = STRUCTURE_LABELS[count["root_structure"]][-1]
    pivots = count["pivots"]
    if len(pivots) < len(STRUCTURE_LABELS[count["root_structure"]]):
        return False
    child = inner.get((count["id"], last))
    return child is not None and child["root_structure"] == "triangle"


def degree_below(degree: str, degrees: Sequence[str]) -> str | None:
    """The degree one below ``degree`` in ``degrees`` (largest first), ``None`` at the bottom."""
    index = degrees.index(degree) + 1
    return degrees[index] if index < len(degrees) else None


def _rules_text(rules: Iterable[RuleId]) -> str:
    return ", ".join(rule.value for rule in rules)


def structure_issue(
    parent_structure: str,
    parent_label: str,
    count: Mapping[str, Any],
    inner: Mapping[tuple[str, str], Mapping[str, Any]],
) -> str | None:
    """Why ``count`` may not be the inner count of that parent leg, or ``None`` when it may."""
    slot = SLOTS[parent_structure][parent_label]
    kinds = label_structure_kinds(count["root_structure"])
    where = f"{parent_structure} {parent_label}"
    if not kinds & slot.structures:
        allowed = ", ".join(sorted(s.value for s in slot.structures))
        return (
            f"{_rules_text(slot.rules)}: {count['root_structure']} {where} konumunda olamaz "
            f"(izinli: {allowed})"
        )
    if is_triangle_ended(count, inner) and not slot.triangle_ended:
        return (
            f"{RuleId.R_CMB_4.value}: üçgenle biten kombo {where} konumunda olamaz "
            "(yalnızca itkinin 4'ü, zigzagın B'si, ikilide X, üçlüde XX)"
        )
    return None


def sibling_issues(
    parent: Mapping[str, Any], inner: Mapping[tuple[str, str], Mapping[str, Any]]
) -> list[tuple[str, str]]:
    """R-CMB-1 / R-CMB-2 across the primary inner counts of a combo's W, Y (and Z).

    Returns ``(leg label, message)`` pairs: a double combo's W and Y are not both zigzags
    (that is a double zigzag); a triple combo has at most one zigzag among W, Y and Z.
    """
    structure = parent["root_structure"]
    if structure not in ("double_combo", "triple_combo"):
        return []
    components = ("W", "Y") if structure == "double_combo" else ("W", "Y", "Z")
    zigzags = [
        label
        for label in components
        if (child := inner.get((parent["id"], label))) is not None
        and child["root_structure"] == "zigzag"
    ]
    if structure == "double_combo" and len(zigzags) == len(components):
        message = (
            f"{RuleId.R_CMB_1.value}: ikili komboda W ve Y ikisi de zigzag olamaz "
            "(zigzag-X-zigzag ikili zigzagdır, R-MZZ-1)"
        )
        return [("Y", message)]
    if structure == "triple_combo" and len(zigzags) > 1:
        message = (
            f"{RuleId.R_CMB_2.value}: üçlü komboda W, Y, Z içinde en fazla bir zigzag olur "
            f"({', '.join(zigzags)} zigzag)"
        )
        return [(zigzags[-1], message)]
    return []


def check_inner_counts(
    counts: Sequence[Mapping[str, Any]],
    degrees: Sequence[str],
    file_name: str,
    file_interval: str | None = None,
) -> tuple[list[LabelIssue], list[LabelIssue]]:
    """``(errors, warnings)`` of every inner count of a schema-valid document (P32.2).

    Only counts whose parent link is sound are checked (``LBL-PARENT`` reports the rest: parent
    missing, itself, a cycle, no such leg, or the leg's pivots missing). ``file_interval``
    (v2.4): the timeframe of the counts without an ``interval``.
    """
    by_id: dict[str, Mapping[str, Any]] = {}
    for count in counts:
        by_id.setdefault(count["id"], count)
    inner = primary_inner_counts(counts)
    errors: list[LabelIssue] = []
    warnings: list[LabelIssue] = []
    seen_primary: set[tuple[str, str]] = set()
    for count in counts:
        parent_id, label = count["parent_id"], count["parent_label"]
        if parent_id is None or label is None or parent_id == count["id"]:
            continue
        parent = by_id.get(parent_id)
        if parent is None or _in_cycle(count["id"], by_id):
            continue
        pairs = end_pairs(count, parent)
        if pairs is None:
            continue
        count_id = count["id"]
        start_label = STRUCTURE_LABELS[parent["root_structure"]][pairs[0][1]]
        leg = f"{parent_id} {start_label}→{label}"

        if count["is_primary"]:
            key = (parent_id, label)
            if key in seen_primary:
                errors.append(
                    LabelIssue(
                        file_name,
                        LBL_INNER_DUPLICATE,
                        f"{leg} bacağının zaten birincil bir iç sayımı var "
                        f"({inner[key]['id']}); ikincisi is_primary=false olmalı",
                        count_id,
                    )
                )
            seen_primary.add(key)

        interval = count.get("interval") or file_interval
        parent_interval = parent.get("interval") or file_interval
        if interval == parent_interval or _is_smaller(interval, parent_interval):
            step = None if interval == parent_interval else interval_duration(parent_interval)
            errors.extend(
                _end_issues(count, parent, pairs, leg, file_name, parent_interval, step)
            )
        else:
            errors.append(
                LabelIssue(
                    file_name,
                    LBL_INNER_INTERVAL,
                    f"iç sayımın zaman dilimi {interval}, üst sayımınki ({parent_id}) "
                    f"{parent_interval}; aynı ya da daha küçük olmalı",
                    count_id,
                )
            )

        parent_degree, degree = parent["degree"], count["degree"]
        if parent_degree is None or degree is None:
            side = "üst sayımın" if parent_degree is None else "iç sayımın"
            warnings.append(
                LabelIssue(
                    file_name,
                    LBL_INNER_DEGREE_UNKNOWN,
                    f"{side} derecesi null; derece denetimi atlandı ({leg})",
                    count_id,
                )
            )
        else:
            expected = degree_below(parent_degree, degrees)
            if degree != expected:
                want = "yok (en küçük derece)" if expected is None else expected
                errors.append(
                    LabelIssue(
                        file_name,
                        LBL_INNER_DEGREE,
                        f"iç sayımın derecesi {degree}; üst sayım {parent_degree} olduğu için "
                        f"bir alt derece bekleniyordu: {want}",
                        count_id,
                    )
                )

        reason = structure_issue(parent["root_structure"], label, count, inner)
        if reason is not None:
            errors.append(LabelIssue(file_name, LBL_INNER_STRUCTURE, reason, count_id))

    for parent in counts:
        for label, message in sibling_issues(parent, inner):
            child = inner[(parent["id"], label)]
            errors.append(LabelIssue(file_name, LBL_INNER_STRUCTURE, message, child["id"]))
    return errors, warnings


def _is_smaller(interval: str | None, other: str | None) -> bool:
    small, large = interval_duration(interval), interval_duration(other)
    return small is not None and large is not None and small < large


def _end_issues(
    count: Mapping[str, Any],
    parent: Mapping[str, Any],
    pairs: tuple[tuple[int, int], tuple[int, int]],
    leg: str,
    file_name: str,
    parent_interval: str | None,
    parent_step: timedelta | None,
) -> list[LabelIssue]:
    """``LBL-INNER-ENDS`` at both ends; ``parent_step`` is ``None`` on the same timeframe."""
    pivots = count["pivots"]
    issues: list[LabelIssue] = []
    for (index, target), side in zip(pairs, ("başlangıcı", "bitişi"), strict=True):
        pivot, end = pivots[index], parent["pivots"][target]
        # v2.4: the drawn prices are free; the same candle and kind is the same wick (R-MEAS-1).
        if parent_step is None:
            same_time = pivot["time"] == end["time"]
            want = "aynı mum ve aynı tür olmalı"
        else:
            same_time = same_point(
                datetime.fromisoformat(pivot["time"]),
                datetime.fromisoformat(end["time"]),
                parent_step,
            )
            want = f"o {parent_interval} mumunun içinde [t, t + {parent_interval}) ve aynı tür olmalı"
        if not same_time or pivot["kind"] != end["kind"]:
            which = "ilk" if index == 0 else "son"
            issues.append(
                LabelIssue(
                    file_name,
                    LBL_INNER_ENDS,
                    f"iç sayımın {which} pivotu {pivot['time']} {pivot['kind']}, "
                    f"üst bacağın ({leg}) {side} {end['time']} {end['kind']}; {want}",
                    count["id"],
                    index,
                    pivot["label"],
                )
            )
    if len(pivots) == 1:
        return issues[:1] if issues else []
    return issues


def _in_cycle(count_id: str, by_id: Mapping[str, Mapping[str, Any]]) -> bool:
    visited: set[str] = set()
    current: str | None = count_id
    while current is not None:
        if current in visited:
            return True
        visited.add(current)
        node = by_id.get(current)
        current = None if node is None else node["parent_id"]
    return False


__all__ = [
    "INNER_ERROR_CODES",
    "LBL_INNER_DEGREE",
    "LBL_INNER_DEGREE_UNKNOWN",
    "LBL_INNER_DUPLICATE",
    "LBL_INNER_ENDS",
    "LBL_INNER_STRUCTURE",
    "SLOTS",
    "Slot",
    "check_inner_counts",
    "degree_below",
    "is_triangle_ended",
    "label_structure_kinds",
    "leg_bounds",
    "primary_inner_counts",
    "sibling_issues",
    "structure_issue",
]
