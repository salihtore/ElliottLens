"""P20.6: ``docs/contracts/analysis_api.md`` (for crypto-chart) agrees with the code.

Checked: the endpoint table equals the OpenAPI paths of the live API; every JSON example
validates against its model (partial examples: keys exist in the model); the error code table
equals ``SESSION_ERROR_CODES`` and every code raised in ``sessions.py`` is in it; the version,
limits and CORS settings match the code; CORS origins are configurable.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from elliottlens.api import create_app, models
from elliottlens.api import sessions as sessions_module
from elliottlens.api.app import DEFAULT_CORS_ORIGINS, ENV_CORS_ORIGINS, cors_origins_from_env
from elliottlens.api.cache import DEFAULT_CACHE_MAX_MB, ENV_CACHE_MAX_MB
from elliottlens.api.sessions import SESSION_ERROR_CODES, SessionConfig
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labeling import SQLiteLabelStore

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "docs" / "contracts" / "analysis_api.md"
TEXT = CONTRACT.read_text(encoding="utf-8")

ENDPOINT_ROW = re.compile(r"^\| `(GET|POST|DELETE|PUT|PATCH)` \| `([^`]+)` \|", re.MULTILINE)
ERROR_ROW = re.compile(r"^\| `([A-Z_]+)` \| (\d{3}) \|", re.MULTILINE)
EXAMPLE = re.compile(r"<!-- (example|example-partial): (\w+) -->\s*```json\n(.*?)```", re.DOTALL)


def _client(tmp_path: Path) -> TestClient:
    return TestClient(
        create_app(
            store=InMemoryCountStore(), review_store=SQLiteLabelStore(tmp_path / "l.sqlite3")
        )
    )


def _openapi_operations() -> set[tuple[str, str]]:
    spec = create_app(store=InMemoryCountStore()).openapi()
    return {
        (method.upper(), path)
        for path, item in spec["paths"].items()
        if path in ("/health", "/labels/check") or path.startswith("/sessions")
        for method in item
    }


def test_endpoint_table_equals_the_openapi_paths() -> None:
    documented = set(ENDPOINT_ROW.findall(TEXT))
    assert documented == _openapi_operations()


def test_documented_status_codes_match_openapi() -> None:
    spec = create_app(store=InMemoryCountStore()).openapi()
    assert "201" in spec["paths"]["/sessions"]["post"]["responses"]
    assert "204" in spec["paths"]["/sessions/{session_id}"]["delete"]["responses"]
    # P24.2: the sendBeacon close endpoint takes no body and answers 204.
    close = spec["paths"]["/sessions/{session_id}/close"]["post"]
    assert "204" in close["responses"]
    assert "requestBody" not in close
    assert "`201 Created`" in TEXT and "`204 No Content`" in TEXT


def _examples() -> list[tuple[str, str, Any]]:
    return [(kind, name, json.loads(body)) for kind, name, body in EXAMPLE.findall(TEXT)]


def test_contract_has_examples_for_every_live_model() -> None:
    names = {name for _, name, _ in _examples()}
    assert {
        "SessionCreateRequest",
        "CandlesAppendRequest",
        "SessionOut",
        "AnalyzeResponse",
        "SessionErrorDetail",
    } <= names


def _assert_keys_in_model(data: dict[str, Any], model: type[BaseModel], where: str) -> None:
    for key, value in data.items():
        assert key in model.model_fields, f"{where}.{key} is not a field of {model.__name__}"
        annotation = model.model_fields[key].annotation
        nested = _nested_model(annotation)
        if nested is not None and isinstance(value, dict):
            _assert_keys_in_model(value, nested, f"{where}.{key}")
        if nested is not None and isinstance(value, list):
            for item in value:
                if isinstance(item, dict):
                    _assert_keys_in_model(item, nested, f"{where}.{key}[]")


def _nested_model(annotation: Any) -> type[BaseModel] | None:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        return annotation
    for arg in getattr(annotation, "__args__", ()):
        found = _nested_model(arg)
        if found is not None:
            return found
    return None


@pytest.mark.parametrize(("kind", "name", "data"), _examples(), ids=lambda v: str(v)[:40])
def test_examples_validate_against_their_models(kind: str, name: str, data: Any) -> None:
    if name == "SessionErrorDetail":
        detail = data["detail"]
        assert detail["code"] in SESSION_ERROR_CODES
        assert set(detail) == {"code", "message", "issues"}
        for issue in detail["issues"]:
            assert set(issue) == {"code", "index", "message"}
        return
    model = getattr(models, name)
    if kind == "example":
        model.model_validate(data)
    else:
        _assert_keys_in_model(data, model, name)


def test_error_table_equals_the_session_error_codes() -> None:
    documented = {code: int(status) for code, status in ERROR_ROW.findall(TEXT)}
    assert documented == SESSION_ERROR_CODES


def test_every_raised_code_is_registered() -> None:
    source = Path(sessions_module.__file__).read_text(encoding="utf-8")
    raised = set(re.findall(r'SessionError\(\s*(\d{3}),\s*"([A-Z_]+)"', source))
    raised |= {(str(SESSION_ERROR_CODES[c]), c) for c in sessions_module.SEQUENCE_CODES}
    assert {code for _, code in raised} == set(SESSION_ERROR_CODES)
    for status, code in raised:
        assert SESSION_ERROR_CODES[code] == int(status), code


def test_version_limits_and_settings_match_the_code() -> None:
    assert f"`api_schema_version` = `{models.API_SCHEMA_VERSION}`" in TEXT
    defaults = SessionConfig()
    for env, value in (
        (sessions_module.ENV_SESSION_TTL_SECONDS, defaults.ttl_seconds),
        (sessions_module.ENV_MAX_SESSIONS, defaults.max_sessions),
        (sessions_module.ENV_SESSION_MAX_CANDLES, defaults.max_candles),
        (ENV_CACHE_MAX_MB, DEFAULT_CACHE_MAX_MB),
        (ENV_CORS_ORIGINS, DEFAULT_CORS_ORIGINS),
    ):
        assert f"| `{env}` | `{value}` |" in TEXT, env


def test_examples_carry_the_current_schema_version() -> None:
    """P22.3: every example with ``api_schema_version`` shows the code's version."""
    versions = [data["api_schema_version"] for _, _, data in _examples() if "api_schema_version" in data]
    assert versions
    assert set(versions) == {models.API_SCHEMA_VERSION}


def test_analysis_example_shows_every_in_progress_field() -> None:
    """P22.3: the analysis example's tail carries every ``in_progress`` field (both extremes)."""
    (data,) = [d for _, name, d in _examples() if name == "AnalyzeResponse"]
    tail = data["ranked_counts"][0]["in_progress"]
    assert set(tail) == set(models.InProgressWaveOut.model_fields)
    assert set(tail["tentative_extreme"]) == set(models.TentativeExtremeOut.model_fields)
    assert set(tail["overshoot_extreme"]) == set(models.OvershootExtremeOut.model_fields)
    # The example is an end_provisional count (overshoot set) returned without candles.
    assert data["ranked_counts"][0]["end_provisional"] is True
    assert data["candles"] == []


def test_examples_show_the_1_5_fields() -> None:
    """P24.6: the examples carry the 1.5 fields (candle range, structure_changed)."""
    examples = {name: d for _, name, d in _examples()}
    analysis = examples["AnalyzeResponse"]
    assert {"candle_count", "first_timestamp", "last_timestamp"} <= set(analysis)
    # The example is returned without candles; the range still describes the analyzed ones.
    assert analysis["candles"] == [] and analysis["candle_count"] > 0
    assert "structure_changed" in examples["SessionOut"]


def test_openapi_lists_the_1_5_additions() -> None:
    spec = create_app(store=InMemoryCountStore()).openapi()
    schemas = spec["components"]["schemas"]
    assert {"candle_count", "first_timestamp", "last_timestamp"} <= set(
        schemas["AnalyzeResponse"]["properties"]
    )
    assert "structure_changed" in schemas["SessionOut"]["properties"]
    assert "post" in spec["paths"]["/sessions/{session_id}/close"]


def test_version_history_lists_1_5_and_the_unplanned_requests() -> None:
    """P24.6: 1.4 -> 1.5 is in the history; crypto-chart requests 6 and 7 are "planlanmadı"."""
    assert "1.4 → 1.5" in TEXT
    unplanned = TEXT.split("## Planlanmayan istekler", 1)
    assert len(unplanned) == 2
    section = unplanned[1].split("\n## ", 1)[0]
    assert section.count("planlanmadı") >= 2
    assert "derece" in section.lower() and "`1M`" in section


def test_openapi_lists_the_1_6_additions() -> None:
    """P25.3: lower candles (R-FRC-5), /health version, POST /labels/check."""
    spec = create_app(store=InMemoryCountStore()).openapi()
    schemas = spec["components"]["schemas"]
    for name in ("AnalyzeRequest", "SessionCreateRequest"):
        assert {"lower_candles", "lower_interval"} <= set(schemas[name]["properties"]), name
    assert "lower_candles" in schemas["CandlesAppendRequest"]["properties"]
    assert {"status", "version", "api_schema_version"} == set(
        schemas["HealthResponse"]["properties"]
    )
    assert "post" in spec["paths"]["/labels/check"]
    issue = set(schemas["LabelCheckIssueOut"]["properties"])
    assert {"count_id", "label", "code", "message", "leg_index", "severity"} <= issue


def test_version_history_and_contract_describe_1_6() -> None:
    assert "1.5 → 1.6" in TEXT
    for term in ("verified_timeframe", "lower_subwave_count", "R-FRC-5", "`POST /labels/check`"):
        assert term in TEXT, term
    examples = {name for _, name, _ in _examples()}
    assert {"HealthResponse", "LabelCheckRequest", "LabelCheckResponse"} <= examples


def test_contract_and_openapi_list_the_1_10_additions() -> None:
    """P33.4: count timeframes, normalized pivots, one CSV per timeframe, severity ``info``."""
    schemas = create_app(store=InMemoryCountStore()).openapi()["components"]["schemas"]
    assert "counts" in schemas["LabelCheckResponse"]["properties"]
    assert "candles_csvs" in schemas["LabelCheckRequest"]["properties"]
    assert schemas["LabelCheckIssueOut"]["properties"]["severity"]["enum"] == [
        "error",
        "warning",
        "info",
    ]
    assert "1.9 → 1.10" in TEXT
    for term in ("candles_csvs", "normalized_price", "normalized_time", "`info`"):
        assert term in TEXT, term
    assert "LabelCheckCountOut" in {name for _, name, _ in _examples()}


def test_openapi_lists_the_1_7_additions() -> None:
    """P27.2: one-tick lower candle differences in ``lower_warnings``."""
    spec = create_app(store=InMemoryCountStore()).openapi()
    schemas = spec["components"]["schemas"]
    assert "lower_warnings" in schemas["AnalyzeResponse"]["properties"]
    assert set(schemas["LowerWarningOut"]["properties"]) == {
        "code", "bar", "timestamp", "side", "price", "lower_price", "tick", "message"
    }


def test_version_history_and_contract_describe_1_7() -> None:
    assert "1.6 → 1.7" in TEXT
    for term in ("`lower_warnings`", "`LOWER_CANDLES_TICK`", "`LBL-LOWER-TICK`", "1 tick"):
        assert term in TEXT, term
    # The tolerance is a data consistency check, not an Elliott rule.
    assert "kural değil" in TEXT
    assert "R-MEAS-1, tolerans yok" not in TEXT


def test_openapi_and_contract_describe_1_8() -> None:
    """P31.1: ``possible_role`` (R-DIA-8) and the four complex structure names (R-WXY-1)."""
    spec = create_app(store=InMemoryCountStore()).openapi()
    role = spec["components"]["schemas"]["RankedCountOut"]["properties"]["possible_role"]
    # 1.13 (P36.2) added the second value (R-TRI-2, range analysis).
    assert {"enum": ["diagonal_wave_1", "triangle_4bx"], "type": "string"} in role["anyOf"]
    assert {"type": "null"} in role["anyOf"]
    assert "1.7 → 1.8" in TEXT
    for term in (
        "`possible_role`", '`"diagonal_wave_1"`', "R-DIA-8", "`triangle_ended`",
        "`double_zigzag`", "`triple_zigzag`", "`double_combo`", "`triple_combo`",
    ):
        assert term in TEXT, term
    (data,) = [d for _, name, d in _examples() if name == "AnalyzeResponse"]
    assert data["ranked_counts"][0]["possible_role"] is None


QUERY_ROW = re.compile(r"^\| `([a-z_]+)` \| `([^`]+)` \| (.+?) \|", re.MULTILINE)
QUERY_ENDPOINT = re.compile(r"`(GET|POST) ([^`]+)`")


def test_query_parameter_table_equals_openapi() -> None:
    """P22.3: documented query parameters (name, default, endpoints) equal the OpenAPI ones."""
    documented = {
        (name, default, method, path)
        for name, default, endpoints in QUERY_ROW.findall(TEXT)
        for method, path in QUERY_ENDPOINT.findall(endpoints)
    }
    spec = create_app(store=InMemoryCountStore()).openapi()
    actual = {
        (p["name"], json.dumps(p["schema"]["default"]), method.upper(), path)
        for path in ("/analyze", "/sessions/{session_id}/analysis")
        for method, op in spec["paths"][path].items()
        for p in op.get("parameters", [])
        if p["in"] == "query"
    }
    assert documented == actual
    assert ("include_candles", "true", "GET", "/sessions/{session_id}/analysis") in documented


def test_openapi_version_is_the_schema_version(tmp_path: Path) -> None:
    spec = _client(tmp_path).get("/openapi.json").json()
    assert spec["info"]["version"] == models.API_SCHEMA_VERSION


def test_cors_origins_are_configurable(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv(ENV_CORS_ORIGINS, "http://localhost:5173, https://chart.example")
    assert cors_origins_from_env() == ["http://localhost:5173", "https://chart.example"]
    client = _client(tmp_path)
    allowed = client.options(
        "/sessions",
        headers={"Origin": "https://chart.example", "Access-Control-Request-Method": "POST"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "https://chart.example"
    denied = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in denied.headers
    monkeypatch.delenv(ENV_CORS_ORIGINS)
    assert cors_origins_from_env() == ["*"]
