"""PreToolUse hook (Bash): run scripts/verify.py before any ``git commit``.

Blocks the commit (exit code 2) when ruff or pytest fails; other commands pass through.
Run this hook with the .venv312 interpreter so verify.py's Python 3.12 check passes.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
VERIFY = ROOT / "scripts" / "verify.py"
TAIL_LINES = 40

# `git [global options] commit` at the start of a shell segment (not `commit-tree`, not `echo git commit`).
_COMMIT_RE = re.compile(
    r"(?:^|[;&|(]\s*|\n\s*)git(?:\s+(?:-[cC]\s+\S+|--?[\w-]+(?:=\S+)?))*\s+commit(?![\w-])"
)

Runner = Callable[[list[str]], tuple[int, str]]


def is_git_commit(command: str) -> bool:
    """True when ``command`` invokes ``git commit`` in any of its shell segments."""
    return bool(_COMMIT_RE.search(command.strip()))


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(
        cmd, cwd=ROOT, capture_output=True, text=True, timeout=280, check=False
    )
    return proc.returncode, (proc.stdout or "") + (proc.stderr or "")


def decide(payload: dict[str, Any], run: Runner = _run) -> tuple[int, str]:
    """Return ``(exit_code, message)``: 2 blocks the commit, 0 lets it through."""
    command = str((payload.get("tool_input") or {}).get("command", ""))
    if not is_git_commit(command):
        return 0, ""
    code, output = run([sys.executable, str(VERIFY)])
    if code == 0:
        return 0, ""
    tail = "\n".join(output.strip().splitlines()[-TAIL_LINES:])
    return 2, f"Commit blocked: scripts/verify.py failed (exit {code}). Fix and retry.\n{tail}"


def main() -> int:
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    code, message = decide(payload)
    if message:
        print(message, file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
