"""P35.2: ``/labels/check`` and ``check_label.py`` trust the user's legs; ``strict`` is the old check.

Leg sources are ``user`` (trusted), ``label`` (inner count) and, only with ``strict``,
``engine``; the leg summary counts them once per leg (automatic N audit).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from nested_fixtures import csv_path, document, json_path
from script_loader import load_script

from elliottlens.api.app import create_app
from elliottlens.api.models import API_SCHEMA_VERSION
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labels.check import CheckLegSummary, check_label_file

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = (ROOT / "docs" / "contracts" / "analysis_api.md").read_text(encoding="utf-8")
LABEL_CONTRACT = (ROOT / "docs" / "contracts" / "label_format.md").read_text(encoding="utf-8")
TREE = json_path("tree")


def _leg_count() -> int:
    return sum(len(c["pivots"]) - 1 for c in document("tree")["counts"])


def test_the_check_trusts_by_default() -> None:
    check = check_label_file(TREE)
    assert check.strict is False
    assert {leg.source for leg in check.legs} == {"user", "label"}
    assert all(leg.verified for leg in check.legs if leg.source == "user")
    # R-FRC-3 only names r3's leg A, whose inner count d3 is no diagonal.
    frc3 = {(i.count_id, i.label) for i in check.items if i.code == "R-FRC-3"}
    assert frc3 == {("r3", "A")}
    assert {(i.count_id, i.code) for i in check.items if i.severity == "warning"} == {
        ("r3", "R-FRC-3"),
        ("d3", "R-DIA-7"),
        ("w1", "LBL-SHORT-LEG"),  # P35 gate (human decision): a warning, an error before
    }
    assert check.ok


def test_the_summary_counts_each_leg_once() -> None:
    total = _leg_count()
    assert check_label_file(TREE).leg_summary == CheckLegSummary(
        user=total - 4, label=4, engine=0, rejected=1
    )
    strict = check_label_file(TREE, strict=True).leg_summary
    assert (strict.user, strict.label, strict.engine) == (0, 4, total - 4)


def test_strict_is_the_engines_check() -> None:
    check = check_label_file(TREE, strict=True)
    assert check.strict is True
    assert {leg.source for leg in check.legs} == {"engine", "label"}


def _post(**changes: Any) -> dict[str, Any]:
    body = {
        "label_file": document("tree"),
        "candles_csv": csv_path("tree").read_text(encoding="utf-8"),
        **changes,
    }
    res = TestClient(create_app(store=InMemoryCountStore())).post("/labels/check", json=body)
    assert res.status_code == 200, res.text
    out: dict[str, Any] = res.json()
    return out


def test_the_endpoint_trusts_by_default_and_takes_strict() -> None:
    trusted, strict = _post(), _post(strict=True)
    assert trusted == _post(strict=False)
    assert (trusted["strict"], strict["strict"]) == (False, True)
    assert {leg["source"] for leg in trusted["legs"]} == {"user", "label"}
    assert {leg["source"] for leg in strict["legs"]} == {"engine", "label"}
    assert trusted["leg_summary"] == {
        "user": _leg_count() - 4,
        "label": 4,
        "engine": 0,
        "rejected": 1,
    }


def test_a_file_that_does_not_import_has_an_empty_summary() -> None:
    body = _post(candles_csv="")
    assert body["ok"] is False and body["legs"] == []
    assert body["leg_summary"] == {"user": 0, "label": 0, "engine": 0, "rejected": 0}


def test_the_script_has_both_conditions(capsys: pytest.CaptureFixture[str]) -> None:
    script = load_script("check_label")
    script.main([str(TREE)])
    trusted = capsys.readouterr().out
    script.main([str(TREE), "--strict"])
    strict = capsys.readouterr().out
    assert "B: kullanıcı" in trusted and ": motor" not in trusted
    assert f"kullanıcı {_leg_count() - 4}, iç sayım 4, motor 0; reddedilen 1" in trusted
    assert "B: motor" in strict and "B: kullanıcı" not in strict
    assert "R-FRC-3 nedenleri" in strict and "R-FRC-3 nedenleri" not in trusted


def test_the_contracts_describe_1_11() -> None:
    # 1.12 (P35 gate): LBL-* severities, test_label_pivot_scale.py; 1.13 (P36): range analysis.
    assert API_SCHEMA_VERSION == "1.14"  # 1.14 (P37.1) keeps it
    assert "1.10 → 1.11" in CONTRACT
    for term in ('`"user"`', "`leg_summary`", "`strict`", "`rejected`"):
        assert term in CONTRACT, term
    assert "kaynak `user`" in LABEL_CONTRACT and "`--strict`" in LABEL_CONTRACT
    assert json.loads(json.dumps(_post()))["api_schema_version"] == "1.14"
