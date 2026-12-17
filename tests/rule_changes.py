"""Approved reports under the P31 rule set (condition pinning, not loosening).

P18/P19/P28/P30 were rendered with the rules of their time and are frozen. Rule set v2 changes a few
lines of the same report; every such line is listed with its rule ids and reason in
``tests/data/rule_changes_P31.json``. The expected text is the frozen text with exactly those
edits, so any unlisted difference still fails the test.

An edit is ``[row, old, new]``: ``row`` is the start of exactly one line of the frozen text, and
``old`` occurs exactly once in the rest of that line and becomes ``new``.
"""

from __future__ import annotations

import json
from pathlib import Path

CHANGES = Path(__file__).resolve().parent / "data" / "rule_changes_P31.json"


def with_rule_changes(phase: str, committed: str) -> str:
    """``committed`` with the recorded line edits of ``phase``; each must match once."""
    lines = committed.split("\n")
    for change in json.loads(CHANGES.read_text(encoding="utf-8"))["changes"]:
        if phase not in change["reports"]:
            continue
        assert change["rules"] and change["reason"], change
        for row, old, new in change["edits"]:
            found = [i for i, line in enumerate(lines) if line.startswith(row)]
            assert len(found) == 1, f"{phase}: satır yok ya da tekrarlı: {row}"
            rest = lines[found[0]][len(row) :]
            assert rest.count(old) == 1, f"{phase}: eski metin yok ya da tekrarlı: {row} {old}"
            lines[found[0]] = row + rest.replace(old, new)
    return "\n".join(lines)
