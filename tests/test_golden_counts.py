"""Golden regression tests ensuring the parser never produces invalid counts (P4.5)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from elliottlens.parser import (
    BASE_UNVERIFIED_LABEL,
    WaveNode,
    analyze_pivots,
    outcome_to_dict,
    validate_count_tree_dict,
)
from elliottlens.pivots import Pivot
from elliottlens.validators import (
    Leg,
    StructureKind,
    Wave,
    WavePosition,
    is_complex,
    is_diagonal,
    is_flat,
    is_impulse,
    is_triangle,
    is_zigzag,
)
from elliottlens.validators.types import COMPLEX_STRUCTURES

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_COUNTS_PATH = ROOT / "tests" / "golden" / "verified_wave_counts.json"
GOLDEN_XRP_PATH = ROOT / "tests" / "golden" / "xrp_c_5m_pixel_pivots_N25.json"


def _pivots_from_prices(prices: list[float]) -> tuple[Pivot, ...]:
    up = prices[1] > prices[0]
    return tuple(
        Pivot(
            index=i * 5,
            timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=25 * i),
            price=float(p),
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=5,
        )
        for i, p in enumerate(prices)
    )


def _child_position(label: str) -> WavePosition:
    """Position named by a child's label; XX is an X wave (R-WXY-1)."""
    return WavePosition.WAVE_X if label == "XX" else WavePosition(label)


def _assert_tree_strictly_valid(
    node: WaveNode,
    pivots_by_bar: dict[int, Pivot],
    *,
    position: WavePosition | None = None,
) -> None:
    """Recursively re-validate every non-leaf WaveNode against Faz 3 validators.

    Base-degree nodes (R-FRC-4: every child is an unverified leg without interior pivots)
    cannot carry internal-structure labels, so they are re-validated on price geometry only:
    a 3-leg node must be ``corrective``; a 5-leg motive node must satisfy the impulse or
    diagonal price rules under a hypothetical 5-3-5-3-5 / 3-3-3-3-3 labeling.
    """
    if not node.children:
        return

    if all(not child.verified for child in node.children):
        _assert_base_degree_node_valid(node, pivots_by_bar, position=position)
        return
    assert all(child.verified for child in node.children), node.pivot_indices

    legs: list[Leg] = []
    for child in node.children:
        # R-CMB-4, R-TRI-2, R-DIA-5 depend on where the child stands in its parent.
        _assert_tree_strictly_valid(child, pivots_by_bar, position=_child_position(child.label))
        sub_legs = tuple(
            Leg(
                start=pivots_by_bar[gc.start_pivot_index],
                end=pivots_by_bar[gc.end_pivot_index],
                structure=gc.structure,
            )
            for gc in child.children
        )
        legs.append(
            Leg(
                start=pivots_by_bar[child.start_pivot_index],
                end=pivots_by_bar[child.end_pivot_index],
                structure=child.structure,
                subwaves=sub_legs,
                geometric_three=(child.structure is StructureKind.CORRECTIVE and not sub_legs),
            )
        )

    wave = Wave(legs=tuple(legs), position=position)
    if node.structure is StructureKind.IMPULSE:
        res = is_impulse(wave)
    elif node.structure is StructureKind.DIAGONAL:
        res = is_diagonal(wave)
    elif node.structure is StructureKind.ZIGZAG:
        res = is_zigzag(wave)
    elif node.structure is StructureKind.FLAT:
        res = is_flat(wave)
    elif node.structure is StructureKind.TRIANGLE:
        res = is_triangle(wave, position=position)
    elif node.structure in COMPLEX_STRUCTURES:
        res = is_complex(wave, node.structure)
    else:
        pytest.fail(f"Unexpected non-leaf structure: {node.structure}")

    assert res.valid, f"Parser produced invalid {node.structure.value}: {res.violations}"


def _assert_base_degree_node_valid(
    node: WaveNode,
    pivots_by_bar: dict[int, Pivot],
    *,
    position: WavePosition | None,
) -> None:
    bars = node.pivot_indices
    pivots = [pivots_by_bar[i] for i in bars]
    assert all(leaf.label == BASE_UNVERIFIED_LABEL for leaf in node.children)
    assert (pivots[-1].price > pivots[0].price) == (pivots[1].price > pivots[0].price)
    if node.structure is StructureKind.CORRECTIVE:
        assert len(node.children) == 3
        return
    assert len(node.children) == 5, f"Unexpected base-degree {node.structure.value}"
    if node.structure is StructureKind.IMPULSE:
        kinds = (StructureKind.IMPULSE, StructureKind.CORRECTIVE) * 2 + (StructureKind.IMPULSE,)
    else:
        kinds = (StructureKind.CORRECTIVE,) * 5
    legs = tuple(
        Leg(start=a, end=b, structure=kind)
        for a, b, kind in zip(pivots, pivots[1:], kinds, strict=False)
    )
    wave = Wave(legs=legs, position=position)
    if node.structure is StructureKind.IMPULSE:
        res = is_impulse(wave)
    elif node.structure is StructureKind.DIAGONAL:
        res = is_diagonal(wave)
    else:
        pytest.fail(f"Unexpected base-degree structure: {node.structure}")
    assert res.valid, f"Base-degree {node.structure.value} breaks price rules: {res.violations}"


def _load_cases() -> list[dict[str, Any]]:
    payload = json.loads(GOLDEN_COUNTS_PATH.read_text(encoding="utf-8"))
    return list(payload["cases"])


@pytest.mark.parametrize("case", _load_cases(), ids=lambda c: c["id"])
def test_golden_verified_count_case_produces_only_valid_counts(case: dict[str, Any]) -> None:
    """Every golden scenario matches expected/forbidden structures with zero invalid counts."""
    pivots = _pivots_from_prices(case["prices"])
    pivots_by_bar = {p.index: p for p in pivots}
    pos = WavePosition(case["position"]) if case["position"] is not None else None

    outcome = analyze_pivots(pivots, max_depth=int(case["max_depth"]), position=pos)

    assert outcome.status == case["expected_status"]
    validate_count_tree_dict(outcome_to_dict(outcome))

    produced_structures = {node.structure.value for node in outcome.counts}
    # R-DIA-2 (P18.2): old diagonal names in the golden file are aliases of ``diagonal``.
    for req in case["required_structures"]:
        canonical = StructureKind(req).value
        assert canonical in produced_structures, (
            f"Missing required structure {req!r} in {case['id']}"
        )
    for forb in case["forbidden_structures"]:
        assert StructureKind(forb).value not in produced_structures, (
            f"Forbidden structure {forb!r} produced in {case['id']}"
        )

    for count in outcome.counts:
        # R-FRC-4: a returned count never labels base-degree (unverified) legs.
        assert all(child.verified for child in count.children)
        _assert_tree_strictly_valid(count, pivots_by_bar, position=pos)


def test_golden_xrp_n25_pivots_produce_only_valid_counts() -> None:
    """Every count produced on the 14-pivot XRP (C) 5m golden sequence is strictly rule-valid."""
    payload = json.loads(GOLDEN_XRP_PATH.read_text(encoding="utf-8"))
    raw = payload["pivots"]
    x0 = int(raw[0]["x"])
    t0 = datetime(2025, 1, 1, 0, 0, tzinfo=UTC)

    pivots = tuple(
        Pivot(
            index=round((int(item["x"]) - x0) / 3),
            timestamp=t0 + timedelta(minutes=5 * round((int(item["x"]) - x0) / 3)),
            price=1000.0 - float(item["y"]),
            kind=item["type"],
            scale=int(payload["N"]),
        )
        for item in raw
    )
    pivots_by_bar = {p.index: p for p in pivots}

    outcome = analyze_pivots(pivots, max_depth=2)
    validate_count_tree_dict(outcome_to_dict(outcome))

    for count in outcome.counts:
        _assert_tree_strictly_valid(count, pivots_by_bar)
