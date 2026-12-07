"""P11.6: fractal verification wired into the parser (R-FRC-1..4, R-DEC-2, R-DEC-7).

End-to-end invariants covered here:
    1. Six atomic pivots never yield an ``impulse``; the result is corrective/uncertain.
    2. Every node of every returned count tree passes ``check_wave_fractal``.
    5. Real XRP 5m data and the gold-set CSVs: no zigzag whose A/C "impulse" legs only have
       3 sub-legs (P18.6: replaces the data/xrp_c_5m.csv test).
"""

from __future__ import annotations

import random
from collections.abc import Iterator, Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from elliottlens.parser import (
    BASE_UNVERIFIED_LABEL,
    RecursiveParser,
    WaveNode,
    analyze_pivots,
    parse_pivots,
    wave_node_to_dict,
    wave_node_to_wave,
)
from elliottlens.pivots import Pivot
from elliottlens.validators import StructureKind, check_wave_fractal
from elliottlens.validators.types import MOTIVE_STRUCTURES

ROOT = Path(__file__).resolve().parent.parent

# 5-3-5-3-5 bullish impulse, majors 100 -> 120 -> 110 -> 155 -> 135 -> 165.
FRACTAL_IMPULSE_PRICES: tuple[float, ...] = (
    100.0, 106.0, 103.0, 114.0, 109.0, 120.0,  # W1: 5 legs
    114.0, 117.0, 110.0,  # W2: 3 legs
    122.0, 116.0, 142.0, 132.0, 155.0,  # W3: 5 legs
    142.0, 148.0, 135.0,  # W4: 3 legs
    144.0, 139.0, 156.0, 149.0, 165.0,  # W5: 5 legs
)
MAJOR_POSITIONS: tuple[int, ...] = (0, 5, 8, 13, 16, 21)


def _pivots(prices: Sequence[float], *, step: int = 5, scale: int = 5) -> tuple[Pivot, ...]:
    up = prices[1] > prices[0]
    t0 = datetime(2025, 1, 1, tzinfo=UTC)
    return tuple(
        Pivot(
            index=i * step,
            timestamp=t0 + timedelta(minutes=5 * i * step),
            price=float(p),
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=scale,
        )
        for i, p in enumerate(prices)
    )


def _walk(node: WaveNode) -> Iterator[WaveNode]:
    yield node
    for child in node.children:
        yield from _walk(child)


def _assert_every_node_fractal(node: WaveNode, pivots_by_bar: dict[int, Pivot]) -> None:
    for sub in _walk(node):
        if not sub.children:
            continue
        result = check_wave_fractal(wave_node_to_wave(sub, pivots_by_bar))
        assert result.valid, f"{sub.structure.value} {sub.pivot_indices}: {result.violations}"
        if sub.structure in MOTIVE_STRUCTURES:
            assert len(sub.children) == 5
            if sub.children[0].verified:
                assert all(child.verified for child in sub.children)


def _random_alternating_prices(rng: random.Random, count: int) -> list[float]:
    prices = [100.0]
    up = rng.random() < 0.5
    for _ in range(count - 1):
        step = rng.uniform(1.0, 30.0)
        prices.append(round(prices[-1] + (step if up else -step), 2))
        up = not up
    return prices


# --- Invariant 1 ------------------------------------------------------------------------------


def test_invariant_1_six_atomic_pivots_never_yield_impulse() -> None:
    """R-FRC-4/R-FRC-3: atomic legs are base degree, unverified; no impulse may be labeled."""
    pivots = _pivots((100.0, 120.0, 110.0, 140.0, 130.0, 150.0))

    for depth in (1, 2, 3):
        for mode in ("full", "recent"):
            outcome = analyze_pivots(pivots, max_depth=depth, mode=mode)
            assert outcome.status == "corrective_or_uncertain"
            assert outcome.fallback_label == "düzeltici/belirsiz"
            assert all(
                node.structure is not StructureKind.IMPULSE
                for count in (*outcome.counts, *outcome.partial_counts)
                for node in _walk(count)
            )
        assert not any(
            node.structure is StructureKind.IMPULSE for node in parse_pivots(pivots, max_depth=depth)
        )


def test_atomic_leaf_option_is_removed() -> None:
    """Atomic legs can no longer be switched back into IMPULSE/ZIGZAG leaves."""
    with pytest.raises(TypeError):
        RecursiveParser(max_depth=2, allow_atomic_leaves=True)  # type: ignore[call-arg]


# --- Fractal 5-3-5-3-5 and R-FRC-4 multi-scale verification ------------------------------------


def test_internally_verified_impulse_is_counted_with_verified_children() -> None:
    """A 5-3-5-3-5 sequence is an impulse whose labeled children are all verified."""
    pivots = _pivots(FRACTAL_IMPULSE_PRICES)
    majors = tuple(pivots[i].index for i in MAJOR_POSITIONS)

    outcome = analyze_pivots(pivots, max_depth=2)

    impulses = [c for c in outcome.counts if c.structure is StructureKind.IMPULSE]
    assert any(c.pivot_indices == majors for c in impulses)
    top = next(c for c in impulses if c.pivot_indices == majors)
    assert top.verified is True
    assert top.verification_scale == 5
    assert all(child.verified for child in top.children)
    # Children's own sub-legs are base degree at the lowest scale: unlabeled, unverified.
    leaves = [leaf for child in top.children for leaf in child.children]
    assert leaves
    assert all(not leaf.verified for leaf in leaves)
    assert all(leaf.label == BASE_UNVERIFIED_LABEL for leaf in leaves)
    assert all(leaf.verification_scale is None for leaf in leaves)


def test_r_frc_4_coarse_leg_is_verified_by_finer_scale_pivots() -> None:
    """R-FRC-4: coarse 6-pivot impulse is only countable when the finer scale verifies legs."""
    fine = _pivots(FRACTAL_IMPULSE_PRICES, scale=5)
    coarse = tuple(
        Pivot(p.index, p.timestamp, p.price, p.kind, 10) for p in (fine[i] for i in MAJOR_POSITIONS)
    )

    alone = analyze_pivots(coarse, max_depth=2)
    assert all(c.structure is not StructureKind.IMPULSE for c in alone.counts)

    verified = analyze_pivots(coarse, max_depth=2, sub_scales=(fine,))
    impulses = [c for c in verified.counts if c.structure is StructureKind.IMPULSE]
    assert impulses
    top = impulses[0]
    assert top.pivot_indices == tuple(p.index for p in coarse)
    assert top.verification_scale == 10
    assert [c.verification_scale for c in top.children] == [5, 5, 5, 5, 5]
    assert [c.structure in MOTIVE_STRUCTURES for c in top.children] == [
        True,
        False,
        True,
        False,
        True,
    ]


def test_r_frc_4_three_sub_legs_on_finer_scale_make_wave_one_corrective() -> None:
    """A coarse wave 1 whose finer-scale interior has 3 legs is corrective, never motive."""
    fine_prices = (
        100.0, 112.0, 106.0, 120.0,  # W1 is a 3-leg move on the finer scale
        114.0, 117.0, 110.0,
        122.0, 116.0, 142.0, 132.0, 155.0,
        142.0, 148.0, 135.0,
        144.0, 139.0, 156.0, 149.0, 165.0,
    )
    fine = _pivots(fine_prices, scale=5)
    coarse = tuple(
        Pivot(p.index, p.timestamp, p.price, p.kind, 10)
        for p in (fine[i] for i in (0, 3, 6, 11, 14, 19))
    )

    outcome = analyze_pivots(coarse, max_depth=2, sub_scales=(fine,))

    assert all(c.structure not in MOTIVE_STRUCTURES for c in outcome.counts)
    for count in outcome.counts:
        _assert_every_node_fractal(count, {p.index: p for p in (*fine, *coarse)})


# --- Invariant 2 ------------------------------------------------------------------------------


def test_invariant_2_every_node_of_every_tree_passes_fractal_check_on_synthetic_series() -> None:
    """Every node of every count/partial tree passes check_wave_fractal (synthetic series)."""
    bearish = tuple(200.0 - (p - 100.0) for p in FRACTAL_IMPULSE_PRICES)
    for prices in (FRACTAL_IMPULSE_PRICES, bearish):
        pivots = _pivots(prices)
        by_bar = {p.index: p for p in pivots}
        for mode in ("full", "recent"):
            outcome = analyze_pivots(pivots, max_depth=2, mode=mode)
            assert outcome.counts
            for count in (*outcome.counts, *outcome.partial_counts):
                _assert_every_node_fractal(count, by_bar)


def test_invariant_2_every_node_of_every_tree_passes_fractal_check_on_random_series() -> None:
    """Every node of every count/partial tree passes check_wave_fractal (seeded random series)."""
    rng = random.Random(20261206)
    for _ in range(60):
        pivots = _pivots(_random_alternating_prices(rng, rng.randint(6, 16)))
        by_bar = {p.index: p for p in pivots}
        for mode in ("full", "recent"):
            outcome = analyze_pivots(pivots, max_depth=2, mode=mode)
            for count in (*outcome.counts, *outcome.partial_counts):
                assert all(child.verified for child in count.children)
                _assert_every_node_fractal(count, by_bar)


# --- JSON contract --------------------------------------------------------------------------


def test_count_tree_json_carries_verification_fields() -> None:
    """Count tree JSON exposes ``verified`` and ``verification_scale`` on every node."""
    pivots = _pivots(FRACTAL_IMPULSE_PRICES)
    outcome = analyze_pivots(pivots, max_depth=2)
    payload = wave_node_to_dict(outcome.counts[0])

    def _nodes(data: dict[str, object]) -> Iterator[dict[str, object]]:
        yield data
        for child in data["children"]:  # type: ignore[union-attr]
            yield from _nodes(child)  # type: ignore[arg-type]

    nodes = list(_nodes(payload))
    assert all("verified" in node and "verification_scale" in node for node in nodes)
    assert any(node["verified"] is False for node in nodes)


# --- Invariant 5 ------------------------------------------------------------------------------


# P18.6: the skipped invariant-5 test needed data/xrp_c_5m.csv (unknown source, P17.6). The
# same invariant runs on the real XRP 5m data (``real_xrp_series``) and on every gold-set CSV.
LABELS_DIR = ROOT / "data" / "labels"
MAX_TOP_K = 10  # ``AnalyzeRequest.top_k`` upper bound: every returned count is checked


def _zigzag_impulse_legs_have_five(response: object) -> int:
    """Assert invariant 5 on one /analyze response; return the zigzag nodes checked."""

    def _dict_nodes(data: dict[str, object]) -> Iterator[dict[str, object]]:
        yield data
        for child in data["children"]:  # type: ignore[union-attr]
            yield from _dict_nodes(child)  # type: ignore[arg-type]

    trees = [rc.tree for rc in response.ranked_counts]  # type: ignore[attr-defined]
    trees += list(response.verified_substructures)  # type: ignore[attr-defined]
    checked = 0
    for tree in trees:
        for node in _dict_nodes(tree):
            if node["structure"] != "zigzag":
                continue
            checked += 1
            a_leg, _, c_leg = node["children"]  # type: ignore[misc]
            for leg in (a_leg, c_leg):
                if leg["structure"] == "impulse":
                    assert len(leg["children"]) == 5, node["pivot_indices"]
    return checked


def _analyze(series: object, n: int | None) -> object:
    from elliottlens.api.models import AnalyzeRequest, CandleIn
    from elliottlens.api.service import run_analysis

    return run_analysis(
        AnalyzeRequest(
            candles=[
                CandleIn(
                    timestamp=c.timestamp,
                    open=c.open,
                    high=c.high,
                    low=c.low,
                    close=c.close,
                    volume=c.volume,
                )
                for c in series  # type: ignore[attr-defined]
            ],
            analysis_mode="recent",
            pivot_scale=n,
            top_k=MAX_TOP_K,
            check_gaps=False,
        )
    )


def test_invariant_5_real_xrp_has_no_zigzag_with_three_leg_impulses(
    real_xrp_series: object,
) -> None:
    """Real XRP 5m (N=10/15/20, recent): no zigzag whose A or C 'impulse' has 3 sub-legs."""
    checked = sum(_zigzag_impulse_legs_have_five(_analyze(real_xrp_series, n)) for n in (10, 15, 20))
    assert checked > 0  # N=15 and N=20 hold zigzags (P18.2 report), so it is not vacuous


def test_invariant_5_gold_set_has_no_zigzag_with_three_leg_impulses() -> None:
    """Every gold-set CSV (N oto and 10, recent): A/C 'impulse' of a zigzag has 5 sub-legs."""
    from elliottlens.labels.goldset import discover_label_set

    if not LABELS_DIR.is_dir() or not any(LABELS_DIR.glob("*.json")):
        pytest.skip("data/labels/ not present (data/ is git-ignored).")
    entries = [e for e in discover_label_set(LABELS_DIR).entries if e.label_file is not None]
    assert entries
    for entry in entries:
        for n in (None, 10):
            _zigzag_impulse_legs_have_five(_analyze(entry.label_file.series, n))
