"""P15.7: impact report (scripts/diagnosis_report.py --p15 -> docs/quality/P15_report.md)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from fractal_fixtures import fractal_prices

from elliottlens.data import generate_synthetic_ohlcv

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "diagnosis_report", ROOT / "scripts" / "diagnosis_report.py"
)
assert _spec is not None and _spec.loader is not None
dr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dr)

REAL_CSV = ROOT / "data" / "xrpusdt_5m.csv"
BASELINE = ROOT / "docs" / "quality" / "P15_baseline.json"


def _synthetic_csv(tmp_path: Path) -> Path:
    prices = fractal_prices((150.0, 100.0, 125.0, 90.0, 110.0, 60.0), "z3z3z")
    waypoints = [(i * 6, p) for i, p in enumerate(prices)]
    series = generate_synthetic_ohlcv(waypoints).series
    path = tmp_path / "synthetic.csv"
    rows = ["timestamp,open,high,low,close,volume"] + [
        f"{c.timestamp.isoformat()},{c.open},{c.high},{c.low},{c.close},{c.volume}" for c in series
    ]
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def test_p15_report_without_csv_says_so() -> None:
    assert "Gerçek XRP CSV bulunamadı" in dr.build_p15_report(None, baseline=None)


def test_p15_report_has_every_section_and_is_deterministic(tmp_path: Path) -> None:
    csv = _synthetic_csv(tmp_path)
    first = dr.build_p15_report(csv, baseline=None, timings=False)
    second = dr.build_p15_report(csv, baseline=None, timings=False)
    assert first == second
    for heading in dr.P15_SECTION_HEADINGS:
        assert heading in first
    assert "önce verisi yok" in first


def test_descent_toggle_restores_the_flag() -> None:
    from elliottlens.parser import recursive

    with dr.finer_scale_descent(False):
        assert recursive.FINER_SCALE_DESCENT is False
    assert recursive.FINER_SCALE_DESCENT is True


@pytest.mark.skipif(not REAL_CSV.is_file(), reason="real XRP CSV not available (git-ignored)")
def test_real_xrp_p15_report_content() -> None:
    report = dr.build_p15_report(REAL_CSV, baseline=BASELINE, timings=False)
    # N=15 had no count before P15 and has counts now.
    assert "| 15 | 15 | 0 → 17 |" in report
    # P15.4 proof: pruning on/off give the same valid count sets.
    for n in (10, 15, 20):
        assert f"| {n} | evet |" in report
    assert "verified_scale" in report
