"""Approved reports under the P31 rule set (condition pinning, not loosening).

P18/P19/P28 were rendered with the rules of their time and are frozen. Rule set v2 changes a few
lines of the same report; every such line is listed with its rule ids and reason in
``tests/data/rule_changes_P31.json``. The expected text is the frozen text with exactly those
lines replaced, so any unlisted difference still fails the test.
"""

from __future__ import annotations

import json
from pathlib import Path

CHANGES = Path(__file__).resolve().parent / "data" / "rule_changes_P31.json"


def with_rule_changes(phase: str, committed: str) -> str:
    """``committed`` with the recorded line changes of ``phase``; each must occur once."""
    lines = committed.split("\n")
    for change in json.loads(CHANGES.read_text(encoding="utf-8"))["changes"]:
        if phase not in change["reports"]:
            continue
        assert change["rules"] and change["reason"], change
        assert lines.count(change["old"]) == 1, f"{phase}: satır yok ya da tekrarlı: {change}"
        lines[lines.index(change["old"])] = change["new"]
    return "\n".join(lines)
