"""Contract tests for RuleId/GuidelineId constants and Violation type (P0.3, P11.5)."""

from __future__ import annotations

import re
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from elliottlens.rules import GuidelineId, RuleId, Violation

ROOT = Path(__file__).resolve().parent.parent
RULES_DOC = ROOT / "docs" / "elliott_rules.md"
SRC_DIR = ROOT / "src" / "elliottlens"
# A rule/guideline is *defined* only by a bullet of the form ``- **R-XXX-n** text``.
DEFINITION_RE = re.compile(r"^-\s+\*\*([RG]-[A-Z]+-\d+)\*\*\s+\S")
# Any identifier *mention* (definitions, cross references, code comments, messages).
MENTION_RE = re.compile(r"\b([RG]-[A-Z]+-\d+)\b")


def _doc_text() -> str:
    return RULES_DOC.read_text(encoding="utf-8")


def _extract_doc_ids(prefix: str) -> set[str]:
    ids: set[str] = set()
    for line in _doc_text().splitlines():
        match = DEFINITION_RE.match(line.strip())
        if match and match.group(1).startswith(prefix):
            ids.add(match.group(1))
    return ids


def _extract_doc_rule_ids() -> set[str]:
    return _extract_doc_ids("R-")


def _source_mentions() -> dict[str, set[str]]:
    mentions: dict[str, set[str]] = {}
    for path in sorted(SRC_DIR.rglob("*.py")):
        for found in MENTION_RE.findall(path.read_text(encoding="utf-8")):
            mentions.setdefault(found, set()).add(path.relative_to(ROOT).as_posix())
    return mentions


def test_every_doc_rule_id_is_defined_in_code() -> None:
    """Every R-... rule in docs/elliott_rules.md must exist in RuleId, with no extras."""
    doc_ids = _extract_doc_rule_ids()
    code_ids = {rule.value for rule in RuleId}
    assert len(doc_ids) > 0
    assert code_ids == doc_ids


def test_every_doc_guideline_id_is_defined_in_code() -> None:
    """Every G-... guideline in the rules doc exists in GuidelineId, with no extras."""
    doc_ids = _extract_doc_ids("G-")
    assert len(doc_ids) > 0
    assert {g.value for g in GuidelineId} == doc_ids


def test_every_identifier_mentioned_in_doc_is_defined_in_doc() -> None:
    """Cross references inside rule bullets (e.g. ``(R-FRC-3)``) point at defined bullets.

    Only bullet lines are scanned: section 8's placeholder text ("R-USR-1, R-USR-2 ...")
    is an instruction to the human, not a reference.
    """
    defined = _extract_doc_ids("R-") | _extract_doc_ids("G-")
    bullets = [ln for ln in _doc_text().splitlines() if ln.strip().startswith("- ")]
    mentioned = {rid for ln in bullets for rid in MENTION_RE.findall(ln)}
    assert mentioned - defined == set()


def test_every_identifier_used_in_source_exists_in_doc() -> None:
    """Code may only cite rule/guideline ids that the rules doc defines (no invented rules)."""
    defined = _extract_doc_ids("R-") | _extract_doc_ids("G-")
    unknown = {rid: files for rid, files in _source_mentions().items() if rid not in defined}
    assert unknown == {}


def test_rule_doc_definitions_are_unique() -> None:
    """No identifier is defined twice in the rules doc."""
    seen: list[str] = []
    for line in _doc_text().splitlines():
        match = DEFINITION_RE.match(line.strip())
        if match:
            seen.append(match.group(1))
    assert len(seen) == len(set(seen))


def test_guideline_id_member_names_match_values() -> None:
    """Each GuidelineId member name uses underscores matching its hyphenated G-... value."""
    for guideline in GuidelineId:
        assert guideline.name == guideline.value.replace("-", "_")
        assert str(guideline) == guideline.value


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
