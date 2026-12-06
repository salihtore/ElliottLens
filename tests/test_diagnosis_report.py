"""P14: diagnosis report (scripts/diagnosis_report.py -> docs/quality/P14_diagnosis_report.md)."""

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
    assert "Gerçek XRP CSV bulunamadı" in dr.build_report(None)


def test_report_has_every_section_and_is_deterministic(tmp_path: Path) -> None:
    csv_path = _synthetic_csv(tmp_path)
    report = dr.build_report(csv_path, timings=False)
    for heading in dr.SECTION_HEADINGS:
        assert heading in report
    assert dr.build_report(csv_path, timings=False) == report


def test_main_writes_utf8_markdown(tmp_path: Path) -> None:
    out = tmp_path / "report.md"
    assert dr.main(["--csv", str(_synthetic_csv(tmp_path)), "--out", str(out), "--no-timings"]) == 0
    assert out.read_text(encoding="utf-8").startswith("# P14 Teşhis raporu")


def test_real_xrp_leg_section_diagnoses_the_n15_fifth_legs() -> None:
    if not REAL_CSV.is_file():
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    section = "\n".join(dr.leg_diagnosis_section(dr.load_csv(REAL_CSV), timings=False))
    for leg in ("682→876", "385→876"):
        assert f"### Bacak {leg} (ölçek 30)" in section
    assert "uç türleri yönle uyumlu: hayır (H→H, aşağı)" in section
    # Control: the same legs ending at the leg's extreme pivot (846 L).
    assert "### Kontrol: 682→846 (ölçek 30)" in section


def test_real_xrp_near_miss_section_compares_bounds() -> None:
    if not REAL_CSV.is_file():
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    section = "\n".join(dr.near_miss_section(dr.load_csv(REAL_CSV), timings=False))
    # P15.4: every N=15 recent range ends at a top (967 H) with a down move (kind mismatch),
    # so no candidate is generated any more (P14.2 listed H->H candidates here).
    assert "| 24 | hayır | — | (aday yok) |" in section
    assert "| 40 | hayır | — | (aday yok) |" in section


def test_real_xrp_verified_ratio_section_has_before_after_rows() -> None:
    if not REAL_CSV.is_file():
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    section = "\n".join(dr.verified_ratio_section(dr.load_csv(REAL_CSV)))
    assert "| 10 | 1 |" in section
    # P15.2 (R-DEC-5 recent end at the previous pivot): N=15 now has a valid count.
    assert "| 15 | 1 |" in section


def test_real_xrp_full_ranking_matches_the_api_top_10() -> None:
    if not REAL_CSV.is_file():
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    series = dr.load_csv(REAL_CSV)
    ranking = dr.rank_all_counts(series, 10)
    api = dr.run_analysis(dr._request(series, 10))
    assert ranking.total_valid_counts == api.total_valid_counts == len(ranking.ranked_counts)
    for mine, theirs in zip(ranking.ranked_counts, api.ranked_counts, strict=False):
        assert mine.count.structure.value == theirs.tree["structure"]
        assert list(mine.count.pivot_indices) == theirs.tree["pivot_indices"]
        assert mine.confidence == pytest.approx(theirs.confidence)


def test_real_xrp_ranking_section_explains_top_five() -> None:
    if not REAL_CSV.is_file():
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    section = "\n".join(dr.ranking_section(dr.load_csv(REAL_CSV)))
    assert "### İlk 5 sayım" in section
    assert "### #1 neden #1?" in section
    assert "| 5 |" in section
