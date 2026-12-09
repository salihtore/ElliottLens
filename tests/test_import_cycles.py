"""P27: modules and report scripts import cleanly in a fresh interpreter (no import cycle).

``scripts/gold_report.py`` run from the command line imported ``elliottlens.labels.audit`` first:
audit -> api.service -> api/__init__ -> api.app -> labels.check -> labels.audit (half loaded),
an ImportError. Tests did not see it because another module had imported ``elliottlens.api``
already. Each case runs in its own subprocess so the import order is the real one.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={"PYTHONPATH": str(SRC), "SYSTEMROOT": "C:\\Windows", "PATH": ""},
        timeout=120,
        check=False,
    )


@pytest.mark.parametrize(
    "module",
    ["elliottlens.labels.audit", "elliottlens.labels.check", "elliottlens.api"],
)
def test_module_imports_first_in_a_fresh_interpreter(module: str) -> None:
    result = _run(["-c", f"import {module}"])
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("script", ["gold_report", "check_label", "lower_tf_needs"])
def test_script_starts_from_the_command_line(script: str) -> None:
    result = _run([str(ROOT / "scripts" / f"{script}.py"), "--help"])
    assert result.returncode == 0, result.stderr
    assert "usage:" in result.stdout
