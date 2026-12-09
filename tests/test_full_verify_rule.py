"""P23.3: a task touching the live / incremental / analysis pipeline needs ``verify.py --full``.

The paths live in one place, ``scripts/verify.py`` ``FULL_VERIFY_PATHS``; the command docs and
README state the rule and point there. ``verify.py`` (without ``--full``) warns when files
changed since ``main`` fall under those paths.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.script_loader import load_script

ROOT = Path(__file__).resolve().parent.parent
verify = load_script("verify")

PIPELINE_ENTRY_MODULES = (
    "elliottlens.api.service",  # analysis pipeline (run_analysis)
    "elliottlens.api.incremental",  # incremental analysis
    "elliottlens.api.sessions",  # live sessions
)


def test_paths_are_repo_relative_posix_under_src() -> None:
    assert verify.FULL_VERIFY_PATHS
    for path in verify.FULL_VERIFY_PATHS:
        assert path.startswith("src/elliottlens/"), path
        assert "\\" not in path
        assert (ROOT / path).exists(), path


def test_paths_cover_every_module_the_pipeline_imports() -> None:
    code = (
        "import importlib, json, sys\n"
        f"for m in {PIPELINE_ENTRY_MODULES!r}: importlib.import_module(m)\n"
        "print(json.dumps(sorted(getattr(mod, '__file__', None) or '' for name, mod in "
        "list(sys.modules.items()) if name.startswith('elliottlens.'))))"
    )
    out = subprocess.run(
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    files = [Path(f).resolve().relative_to(ROOT).as_posix() for f in json.loads(out) if f]
    pipeline = [f for f in files if f != "src/elliottlens/__init__.py"]
    assert pipeline
    assert verify.pipeline_changes(pipeline) == sorted(pipeline)


def test_pipeline_changes_keeps_only_pipeline_paths() -> None:
    changed = [
        "src/elliottlens/rules.py",
        "web/src/types.ts",
        "src\\elliottlens\\api\\incremental.py",
        "src/elliottlens/labels/importer.py",
        "src/elliottlens/parser/recursive.py",
        "tests/test_incremental_analysis.py",
        "docs/contracts/analysis_api.md",
    ]
    # P25.3: ``labels/`` is pipeline since ``api/app.py`` imports ``labels.check``
    # (``POST /labels/check``); ``test_paths_cover_every_module_the_pipeline_imports`` requires it.
    assert verify.pipeline_changes(changed) == [
        "src/elliottlens/api/incremental.py",
        "src/elliottlens/labels/importer.py",
        "src/elliottlens/parser/recursive.py",
        "src/elliottlens/rules.py",
    ]


def test_changed_files_combines_diff_and_untracked_since_the_merge_base() -> None:
    calls: list[list[str]] = []
    replies = {
        "merge-base": "abc123\n",
        "diff": "src/elliottlens/api/service.py\nREADME.md\n",
        "ls-files": "src/elliottlens/api/new.py\nREADME.md\n",
    }

    def git(args: list[str]) -> str | None:
        calls.append(args)
        return replies[args[0]]

    assert verify.changed_files(git=git) == [
        "README.md",
        "src/elliottlens/api/new.py",
        "src/elliottlens/api/service.py",
    ]
    assert calls[0] == ["merge-base", verify.BASE_REF, "HEAD"]
    assert calls[1] == ["diff", "--name-only", "abc123"]


def test_changed_files_is_none_without_a_base() -> None:
    assert verify.changed_files(git=lambda args: None) is None


def _main(argv: list[str], changed: list[str] | None) -> int:
    return verify.main(argv, version_info=(3, 12, 10), run=lambda cmd: 0, changed=lambda: changed)


def test_default_verify_warns_and_recommends_full(capsys: pytest.CaptureFixture[str]) -> None:
    assert _main([], ["src/elliottlens/parser/recursive.py", "README.md"]) == 0
    err = capsys.readouterr().err
    assert "scripts/verify.py --full" in err
    assert "src/elliottlens/parser/recursive.py" in err
    assert "README.md" not in err


@pytest.mark.parametrize(
    ("argv", "changed"),
    [
        (["--full"], ["src/elliottlens/parser/recursive.py"]),
        ([], ["README.md", "web/src/types.ts"]),
        ([], []),
        ([], None),
    ],
)
def test_no_warning(argv: list[str], changed: list[str] | None, capsys: pytest.CaptureFixture[str]) -> None:
    assert _main(argv, changed) == 0
    assert "--full" not in capsys.readouterr().err


def test_warning_does_not_change_a_failing_exit_code() -> None:
    code = verify.main(
        [],
        version_info=(3, 12, 10),
        run=lambda cmd: 3,
        changed=lambda: ["src/elliottlens/api/service.py"],
    )
    assert code == 3


@pytest.mark.parametrize(
    "doc", [".claude/commands/autopilot.md", ".claude/commands/phase-gate.md", "README.md"]
)
def test_docs_state_the_rule_and_point_to_the_single_list(doc: str) -> None:
    text = (ROOT / doc).read_text(encoding="utf-8")
    assert "scripts/verify.py --full" in text
    assert "FULL_VERIFY_PATHS" in text
    assert "src/elliottlens" in text
