"""P18.2: single ``diagonal`` structure (R-DIA-2/3/5) and the W-X-Y-XX-Z triple structures.

P31.1: the former ``wxyxz`` kind (R-WXY-5) is ``triple_zigzag`` / ``triple_combo`` (R-WXY-1).
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.api.models import API_SCHEMA_VERSION
from elliottlens.parser import WaveNode, analyze_pivots, wave_node_to_dict
from elliottlens.parser.invalidation import compute_invalidation_level
from elliottlens.parser.schema import (
    SCHEMA_VERSION,
    outcome_to_dict,
    validate_count_tree_dict,
    wave_node_from_dict,
)
from elliottlens.pivots import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators import Leg, StructureKind, Wave, WavePosition, is_complex, is_diagonal
from elliottlens.validators.diagonal import diagonal_variant
from elliottlens.validators.impulse import is_impulse
from elliottlens.validators.types import DOUBLE_STRUCTURES, MOTIVE_STRUCTURES
from elliottlens.validators.zigzag import is_zigzag


def _pivot(index: int, price: float, kind: str) -> Pivot:
    return Pivot(
        index=index,
        timestamp=datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=5 * index),
        price=price,
        kind=kind,  # type: ignore[arg-type]
        scale=5,
    )


def _wave(
    prices: tuple[float, ...],
    structures: tuple[StructureKind, ...],
    *,
    position: WavePosition | None = None,
) -> Wave:
    up = prices[1] > prices[0]
    pivots = tuple(
        _pivot(i * 5, p, ("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"))
        for i, p in enumerate(prices)
    )
    legs = tuple(
        Leg(start=pivots[i], end=pivots[i + 1], structure=structures[i])
        for i in range(len(structures))
    )
    return Wave(legs=legs, position=position)


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


Z, I, D, F, T = (
    StructureKind.ZIGZAG,
    StructureKind.IMPULSE,
    StructureKind.DIAGONAL,
    StructureKind.FLAT,
    StructureKind.TRIANGLE,
)
WEDGE = (100.0, 120.0, 108.0, 126.0, 115.0, 130.0)


# --- StructureKind ---------------------------------------------------------------------------


def test_single_diagonal_structure_kind() -> None:
    """R-DIA-2: one ``diagonal`` structure; no separate leading/ending kinds remain."""
    assert StructureKind.DIAGONAL.value == "diagonal"
    values = {kind.value for kind in StructureKind}
    assert "leading_diagonal" not in values and "ending_diagonal" not in values
    assert MOTIVE_STRUCTURES == frozenset({StructureKind.IMPULSE, StructureKind.DIAGONAL})


@pytest.mark.parametrize("alias", ["leading_diagonal", "ending_diagonal", "diagonal"])
def test_old_diagonal_names_are_aliases(alias: str) -> None:
    """R-DIA-2: the old names are accepted as aliases of ``diagonal``."""
    assert StructureKind(alias) is StructureKind.DIAGONAL


# --- is_diagonal (R-DIA-2/3/5) --------------------------------------------------------------


@pytest.mark.parametrize(
    ("structures", "variant"),
    [((I, Z, I, Z, I), "diagonal_535"), ((Z, Z, Z, Z, Z), "diagonal_333")],
)
def test_diagonal_internal_structure_535_or_333(
    structures: tuple[StructureKind, ...], variant: str
) -> None:
    """R-DIA-3: 5-3-5-3-5 or 3-3-3-3-3; the variant is kept as information."""
    wave = _wave(WEDGE, structures)
    assert is_diagonal(wave).valid
    assert diagonal_variant(wave) == variant


@pytest.mark.parametrize("structures", [(I, Z, Z, Z, I), (Z, Z, I, Z, Z), (I, Z, I, Z, Z)])
def test_diagonal_mixed_internal_structure_is_rejected(
    structures: tuple[StructureKind, ...],
) -> None:
    """R-DIA-3: 1, 3, 5 all 5-wave or all 3-wave; never mixed."""
    result = is_diagonal(_wave(WEDGE, structures))
    assert not result.valid
    assert RuleId.R_DIA_3 in result.rule_ids
    assert diagonal_variant(_wave(WEDGE, structures)) is None


@pytest.mark.parametrize("structures", [(I, Z, I, Z, I), (Z, Z, Z, Z, Z)])
@pytest.mark.parametrize(
    "position",
    [None, WavePosition.WAVE_1, WavePosition.WAVE_5, WavePosition.WAVE_A, WavePosition.WAVE_C],
)
def test_diagonal_positions_1_5_a_c(
    structures: tuple[StructureKind, ...], position: WavePosition | None
) -> None:
    """R-DIA-5: both internal forms may be wave 1, 5, A or C (and an unknown root)."""
    assert is_diagonal(_wave(WEDGE, structures, position=position)).valid


@pytest.mark.parametrize("structures", [(I, Z, I, Z, I), (Z, Z, Z, Z, Z)])
def test_diagonal_never_wave_3(structures: tuple[StructureKind, ...]) -> None:
    """R-DIA-5: a diagonal can never be wave 3."""
    result = is_diagonal(_wave(WEDGE, structures, position=WavePosition.WAVE_3))
    assert not result.valid
    assert RuleId.R_DIA_5 in result.rule_ids


def test_other_diagonal_rules_still_hold() -> None:
    """R-DIA-1, R-DIA-4, R-DIA-6 and the 4 -> 1 overlap (R-DIA-7) apply to every diagonal.

    P31.2: the wedge condition is gone from R-DIA-2; parallel lines are valid.
    """
    short_w3 = is_diagonal(_wave((100.0, 120.0, 112.0, 122.0, 116.0, 131.0), (Z,) * 5))
    assert RuleId.R_DIA_1 in short_w3.rule_ids
    flat_w2 = is_diagonal(_wave(WEDGE, (I, F, I, Z, I)))
    assert RuleId.R_DIA_4 in flat_w2.rule_ids
    broken_w2 = is_diagonal(_wave((100.0, 120.0, 99.5, 126.0, 115.0, 130.0), (Z,) * 5))
    assert RuleId.R_DIA_6 in broken_w2.rule_ids
    parallel = is_diagonal(_wave((100.0, 120.0, 105.0, 130.0, 115.0, 140.0), (I, Z, I, Z, I)))
    assert parallel.valid
    no_overlap = is_diagonal(_wave((100.0, 120.0, 105.0, 130.0, 121.0, 140.0), (I, Z, I, Z, I)))
    assert RuleId.R_DIA_7 in no_overlap.rule_ids


def test_diagonal_slots_of_impulse_and_zigzag() -> None:
    """Impulse wave 1 and 5, zigzag A and C may be a diagonal; impulse wave 3 may not."""
    impulse = (100.0, 120.0, 110.0, 150.0, 135.0, 160.0)
    assert is_impulse(_wave(impulse, (D, Z, I, Z, D))).valid
    assert RuleId.R_IMP_4 in is_impulse(_wave(impulse, (I, Z, D, Z, I))).rule_ids
    assert is_zigzag(_wave((100.0, 80.0, 90.0, 70.0), (D, Z, D))).valid


# --- Parser ----------------------------------------------------------------------------------

# Leading diagonal 5-3-5-3-5 as the root: overlap 4 -> 1, contracting wedge.
DIAGONAL_535 = fractal_prices((100.0, 120.0, 108.0, 126.0, 115.0, 130.0), "53535")
DIAGONAL_333 = fractal_prices((100.0, 120.0, 108.0, 126.0, 115.0, 130.0), "33333")


@pytest.mark.parametrize(
    ("prices", "variant"), [(DIAGONAL_535, "diagonal_535"), (DIAGONAL_333, "diagonal_333")]
)
def test_parser_emits_one_diagonal_node_with_variant(
    prices: tuple[float, ...], variant: str
) -> None:
    """One ``diagonal`` count per pivot set (no leading/ending twins); variant in the JSON."""
    outcome = analyze_pivots(pivots_from_prices(prices), max_depth=2)
    diagonals = [c for c in outcome.counts if c.structure is StructureKind.DIAGONAL]
    assert diagonals
    keys = [(c.pivot_indices, tuple(ch.structure for ch in c.children)) for c in diagonals]
    assert len(keys) == len(set(keys))
    assert {c.diagonal_variant for c in diagonals} == {variant}
    payload = wave_node_to_dict(diagonals[0])
    assert payload["structure"] == "diagonal"
    assert payload["diagonal_variant"] == variant
    for count in outcome.counts:
        for node in _walk(count):
            assert node.structure.value not in {"leading_diagonal", "ending_diagonal"}
            if node.structure is not StructureKind.DIAGONAL:
                assert node.diagonal_variant is None


def test_tree_json_accepts_old_diagonal_names() -> None:
    """Old trees with ``leading_diagonal``/``ending_diagonal`` load as ``diagonal``."""
    outcome = analyze_pivots(pivots_from_prices(DIAGONAL_535), max_depth=2)
    payload = wave_node_to_dict(
        next(c for c in outcome.counts if c.structure is StructureKind.DIAGONAL)
    )
    payload["structure"] = "leading_diagonal"
    del payload["diagonal_variant"]
    node = wave_node_from_dict(payload)
    assert node.structure is StructureKind.DIAGONAL


def test_schema_versions_are_bumped() -> None:
    """P18.2: count-tree schema (``diagonal_variant``) and API schema version increase."""
    # 1.4 (P31.1): four complex structure names and the optional ``triangle_ended`` key.
    assert SCHEMA_VERSION == "1.4"
    # 1.2 (P18.2); 1.3 (P20.3, in_progress.tentative_extreme) and 1.4 (P22.3,
    # in_progress.overshoot_extreme + include_candles) and 1.5 (P24.6, candle range,
    # structure_changed, close endpoint) and 1.6 (P25.3, lower candles + verified_timeframe,
    # /health version, /labels/check) and 1.7 (P27.2, one-tick lower_warnings) keep the P18.2
    # fields. The count-tree SCHEMA_VERSION above is a separate version and did not change in
    # P20/P22/P24/P25/P27 (P25's verified_timeframe / lower_subwave_count are optional node
    # keys). 1.8 (P31.1) adds possible_role and the four complex structure names; 1.9 (P32.3,
    # leg sources of /labels/check), 1.10 (P33.4, its counts[]), 1.11 and 1.12 (P35)
    # and 1.13 (P36) keep them.
    assert API_SCHEMA_VERSION == "1.14"  # 1.14 (P37.1) keeps it
    outcome = analyze_pivots(pivots_from_prices(DIAGONAL_535), max_depth=2)

    validate_count_tree_dict(outcome_to_dict(outcome))


# --- W-X-Y-XX-Z (R-WXY-1) --------------------------------------------------------------------

TRIPLE = (100.0, 80.0, 92.0, 70.0, 82.0, 60.0)
# Triple zigzag. The first X is a zigzag: in a triple only XX may be a triangle (R-WXY-1).
TRIPLE_ZIGZAG = fractal_prices((100.0, 80.0, 88.0, 70.0, 78.0, 60.0), "z3z3z")


def test_triple_labels_x_and_xx() -> None:
    """R-WXY-1 / R-MZZ-2: connectors are X and XX; neither may pass W's start."""
    assert is_complex(_wave(TRIPLE, (Z, Z, Z, Z, Z))).valid
    beyond = is_complex(_wave((100.0, 80.0, 92.0, 70.0, 101.0, 60.0), (Z, Z, Z, Z, Z)))
    assert not beyond.valid
    assert any("XX" in v.message for v in beyond.violations)
    x_beyond = is_complex(_wave((100.0, 80.0, 101.0, 70.0, 82.0, 60.0), (Z, Z, Z, Z, Z)))
    assert any("Connector wave X " in v.message for v in x_beyond.violations)


def test_triple_triangle_only_as_z() -> None:
    """R-CMB-2 / R-TRI-2: of W, Y, Z in W-X-Y-XX-Z only Z may be a triangle (Y may not)."""
    wave_4 = WavePosition.WAVE_4
    assert is_complex(_wave(TRIPLE, (Z, Z, F, Z, T), position=wave_4)).valid
    result = is_complex(_wave(TRIPLE, (Z, Z, T, Z, F), position=wave_4))
    assert result.rule_ids == (RuleId.R_CMB_2,)


def test_parser_emits_triple_with_labels_w_x_y_xx_z() -> None:
    """Five zigzag components are a ``triple_zigzag`` with children W, X, Y, XX, Z."""
    outcome = analyze_pivots(pivots_from_prices(TRIPLE_ZIGZAG), max_depth=2)
    triples = [c for c in outcome.counts if c.structure is StructureKind.TRIPLE_ZIGZAG]
    assert triples
    for count in triples:
        assert [child.label for child in count.children] == ["W", "X", "Y", "XX", "Z"]
    assert all(len(c.children) == 3 for c in outcome.counts if c.structure in DOUBLE_STRUCTURES)
    assert wave_node_to_dict(triples[0])["structure"] == "triple_zigzag"


def test_triple_invalidation_is_w_start() -> None:
    """R-WXY-4: the invalidation level of a triple structure is the start of W."""
    pivots = pivots_from_prices(TRIPLE_ZIGZAG)
    outcome = analyze_pivots(pivots, max_depth=2)
    triple = next(c for c in outcome.counts if c.structure is StructureKind.TRIPLE_ZIGZAG)
    level = compute_invalidation_level(triple, {p.index: p for p in pivots})
    assert level.price == 100.0
    assert level.rule_id is RuleId.R_WXY_4
