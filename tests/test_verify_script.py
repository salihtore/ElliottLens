"""Tests for scripts/verify.py (ruff + pytest gate pinned to Python 3.12)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location("verify", ROOT / "scripts" / "verify.py")
assert _spec is not None and _spec.loader is not None
verify = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verify)


FULL_PYTEST = ["py", "-m", "pytest", "-q", "-n", "auto", "--dist", "loadfile"]


def test_commands_run_ruff_then_pytest_with_given_interpreter() -> None:
    assert verify.build_commands("py") == [
        ["py", "-m", "ruff", "check", "."],
        # P16.4: parallel (pytest-xdist); a file stays on one worker so its tests share the
        # session caches. P22.4: tests marked ``slow`` run only with ``--full``.
        [*FULL_PYTEST, "-m", "not slow"],
    ]


def test_full_runs_every_test_including_slow() -> None:
    assert verify.build_commands("py", full=True) == [
        ["py", "-m", "ruff", "check", "."],
        FULL_PYTEST,
    ]


def test_main_passes_full_to_the_commands() -> None:
    for argv, want in (([], ["-m", "not slow"]), (["--full"], [])):
        calls: list[list[str]] = []

        def fake_run(cmd: list[str], calls: list[list[str]] = calls) -> int:
            calls.append(cmd)
            return 0

        assert verify.main(argv, version_info=(3, 12, 10), run=fake_run) == 0
        pytest_cmd = calls[-1]
        assert pytest_cmd[2] == "pytest"
        assert pytest_cmd[len(FULL_PYTEST):] == want


def test_slow_marker_is_registered() -> None:
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"slow: ' in pyproject


def test_only_the_agreed_tests_are_slow() -> None:
    """P22.4: the default verify leaves out only these (all run with ``--full``).

    P26 (human decision at the P26 gate): ``test_p15_report.py`` added (its real XRP report
    test, ~72 s, was the default verify's critical path).
    P28 (human decision at the P28 gate): ``test_gold_regression.py`` added (only its P28 report
    reproduction test, ~30 s).
    P30 (human decision at the P30 gate): in ``test_gold_regression.py`` also the gold rank test
    (~52 s) and the P19 report test (~24 s); ``test_coarse_lower_report.py`` as a whole (~25 s).
    P31 (human decision at the P31 gate): in ``test_gold_regression.py`` also the P31.6 rules
    impact report test.
    """
    marker = "pytest.mark." + "slow"  # split so this file does not match itself
    marked = sorted(
        path.name
        for path in (ROOT / "tests").glob("test_*.py")
        if marker in path.read_text(encoding="utf-8")
    )
    assert marked == [
        "test_coarse_lower_report.py",
        "test_gold_regression.py",
        "test_incremental_analysis.py",
        "test_incremental_real_xrp.py",
        "test_p15_report.py",
    ]


def test_long_files_first_hint_names_existing_files_one_per_worker() -> None:
    """P22.4: the xdist ordering hint (tests/conftest.py) is not stale and holds at most 8."""
    from conftest import LONG_FILES_FIRST

    assert 0 < len(LONG_FILES_FIRST) <= 8
    assert len(set(LONG_FILES_FIRST)) == len(LONG_FILES_FIRST)
    for rel in LONG_FILES_FIRST:
        assert (ROOT / rel).is_file(), rel


def test_phase_gate_requires_full_verify() -> None:
    gate = (ROOT / ".claude" / "commands" / "phase-gate.md").read_text(encoding="utf-8")
    assert "scripts/verify.py --full" in gate


def test_xdist_is_a_dev_dependency() -> None:
    # P23.2: pinned to the 3.x line; tests/conftest.py relies on xdist internals.
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert '"pytest-xdist>=3.6,<4"' in pyproject


def test_makefile_test_target_matches_verify_full() -> None:
    # CI runs ``make verify``: every test, slow included (= ``scripts/verify.py --full``).
    makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
    assert "python -m pytest -q -n auto --dist loadfile\n" in makefile.replace("\r\n", "\n")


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
