"""Count tree JSON schema definition, validator, and JSON round-trip helpers (P4.4)."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from elliottlens.parser.decision import CountStatus, ParseOutcome
from elliottlens.parser.recursive import WaveNode
from elliottlens.rules import RuleId
from elliottlens.validators.diagonal import DIAGONAL_333, DIAGONAL_535
from elliottlens.validators.types import STRUCTURE_ALIASES, StructureKind

# 1.1: verified + verification_scale (R-FRC-4); 1.2: verified_scale (R-FRC-4 descent, P15.3);
# 1.3: single ``diagonal`` + ``diagonal_variant`` (R-DIA-2/3), P18.2;
# 1.4: the four complex types replace ``wxy``/``wxyxz`` (R-WXY-1), optional
# ``triangle_ended`` (R-CMB-4), P31.1.
SCHEMA_VERSION: str = "1.4"
VALID_STATUSES: frozenset[str] = frozenset({"counted", "corrective_or_uncertain"})
VALID_RULE_IDS: frozenset[str] = frozenset(r.value for r in RuleId)
# Output is always canonical; old names (R-DIA-2 aliases) are accepted on input.
VALID_STRUCTURES: frozenset[str] = frozenset(s.value for s in StructureKind) | frozenset(
    STRUCTURE_ALIASES
)
VALID_DIAGONAL_VARIANTS: frozenset[str] = frozenset({DIAGONAL_535, DIAGONAL_333})

REQUIRED_OUTCOME_KEYS: tuple[str, ...] = (
    "schema_version",
    "status",
    "fallback_label",
    "tentative",
    "rules_applied",
    "counts",
)
REQUIRED_NODE_KEYS: tuple[str, ...] = (
    "degree",
    "label",
    "structure",
    "start_pivot_index",
    "end_pivot_index",
    "pivot_indices",
    "rules_used",
    "tentative",
    "verified",
    "verification_scale",
    "verified_scale",
    "children",
)

COUNT_TREE_JSON_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "ElliottLensCountOutcome",
    "type": "object",
    "required": list(REQUIRED_OUTCOME_KEYS),
    "additionalProperties": False,
    "properties": {
        "schema_version": {"type": "string", "const": SCHEMA_VERSION},
        "status": {"type": "string", "enum": sorted(VALID_STATUSES)},
        "fallback_label": {"type": ["string", "null"]},
        "tentative": {"type": "boolean"},
        "rules_applied": {
            "type": "array",
            "items": {"type": "string", "enum": sorted(VALID_RULE_IDS)},
        },
        "counts": {
            "type": "array",
            "items": {"$ref": "#/$defs/WaveNode"},
        },
    },
    "$defs": {
        "WaveNode": {
            "type": "object",
            "required": list(REQUIRED_NODE_KEYS),
            "additionalProperties": False,
            "properties": {
                "degree": {"type": "integer", "minimum": 0},
                "label": {"type": "string", "minLength": 1},
                "structure": {"type": "string", "enum": sorted(VALID_STRUCTURES)},
                "start_pivot_index": {"type": "integer", "minimum": 0},
                "end_pivot_index": {"type": "integer", "minimum": 0},
                "pivot_indices": {
                    "type": "array",
                    "minItems": 2,
                    "items": {"type": "integer", "minimum": 0},
                },
                "rules_used": {
                    "type": "array",
                    "items": {"type": "string", "enum": sorted(VALID_RULE_IDS)},
                },
                "tentative": {"type": "boolean"},
                "verified": {"type": "boolean"},
                "verification_scale": {"type": ["integer", "null"], "minimum": 1},
                "verified_scale": {"type": ["integer", "null"], "minimum": 1},
                "diagonal_variant": {
                    "type": ["string", "null"],
                    "enum": [*sorted(VALID_DIAGONAL_VARIANTS), None],
                },
                # R-FRC-5 (P25.2), only on a leg verified on the lower timeframe.
                "verified_timeframe": {"type": "string", "minLength": 1},
                "lower_subwave_count": {"type": "integer", "enum": [3, 5]},
                # R-CMB-4 (P31.1), only on such a leg when it is a triangle-ended combo.
                "triangle_ended": {"type": "boolean", "const": True},
                "children": {
                    "type": "array",
                    "items": {"$ref": "#/$defs/WaveNode"},
                },
            },
        }
    },
}


def wave_node_to_dict(node: WaveNode) -> dict[str, Any]:
    """Serialize a ``WaveNode`` tree to a JSON-compatible dictionary.

    R-FRC-5 (P25.2): a leg verified on the lower timeframe also carries
    ``verified_timeframe`` (its ``verified_scale`` is in lower candle units) and
    ``lower_subwave_count``, and ``triangle_ended: true`` when it is a triangle-ended combo
    (R-CMB-4; its components are in the lower candles). The keys are absent otherwise.
    """
    data = _node_dict(node)
    if node.verified_timeframe is not None:
        data["verified_timeframe"] = node.verified_timeframe
        data["lower_subwave_count"] = node.lower_subwave_count
        if node.triangle_ended:
            data["triangle_ended"] = True
    return data


def _node_dict(node: WaveNode) -> dict[str, Any]:
    return {
        "degree": node.degree,
        "label": node.label,
        "structure": node.structure.value,
        "start_pivot_index": node.start_pivot_index,
        "end_pivot_index": node.end_pivot_index,
        "pivot_indices": list(node.pivot_indices),
        "rules_used": [rule.value for rule in node.rules_used],
        "tentative": node.tentative,
        "verified": node.verified,
        "verification_scale": node.verification_scale,
        # R-FRC-4 (P15.3): the scale the leg was verified on (null when unverified).
        "verified_scale": node.verified_scale,
        # R-DIA-3 (P18.2): diagonal_535 / diagonal_333 for a diagonal node, else null.
        "diagonal_variant": node.diagonal_variant,
        "children": [wave_node_to_dict(child) for child in node.children],
    }


def outcome_to_dict(outcome: ParseOutcome) -> dict[str, Any]:
    """Serialize a ``ParseOutcome`` to a schema-compliant dictionary."""
    return {
        "schema_version": SCHEMA_VERSION,
        "status": outcome.status,
        "fallback_label": outcome.fallback_label,
        "tentative": outcome.tentative,
        "rules_applied": [rule.value for rule in outcome.rules_applied],
        "counts": [wave_node_to_dict(node) for node in outcome.counts],
    }


def outcome_to_json(outcome: ParseOutcome, *, indent: int | None = None) -> str:
    """Serialize a ``ParseOutcome`` to deterministic JSON text."""
    return json.dumps(outcome_to_dict(outcome), ensure_ascii=False, indent=indent)


def _is_non_negative_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _validate_rule_list(values: Any, field: str) -> None:
    if not isinstance(values, list):
        raise TypeError(f"{field} must be a list of RuleId strings")
    for item in values:
        if not isinstance(item, str) or item not in VALID_RULE_IDS:
            raise ValueError(f"Invalid RuleId in {field}: {item!r}")


def _validate_wave_node_dict(data: Any, path: str) -> None:
    if not isinstance(data, Mapping):
        raise TypeError(f"{path} must be a JSON object")

    missing = [key for key in REQUIRED_NODE_KEYS if key not in data]
    if missing:
        raise ValueError(f"{path} missing required field(s): {', '.join(missing)}")

    if not _is_non_negative_int(data["degree"]):
        raise ValueError(f"{path}.degree must be a non-negative integer, got {data['degree']!r}")

    if not isinstance(data["label"], str) or not data["label"]:
        raise ValueError(f"{path}.label must be a non-empty string")

    if not isinstance(data["structure"], str) or data["structure"] not in VALID_STRUCTURES:
        raise ValueError(f"{path}.structure invalid: {data['structure']!r}")

    if not _is_non_negative_int(data["start_pivot_index"]):
        raise ValueError(f"{path}.start_pivot_index must be a non-negative integer")

    if not _is_non_negative_int(data["end_pivot_index"]):
        raise ValueError(f"{path}.end_pivot_index must be a non-negative integer")

    pivot_indices = data["pivot_indices"]
    if (
        not isinstance(pivot_indices, list)
        or len(pivot_indices) < 2
        or not all(_is_non_negative_int(i) for i in pivot_indices)
    ):
        raise ValueError(f"{path}.pivot_indices must be a list of >= 2 non-negative integers")

    _validate_rule_list(data["rules_used"], f"{path}.rules_used")

    if not isinstance(data["tentative"], bool):
        raise TypeError(f"{path}.tentative must be a boolean")

    if not isinstance(data["verified"], bool):
        raise TypeError(f"{path}.verified must be a boolean")
    scale = data["verification_scale"]
    if scale is not None and (not _is_non_negative_int(scale) or scale < 1):
        raise ValueError(f"{path}.verification_scale must be a positive integer or null")
    expected_verified_scale = scale if data["verified"] else None
    if data["verified_scale"] != expected_verified_scale:
        raise ValueError(
            f"{path}.verified_scale must equal verification_scale for a verified node, "
            "else null (R-FRC-4)"
        )

    variant = data.get("diagonal_variant")
    if variant is not None and variant not in VALID_DIAGONAL_VARIANTS:
        raise ValueError(f"{path}.diagonal_variant invalid: {variant!r}")

    children = data["children"]
    if not isinstance(children, list):
        raise TypeError(f"{path}.children must be a list")
    for idx, child in enumerate(children):
        _validate_wave_node_dict(child, f"{path}.children[{idx}]")


def validate_count_tree_dict(data: Mapping[str, Any]) -> None:
    """Validate a serialized ``ParseOutcome`` dictionary against ``COUNT_TREE_JSON_SCHEMA``.

    Raises:
        ValueError: If any required key, type, enum, or nested child node is invalid.
    """
    if not isinstance(data, Mapping):
        raise TypeError("Count outcome payload must be a JSON object")

    missing = [key for key in REQUIRED_OUTCOME_KEYS if key not in data]
    if missing:
        raise ValueError(f"Missing required field(s): {', '.join(missing)}")

    if data["schema_version"] != SCHEMA_VERSION:
        raise ValueError(
            f"Unsupported schema_version: {data['schema_version']!r} (expected {SCHEMA_VERSION!r})"
        )

    if not isinstance(data["status"], str) or data["status"] not in VALID_STATUSES:
        raise ValueError(f"Invalid status: {data['status']!r}")

    if data["fallback_label"] is not None and not isinstance(data["fallback_label"], str):
        raise ValueError("fallback_label must be a string or null")

    if not isinstance(data["tentative"], bool):
        raise TypeError("tentative must be a boolean")

    _validate_rule_list(data["rules_applied"], "rules_applied")

    counts = data["counts"]
    if not isinstance(counts, list):
        raise TypeError("counts must be a list")
    for idx, node in enumerate(counts):
        _validate_wave_node_dict(node, f"counts[{idx}]")


def wave_node_from_dict(data: Mapping[str, Any]) -> WaveNode:
    """Deserialize a validated dictionary into a ``WaveNode`` tree."""
    _validate_wave_node_dict(data, "node")
    return WaveNode(
        structure=StructureKind(data["structure"]),
        degree=int(data["degree"]),
        label=str(data["label"]),
        start_pivot_index=int(data["start_pivot_index"]),
        end_pivot_index=int(data["end_pivot_index"]),
        pivot_indices=tuple(int(i) for i in data["pivot_indices"]),
        rules_used=tuple(RuleId(r) for r in data["rules_used"]),
        children=tuple(wave_node_from_dict(c) for c in data["children"]),
        tentative=bool(data["tentative"]),
        verified=bool(data["verified"]),
        verification_scale=(
            int(data["verification_scale"]) if data["verification_scale"] is not None else None
        ),
        diagonal_variant=data.get("diagonal_variant"),
        verified_timeframe=data.get("verified_timeframe"),
        lower_subwave_count=int(data.get("lower_subwave_count", 0)),
        triangle_ended=bool(data.get("triangle_ended", False)),
    )


def outcome_from_dict(data: Mapping[str, Any]) -> ParseOutcome:
    """Deserialize a validated dictionary into a ``ParseOutcome``."""
    validate_count_tree_dict(data)
    status: CountStatus = data["status"]
    return ParseOutcome(
        status=status,
        counts=tuple(wave_node_from_dict(node) for node in data["counts"]),
        fallback_label=data["fallback_label"],
        tentative=bool(data["tentative"]),
        rules_applied=tuple(RuleId(r) for r in data["rules_applied"]),
    )


def outcome_from_json(payload: str) -> ParseOutcome:
    """Parse and validate a JSON string into a ``ParseOutcome``."""
    parsed = json.loads(payload)
    return outcome_from_dict(parsed)


__all__ = [
    "COUNT_TREE_JSON_SCHEMA",
    "SCHEMA_VERSION",
    "outcome_from_dict",
    "outcome_from_json",
    "outcome_to_dict",
    "outcome_to_json",
    "validate_count_tree_dict",
    "wave_node_from_dict",
    "wave_node_to_dict",
]
