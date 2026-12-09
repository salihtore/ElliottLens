"""Project verification gate: ruff + pytest, pinned to the Python 3.12 interpreter.

Replaces ``make verify`` (``make`` is not available on the Windows dev machine).

Usage (from the repository root):
    Windows:      .venv312\\Scripts\\python.exe scripts/verify.py [--full]
    Linux/macOS:  .venv312/bin/python scripts/verify.py [--full]

P22.4: the default run leaves out tests marked ``slow`` (every-step and real-data replays;
their sampled counterparts stay in). ``--full`` runs every test and is required at every phase
gate (``.claude/commands/phase-gate.md``); CI (``make verify``) also runs every test.

P23.3: a task that touches the live, incremental or analysis pipeline (``FULL_VERIFY_PATHS``,
the single list) must run ``--full`` before its commit. Without ``--full``, verify prints a
warning when files changed since ``main`` (committed, uncommitted or untracked) fall under
those paths. The warning never changes the exit code.

Exit code 0 when everything is green, otherwise the first failing command's code
(1 when the interpreter is not Python 3.12).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Callable, Iterable, Sequence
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


#: P22.4: pytest marker of the tests that run only with ``--full``.
SLOW_MARKER = "slow"


def build_commands(python: str, *, full: bool = False) -> list[list[str]]:
    """Return the ordered verification commands for interpreter ``python``.

    ``full`` runs every test; otherwise the ``slow`` tests are deselected (P22.4).
    """
    # P16.4: parallel (pytest-xdist); a test file stays on one worker so its tests share the
    # session caches.
    pytest_cmd = [python, "-m", "pytest", "-q", "-n", "auto", "--dist", "loadfile"]
    if not full:
        pytest_cmd += ["-m", f"not {SLOW_MARKER}"]
    return [[python, "-m", "ruff", "check", "."], pytest_cmd]


#: P23.3, the single list: repo-relative paths (a trailing ``/`` is a directory) of the live,
#: incremental and analysis pipeline. A task changing any of them runs ``verify.py --full``
#: before its commit. It is everything ``elliottlens.api.service`` / ``.incremental`` /
#: ``.sessions`` import (checked by ``tests/test_full_verify_rule.py``) plus the HTTP layer.
#: ``labeling/`` is in because ``api/models.py`` imports ``labeling.reasons`` (and with it the
#: package). ``labels/`` is in since P25.3: ``api/app.py`` imports ``labels.check`` for
#: ``POST /labels/check``.
FULL_VERIFY_PATHS: tuple[str, ...] = (
    "src/elliottlens/api/",
    "src/elliottlens/data/",
    "src/elliottlens/labeling/",
    "src/elliottlens/labels/",
    "src/elliottlens/parser/",
    "src/elliottlens/pivots/",
    "src/elliottlens/quality/",
    "src/elliottlens/rules.py",
    "src/elliottlens/scoring/",
    "src/elliottlens/validators/",
)
#: Branch the changes are measured against (its merge base with ``HEAD``).
BASE_REF = "main"


def pipeline_changes(changed: Iterable[str]) -> list[str]:
    """The paths of ``changed`` (any separator) under ``FULL_VERIFY_PATHS``, sorted, unique."""
    hits = set()
    for raw in changed:
        path = raw.strip().replace("\\", "/")
        if any(
            path.startswith(p) if p.endswith("/") else path == p for p in FULL_VERIFY_PATHS
        ):
            hits.add(path)
    return sorted(hits)


def _git(args: list[str]) -> str | None:
    """stdout of ``git <args>`` in the repository, or ``None`` if git fails."""
    try:
        done = subprocess.run(
            ["git", *args], cwd=ROOT, capture_output=True, text=True, check=False
        )
    except OSError:
        return None
    return done.stdout if done.returncode == 0 else None


def changed_files(git: Callable[[list[str]], str | None] = _git) -> list[str] | None:
    """Files changed since the merge base of ``BASE_REF`` and ``HEAD``, or ``None`` if unknown.

    Committed, staged, unstaged (``git diff --name-only <base>`` against the working tree) and
    untracked files.
    """
    base = git(["merge-base", BASE_REF, "HEAD"])
    if base is None or not base.strip():
        return None
    diff = git(["diff", "--name-only", base.strip()])
    untracked = git(["ls-files", "--others", "--exclude-standard"])
    if diff is None or untracked is None:
        return None
    return sorted({line for line in (diff + untracked).splitlines() if line.strip()})


def full_verify_warning(changed: Iterable[str] | None) -> str | None:
    """Warning text when ``changed`` touches the pipeline, else ``None``."""
    hits = pipeline_changes(changed or ())
    if not hits:
        return None
    listed = "\n".join(f"  {p}" for p in hits)
    return (
        f"verify: WARNING (P23.3): files changed since {BASE_REF} touch the live / incremental /"
        f" analysis pipeline (FULL_VERIFY_PATHS):\n{listed}\n"
        "verify: run `scripts/verify.py --full` before committing this task."
    )


def _run(cmd: list[str]) -> int:
    print(f"$ {' '.join(cmd)}", flush=True)
    return subprocess.run(cmd, cwd=ROOT, check=False).returncode


def main(
    argv: Sequence[str] = (),
    *,
    version_info: Sequence[int] | None = None,
    run: Callable[[list[str]], int] = _run,
    changed: Callable[[], list[str] | None] = changed_files,
) -> int:
    """Run ruff then pytest; stop at the first failure and return its exit code.

    Without ``--full``, first warn if the changes since ``main`` touch ``FULL_VERIFY_PATHS``.
    """
    parser = argparse.ArgumentParser(description="ruff + pytest (Python 3.12)")
    parser.add_argument(
        "--full", action="store_true", help="also run tests marked slow (required at phase gates)"
    )
    args = parser.parse_args(list(argv))
    error = interpreter_error(tuple(version_info) if version_info else sys.version_info)
    if error is not None:
        print(error, file=sys.stderr)
        return 1
    if not args.full:
        warning = full_verify_warning(changed())
        if warning is not None:
            print(warning, file=sys.stderr, flush=True)
    for cmd in build_commands(sys.executable, full=args.full):
        code = run(cmd)
        if code != 0:
            print(f"verify: FAILED ({cmd[2]}, exit {code})", file=sys.stderr)
            return code
    print("verify: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
