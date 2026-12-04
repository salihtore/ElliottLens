"""Tests for GitHub Actions CI workflow configuration (P0.2)."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORKFLOW_PATH = ROOT / ".github" / "workflows" / "ci.yml"


def test_ci_workflow_exists_and_runs_make_verify() -> None:
    """CI workflow file must exist and invoke make verify on Python 3.12."""
    assert WORKFLOW_PATH.is_file(), f"Missing CI workflow: {WORKFLOW_PATH}"
    content = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "actions/checkout@" in content
    assert "actions/setup-python@" in content
    assert "3.12" in content
    assert "make verify" in content
