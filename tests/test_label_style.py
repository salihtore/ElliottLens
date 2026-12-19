"""P33.7 (label format v2.4): ``counts[].style`` is only how crypto-chart draws a count.

The schema accepts it whatever it holds; the import and the audit read nothing from it, so a file
with it and the same file without it give the same result.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Any

import multi_tf_fixtures as multi
import pytest
from fastapi.testclient import TestClient

from elliottlens.api.app import create_app
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.check import check_label_file

CONTRACTS = Path(__file__).resolve().parent.parent / "docs" / "contracts"
FIELDS = ("line_color", "line_width", "line_style", "label_color", "font_size", "locked")
STYLES: dict[str, dict[str, Any]] = {
    "full": {
        "line_color": "#2962ff",
        "line_width": 2,
        "line_style": "dashed",
        "label_color": "#ffffff",
        "font_size": 14,
        "locked": True,
    },
    "part": {"locked": False},
    "empty": {},
    # Nothing in it can reject the file: odd values and fields crypto-chart may add later.
    "odd": {"line_width": "thick", "font_size": None, "opacity": 0.5},
}


def _styled(style: dict[str, Any]) -> dict[str, Any]:
    doc = multi.document("free")
    for count in doc["counts"]:
        count["style"] = dict(style)
    return doc


@pytest.mark.parametrize("name", sorted(STYLES))
def test_the_style_changes_nothing(name: str, tmp_path: Path) -> None:
    path = multi.write(tmp_path, _styled(STYLES[name]))
    assert validate_label_file(path) == ()
    styled, plain = load_label_file(path), load_label_file(multi.json_path("free"))
    assert styled.counts == plain.counts and styled.warnings == plain.warnings
    assert [replace(i, file="") for i in styled.infos] == [
        replace(i, file="") for i in plain.infos
    ]
    assert check_label_file(path) == check_label_file(multi.json_path("free"))


def test_labels_check_ignores_it() -> None:
    client = TestClient(create_app(store=InMemoryCountStore()))
    answers = [
        client.post(
            "/labels/check",
            json={
                "label_file": doc,
                "candles_csv": multi.csv_text("5m"),
                "candles_csvs": {"1m": multi.csv_text("1m")},
            },
        ).json()
        for doc in (_styled(STYLES["full"]), multi.document("free"))
    ]
    assert answers[0] == answers[1] and answers[0]["ok"] is True


def test_only_an_object_is_a_style(tmp_path: Path) -> None:
    doc = multi.document()
    doc["counts"][0]["style"] = "red"
    (issue,) = validate_label_file(multi.write(tmp_path, doc))
    assert (issue.code, issue.count_id) == ("LBL-SCHEMA", "r1")


def test_contract_and_schema_list_the_fields() -> None:
    schema = json.loads((CONTRACTS / "label_format.schema.json").read_text(encoding="utf-8"))
    style = schema["$defs"]["count"]["properties"]["style"]
    assert tuple(style["properties"]) == FIELDS
    assert "style" not in schema["$defs"]["count"]["required"]
    text = (CONTRACTS / "label_format.md").read_text(encoding="utf-8")
    section = text.split("### Görünüm (`counts[].style`, v2.4)")[1].split("\n### ")[0]
    assert all(f"| `{field}` |" in section for field in FIELDS)
