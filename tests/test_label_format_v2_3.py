"""P32.1: label format v2.3 (schema_version stays 2; backward compatible).

v2.3 adds the degrees of TradingView's Elliott degree list that were missing (three above
``grand_supercycle``, one below ``submicro``) and defines ``parent_id`` / ``parent_label`` as the
inner count link: an inner count labels the inside of one leg of its parent count (P32 human
decision 1; no new field). Files written before v2.3 import exactly as before.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.importer import SCHEMA_PATHS, WAVE_DEGREES, normalize_v1_degree

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
CONTRACT = ROOT / "docs" / "contracts" / "label_format.md"

#: TradingView's Elliott wave degree list, largest to smallest (drawing tools > Style > Degree).
TRADINGVIEW_DEGREES = (
    "supermillennium",
    "millennium",
    "submillennium",
    "grand_supercycle",
    "supercycle",
    "cycle",
    "primary",
    "intermediate",
    "minor",
    "minute",
    "minuette",
    "subminuette",
    "micro",
    "submicro",
    "miniscule",
)
#: The v2 degrees before v2.3; their order and names do not change.
V2_DEGREES = TRADINGVIEW_DEGREES[3:14]


def _doc(version: int = 2) -> dict[str, Any]:
    doc: dict[str, Any] = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    doc["schema_version"] = version
    return doc


def _write(tmp_path: Path, doc: dict[str, Any], folder: Path = FIXTURES) -> Path:
    shutil.copy(folder / f"{STEM}.csv", tmp_path / f"{STEM}.csv")
    path = tmp_path / f"{STEM}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_degree_list_is_tradingviews_full_list() -> None:
    assert WAVE_DEGREES == TRADINGVIEW_DEGREES
    schema = json.loads(SCHEMA_PATHS[2].read_text(encoding="utf-8"))
    enum = schema["$defs"]["count"]["properties"]["degree"]["enum"]
    assert enum == [*TRADINGVIEW_DEGREES, None]


def test_old_degrees_keep_their_order() -> None:
    assert tuple(d for d in WAVE_DEGREES if d in V2_DEGREES) == V2_DEGREES


@pytest.mark.parametrize("degree", ["supermillennium", "millennium", "submillennium", "miniscule"])
def test_new_degrees_import(degree: str, tmp_path: Path) -> None:
    doc = _doc()
    doc["counts"] = doc["counts"][:1]  # no inner count: its degree would be checked (P32.2)
    doc["counts"][0]["degree"] = degree
    label_file = load_label_file(_write(tmp_path, doc))
    assert label_file.counts[0].degree == degree
    assert label_file.warnings == ()


def test_unknown_degree_is_still_a_schema_error(tmp_path: Path) -> None:
    doc = _doc()
    doc["counts"][0]["degree"] = "nano"
    assert {issue.code for issue in validate_label_file(_write(tmp_path, doc))} == {"LBL-SCHEMA"}


@pytest.mark.parametrize(
    ("text", "degree"),
    [
        ("Supermillennium", "supermillennium"),
        ("Submillennium", "submillennium"),
        ("Miniscule", "miniscule"),
        ("Grand Supercycle", "grand_supercycle"),
    ],
)
def test_v1_free_text_maps_to_the_new_degrees(text: str, degree: str) -> None:
    assert normalize_v1_degree(text) == degree


@pytest.mark.parametrize("folder", ["", "invalid", "regression"])
def test_files_written_before_v2_3_import_unchanged(folder: str) -> None:
    """Old fixtures (no new degree; parent fields as before) give the same result as before."""
    directory = FIXTURES / folder if folder else FIXTURES
    (path,) = directory.glob("*.json")
    issues = validate_label_file(path)
    if folder == "invalid":
        assert issues  # still invalid, for the reasons it always was
    else:
        assert issues == ()


def test_old_v2_file_without_parent_imports_without_warnings(tmp_path: Path) -> None:
    doc = _doc()
    doc["counts"] = doc["counts"][:1]
    label_file = load_label_file(_write(tmp_path, doc))
    assert label_file.warnings == ()
    assert label_file.counts[0].parent_id is None


def test_schema_and_contract_describe_v2_3() -> None:
    schema = json.loads(SCHEMA_PATHS[2].read_text(encoding="utf-8"))
    assert schema["properties"]["schema_version"] == {"const": 2}
    assert "v2.3" in schema["description"]
    count = schema["$defs"]["count"]["properties"]
    assert "inner count" in count["parent_id"]["description"]
    assert "inner count" in count["parent_label"]["description"]
    assert "parent" not in count  # human decision 1: no new field
    text = CONTRACT.read_text(encoding="utf-8")
    # The title names the current version (v2.4 since P33.1); v2.3 keeps its own section.
    assert "## İç sayım (v2.3)" in text
    for degree in TRADINGVIEW_DEGREES:
        assert f"| `{degree}` |" in text, degree
