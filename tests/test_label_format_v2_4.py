"""P33.1: label format v2.4 (schema_version stays 2; backward compatible).

A count may be drawn on its own timeframe (``counts[].interval``, default: the file's
``interval``). ``candles_files`` names one CSV per timeframe; without it the main and lower CSV
fields of v2.1 serve. The other timeframes of the file are also its R-FRC-5 lower data.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import multi_tf_fixtures as multi
import pytest

from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.importer import SCHEMA_PATHS, inspect_label_file

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
CONTRACT = ROOT / "docs" / "contracts" / "label_format.md"


def _codes(path: Path) -> list[str]:
    return [issue.code for issue in validate_label_file(path)]


def _write(
    folder: Path, doc: dict[str, Any] | None = None, *, csvs: dict[str, str] | None = None
) -> Path:
    """The fixture with two root counts (inner counts: ``tests/test_free_labels.py``)."""
    return multi.write(folder, multi.unlinked(doc), csvs=csvs)


def _legacy(doc: dict[str, Any]) -> dict[str, Any]:
    """``doc`` with the v2.1 fields instead of ``candles_files``."""
    out = copy.deepcopy(doc)
    del out["candles_files"]
    out["lower_interval"] = multi.LOWER
    out["lower_candles_file"] = multi.csv_name(multi.LOWER)
    return out


# --- counts on their own timeframe ----------------------------------------------------------


def test_each_count_is_bound_to_the_candles_of_its_interval(tmp_path: Path) -> None:
    label_file = load_label_file(_write(tmp_path))
    r1, a1 = label_file.counts
    assert (r1.interval, a1.interval) == (None, "1m")
    assert [label_file.interval_of(c) for c in label_file.counts] == ["5m", "1m"]
    assert [p.bar for p in r1.pivots] == [b // multi.PER_BAR for b in multi.ROOT_BARS]
    assert [p.bar for p in a1.pivots] == multi.A_BARS
    assert label_file.candles_of(r1).candles == multi.UPPER_SERIES.candles
    assert label_file.candles_of(a1).candles == multi.LOWER_SERIES.candles
    assert label_file.candles_of(a1).timeframe == "1m"


def test_smaller_timeframes_are_the_lower_data(tmp_path: Path) -> None:
    """R-FRC-5: the 1m candles verify the 5m count; nothing is below the 1m count."""
    label_file = load_label_file(_write(tmp_path))
    r1, a1 = label_file.counts
    lower = label_file.lower_of(r1)
    assert lower is not None and lower.interval == "1m"
    assert lower.series.candles == multi.LOWER_SERIES.candles
    assert label_file.lower_of(a1) is None
    assert label_file.lower == lower
    assert label_file.lower_candles_file == multi.csv_name("1m")


def test_an_explicit_file_interval_is_the_same_as_none(tmp_path: Path) -> None:
    doc = multi.document()
    doc["counts"][0]["interval"] = "5m"
    label_file = load_label_file(_write(tmp_path, doc))
    r1 = label_file.counts[0]
    assert label_file.interval_of(r1) == "5m"
    assert label_file.candles_of(r1) == label_file.analysis_series()


def test_without_candles_files_the_v2_1_fields_serve(tmp_path: Path) -> None:
    label_file = load_label_file(_write(tmp_path, _legacy(multi.document())))
    a1 = label_file.counts[1]
    assert [p.bar for p in a1.pivots] == multi.A_BARS
    assert label_file.candles_of(a1).candles == multi.LOWER_SERIES.candles


def test_main_csv_need_not_be_repeated_in_candles_files(tmp_path: Path) -> None:
    doc = multi.document()
    del doc["candles_files"]["5m"]
    assert validate_label_file(_write(tmp_path, doc)) == ()


# --- errors ---------------------------------------------------------------------------------


def test_interval_without_a_csv_is_an_error(tmp_path: Path) -> None:
    doc = multi.document()
    doc["counts"][1]["interval"] = "3m"
    (issue,) = validate_label_file(_write(tmp_path, doc))
    assert (issue.code, issue.count_id) == ("LBL-INTERVAL", "a1")
    assert "3m" in issue.message and "candles_files" in issue.message


def test_missing_csv_of_candles_files_is_an_error(tmp_path: Path) -> None:
    path = _write(tmp_path)
    (tmp_path / multi.csv_name("1m")).unlink()
    (issue,) = validate_label_file(path)
    assert issue.code == "LBL-CANDLES"
    assert "candles_files[1m]" in issue.message


def test_candles_files_must_agree_with_candles_file(tmp_path: Path) -> None:
    doc = multi.document()
    doc["candles_files"]["5m"] = "MULTIUSDT_5m_20250101T0000Z_20250102T0000Z.csv"
    assert _codes(_write(tmp_path, doc)) == ["LBL-CANDLES"]


def test_csv_name_must_carry_its_interval(tmp_path: Path) -> None:
    """One CSV given for two timeframes would bind the counts to the wrong candles."""
    doc = multi.document()
    doc["candles_files"]["1m"] = multi.csv_name("5m")
    assert _codes(_write(tmp_path, doc)) == ["LBL-CANDLES"]


def test_timeframes_must_be_consistent(tmp_path: Path) -> None:
    """The R-FRC-5 input check holds between the timeframes of ``candles_files`` as well."""
    lines = multi.csv_text("1m").splitlines()
    cells = lines[8].split(",")
    cells[2] = repr(float(cells[2]) + 5)
    lines[8] = ",".join(cells)
    (issue,) = validate_label_file(_write(tmp_path, csvs={"1m": "\n".join(lines) + "\n"}))
    assert issue.code == "LBL-LOWER"
    assert "LOWER_CANDLES_INCONSISTENT" in issue.message


@pytest.mark.parametrize("field", ["candles_files", "interval"])
def test_v2_4_fields_are_not_v1(tmp_path: Path, field: str) -> None:
    doc = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    assert doc["schema_version"] == 1
    if field == "interval":
        doc["counts"][0]["interval"] = "1h"
    else:
        doc["candles_files"] = {"1h": doc["candles_file"]}
    path = tmp_path / f"{STEM}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert "LBL-SCHEMA" in _codes(path)


# --- a smaller timeframe that does not cover whole upper candles ----------------------------


def test_partly_covered_edge_candles_are_no_lower_data(tmp_path: Path) -> None:
    """A 1m CSV cut inside a 5m candle still imports: that 5m candle has no lower data."""
    header, *rows = multi.csv_text("1m").splitlines()
    cut = "\n".join([header, *rows[3:-2]]) + "\n"
    label_file = load_label_file(_write(tmp_path, csvs={"1m": cut}))
    r1, a1 = label_file.counts
    assert [p.bar for p in a1.pivots] == [b - 3 for b in multi.A_BARS]
    assert len(label_file.candles_of(a1)) == len(multi.LOWER_SERIES) - 5
    lower = label_file.lower_of(r1)
    assert lower is not None
    assert lower.series.candles == multi.LOWER_SERIES.candles[5:-5]


# --- gold set, --ignore-lower, old files ----------------------------------------------------


def test_candles_files_are_no_orphans(tmp_path: Path) -> None:
    _write(tmp_path)
    gold = discover_label_set(tmp_path)
    assert gold.ok
    assert gold.orphan_csvs == ()


@pytest.mark.parametrize("legacy", [False, True])
def test_ignore_lower_keeps_the_counts_own_candles(tmp_path: Path, legacy: bool) -> None:
    doc = _legacy(multi.document()) if legacy else multi.document()
    issues, label_file = inspect_label_file(_write(tmp_path, doc), ignore_lower=True)
    assert issues == () and label_file is not None
    assert label_file.lower is None
    assert [label_file.lower_of(c) for c in label_file.counts] == [None, None]
    assert len(label_file.candles_of(label_file.counts[1])) == len(multi.LOWER_SERIES)


@pytest.mark.parametrize(
    "path",
    [
        FIXTURES / f"{STEM}.json",
        *sorted((FIXTURES / "nested").glob("*/*.json")),
        *sorted((FIXTURES / "regression").glob("*.json")),
    ],
    ids=lambda p: p.parent.name,
)
def test_old_files_read_the_files_interval(path: Path) -> None:
    label_file = load_label_file(path)
    for count in label_file.counts:
        assert count.interval is None
        assert label_file.interval_of(count) == label_file.interval
        assert label_file.candles_of(count) is label_file.series
        assert label_file.lower_of(count) is None


# --- contract -------------------------------------------------------------------------------


def test_contract_and_schema_describe_v2_4() -> None:
    text = CONTRACT.read_text(encoding="utf-8")
    assert text.splitlines()[0].endswith("v2.4)")
    for term in ("(v2.4)", "`candles_files`", "`interval`", "| `LBL-INTERVAL` | hata |"):
        assert term in text, term
    schema = json.loads(SCHEMA_PATHS[2].read_text(encoding="utf-8"))
    assert schema["properties"]["schema_version"] == {"const": 2}
    assert "candles_files" not in schema["required"]
    assert "interval" not in schema["$defs"]["count"]["required"]
