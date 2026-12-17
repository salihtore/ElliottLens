"""Complex correction validators: double/triple zigzag and double/triple combo.

Implements R-WXY-1..3 and R-WXY-6..7 (common rules), R-MZZ-1..2 (zigzag types) and
R-CMB-1..4 (combos) with R-MEAS-1/R-MEAS-2: every price check compares leg END pivots, with
no tolerance; exact equality is not a violation. The invalidation level (R-WXY-4) is computed
in ``parser.invalidation``.
"""

from __future__ import annotations

from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import (
    COMBO_STRUCTURES,
    TRIPLE_STRUCTURES,
    Leg,
    Result,
    StructureKind,
    Wave,
    WavePosition,
)

_COMMON_RULES: tuple[RuleId, ...] = (
    RuleId.R_MEAS_1,
    RuleId.R_MEAS_2,
    RuleId.R_WXY_1,
    RuleId.R_WXY_2,
    RuleId.R_WXY_3,
)
# Rules a validated node of each type satisfied.
APPLIED_RULES: dict[StructureKind, tuple[RuleId, ...]] = {
    StructureKind.DOUBLE_ZIGZAG: (
        *_COMMON_RULES, RuleId.R_WXY_7, RuleId.R_MZZ_1, RuleId.R_MZZ_2,
    ),
    StructureKind.TRIPLE_ZIGZAG: (
        *_COMMON_RULES, RuleId.R_WXY_6, RuleId.R_WXY_7, RuleId.R_MZZ_1, RuleId.R_MZZ_2,
    ),
    StructureKind.DOUBLE_COMBO: (
        *_COMMON_RULES, RuleId.R_WXY_7, RuleId.R_CMB_1, RuleId.R_CMB_3, RuleId.R_CMB_4,
    ),
    StructureKind.TRIPLE_COMBO: (
        *_COMMON_RULES, RuleId.R_WXY_6, RuleId.R_WXY_7, RuleId.R_CMB_2, RuleId.R_CMB_3,
        RuleId.R_CMB_4,
    ),
}

# R-WXY-1: labels of a double and of a triple structure; there is nothing longer.
DOUBLE_LABELS: tuple[str, ...] = ("W", "X", "Y")
TRIPLE_LABELS: tuple[str, ...] = ("W", "X", "Y", "XX", "Z")
DOUBLE_LEG_COUNT: int = len(DOUBLE_LABELS)
TRIPLE_LEG_COUNT: int = len(TRIPLE_LABELS)

# R-WXY-2: W, Y and Z are single patterns; W is never a triangle.
SINGLE_PATTERNS: frozenset[StructureKind] = frozenset(
    {StructureKind.ZIGZAG, StructureKind.FLAT, StructureKind.TRIANGLE}
)
W_PATTERNS: frozenset[StructureKind] = SINGLE_PATTERNS - {StructureKind.TRIANGLE}
# R-WXY-7: triangles among the direct components W, X, Y, XX, Z.
MAX_DIRECT_TRIANGLES: int = 1
# R-CMB-2: zigzags among W, Y, Z of a triple combo.
MAX_TRIPLE_COMBO_ZIGZAGS: int = 1

# R-CMB-4: places of a triangle-ended combo (as a triangle, R-TRI-2). Which B or X it is
# (zigzag B, XX of a triple) is checked by the parent's validator. An unknown root is no place.
TRIANGLE_ENDED_COMBO_POSITIONS: frozenset[WavePosition] = frozenset(
    {WavePosition.WAVE_4, WavePosition.WAVE_B, WavePosition.WAVE_X}
)
# R-CMB-4: places of the other combos: impulse 2 and 4, zigzag B, flat A and B, the legs of a
# diagonal and the X waves. Never a triangle leg (D, E; A and B are checked by the triangle).
COMBO_POSITIONS: frozenset[WavePosition] = TRIANGLE_ENDED_COMBO_POSITIONS | {
    WavePosition.WAVE_1,
    WavePosition.WAVE_2,
    WavePosition.WAVE_3,
    WavePosition.WAVE_5,
    WavePosition.WAVE_A,
}


def complex_structure(wave: Wave) -> StructureKind | None:
    """R-WXY-1 type named by the components: every W, Y (and Z) a zigzag -> zigzag type.

    ``None`` when ``wave`` has neither 3 nor 5 legs. The type is only a name here; whether the
    wave is valid is decided by ``is_complex``.
    """
    if len(wave) not in (DOUBLE_LEG_COUNT, TRIPLE_LEG_COUNT):
        return None
    triple = len(wave) == TRIPLE_LEG_COUNT
    if all(leg.structure is StructureKind.ZIGZAG for leg in wave.legs[::2]):
        return StructureKind.TRIPLE_ZIGZAG if triple else StructureKind.DOUBLE_ZIGZAG
    return StructureKind.TRIPLE_COMBO if triple else StructureKind.DOUBLE_COMBO


def _component_violations(labels: tuple[str, ...], wave: Wave) -> list[Violation]:
    """R-WXY-1 (X waves), R-WXY-2 (single patterns) and R-WXY-7 (one direct triangle)."""
    found: list[Violation] = []
    triple = len(wave) == TRIPLE_LEG_COUNT
    for idx, (label, leg) in enumerate(zip(labels, wave.legs, strict=True)):
        if idx % 2 == 1:
            if not leg.is_corrective_structure:
                found.append(
                    Violation(
                        RuleId.R_WXY_1,
                        f"Connector wave {label} must be corrective (3-wave), "
                        f"got {leg.structure.value}",
                    )
                )
            elif triple and idx == 1 and _is_triangle_like(leg):
                found.append(
                    Violation(
                        RuleId.R_WXY_1,
                        f"Connector wave {label} of a triple structure may not be a triangle "
                        f"or a triangle-ended combo, got {leg.structure.value}",
                    )
                )
            continue
        allowed = W_PATTERNS if idx == 0 else SINGLE_PATTERNS
        if leg.structure not in allowed:
            kinds = "zigzag or flat" if idx == 0 else "zigzag, flat, or triangle"
            found.append(
                Violation(
                    RuleId.R_WXY_2,
                    f"Wave {label} must be a single pattern ({kinds}), got {leg.structure.value}",
                )
            )
    triangles = [
        label
        for label, leg in zip(labels, wave.legs, strict=True)
        if leg.structure is StructureKind.TRIANGLE
    ]
    if len(triangles) > MAX_DIRECT_TRIANGLES:
        found.append(
            Violation(
                RuleId.R_WXY_7,
                f"At most {MAX_DIRECT_TRIANGLES} direct component may be a triangle, "
                f"got {', '.join(triangles)}",
            )
        )
    return found


def _is_triangle_like(leg: Leg) -> bool:
    return leg.structure is StructureKind.TRIANGLE or leg.is_triangle_ended_combo


def _type_violations(structure: StructureKind, wave: Wave) -> list[Violation]:
    """R-MZZ-1, R-CMB-1 or R-CMB-2: the component patterns of the claimed type."""
    labels = TRIPLE_LABELS if structure in TRIPLE_STRUCTURES else DOUBLE_LABELS
    actionary = list(zip(labels[::2], wave.legs[::2], strict=True))
    zigzags = [label for label, leg in actionary if leg.structure is StructureKind.ZIGZAG]
    if structure not in COMBO_STRUCTURES:
        return [
            Violation(
                RuleId.R_MZZ_1,
                f"Wave {label} of a {structure.value} must be a zigzag, got {leg.structure.value}",
            )
            for label, leg in actionary
            if leg.structure is not StructureKind.ZIGZAG
        ]
    if structure is StructureKind.DOUBLE_COMBO:
        if len(zigzags) == len(actionary):
            return [
                Violation(
                    RuleId.R_CMB_1,
                    "Zigzag-X-zigzag is a double zigzag (R-MZZ-1), not a double combo",
                )
            ]
        return []
    found: list[Violation] = []
    if len(zigzags) > MAX_TRIPLE_COMBO_ZIGZAGS:
        found.append(
            Violation(
                RuleId.R_CMB_2,
                f"A triple combo has at most {MAX_TRIPLE_COMBO_ZIGZAGS} zigzag among W, Y, Z, "
                f"got {', '.join(zigzags)}",
            )
        )
    if wave.legs[2].structure is StructureKind.TRIANGLE:
        found.append(
            Violation(
                RuleId.R_CMB_2,
                "Wave Y of a triple combo must be zigzag or flat, got triangle",
            )
        )
    return found


def _price_violations(
    structure: StructureKind, labels: tuple[str, ...], wave: Wave
) -> list[Violation]:
    """R-WXY-3, R-WXY-6, R-MZZ-2 and R-CMB-3 on the end pivots (R-MEAS-1, R-MEAS-2)."""
    found: list[Violation] = []
    w_leg = wave.legs[0]
    up = w_leg.direction == "up"
    w_start = w_leg.start.price

    def _beyond(price: float, limit: float) -> bool:
        return price < limit if up else price > limit

    for label, leg in zip(labels[::2], wave.legs[::2], strict=True):
        if leg.direction != w_leg.direction:
            found.append(
                Violation(
                    RuleId.R_WXY_3,
                    f"Wave {label} must move in Wave W's direction ({w_leg.direction})",
                )
            )
    # X and XX stay inside W's start in all four types.
    start_rule = RuleId.R_CMB_3 if structure in COMBO_STRUCTURES else RuleId.R_MZZ_2
    for label, leg in zip(labels[1::2], wave.legs[1::2], strict=True):
        if _beyond(leg.end.price, w_start):
            found.append(
                Violation(
                    start_rule,
                    f"Connector wave {label} end ({leg.end.price}) moved beyond "
                    f"Wave W start ({w_start})",
                )
            )
    if structure in TRIPLE_STRUCTURES:
        x_end, xx_end = wave.legs[1].end.price, wave.legs[3].end.price
        if _beyond(xx_end, x_end):
            found.append(
                Violation(
                    RuleId.R_WXY_6,
                    f"Connector wave XX end ({xx_end}) moved beyond Wave X end ({x_end})",
                )
            )
    return found


def _placement_violations(wave: Wave) -> list[Violation]:
    """R-CMB-4: where a combo may stand; an unknown position only blocks a triangle-ended one."""
    position = wave.position
    if wave.legs[-1].structure is StructureKind.TRIANGLE:
        if position is None or position not in TRIANGLE_ENDED_COMBO_POSITIONS:
            got = "an unknown position" if position is None else f"position {position.value}"
            return [
                Violation(
                    RuleId.R_CMB_4,
                    "A triangle-ended combo is only permitted in impulse Wave 4, zigzag B, X of "
                    f"a double or XX of a triple; got {got}",
                )
            ]
    elif position is not None and position not in COMBO_POSITIONS:
        return [
            Violation(RuleId.R_CMB_4, f"A combo is not permitted in position {position.value}")
        ]
    return []


def is_complex(wave: Wave, structure: StructureKind | None = None) -> Result:
    """Validate a complex correction of the given type with every violation.

    Implements:
        - ``R-WXY-1``: 3 legs W-X-Y or 5 legs W-X-Y-XX-Z; X and XX are corrections of any
          kind, but X of a triple is no triangle or triangle-ended combo.
        - ``R-WXY-2``: W, Y, Z are single patterns (zigzag, flat, triangle); W is no triangle.
        - ``R-WXY-3``: W, Y and Z share one direction.
        - ``R-WXY-6``: XX does not pass the end of X.
        - ``R-WXY-7``: at most one triangle among the direct components.
        - ``R-MZZ-1``/``R-MZZ-2``: zigzag types: W, Y, Z zigzags; X, XX do not pass W's
          start.
        - ``R-CMB-1``/``R-CMB-2``: allowed combo sequences (a double of two zigzags is no
          combo; a triple has at most one zigzag and no triangle as Y).
        - ``R-CMB-3``: X and XX of a combo do not pass W's start.
        - ``R-CMB-4``: placement (``wave.position``; ``None`` = unknown root).

    Args:
        wave: Candidate ``Wave`` with its ``position`` in the parent.
        structure: Claimed type; ``None`` = the type its components name
            (``complex_structure``).

    Returns:
        ``Result.ok()`` if valid, otherwise ``Result.fail(...)`` with every violation.
    """
    if len(wave) not in (DOUBLE_LEG_COUNT, TRIPLE_LEG_COUNT):
        return Result.fail(
            Violation(
                RuleId.R_WXY_1,
                f"A complex correction requires {DOUBLE_LEG_COUNT} (W-X-Y) or "
                f"{TRIPLE_LEG_COUNT} (W-X-Y-XX-Z) legs, got {len(wave)}",
            )
        )
    kind = complex_structure(wave) if structure is None else structure
    assert kind is not None  # the leg count is 3 or 5
    labels = TRIPLE_LABELS if kind in TRIPLE_STRUCTURES else DOUBLE_LABELS
    if len(wave) != len(labels):
        return Result.fail(
            Violation(
                RuleId.R_WXY_1,
                f"A {kind.value} requires {len(labels)} legs ({'-'.join(labels)}), "
                f"got {len(wave)}",
            )
        )
    violations = [
        *_component_violations(labels, wave),
        *_type_violations(kind, wave),
        *_price_violations(kind, labels, wave),
    ]
    if kind in COMBO_STRUCTURES:
        violations.extend(_placement_violations(wave))
    return Result.from_violations(violations)


def is_double_zigzag(wave: Wave) -> Result:
    """``is_complex`` for a double zigzag (R-MZZ-1, R-MZZ-2)."""
    return is_complex(wave, StructureKind.DOUBLE_ZIGZAG)


def is_triple_zigzag(wave: Wave) -> Result:
    """``is_complex`` for a triple zigzag (R-MZZ-1, R-MZZ-2)."""
    return is_complex(wave, StructureKind.TRIPLE_ZIGZAG)


def is_double_combo(wave: Wave) -> Result:
    """``is_complex`` for a double combo (R-CMB-1, R-CMB-3, R-CMB-4)."""
    return is_complex(wave, StructureKind.DOUBLE_COMBO)


def is_triple_combo(wave: Wave) -> Result:
    """``is_complex`` for a triple combo (R-CMB-2, R-CMB-3, R-CMB-4)."""
    return is_complex(wave, StructureKind.TRIPLE_COMBO)


__all__ = [
    "APPLIED_RULES",
    "COMBO_POSITIONS",
    "DOUBLE_LABELS",
    "DOUBLE_LEG_COUNT",
    "SINGLE_PATTERNS",
    "TRIANGLE_ENDED_COMBO_POSITIONS",
    "TRIPLE_LABELS",
    "TRIPLE_LEG_COUNT",
    "W_PATTERNS",
    "complex_structure",
    "is_complex",
    "is_double_combo",
    "is_double_zigzag",
    "is_triple_combo",
    "is_triple_zigzag",
]
