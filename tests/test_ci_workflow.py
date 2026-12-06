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


def _playwright_version() -> str:
    import json

    lock = json.loads((ROOT / "web" / "package-lock.json").read_text(encoding="utf-8"))
    return str(lock["packages"]["node_modules/@playwright/test"]["version"])


def test_ci_runs_playwright_screenshot_tests_in_the_pinned_linux_image() -> None:
    """P12.5/P12.6 (P16.5): E2E + visual regression run in CI, in the Playwright image whose
    browser and fonts produced the committed ``*-linux.png`` baselines."""
    content = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert f"mcr.microsoft.com/playwright:v{_playwright_version()}-noble" in content
    assert "npm ci" in content
    assert "npm test" in content
    assert "npx playwright test" in content
    assert "--update-snapshots" not in content  # CI compares, never rewrites baselines
    assert "actions/upload-artifact@" in content
    assert 'python-version: "3.12"' in content


def test_linux_baselines_exist_for_every_screenshot() -> None:
    spec = (ROOT / "web" / "e2e" / "analysis.spec.ts").read_text(encoding="utf-8")
    import re

    names = set(re.findall(r'toHaveScreenshot\("([\w-]+)\.png"', spec))
    assert {"state-empty", "state-loading", "state-error", "state-diagnostics"} <= names
    snapshots = ROOT / "web" / "e2e" / "analysis.spec.ts-snapshots"
    for name in sorted(names):
        assert (snapshots / f"{name}-linux.png").is_file(), name
        assert (snapshots / f"{name}-win32.png").is_file(), name
