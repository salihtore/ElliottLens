"""Tests for scripts/verify.py (ruff + pytest gate pinned to Python 3.12)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location("verify", ROOT / "scripts" / "verify.py")
assert _spec is not None and _spec.loader is not None
verify = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verify)


def test_commands_run_ruff_then_pytest_with_given_interpreter() -> None:
    assert verify.build_commands("py") == [
        ["py", "-m", "ruff", "check", "."],
        # P16.4: every test runs, in parallel (pytest-xdist); a file stays on one worker so its
        # tests share the session caches (real XRP series, memoized report rankings).
        ["py", "-m", "pytest", "-q", "-n", "auto", "--dist", "loadfile"],
    ]


def test_xdist_is_a_dev_dependency() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"pytest-xdist>=3.6"' in pyproject


def test_makefile_test_target_matches_verify() -> None:
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "python -m pytest -q -n auto --dist loadfile" in makefile


def test_python_312_is_accepted() -> None:
    assert verify.interpreter_error((3, 12, 10)) is None


def test_other_python_versions_are_rejected_with_hint() -> None:
    message = verify.interpreter_error((3, 14, 0))
    assert message is not None
    assert "3.12" in message and ".venv312" in message


def test_wrong_interpreter_fails_without_running_commands() -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> int:
        calls.append(cmd)
        return 0

    assert verify.main(version_info=(3, 14, 0), run=fake_run) == 1
    assert calls == []


def test_stops_at_first_failing_command() -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> int:
        calls.append(cmd)
        return 1

    assert verify.main(version_info=(3, 12, 10), run=fake_run) == 1
    assert len(calls) == 1 and "ruff" in calls[0]


def test_all_green_returns_zero() -> None:
    assert verify.main(version_info=(3, 12, 10), run=lambda cmd: 0) == 0
