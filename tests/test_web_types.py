"""P23.4/P24.6: ``web/src/types.ts`` matches the API schema (fields, session endpoints, query).

The TypeScript interfaces are parsed with a small regex (one ``key?: type;`` per line, as the
file is written) and compared with the pydantic models. UI code is not touched; this only keeps
the client types from drifting from the API.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import get_args

import pytest
from pydantic import BaseModel

from elliottlens.api.models import (
    API_SCHEMA_VERSION,
    AnalyzeResponse,
    CandlesAppendRequest,
    FallbackCountOut,
    HealthResponse,
    InProgressWaveOut,
    LabelCheckCountOut,
    LabelCheckIssueOut,
    LabelCheckLegOut,
    LabelCheckLegSummaryOut,
    LabelCheckPivotOut,
    LabelCheckRequest,
    LabelCheckResponse,
    LiveCandleIn,
    LowerWarningOut,
    OvershootExtremeOut,
    RangeEndOut,
    RangeEndsOut,
    RankedCountOut,
    SelectionOut,
    SessionCreateRequest,
    SessionOut,
    TentativeExtremeOut,
    UnverifiedCountOut,
    UnverifiedLegOut,
    WaveEndViolationOut,
)
from elliottlens.api.sessions import SESSION_ERROR_CODES
from elliottlens.parser.unverified import UnverifiedReason

ROOT = Path(__file__).resolve().parent.parent
#: LF-normalized (a CRLF checkout would break the ``$`` anchors).
TYPES_TS = (ROOT / "web" / "src" / "types.ts").read_text(encoding="utf-8").replace("\r\n", "\n")

INTERFACE_RE = re.compile(r"^export interface (\w+) \{\n(.*?)^\}", re.MULTILINE | re.DOTALL)
FIELD_RE = re.compile(r"^  (\w+)(\??): (.+);$", re.MULTILINE)


def _interfaces() -> dict[str, dict[str, tuple[bool, str]]]:
    """``{interface: {field: (optional, type)}}`` of every exported interface."""
    return {
        name: {f: (opt == "?", typ) for f, opt, typ in FIELD_RE.findall(body)}
        for name, body in INTERFACE_RE.findall(TYPES_TS)
    }


#: Response DTOs: the TS keys are exactly the model's fields.
RESPONSES: dict[str, type[BaseModel]] = {
    "TentativeExtremeDto": TentativeExtremeOut,
    "OvershootExtremeDto": OvershootExtremeOut,
    "InProgressWaveDto": InProgressWaveOut,
    "RankedCountDto": RankedCountOut,
    "AnalyzeResponseDto": AnalyzeResponse,
    "SessionDto": SessionOut,
    "HealthResponseDto": HealthResponse,
    "LabelCheckIssueDto": LabelCheckIssueOut,
    "LabelCheckResponseDto": LabelCheckResponse,
    "LabelCheckLegDto": LabelCheckLegOut,
    "LabelCheckLegSummaryDto": LabelCheckLegSummaryOut,  # P35.2 (1.11)
    "LabelCheckCountDto": LabelCheckCountOut,  # P33.4 (1.10)
    "LabelCheckPivotDto": LabelCheckPivotOut,  # P33.4 (1.10)
    "LowerWarningDto": LowerWarningOut,  # P27.2 (1.7)
    "SelectionDto": SelectionOut,  # P36.2 (1.13)
    "UnverifiedCountDto": UnverifiedCountOut,  # P37.1 (1.14)
    "UnverifiedLegDto": UnverifiedLegOut,  # P37.1 (1.14)
    "FallbackCountDto": FallbackCountOut,  # P48 (1.17)
    "WaveEndViolationDto": WaveEndViolationOut,  # P48 (1.17)
    "RangeEndsDto": RangeEndsOut,  # P53 (1.18)
    "RangeEndDto": RangeEndOut,  # P53 (1.18)
}
#: Request DTOs: same keys, and ``?`` exactly where the model has a default.
REQUESTS: dict[str, type[BaseModel]] = {
    "LiveCandleDto": LiveCandleIn,
    "SessionCreateRequestDto": SessionCreateRequest,
    "CandlesAppendRequestDto": CandlesAppendRequest,
    "LabelCheckRequestDto": LabelCheckRequest,
}


@pytest.mark.parametrize("name", sorted(RESPONSES | REQUESTS))
def test_interface_keys_match_the_model(name: str) -> None:
    fields = _interfaces().get(name)
    assert fields is not None, f"web/src/types.ts has no interface {name}"
    model = (RESPONSES | REQUESTS)[name]
    assert set(fields) == set(model.model_fields), name


@pytest.mark.parametrize("name", sorted(REQUESTS))
def test_request_optional_fields_are_the_ones_with_defaults(name: str) -> None:
    fields = _interfaces()[name]
    model = REQUESTS[name]
    for key, info in model.model_fields.items():
        assert fields[key][0] == (not info.is_required()), f"{name}.{key}"


def test_in_progress_carries_both_extremes_as_nullable() -> None:
    fields = _interfaces()["InProgressWaveDto"]
    assert fields["tentative_extreme"][1] == "TentativeExtremeDto | null"
    assert fields["overshoot_extreme"][1] == "OvershootExtremeDto | null"
    for name in ("TentativeExtremeDto", "OvershootExtremeDto"):
        ext = _interfaces()[name]
        assert ext["kind"] == (False, "PivotKind")
        assert ext["rule_id"] == (False, '"R-DEC-5"')


def test_include_candles_query_parameter() -> None:
    assert _interfaces()["AnalysisQueryDto"] == {"include_candles": (True, "boolean")}


def test_session_error_codes_match_the_server() -> None:
    m = re.search(
        r"^export type SessionErrorCode =\n?(.*?);$", TYPES_TS, re.MULTILINE | re.DOTALL
    )
    assert m is not None
    codes = set(re.findall(r'"([A-Z_]+)"', m.group(1)))
    assert codes == set(SESSION_ERROR_CODES)
    error = _interfaces()["SessionErrorDetailDto"]
    assert set(error) == {"code", "message", "issues"}
    assert error["code"][1] == "SessionErrorCode"
    assert set(_interfaces()["SessionErrorIssueDto"]) == {"code", "index", "message"}
    assert _interfaces()["SessionErrorResponseDto"] == {"detail": (False, "SessionErrorDetailDto")}


def test_schema_version_constant_matches_the_api() -> None:
    m = re.search(r'^export const API_SCHEMA_VERSION = "([\d.]+)";$', TYPES_TS, re.MULTILINE)
    assert m is not None
    # 1.4 (P23.4) -> 1.5 (P24.6: candle range, structure_changed, close endpoint)
    # -> 1.6 (P25.3: lower candles R-FRC-5, /health version, POST /labels/check)
    # -> 1.7 (P27.2: one-tick lower_warnings)
    # -> 1.8 (P31.1: possible_role R-DIA-8, four complex structure names, triangle_ended)
    # -> 1.9 (P32.3: /labels/check legs[], inner count audit)
    # -> 1.10 (P33.4: /labels/check counts[], candles_csvs, severity info)
    # -> 1.11 (P35.2: /labels/check strict, leg source user, leg_summary)
    # -> 1.12 (P35 gate: LBL-SHORT-LEG is a warning, new warning LBL-PIVOT-SCALE)
    # -> 1.13 (P36.2: range analysis selection, possible_role triangle_4bx).
    # -> 1.14 (P37.1: include_unverified, unverified_counts)
    # -> 1.15 (P38: variants_truncated, unverified_counts[].verified_same_endpoints).
    assert m.group(1) == API_SCHEMA_VERSION == "1.18"


def test_unverified_option_and_reasons_match_the_api() -> None:
    assert _interfaces()["AnalyzeUnverifiedOptionDto"] == {"include_unverified": (True, "boolean")}
    m = re.search(r"^export type UnverifiedReason =\n?(.*?);$", TYPES_TS, re.MULTILINE | re.DOTALL)
    assert m is not None
    reasons = set(re.findall(r'"([A-Z_]+)"', m.group(1)))
    assert reasons == set(get_args(UnverifiedReason))


def test_wave_node_carries_the_optional_lower_timeframe_fields() -> None:
    node = _interfaces()["WaveNodeDto"]
    assert node["verified_timeframe"] == (True, "string")
    assert node["lower_subwave_count"] == (True, "number")
    assert node["triangle_ended"] == (True, "boolean")  # R-CMB-4 (P31.1)
