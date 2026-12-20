"""P19.3: ``scripts/check_label.py <json>`` — import + audit + resolution + comparison summary of
one label file (Oto N and N_label), for checking a label right after saving it.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from script_loader import load_script

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"


@pytest.fixture(scope="module")
def check():  # type: ignore[no-untyped-def]
    return load_script("check_label")


def test_valid_file_summary(check, capsys) -> None:  # type: ignore[no-untyped-def]
    code = check.main([str(FIXTURES / f"{STEM}.json")])
    out = capsys.readouterr().out
    # P25.4: the file imports, but every leg is under 8 candles without a lower timeframe
    # CSV: LBL-SHORT-LEG. P35 gate (human decision): a warning, the check passes (exit 0).
    assert code == 0
    assert "İçe aktarma: OK" in out
    assert "LBL-SHORT-LEG (en az 8 mum): UYARI" in out
    assert "Etiket kontrolü: OK (uyarı: LBL-SHORT-LEG 8)" in out
    for count_id in ("c1", "c2"):
        assert f"{STEM}#{count_id}" in out
    for text in ("Oto N", "N_label", "Denetim", "Çözünürlük", "Karşılaştırma", "full", "recent"):
        assert text in out, text
    assert "N_label: 4" in out  # c1


def test_invalid_file_exits_1_with_issues(check, capsys) -> None:  # type: ignore[no-untyped-def]
    code = check.main([str(FIXTURES / "invalid" / f"{STEM}.json")])
    out = capsys.readouterr().out
    assert code == 1
    assert "İçe aktarma: HATA" in out
    assert "LBL-" in out


def test_missing_file_exits_2(check, tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    assert check.main([str(tmp_path / "nope.json")]) == 2
    assert "nope.json" in capsys.readouterr().err


def test_summary_is_deterministic(check) -> None:  # type: ignore[no-untyped-def]
    path = FIXTURES / f"{STEM}.json"
    assert check.render_check(path) == check.render_check(path)
