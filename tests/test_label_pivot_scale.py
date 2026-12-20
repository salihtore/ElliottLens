"""P35 closing (human decisions): ``LBL-SHORT-LEG`` is a warning; new warning ``LBL-PIVOT-SCALE``.

``LBL-PIVOT-SCALE``: a hand-made pivot that is a detector pivot on none of the tool's scales
(automatic N, R-PIV-5). It names the pivot and changes neither ``ok`` nor the count's result.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from nested_fixtures import csv_path, csv_text, document, json_path
from script_loader import load_script

from elliottlens.api.app import create_app
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labels.check import LBL_PIVOT_SCALE, CheckItem, check_label_file

ROOT = Path(__file__).resolve().parent.parent
OLD = "old_format"


def _off_scale_doc() -> dict[str, Any]:
    """Wave A one candle early, on the way up: 19:00 is no N-candle extreme on any scale."""
    doc = document(OLD)
    doc["counts"][0]["pivots"][1].update(time="2026-01-01T19:00:00Z", price=108.5)
    return doc


def _write(folder: Path, doc: dict[str, Any], csv: str | None = None) -> Path:
    (folder / csv_path(OLD).name).write_text(csv or csv_text(OLD), encoding="utf-8")
    path = folder / json_path(OLD).name
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _found(path: Path, **kwargs: bool) -> list[CheckItem]:
    return [i for i in check_label_file(path, **kwargs).items if i.code == LBL_PIVOT_SCALE]


def test_pivots_on_a_scale_have_no_warning() -> None:
    assert _found(json_path(OLD)) == [] and _found(json_path("tree")) == []


@pytest.mark.parametrize("strict", [False, True])
def test_the_warning_names_the_pivot(tmp_path: Path, strict: bool) -> None:
    (item,) = _found(_write(tmp_path, _off_scale_doc()), strict=strict)
    assert (item.severity, item.count_id, item.label, item.leg_index, item.base_scale) == (
        "warning",
        "c1",
        "A",
        0,
        None,
    )
    assert "pivot A (2026-01-01T19:00:00Z, H)" in item.message
    assert "veri sonuna" not in item.message


def test_it_blocks_neither_the_file_nor_the_count(tmp_path: Path) -> None:
    check = check_label_file(_write(tmp_path, _off_scale_doc()))
    assert check.ok and check.leg_summary.rejected == 0
    assert not [i for i in check.items if i.code.startswith("R-")]


def test_a_pivot_at_the_end_of_the_data_says_so(tmp_path: Path) -> None:
    """R-PIV-1 needs N candles after the pivot: C has one."""
    lines = csv_text(OLD).splitlines(keepends=True)
    (item,) = _found(_write(tmp_path, document(OLD), "".join(lines[: 1 + 38])))
    assert (item.label, item.leg_index) == ("C", 2)
    assert "veri sonuna 1 mum" in item.message


def test_the_endpoint_and_the_script_show_it(tmp_path: Path) -> None:
    body = {"label_file": _off_scale_doc(), "candles_csv": csv_text(OLD)}
    res = TestClient(create_app(store=InMemoryCountStore())).post("/labels/check", json=body)
    out = res.json()
    assert out["ok"] is True
    (issue,) = [i for i in out["issues"] if i["code"] == "LBL-PIVOT-SCALE"]
    script = load_script("check_label")
    path = _write(tmp_path, _off_scale_doc())
    text = script.render_check(path)
    assert f"LBL-PIVOT-SCALE: UYARI {issue['message']}" in text
    assert script.main([str(path)]) == 0


def test_the_contracts_describe_1_12() -> None:
    api = (ROOT / "docs" / "contracts" / "analysis_api.md").read_text(encoding="utf-8")
    labels = (ROOT / "docs" / "contracts" / "label_format.md").read_text(encoding="utf-8")
    assert "1.11 → 1.12" in api and "`LBL-PIVOT-SCALE`" in api
    assert "| `LBL-SHORT-LEG` | uyarı |" in labels
    assert "| `LBL-PIVOT-SCALE` | uyarı |" in labels
