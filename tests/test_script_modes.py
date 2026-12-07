"""Tracked files with a shebang must be executable in git (ruff EXE001 on Linux CI).

Ruff only checks the executable bit on POSIX, so a Windows checkout cannot see the
violation through the filesystem. This test reads the mode recorded in the git index
instead, which is the mode a Linux CI checkout gets.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
EXECUTABLE_MODE = "100755"


def _tracked_modes() -> dict[str, str]:
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(
        ["git", "ls-files", "-s"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout
    modes: dict[str, str] = {}
    for line in out.splitlines():
        meta, path = line.split("\t", 1)
        modes[path] = meta.split()[0]
    return modes


def test_shebang_files_are_executable_in_git() -> None:
    offenders = []
    for path, mode in _tracked_modes().items():
        file = ROOT / path
        if not file.is_file():
            continue
        with file.open("rb") as handle:
            if handle.read(2) == b"#!" and mode != EXECUTABLE_MODE:
                offenders.append(f"{path} ({mode})")
    assert not offenders, "EXE001: shebang without executable bit: " + ", ".join(offenders)
