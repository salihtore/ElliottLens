"""Tests for the Claude Code PreToolUse hooks under .claude/hooks/."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parent.parent
HOOKS = ROOT / ".claude" / "hooks"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = _load("guard_edits")
commit_hook = _load("pre_commit_verify")


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "elliott_rules.md").write_text("# rules\n", encoding="utf-8")
    (tmp_path / "PROGRESS.md").write_text(
        "## Onaylı fazlar\nAPPROVED: P0\n\n## Notlar\n", encoding="utf-8"
    )
    return tmp_path


def _edit(path: str, old: str = "a", new: str = "b") -> dict:
    return {"tool_name": "Edit", "tool_input": {"file_path": path, "old_string": old, "new_string": new}}


# --- (a) docs/elliott_rules.md ------------------------------------------------


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
def test_rules_doc_edit_is_blocked(project: Path, tool: str) -> None:
    payload = {"tool_name": tool, "tool_input": {"file_path": str(project / "docs" / "elliott_rules.md")}}
    reason = guard.check(payload, project)
    assert reason is not None and "elliott_rules.md" in reason


def test_rules_doc_relative_and_backslash_paths_are_blocked(project: Path) -> None:
    assert guard.check(_edit("docs/elliott_rules.md"), project) is not None
    assert guard.check(_edit("docs\\elliott_rules.md"), project) is not None


def test_other_files_are_allowed(project: Path) -> None:
    assert guard.check(_edit(str(project / "README.md")), project) is None
    assert guard.check(_edit(str(project / "docs" / "other.md")), project) is None


# --- (b) new APPROVED: lines in PROGRESS.md -----------------------------------


def test_edit_adding_approved_line_is_blocked(project: Path) -> None:
    payload = _edit(str(project / "PROGRESS.md"), "APPROVED: P0\n", "APPROVED: P0\nAPPROVED: P1\n")
    reason = guard.check(payload, project)
    assert reason is not None and "APPROVED" in reason


def test_write_adding_approved_line_is_blocked(project: Path) -> None:
    content = "## Onaylı fazlar\nAPPROVED: P0\nAPPROVED: P1\n\n## Notlar\n"
    payload = {"tool_name": "Write", "tool_input": {"file_path": str(project / "PROGRESS.md"), "content": content}}
    assert guard.check(payload, project) is not None


def test_multiedit_adding_approved_line_is_blocked(project: Path) -> None:
    payload = {
        "tool_name": "MultiEdit",
        "tool_input": {
            "file_path": str(project / "PROGRESS.md"),
            "edits": [
                {"old_string": "## Notlar\n", "new_string": "## Notlar\n- x\n"},
                {"old_string": "APPROVED: P0\n", "new_string": "APPROVED: P0\n  APPROVED: P2\n"},
            ],
        },
    }
    assert guard.check(payload, project) is not None


def test_progress_edit_without_new_approval_is_allowed(project: Path) -> None:
    payload = _edit(str(project / "PROGRESS.md"), "## Notlar\n", "## Notlar\n- [ ] P1.1 bitti\n")
    assert guard.check(payload, project) is None


def test_mentioning_approved_mid_line_is_allowed(project: Path) -> None:
    payload = _edit(str(project / "PROGRESS.md"), "## Notlar\n", "## Notlar\n- `APPROVED: P1` insan yazar\n")
    assert guard.check(payload, project) is None


def test_removing_approved_line_is_allowed(project: Path) -> None:
    payload = _edit(str(project / "PROGRESS.md"), "APPROVED: P0\n", "")
    assert guard.check(payload, project) is None


def test_guard_script_exits_2_on_block(project: Path) -> None:
    payload = json.dumps(_edit("docs/elliott_rules.md") | {"cwd": str(project)})
    proc = subprocess.run(
        [sys.executable, str(HOOKS / "guard_edits.py")],
        input=payload,
        capture_output=True,
        text=True,
        env={"CLAUDE_PROJECT_DIR": str(project), "SYSTEMROOT": "C:\\Windows"},
        check=False,
    )
    assert proc.returncode == 2
    assert "elliott_rules.md" in proc.stderr


def test_guard_script_exits_0_when_allowed(project: Path) -> None:
    payload = json.dumps(_edit(str(project / "README.md")))
    proc = subprocess.run(
        [sys.executable, str(HOOKS / "guard_edits.py")],
        input=payload,
        capture_output=True,
        text=True,
        env={"CLAUDE_PROJECT_DIR": str(project), "SYSTEMROOT": "C:\\Windows"},
        check=False,
    )
    assert proc.returncode == 0, proc.stderr


# --- (c) git commit runs scripts/verify.py ------------------------------------


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'x'",
        "git add -A && git commit -m x",
        'git -c user.name=a commit -F msg.txt',
        "cd repo; git commit --amend",
    ],
)
def test_git_commit_commands_are_detected(command: str) -> None:
    assert commit_hook.is_git_commit(command)


@pytest.mark.parametrize(
    "command",
    ["git status", "git log --grep commit", "echo git commit", "git commit-tree abc", "ls"],
)
def test_non_commit_commands_are_ignored(command: str) -> None:
    assert not commit_hook.is_git_commit(command)


def _bash(command: str) -> dict:
    return {"tool_name": "Bash", "tool_input": {"command": command}}


def test_commit_blocked_when_verify_fails() -> None:
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> tuple[int, str]:
        calls.append(cmd)
        return 1, "ruff: E501\nverify: FAILED (ruff, exit 1)"

    code, message = commit_hook.decide(_bash("git commit -m x"), run=fake_run)
    assert code == 2
    assert "verify" in message
    assert len(calls) == 1 and calls[0][-1].endswith("verify.py")


def test_commit_allowed_when_verify_passes() -> None:
    code, _ = commit_hook.decide(_bash("git commit -m x"), run=lambda cmd: (0, "verify: OK"))
    assert code == 0


def test_non_commit_does_not_run_verify() -> None:
    def fail_run(cmd: list[str]) -> tuple[int, str]:
        raise AssertionError("verify must not run")

    assert commit_hook.decide(_bash("git status"), run=fail_run) == (0, "")
