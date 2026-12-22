"""P11.4: quality report (golden #1 pivot agreement, verified_ratio, range diagnostics)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fractal_fixtures import fractal_prices, pivots_from_prices

from elliottlens.parser import WaveNode, analyze_pivots
from elliottlens.quality import (
    GoldenCaseResult,
    diagnose_range,
    evaluate_golden_cases,
    pivot_agreement,
    render_golden_section,
    verification_summary,
    verified_ratio,
)
from elliottlens.validators import StructureKind

ROOT = Path(__file__).resolve().parent.parent
GOLDEN_COUNTS_PATH = ROOT / "tests" / "golden" / "verified_wave_counts.json"
BASELINE_PATH = ROOT / "tests" / "golden" / "quality_baseline.json"


def _leaf(start: int, end: int, *, verified: bool, degree: int) -> WaveNode:
    return WaveNode(
        structure=StructureKind.UNKNOWN if not verified else StructureKind.CORRECTIVE,
        degree=degree, label="x", start_pivot_index=start, end_pivot_index=end,
        pivot_indices=(start, end), rules_used=(), verified=verified,
    )


def _tree() -> WaveNode:
    a = WaveNode(
        structure=StructureKind.CORRECTIVE, degree=1, label="A", start_pivot_index=0,
        end_pivot_index=30, pivot_indices=(0, 10, 20, 30), rules_used=(),
        children=(
            _leaf(0, 10, verified=False, degree=2),
            _leaf(10, 20, verified=False, degree=2),
            _leaf(20, 30, verified=False, degree=2),
        ),
    )
    b = _leaf(30, 40, verified=True, degree=1)
    c = _leaf(40, 50, verified=True, degree=1)
    return WaveNode(
        structure=StructureKind.ZIGZAG, degree=0, label="root", start_pivot_index=0,
        end_pivot_index=50, pivot_indices=(0, 30, 40, 50), rules_used=(), children=(a, b, c),
    )


def test_verification_summary_counts_every_leg_below_root() -> None:
    summary = verification_summary(_tree())
    assert (summary.verified_legs, summary.total_legs) == (3, 6)
    assert summary.ratio == pytest.approx(0.5)
    assert summary.by_degree == ((1, 3, 3), (2, 0, 3))
    assert verified_ratio(_tree()) == pytest.approx(0.5)


def test_verified_ratio_of_a_leaf_is_zero_legs() -> None:
    assert verified_ratio(_leaf(0, 1, verified=True, degree=0)) == 0.0


def test_pivot_agreement_is_jaccard_of_boundary_bars() -> None:
    assert pivot_agreement((0, 10, 20, 30), (0, 10, 20, 30)) == 1.0
    assert pivot_agreement((0, 10, 20, 30), (0, 10, 20, 30, 40, 50)) == pytest.approx(4 / 6)
    assert pivot_agreement((0, 10), (20, 30)) == 0.0
    assert pivot_agreement((), ()) == 1.0


def _cases() -> list[dict[str, Any]]:
    return list(json.loads(GOLDEN_COUNTS_PATH.read_text(encoding="utf-8"))["cases"])


def test_golden_report_does_not_regress_against_baseline() -> None:
    """CI regression: #1 pivot agreement and structure match never fall below the baseline."""
    results = evaluate_golden_cases(_cases())
    baseline = json.loads(BASELINE_PATH.read_text(encoding="utf-8"))["cases"]
    by_id = {r.case_id: r for r in results}
    assert set(by_id) == set(baseline)
    for case_id, expected in baseline.items():
        result = by_id[case_id]
        assert result.agreement >= expected["agreement"], case_id
        assert result.structure_match or not expected["structure_match"], case_id
    assert all(isinstance(r, GoldenCaseResult) for r in results)


def test_golden_counted_cases_have_rank_one_matching_majors() -> None:
    for result in evaluate_golden_cases(_cases()):
        if result.expected_status == "counted":
            assert result.structure_match, result.case_id
            assert result.agreement == 1.0, result.case_id
        else:
            assert result.top_structure is None, result.case_id


def test_golden_section_renders_markdown_table() -> None:
    text = render_golden_section(evaluate_golden_cases(_cases()))
    assert "| bullish_impulse_basic |" in text
    assert "P10.6" in text


def test_diagnose_range_reports_attempts_and_top_rejections() -> None:
    impulse = pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 140.0, 130.0, 150.0), "53535")
    )
    diag = diagnose_range({5: impulse}, scale=5, start_bar=impulse[0].index, max_depth=2)
    assert diag is not None
    assert diag.start_bar == impulse[0].index
    assert diag.end_bar == impulse[-1].index
    assert diag.valid_counts >= 1
    assert diag.attempted_groupings > 0
    assert len(diag.top_rejections) <= 5
    counts = [r.count for r in diag.top_rejections]
    assert counts == sorted(counts, reverse=True)
    assert diagnose_range({5: impulse}, scale=5, start_bar=-1, max_depth=2) is None


def test_diagnose_range_matches_analyze_pivots_counts() -> None:
    impulse = pivots_from_prices(
        fractal_prices((100.0, 120.0, 110.0, 140.0, 130.0, 150.0), "53535")
    )
    diag = diagnose_range({5: impulse}, scale=5, start_bar=impulse[0].index, max_depth=2)
    full = analyze_pivots(impulse, mode="full", max_depth=2)
    assert diag is not None
    assert diag.valid_counts == len(full.counts)


def _walk_legs(node: dict[str, Any]) -> list[dict[str, Any]]:
    legs: list[dict[str, Any]] = []
    for child in node.get("children", []):
        legs.append(child)
        legs.extend(_walk_legs(child))
    return legs


def test_api_ranked_counts_expose_verified_ratio_outside_the_score(monkeypatch) -> None:
    """``verified_ratio`` = verified / attempted legs (P14.3); score unaffected.

    Every scale holds the same pivots and N=1 has no finer scale, so every unverified leaf is
    base degree (attempted, failed): nothing is out of budget here.
    """
    from datetime import UTC, datetime, timedelta

    from fastapi.testclient import TestClient

    from elliottlens.api import create_app
    from elliottlens.pivots import Pivot, PivotHierarchy

    prices = fractal_prices((157.0, 138.0, 148.0, 128.0), "535")
    timestamps = [
        datetime(2025, 1, 1, tzinfo=UTC) + timedelta(minutes=5 * i)
        for i in range(5 * len(prices) + 1)
    ]
    pivots = tuple(
        Pivot(i * 5, timestamps[i * 5], price, "H" if i % 2 == 0 else "L", 1)
        for i, price in enumerate(prices)
    )
    hierarchy = PivotHierarchy(scales=(1, 2, 4), levels={s: pivots for s in (1, 2, 4)})
    monkeypatch.setattr(
        "elliottlens.api.service.extract_multiscale_pivots",
        lambda _series, _scales, **_kwargs: hierarchy,
    )
    # The candles lie on the lines between the pivots: R-UC-5 reads their wicks (P47).
    path = [
        a + (b - a) * step / 5
        for a, b in zip(prices, (*prices[1:], prices[-1]), strict=True)
        for step in range(5)
    ]
    candles = [
        {"timestamp": t.isoformat(), "open": p, "high": p, "low": p, "close": p, "volume": 0.0}
        for t, p in zip(timestamps, (*path, prices[-1]), strict=True)
    ]
    body = TestClient(create_app()).post(
        "/analyze", json={"pivot_scale": 1, "max_depth": 2, "candles": candles}
    ).json()
    assert body["ranked_counts"]
    for item in body["ranked_counts"]:
        legs = _walk_legs(item["tree"])
        assert item["out_of_budget"] == 0
        expected = sum(1 for leg in legs if leg["verified"]) / len(legs)
        assert item["verified_ratio"] == pytest.approx(expected)
        assert 0.0 < item["verified_ratio"] < 1.0
        assert "verified_ratio" not in item["score_breakdown"]


def test_quality_report_script_renders_golden_section_without_real_data() -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "quality_report", ROOT / "scripts" / "quality_report.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    report = module.build_report(None)
    assert report.startswith("# P11.4 Kalite raporu")
    assert "Ortalama pivot uyumu: 1.00" in report
    assert "gerçek veri bölümü atlandı" in report
