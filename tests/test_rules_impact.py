"""P31.6: the rule set v2 impact report (the real-set reproduction test is in
``test_gold_regression.py``, next to the other gold analyses)."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
from labels_snapshot import label_snapshot
from script_loader import load_script

from elliottlens.labels.goldset import discover_label_set

ROOT = Path(__file__).resolve().parent.parent
KEY = "SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1"


def _ranking(valid: int, exact: int | None) -> dict[str, Any]:
    row = {"valid_counts": valid, "exact": exact, "tolerant": exact, "error": None}
    return {"full": row, "recent": dict(row)}


def _record() -> dict[str, Any]:
    return {
        "structure": "diagonal",
        "valid": True,
        "price_violations": [],
        "price_messages": [],
        "legs": {"1": ["impulse"], "2": ["corrective"]},
        "violations": [],
        "rankings": {"oto": _ranking(4, 3), "10": _ranking(2, 2)},
    }


def test_the_rule_that_changes_a_count_is_named() -> None:
    script = load_script("rules_impact")
    old = {KEY: _record()}
    new = copy.deepcopy(old)
    new[KEY] |= {
        "valid": False,
        "violations": ["R-DIA-7 (4)"],
        "price_violations": ["R-DIA-7 (4)"],
        "price_messages": ["4. dalga bölgeye girmiyor"],
        "rankings": {"oto": _ranking(1, None), "10": _ranking(2, None)},
    }
    assert script.changing_rules(old[KEY], new[KEY]) == ([], ["R-DIA-7 (4)"])
    text = script.render(old, new)
    assert "Geçerli altın sayım: eski 1/1, yeni 0/1." in text
    assert "| geçerli | geçersiz | #2 / #2 | — / — |" in text
    assert "| geçerli → geçersiz | yok | R-DIA-7 (4) | 4. dalga bölgeye girmiyor |" in text
    assert "| oto | 4 → 1 | 4 → 1 |" in text


def test_an_unchanged_count_names_no_rule() -> None:
    script = load_script("rules_impact")
    record = {KEY: _record()}
    assert script.changing_rules(record[KEY], record[KEY]) == ([], [])
    assert "İhlal listesi değişen sayım: 0 (yok)." in script.render(record, record)


def test_a_changed_leg_structure_is_listed() -> None:
    script = load_script("rules_impact")
    old = {KEY: _record()}
    new = copy.deepcopy(old)
    old[KEY]["legs"]["1"] = ["impulse", "diagonal"]
    assert "| 1 | impulse/diagonal | impulse |" in script.render(old, new)


def test_records_of_different_gold_sets_are_refused() -> None:
    script = load_script("rules_impact")
    with pytest.raises(ValueError, match="different gold counts"):
        script.render({}, {KEY: _record()})


def test_old_record_holds_the_gold_counts_of_the_snapshot() -> None:
    old = json.loads((ROOT / "tests/data/gold_old_rules_P31.json").read_text(encoding="utf-8"))
    assert len(old) == 9
    gold = discover_label_set(label_snapshot("P31"))
    assert {key for key, _, _ in gold.gold_counts()} == set(old)
