"""Contract tests for RuleId constants and Violation type (P0.3)."""

from __future__ import annotations

import re
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from elliottlens.rules import RuleId, Violation

ROOT = Path(__file__).resolve().parent.parent
RULES_DOC = ROOT / "docs" / "elliott_rules.md"
RULE_BULLET_RE = re.compile(r"^(?:-\s+\*\*)?(R-[A-Z]+-\d+)(?:\*\*)?\b")


def _extract_doc_rule_ids() -> set[str]:
    ids: set[str] = set()
    for line in RULES_DOC.read_text(encoding="utf-8").splitlines():
        match = RULE_BULLET_RE.match(line.strip())
        if match:
            ids.add(match.group(1))
    return ids


def test_every_doc_rule_id_is_defined_in_code() -> None:
    """Every R-... rule in docs/elliott_rules.md must exist in RuleId, with no extras."""
    doc_ids = _extract_doc_rule_ids()
    code_ids = {rule.value for rule in RuleId}
    assert len(doc_ids) > 0
    assert code_ids == doc_ids


def test_ongoing_wave_rule_has_a_canonical_identifier() -> None:
    """R-DEC-5 identifies an ongoing final wave separately from truncated history."""
    assert RuleId.R_DEC_5.value == "R-DEC-5"


def test_rule_id_member_names_match_values() -> None:
    """Each RuleId member name uses underscores matching its hyphenated R-... value."""
    for rule in RuleId:
        assert rule.name == rule.value.replace("-", "_")
        assert str(rule) == rule.value


def test_violation_fields_and_formatting() -> None:
    """Violation carries rule_id and message, formats with rule_id prefix, and is immutable."""
    v = Violation(rule_id=RuleId.R_IMP_2, message="Wave 3 cannot be the shortest")
    assert v.rule_id is RuleId.R_IMP_2
    assert v.message == "Wave 3 cannot be the shortest"
    assert str(v) == "R-IMP-2: Wave 3 cannot be the shortest"

    with pytest.raises(FrozenInstanceError):
        v.message = "mutated"  # type: ignore[misc]


def test_violation_rejects_empty_message() -> None:
    """Violation must have a non-empty human-readable message."""
    with pytest.raises(ValueError, match="message"):
        Violation(rule_id=RuleId.R_IMP_1, message="   ")


def test_violation_rejects_non_rule_id() -> None:
    """Violation rule_id must be a RuleId enum member."""
    with pytest.raises(TypeError, match="RuleId"):
        Violation(rule_id="R-IMP-1", message="invalid type")  # type: ignore[arg-type]
