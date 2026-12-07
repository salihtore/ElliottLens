"""P19.1: phase reports are history — ``scripts/gold_report.py`` never overwrites another phase's
report nor the report of an approved phase; ``--phase`` is required; the P17 report is the
4a94be5 version (frozen).
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from script_loader import load_script

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
# sha256 of ``git show 4a94be5:docs/quality/P17_gold_report.md`` (P17.7, approved P17 report).
P17_REPORT_SHA256 = "f5909d20c374d841f8e4d2256061bc7ef45c5f0061bfacdbbd97712200523623"


@pytest.fixture(scope="module")
def report():  # type: ignore[no-untyped-def]
    return load_script("gold_report")


def _progress(tmp_path: Path, *approved: str) -> Path:
    path = tmp_path / "PROGRESS.md"
    lines = ["# x", "## Onaylı fazlar", *(f"APPROVED: {p}" for p in approved), "## Günlük"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def test_p17_report_is_the_approved_4a94be5_version() -> None:
    # Git-normalized bytes (core.autocrlf may check the file out with CRLF).
    data = (ROOT / "docs" / "quality" / "P17_gold_report.md").read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == P17_REPORT_SHA256


def test_phase_is_required(report, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(SystemExit) as exc:
        report.main(["--dir", str(FIXTURES), "--out", str(tmp_path / "r.md")])
    assert exc.value.code != 0
    assert not (tmp_path / "r.md").exists()


def test_refuses_to_write_another_phases_report(report, tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    other = tmp_path / "P17_gold_report.md"
    other.write_text("history\n", encoding="utf-8")
    progress = _progress(tmp_path)
    code = report.main(
        ["--dir", str(FIXTURES), "--phase", "P18", "--out", str(other),
         "--progress", str(progress)]
    )
    assert code != 0
    assert other.read_text(encoding="utf-8") == "history\n"
    assert "P17" in capsys.readouterr().err


def test_refuses_another_phases_file_name_even_if_absent(report, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    target = tmp_path / "P17_gold_report.md"
    code = report.main(
        ["--dir", str(FIXTURES), "--phase", "P18", "--out", str(target),
         "--progress", str(_progress(tmp_path))]
    )
    assert code != 0
    assert not target.exists()


def test_refuses_to_overwrite_an_approved_phases_report(report, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    target = tmp_path / "P18_gold_report.md"
    target.write_text("approved\n", encoding="utf-8")
    code = report.main(
        ["--dir", str(FIXTURES), "--phase", "P18", "--out", str(target),
         "--progress", str(_progress(tmp_path, "P17", "P18"))]
    )
    assert code != 0
    assert target.read_text(encoding="utf-8") == "approved\n"


def test_writes_its_own_phase_report_while_the_phase_is_open(report, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    target = tmp_path / "P18_gold_report.md"
    target.write_text("old draft\n", encoding="utf-8")
    code = report.main(
        ["--dir", str(FIXTURES), "--phase", "P18", "--out", str(target),
         "--progress", str(_progress(tmp_path, "P17"))]
    )
    assert code == 0
    assert target.read_text(encoding="utf-8") == report.render_report(FIXTURES, phase="P18")


def test_report_command_names_its_phase(report) -> None:  # type: ignore[no-untyped-def]
    for phase in report.REPORT_PHASES:
        text = report.render_report(FIXTURES, phase=phase)
        assert (
            f"scripts/gold_report.py --phase {phase} --out docs/quality/{phase}_gold_report.md"
            in text
        )
