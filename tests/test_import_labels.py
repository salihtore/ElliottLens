"""P17.2: gold label set discovery (``elliottlens.labels.goldset``) and ``scripts/import_labels.py``."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from script_loader import load_script

from elliottlens.labels.goldset import GoldSet, discover_label_set

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
INVALID_FIXTURES = FIXTURES / "invalid"
REAL_LABELS = ROOT / "data" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"


def _script():
    return load_script("import_labels")


def test_fixture_set_is_valid_and_lists_gold_counts() -> None:
    gold = discover_label_set(FIXTURES)
    assert isinstance(gold, GoldSet)
    assert [entry.json_path.name for entry in gold.entries] == [f"{STEM}.json"]
    assert gold.ok
    assert gold.orphan_csvs == ()
    assert [key for key, _, _ in gold.gold_counts()] == [f"{STEM}#c1", f"{STEM}#c2"]


def test_invalid_fixture_reports_issues() -> None:
    gold = discover_label_set(INVALID_FIXTURES)
    assert not gold.ok
    entry = gold.entries[0]
    assert entry.label_file is None
    assert {issue.code for issue in entry.issues} >= {"LBL-PRICE", "LBL-TIME"}
    assert list(gold.gold_counts()) == []


def test_orphan_csv_and_sorted_entries(tmp_path: Path) -> None:
    for suffix in (".csv", ".json"):
        shutil.copy(FIXTURES / f"{STEM}{suffix}", tmp_path / f"{STEM}{suffix}")
    shutil.copy(FIXTURES / f"{STEM}.json", tmp_path / f"{STEM} (1).json")
    shutil.copy(FIXTURES / f"{STEM}.csv", tmp_path / f"{STEM} (1).csv")
    gold = discover_label_set(tmp_path)
    assert [e.json_path.name for e in gold.entries] == [f"{STEM} (1).json", f"{STEM}.json"]
    assert all(e.csv_name == f"{STEM}.csv" for e in gold.entries)
    assert [p.name for p in gold.orphan_csvs] == [f"{STEM} (1).csv"]
    assert gold.ok


def test_script_lists_and_exits_zero_on_valid_set(capsys: pytest.CaptureFixture[str]) -> None:
    code = _script().main(["--dir", str(FIXTURES)])
    out = capsys.readouterr().out
    assert code == 0
    assert f"{STEM}.json" in out
    assert "impulse" in out and "zigzag" in out
    assert "OK" in out


def test_script_exits_one_and_prints_issues_on_invalid_set(
    capsys: pytest.CaptureFixture[str],
) -> None:
    code = _script().main(["--dir", str(INVALID_FIXTURES)])
    out = capsys.readouterr().out
    assert code == 1
    assert "LBL-PRICE" in out and "LBL-TIME" in out


def test_script_json_output(capsys: pytest.CaptureFixture[str]) -> None:
    assert _script().main(["--dir", str(FIXTURES), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["ok"] is True
    assert data["files"][0]["json"] == f"{STEM}.json"
    assert [c["key"] for c in data["gold_counts"]] == [f"{STEM}#c1", f"{STEM}#c2"]


def test_real_gold_set_is_valid() -> None:
    if not REAL_LABELS.is_dir() or not any(REAL_LABELS.glob("*.json")):
        pytest.skip("data/labels/ not present (data/ is git-ignored).")
    gold = discover_label_set(REAL_LABELS)
    problems = [str(issue) for entry in gold.entries for issue in entry.issues]
    assert gold.ok, problems
    assert list(gold.gold_counts())
