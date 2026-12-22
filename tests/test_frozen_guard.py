"""P23.1: no script writes over a frozen (approved) report.

Every test points the guard at a temporary manifest and root (``frozen_guard.ROOT`` /
``frozen_guard.MANIFEST``), so a script that failed to refuse would only touch ``tmp_path``,
never a real frozen report.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType

import pytest

from tests.script_loader import load_script

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
frozen_guard = importlib.import_module("frozen_guard")

FROZEN_REL = "docs/quality/P99_report.md"
FROZEN_TEXT = "approved report: history\n"

#: Scripts that write files, and the argv that asks them to write ``out``.
WRITERS: dict[str, Callable[[ModuleType, Path], list[str]]] = {
    "coarse_lower_report": lambda m, out: ["--out", str(out)],  # P30
    "coverage_report": lambda m, out: ["--out", str(out)],
    "diagnosis_report": lambda m, out: ["--out", str(out)],
    "engine_compare": lambda m, out: ["run", str(out.parent), str(out)],  # P43.2
    "gold_report": lambda m, out: ["--phase", m.REPORT_PHASES[-1], "--out", str(out)],
    "label_migration": lambda m, out: ["--out", str(out)],  # P31.5
    "live_replay": lambda m, out: ["--out", str(out)],
    "lower_tf_needs": lambda m, out: ["--out", str(out)],  # P25.5
    "p16_report": lambda m, out: ["--out", str(out)],
    "piv6_lower_report": lambda m, out: ["--out", str(out)],  # P29.2
    "quality_report": lambda m, out: ["--out", str(out)],
    "rules_impact": lambda m, out: ["--out", str(out)],  # P31.6
    "run_summary": lambda m, out: ["--out", str(out)],
    "export_labels": lambda m, out: ["--output", str(out)],
}
#: Scripts that write files but are not guarded, with the reason.
UNGUARDED = {
    # Writes the manifest itself; the manifest is never a frozen path.
    "freeze_reports",
    # P27.1: rewrites label JSONs in place (data/labels, git-ignored); never a report.
    "upgrade_labels",
}


@pytest.fixture
def frozen(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A temporary root whose manifest freezes ``FROZEN_REL``; returns the frozen file."""
    target = tmp_path / FROZEN_REL
    target.parent.mkdir(parents=True)
    target.write_text(FROZEN_TEXT, encoding="utf-8")
    manifest = tmp_path / "docs" / "quality" / "frozen_reports.json"
    digest = frozen_guard.normalized_sha256(target.read_bytes())
    manifest.write_text(json.dumps({"phases": {"P99": {FROZEN_REL: digest}}}), encoding="utf-8")
    monkeypatch.setattr(frozen_guard, "ROOT", tmp_path)
    monkeypatch.setattr(frozen_guard, "MANIFEST", manifest)
    return target


def test_frozen_path_is_refused_with_phase_and_path(frozen: Path) -> None:
    refusal = frozen_guard.frozen_refusal(frozen)
    assert refusal is not None
    assert FROZEN_REL in refusal and "P99" in refusal


def test_other_paths_are_allowed(frozen: Path, tmp_path: Path) -> None:
    assert frozen_guard.frozen_refusal(tmp_path / "docs" / "quality" / "P100_report.md") is None
    assert frozen_guard.frozen_refusal(tmp_path / "elsewhere.md") is None


def test_relative_path_is_resolved(frozen: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(frozen.parent)
    assert frozen_guard.frozen_refusal(Path(frozen.name)) is not None


def test_missing_manifest_freezes_nothing(frozen: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(frozen_guard, "MANIFEST", frozen.parent / "absent.json")
    assert frozen_guard.frozen_refusal(frozen) is None


def test_refuse_writes_a_clear_message(frozen: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert frozen_guard.refuse_if_frozen(frozen, "demo") is True
    err = capsys.readouterr().err
    assert err.startswith("demo: refused: ")
    assert FROZEN_REL in err and "frozen" in err
    assert frozen_guard.refuse_if_frozen(frozen.with_name("free.md"), "demo") is False


def test_real_manifest_freezes_the_p20_live_report() -> None:
    # The real manifest, read only: the P20 report (live_replay's old default) is frozen.
    assert frozen_guard.frozen_refusal(ROOT / "docs" / "quality" / "P20_live_report.md")


@pytest.mark.parametrize("name", sorted(WRITERS))
def test_script_refuses_to_write_a_frozen_path(
    name: str, frozen: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    module = load_script(name)
    assert module.main(WRITERS[name](module, frozen)) == 1
    assert frozen.read_text(encoding="utf-8") == FROZEN_TEXT
    assert f"{name}: refused: " in capsys.readouterr().err


def test_diagnosis_report_p15_mode_refuses_too(
    frozen: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    module = load_script("diagnosis_report")
    assert module.main(["--p15", "--out", str(frozen)]) == 1
    assert frozen.read_text(encoding="utf-8") == FROZEN_TEXT


def test_gold_baseline_write_refuses_a_frozen_baseline(
    frozen: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = load_script("gold_baseline")
    monkeypatch.setattr(module, "BASELINE", frozen)
    assert module.main(["--write"]) == 1
    assert frozen.read_text(encoding="utf-8") == FROZEN_TEXT
    assert "gold_baseline: refused: " in capsys.readouterr().err


def test_live_replay_requires_out() -> None:
    module = load_script("live_replay")
    assert not hasattr(module, "DEFAULT_OUT")
    with pytest.raises(SystemExit) as exc:
        module.main([])
    assert exc.value.code == 2


WRITE_RE = re.compile(r"\.write_text\(|\.write_bytes\(|open\([^)]*['\"][wa]")


def test_every_file_writing_script_is_guarded() -> None:
    # Drift guard: a new script that writes files must use frozen_guard (or be listed above).
    writers = {
        p.stem
        for p in SCRIPTS.glob("*.py")
        if p.stem != "frozen_guard" and WRITE_RE.search(p.read_text(encoding="utf-8"))
    } | {"export_labels"}  # writes through elliottlens.labeling.export_labels
    guarded = {
        p.stem
        for p in SCRIPTS.glob("*.py")
        if p.stem != "frozen_guard" and "refuse_if_frozen(" in p.read_text(encoding="utf-8")
    }
    assert writers - UNGUARDED <= guarded, writers - UNGUARDED - guarded
    assert guarded == set(WRITERS) | {"gold_baseline"}
