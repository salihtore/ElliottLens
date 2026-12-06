"""Tests for count tree JSON schema and serialization round-trip (P4.4)."""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta

import pytest
from fractal_fixtures import fractal_prices, major_positions

from elliottlens.parser import (
    COUNT_TREE_JSON_SCHEMA,
    SCHEMA_VERSION,
    analyze_pivots,
    outcome_from_json,
    outcome_to_dict,
    outcome_to_json,
    validate_count_tree_dict,
)
from elliottlens.pivots import Pivot

IMPULSE_PRICES = fractal_prices((100.0, 120.0, 110.0, 150.0, 130.0, 165.0), "53535")


def _pivots_from_prices(prices: tuple[float, ...]) -> tuple[Pivot, ...]:
    up = prices[1] > prices[0]
    return tuple(
        Pivot(
            index=i * 5,
            timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=25 * i),
            price=p,
            kind=("L" if i % 2 == 0 else "H") if up else ("H" if i % 2 == 0 else "L"),
            scale=5,
        )
        for i, p in enumerate(prices)
    )


def test_outcome_json_round_trip_preserves_full_tree_and_required_fields() -> None:
    """Serialized ParseOutcome carries degree, label, pivot_indices, rules_used and round-trips."""
    pivots = _pivots_from_prices(IMPULSE_PRICES)
    outcome = analyze_pivots(pivots, max_depth=1)

    payload_dict = outcome_to_dict(outcome)
    validate_count_tree_dict(payload_dict)

    assert payload_dict["schema_version"] == SCHEMA_VERSION
    assert payload_dict["status"] == "counted"
    first_count = payload_dict["counts"][0]
    assert first_count["degree"] == 0
    assert first_count["label"] == "root"
    assert first_count["pivot_indices"] == [pivots[i].index for i in major_positions("53535")]
    assert all(r.startswith("R-") for r in first_count["rules_used"])
    assert len(first_count["children"]) == 5
    assert first_count["verified"] is True
    assert first_count["verification_scale"] == 5
    base_leaf = first_count["children"][0]["children"][0]
    assert base_leaf["verified"] is False
    assert base_leaf["verification_scale"] is None

    raw_json = outcome_to_json(outcome, indent=2)
    restored = outcome_from_json(raw_json)
    assert restored == outcome


def test_fallback_uncertain_outcome_serializes_and_round_trips() -> None:
    """Uncertain fallback outcome passes schema validation and round-trips cleanly."""
    pivots = _pivots_from_prices((100.0, 120.0))
    outcome = analyze_pivots(pivots, max_depth=1, truncated_start=True)

    raw_json = outcome_to_json(outcome)
    parsed = json.loads(raw_json)
    validate_count_tree_dict(parsed)

    assert parsed["status"] == "corrective_or_uncertain"
    assert parsed["fallback_label"] == "düzeltici/belirsiz"
    assert parsed["tentative"] is True
    assert parsed["counts"] == []
    assert outcome_from_json(raw_json) == outcome


def test_schema_definition_contains_required_properties() -> None:
    """COUNT_TREE_JSON_SCHEMA exposes JSON Schema metadata and WaveNode required fields."""
    assert "$schema" in COUNT_TREE_JSON_SCHEMA
    node_def = COUNT_TREE_JSON_SCHEMA["$defs"]["WaveNode"]
    for field in (
        "degree",
        "label",
        "structure",
        "pivot_indices",
        "rules_used",
        "verified",
        "verification_scale",
        "children",
    ):
        assert field in node_def["required"]


def test_validate_count_tree_dict_rejects_malformed_payloads() -> None:
    """Schema validator rejects missing keys, invalid RuleId, negative degree, bad verification."""
    pivots = _pivots_from_prices(IMPULSE_PRICES)
    valid = outcome_to_dict(analyze_pivots(pivots, max_depth=1))

    missing_status = dict(valid)
    missing_status.pop("status")
    with pytest.raises(ValueError, match="status"):
        validate_count_tree_dict(missing_status)

    bad_rule = json.loads(json.dumps(valid))
    bad_rule["counts"][0]["rules_used"] = ["R-FAKE-99"]
    with pytest.raises(ValueError, match="RuleId"):
        validate_count_tree_dict(bad_rule)

    bad_degree = json.loads(json.dumps(valid))
    bad_degree["counts"][0]["degree"] = -1
    with pytest.raises(ValueError, match="degree"):
        validate_count_tree_dict(bad_degree)

    missing_verified = json.loads(json.dumps(valid))
    missing_verified["counts"][0].pop("verified")
    with pytest.raises(ValueError, match="verified"):
        validate_count_tree_dict(missing_verified)

    bad_scale = json.loads(json.dumps(valid))
    bad_scale["counts"][0]["verification_scale"] = 0
    with pytest.raises(ValueError, match="verification_scale"):
        validate_count_tree_dict(bad_scale)
