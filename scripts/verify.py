"""Project verification gate: ruff + pytest, pinned to the Python 3.12 interpreter.

Replaces ``make verify`` (``make`` is not available on the Windows dev machine).

Usage (from the repository root):
    Windows:      .venv312\\Scripts\\python.exe scripts/verify.py
    Linux/macOS:  .venv312/bin/python scripts/verify.py

Exit code 0 when everything is green, otherwise the first failing command's code
(1 when the interpreter is not Python 3.12).
"""

from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_PYTHON: tuple[int, int] = (3, 12)


def interpreter_error(version_info: Sequence[int]) -> str | None:
    """Return an error message when ``version_info`` is not Python 3.12, else ``None``."""
    major, minor = version_info[0], version_info[1]
    if (major, minor) == REQUIRED_PYTHON:
        return None
    return (
        f"verify: Python {REQUIRED_PYTHON[0]}.{REQUIRED_PYTHON[1]} required, "
        f"got {major}.{minor}. Run with .venv312 "
        "(Windows: .venv312\\Scripts\\python.exe scripts/verify.py)."
    )


def build_commands(python: str) -> list[list[str]]:
    """Return the ordered verification commands for interpreter ``python``."""
    return [
        [python, "-m", "ruff", "check", "."],
        # P16.4: parallel (pytest-xdist); a test file stays on one worker so its tests share the
        # session caches. Nothing is skipped or deselected.
        [python, "-m", "pytest", "-q", "-n", "auto", "--dist", "loadfile"],
    ]


def _run(cmd: list[str]) -> int:
    print(f"$ {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode


def main(
    *,
    version_info: Sequence[int] | None = None,
    run: Callable[[list[str]], int] = _run,
) -> int:
    """Run ruff then pytest; stop at the first failure and return its exit code."""
    error = interpreter_error(tuple(version_info) if version_info else sys.version_info)
    if error is not None:
        print(error, file=sys.stderr)
        return 1
    for cmd in build_commands(sys.executable):
        code = run(cmd)
        if code != 0:
            print(f"verify: FAILED ({cmd[2]}, exit {code})", file=sys.stderr)
            return code
    print("verify: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
