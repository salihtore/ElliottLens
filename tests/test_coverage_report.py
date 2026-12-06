"""P13.3: coverage experiment report (scripts/coverage_report.py)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest
from fractal_fixtures import fractal_prices

from elliottlens.data import generate_synthetic_ohlcv

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "coverage_report", ROOT / "scripts" / "coverage_report.py"
)
assert _spec is not None and _spec.loader is not None
cr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cr)

SECTIONS = (
    "## 1) İnce doğrulama (P13.1) öncesi / sonrası",
    "## 2) Global tepe",
    "## 3) Yeni #1 sayımın fraktal denetimi",
    "## 4) Recent analizde sayım yoksa gösterilen near-miss",
)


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


def test_report_without_csv_says_so() -> None:
    assert "Gerçek XRP CSV bulunamadı" in cr.build_report(None)


def test_report_has_every_section_and_is_deterministic_without_timings(tmp_path: Path) -> None:
    csv_path = _synthetic_csv(tmp_path)
    report = cr.build_report(csv_path, timings=False)
    for heading in SECTIONS:
        assert heading in report
    assert "| 10 | önce |" in report and "| 15 | sonra |" in report
    assert "HAYIR" not in report
    assert cr.build_report(csv_path, timings=False) == report


def test_main_writes_utf8_markdown(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    assert cr.main(["--csv", str(_synthetic_csv(tmp_path)), "--out", str(out), "--no-timings"]) == 0
    assert out.read_text(encoding="utf-8").startswith("# P13 Kapsam deneyi raporu")


def test_real_xrp_report_proves_new_top_count_is_fractal() -> None:
    csv_path = ROOT / "data" / "xrpusdt_5m.csv"
    if not csv_path.is_file():
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    section = "\n".join(cr.fractal_proof_section(cr.load_csv(csv_path), 10))
    assert "Tüm düğümler geçti: evet" in section
    assert "Kök sınırları sayım ölçeği pivotları: evet" in section
