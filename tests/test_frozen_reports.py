"""P20.0: approved phase reports are frozen with sha256 at approval time.

``scripts/freeze_reports.py --phase Pn`` records the git-normalized (LF) sha256 of the phase's
reports (``docs/quality/Pn_*`` and ``docs/gates/Pn.md``) in ``docs/quality/frozen_reports.json``.
It refuses an unapproved phase and never re-freezes a phase. From P18 on, every approved phase
must be frozen, so a new ``APPROVED: Pn`` line turns this test red until the phase is frozen.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from script_loader import load_script

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "docs" / "quality" / "frozen_reports.json"


@pytest.fixture(scope="module")
def freeze():  # type: ignore[no-untyped-def]
    return load_script("freeze_reports")


def _progress(root: Path, *approved: str) -> Path:
    path = root / "PROGRESS.md"
    lines = ["# x", "## Onaylı fazlar", *(f"APPROVED: {p}" for p in approved), "## Günlük"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def _tree(root: Path) -> Path:
    quality = root / "docs" / "quality"
    gates = root / "docs" / "gates"
    quality.mkdir(parents=True)
    gates.mkdir(parents=True)
    (quality / "P18_gold_report.md").write_bytes(b"p18 gold\r\n")
    (quality / "P18_diagonal_after.json").write_bytes(b"{}\n")
    (quality / "P1_other.md").write_bytes(b"not p18\n")
    (quality / "P180_x.md").write_bytes(b"not p18 either\n")
    (gates / "P18.md").write_bytes(b"gate\n")
    (gates / "P1.md").write_bytes(b"gate p1\n")
    return root


def test_normalized_sha256_ignores_crlf(freeze) -> None:  # type: ignore[no-untyped-def]
    assert freeze.normalized_sha256(b"a\r\nb\r\n") == freeze.normalized_sha256(b"a\nb\n")
    assert freeze.normalized_sha256(b"a\nb\n") == hashlib.sha256(b"a\nb\n").hexdigest()


def test_phase_report_files_are_the_phases_quality_files_and_gate(  # type: ignore[no-untyped-def]
    freeze, tmp_path: Path
) -> None:
    root = _tree(tmp_path)
    assert freeze.phase_report_files(root, "P18") == [
        "docs/gates/P18.md",
        "docs/quality/P18_diagonal_after.json",
        "docs/quality/P18_gold_report.md",
    ]


def test_freeze_writes_the_phase_entry(freeze, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    root = _tree(tmp_path)
    manifest = root / "frozen.json"
    code = freeze.main(
        ["--phase", "P18", "--root", str(root), "--manifest", str(manifest),
         "--progress", str(_progress(root, "P18"))]
    )
    assert code == 0
    data = json.loads(manifest.read_text(encoding="utf-8"))
    entry = data["phases"]["P18"]
    assert entry["docs/quality/P18_gold_report.md"] == hashlib.sha256(b"p18 gold\n").hexdigest()
    assert set(entry) == set(freeze.phase_report_files(root, "P18"))
    assert freeze.verify_manifest(root, data) == []


def test_refuses_an_unapproved_phase(freeze, tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    root = _tree(tmp_path)
    manifest = root / "frozen.json"
    code = freeze.main(
        ["--phase", "P18", "--root", str(root), "--manifest", str(manifest),
         "--progress", str(_progress(root, "P17"))]
    )
    assert code != 0
    assert not manifest.exists()
    assert "P18" in capsys.readouterr().err


def test_never_refreezes_a_phase(freeze, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    root = _tree(tmp_path)
    manifest = root / "frozen.json"
    args = ["--phase", "P18", "--root", str(root), "--manifest", str(manifest),
            "--progress", str(_progress(root, "P18"))]
    assert freeze.main(args) == 0
    before = manifest.read_bytes()
    (root / "docs" / "quality" / "P18_gold_report.md").write_bytes(b"edited later\n")
    assert freeze.main(args) != 0
    assert manifest.read_bytes() == before


def test_refuses_a_phase_without_reports(freeze, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    root = _tree(tmp_path)
    manifest = root / "frozen.json"
    code = freeze.main(
        ["--phase", "P19", "--root", str(root), "--manifest", str(manifest),
         "--progress", str(_progress(root, "P19"))]
    )
    assert code != 0
    assert not manifest.exists()


def test_verify_manifest_reports_changed_and_missing_files(freeze, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    root = _tree(tmp_path)
    data = {"phases": {"P18": {
        "docs/quality/P18_gold_report.md": freeze.normalized_sha256(b"other\n"),
        "docs/quality/P18_gone.md": freeze.normalized_sha256(b"x\n"),
        "docs/gates/P18.md": freeze.normalized_sha256(b"gate\n"),
    }}}
    problems = freeze.verify_manifest(root, data)
    assert len(problems) == 2
    assert any("P18_gold_report.md" in p for p in problems)
    assert any("P18_gone.md" in p for p in problems)


# --- the committed manifest -------------------------------------------------------


def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def test_p18_and_p19_reports_are_frozen(freeze) -> None:  # type: ignore[no-untyped-def]
    phases = _manifest()["phases"]
    assert "docs/quality/P18_gold_report.md" in phases["P18"]
    assert "docs/quality/P19_gold_report.md" in phases["P19"]
    assert "docs/gates/P19.md" in phases["P19"]


def test_frozen_reports_are_unchanged(freeze) -> None:  # type: ignore[no-untyped-def]
    problems = freeze.verify_manifest(ROOT, _manifest())
    assert not problems, "\n".join(problems)


def test_every_approved_phase_from_p18_is_frozen(freeze) -> None:  # type: ignore[no-untyped-def]
    approved = freeze.approved_phases(ROOT / "PROGRESS.md")
    due = sorted(p for p in approved if int(p[1:]) >= freeze.FREEZE_FROM)
    missing = [p for p in due if p not in _manifest()["phases"]]
    assert not missing, (
        "approved but not frozen (run scripts/freeze_reports.py --phase Pn): " + ", ".join(missing)
    )
