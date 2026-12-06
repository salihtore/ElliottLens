"""PreToolUse hook (Edit|Write|MultiEdit): enforce two AGENTS.md rules.

(a) ``docs/elliott_rules.md`` is never edited by the agent.
(b) The agent never adds a new ``APPROVED:`` line to ``PROGRESS.md`` (only a human approves).

Exit code 2 blocks the tool call; the stderr message is shown to Claude.
Limitation: Bash commands (sed, echo >>) bypass this hook; AGENTS.md still forbids them.
"""

from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any

RULES_DOC = "docs/elliott_rules.md"
PROGRESS = "PROGRESS.md"
_APPROVED_RE = re.compile(r"^[ \t]*APPROVED:", re.MULTILINE)


def _resolve(file_path: str, project_dir: Path) -> str:
    path = Path(file_path.replace("\\", "/"))
    if not path.is_absolute():
        path = project_dir / path
    return os.path.normcase(os.path.realpath(path))


def _same(file_path: str, rel: str, project_dir: Path) -> bool:
    return _resolve(file_path, project_dir) == _resolve(rel, project_dir)


def _count_approved(text: str) -> int:
    return len(_APPROVED_RE.findall(text))


def _apply(text: str, old: str, new: str, replace_all: bool) -> str:
    if not old:
        return text + new
    if old not in text:
        # Cannot simulate on the real file; judge the snippet's own delta instead.
        return text + "\n" + new if _count_approved(new) > _count_approved(old) else text
    return text.replace(old, new) if replace_all else text.replace(old, new, 1)


def _progress_after(tool: str, tool_input: dict[str, Any], current: str) -> str:
    if tool == "Write":
        return str(tool_input.get("content", ""))
    edits = tool_input.get("edits") if tool == "MultiEdit" else [tool_input]
    result = current
    for edit in edits or []:
        result = _apply(
            result,
            str(edit.get("old_string", "")),
            str(edit.get("new_string", "")),
            bool(edit.get("replace_all", False)),
        )
    return result


def check(payload: dict[str, Any], project_dir: Path) -> str | None:
    """Return a block reason for ``payload``, or ``None`` when the edit is allowed."""
    tool = str(payload.get("tool_name", ""))
    tool_input = payload.get("tool_input") or {}
    file_path = str(tool_input.get("file_path", ""))
    if not file_path:
        return None

    if _same(file_path, RULES_DOC, project_dir):
        return (
            f"Blocked: {RULES_DOC} is owned by the human (AGENTS.md). "
            "Write rule questions to PROGRESS.md > 'Kural sorulari' instead."
        )

    if _same(file_path, PROGRESS, project_dir):
        progress = project_dir / PROGRESS
        current = progress.read_text(encoding="utf-8") if progress.exists() else ""
        after = _progress_after(tool, tool_input, current)
        if _count_approved(after) > _count_approved(current):
            return (
                "Blocked: only a human writes 'APPROVED: Pn' lines in PROGRESS.md (AGENTS.md). "
                "Stop at the phase gate and ask the user to approve."
            )
    return None


def _project_dir(payload: dict[str, Any]) -> Path:
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    if env:
        return Path(env)
    if payload.get("cwd"):
        return Path(str(payload["cwd"]))
    return Path(__file__).resolve().parents[2]


def main() -> int:
    payload = json.loads(sys.stdin.buffer.read().decode("utf-8") or "{}")
    reason = check(payload, _project_dir(payload))
    if reason is None:
        return 0
    print(reason, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
