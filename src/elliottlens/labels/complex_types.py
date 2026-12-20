"""P31.5: which of the four complex types an old ``wxy``/``wxyxz`` label is (R-WXY-1).

Old labels do not name the type. It follows from the kinds of W, Y (and Z): all zigzags is a
zigzag type (R-MZZ-1), otherwise a combo (R-CMB-1, R-CMB-2). The kinds are read from the
candles: the structures the parser verifies for the hand-made leg (R-FRC-4, R-FRC-5). A type is
assigned only when one type remains possible; everything else is reported, never guessed, and
no file is written.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import product

from elliottlens.labels.audit import CountAudit, LegAudit, audit_count
from elliottlens.labels.goldset import GoldSet
from elliottlens.labels.types import UNTYPED_COMPLEX_LABELS
from elliottlens.validators.types import MULTIPLE_ZIGZAG_STRUCTURES, StructureKind

# R-WXY-2: W, Y and Z are single patterns; their leg labels.
COMPONENT_LABELS: frozenset[str] = frozenset({"W", "Y", "Z"})
_ZIGZAG = StructureKind.ZIGZAG
_SINGLE: frozenset[StructureKind] = frozenset(
    {StructureKind.ZIGZAG, StructureKind.FLAT, StructureKind.TRIANGLE}
)
# R-CMB-2: at most one zigzag among W, Y and Z of a triple combo.
MAX_TRIPLE_COMBO_ZIGZAGS: int = 1
TRIPLE_COMPONENTS: int = 3


@dataclass(frozen=True, slots=True)
class OldComplexLabel:
    """One ``wxy``/``wxyxz`` label and the type the candles give it.

    Attributes:
        key: Gold count key ``{json stem}#{count id}``.
        root_structure: The name written in the file.
        possible: Types the verified legs allow.
        assigned: The only possible type, or ``None``.
        reason: Human readable basis (Turkish), with the legs that decide or are open.
    """

    key: str
    root_structure: str
    possible: tuple[StructureKind, ...]
    assigned: StructureKind | None
    reason: str


def _leg_kinds(verified: Sequence[str]) -> frozenset[StructureKind]:
    """Single patterns the leg may be; unverified or generic ``corrective`` leaves all open."""
    kinds = {StructureKind(name) for name in verified}
    if not kinds or StructureKind.CORRECTIVE in kinds:
        return _SINGLE
    return frozenset(kinds & _SINGLE)


def _type_of(kinds: tuple[StructureKind, ...]) -> StructureKind | None:
    """The type of W, Y (, Z) kinds (R-MZZ-1, R-CMB-1, R-CMB-2), ``None`` if there is none."""
    zigzags = kinds.count(_ZIGZAG)
    triple = len(kinds) == TRIPLE_COMPONENTS
    if zigzags == len(kinds):
        return StructureKind.TRIPLE_ZIGZAG if triple else StructureKind.DOUBLE_ZIGZAG
    # R-WXY-2, R-CMB-2: a triangle only as the last component.
    if StructureKind.TRIANGLE in kinds[:-1]:
        return None
    if not triple:
        return StructureKind.DOUBLE_COMBO
    return StructureKind.TRIPLE_COMBO if zigzags <= MAX_TRIPLE_COMBO_ZIGZAGS else None


def possible_types(
    root_structure: str, component_structures: Sequence[Sequence[str]]
) -> tuple[StructureKind, ...]:
    """Types an old label may have, given the verified structures of W, Y (and Z), in order."""
    types = {_type_of(kinds) for kinds in product(*map(_leg_kinds, component_structures))}
    return tuple(kind for kind in UNTYPED_COMPLEX_LABELS[root_structure] if kind in types)


def _leg_text(leg: LegAudit) -> str:
    if not leg.verified_structures:
        return f"{leg.label}: doğrulanmadı"
    return f"{leg.label}: {'/'.join(leg.verified_structures)}"


def _reason(possible: tuple[StructureKind, ...], legs: Sequence[LegAudit]) -> str:
    found = "; ".join(_leg_text(leg) for leg in legs)
    if len(possible) == 1:
        rule = "R-MZZ-1" if possible[0] in MULTIPLE_ZIGZAG_STRUCTURES else "R-CMB-1, R-CMB-2"
        return f"{found} ({rule})"
    if not possible:
        return f"{found}; hiçbir türe uymuyor (R-WXY-2, R-CMB-2)"
    return f"{found}; tür fiyattan çıkmıyor"


def classify_old_label(audit: CountAudit) -> OldComplexLabel:
    """Type of an old complex label from its audit (``audit_count``); pure."""
    legs = [leg for leg in audit.legs if leg.label in COMPONENT_LABELS]
    if not audit.complete:
        possible = UNTYPED_COMPLEX_LABELS[audit.root_structure]
        return OldComplexLabel(
            audit.key, audit.root_structure, possible, None, "sayım eksik; tür çıkarılamaz"
        )
    possible = possible_types(audit.root_structure, [leg.verified_structures for leg in legs])
    return OldComplexLabel(
        key=audit.key,
        root_structure=audit.root_structure,
        possible=possible,
        assigned=possible[0] if len(possible) == 1 else None,
        reason=_reason(possible, legs),
    )


def untyped_counts(gold: GoldSet) -> tuple[OldComplexLabel, ...]:
    """Every ``wxy``/``wxyxz`` label of a gold set with its type or the reason it has none."""
    return tuple(
        classify_old_label(
            audit_count(
                label_file.candles_of(count),
                count,
                key=key,
                lower=label_file.lower_of(count),
                strict=True,  # the kinds of W, Y, Z are read from the candles (R-FRC-4/5)
            )
        )
        for key, label_file, count in gold.gold_counts()
        if count.root_structure in UNTYPED_COMPLEX_LABELS
    )


__all__ = ["OldComplexLabel", "classify_old_label", "possible_types", "untyped_counts"]
