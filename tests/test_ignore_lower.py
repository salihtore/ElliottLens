"""P27: reading the gold set without lower timeframe data (``--ignore-lower``).

The backfill added lower timeframe CSVs to ``data/labels``; reports made before it (P18, P19
gold reports, the P26 needs list) are reproduced in their own condition: labels read without
their lower CSVs, and the lower CSVs not listed as orphans. This pins the condition; it does
not loosen any expected value. New reports use the lower data.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from script_loader import load_script
from test_label_lower_tf import LOWER_NAME, STEM, write_label

from elliottlens.labels import load_label_file
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.importer import inspect_label_file
from elliottlens.labels.lower_needs import discover_without_lower, label_needs


def test_ignore_lower_reads_the_file_as_without_lower_data(tmp_path: Path) -> None:
    with_lower = load_label_file(write_label(tmp_path))
    assert with_lower.lower_series is not None
    issues, label_file = inspect_label_file(tmp_path / f"{STEM}.json", ignore_lower=True)
    assert issues == () and label_file is not None
    assert label_file.lower_interval is None
    assert label_file.lower_candles_file is None
    assert label_file.lower_series is None
    assert label_file.counts == with_lower.counts
    assert label_file.analysis_series() is label_file.series


def test_ignore_lower_does_not_read_the_lower_csv(tmp_path: Path) -> None:
    path = write_label(tmp_path)
    (tmp_path / LOWER_NAME).write_text("broken\n", encoding="utf-8")
    assert inspect_label_file(path)[1] is None
    issues, label_file = inspect_label_file(path, ignore_lower=True)
    assert issues == () and label_file is not None


def test_default_still_uses_the_lower_data(tmp_path: Path) -> None:
    write_label(tmp_path)
    (entry,) = discover_label_set(tmp_path).entries
    assert entry.label_file is not None and entry.label_file.lower_series is not None


def test_discover_without_lower_hides_lower_csvs_only(tmp_path: Path) -> None:
    write_label(tmp_path)
    (label_file,) = [e.label_file for e in discover_label_set(tmp_path).entries]
    assert label_file is not None
    backfilled = label_needs(f"{STEM}.json", label_file)["lower_candles_file"]
    assert backfilled != LOWER_NAME
    (tmp_path / backfilled).write_text("timestamp\n", encoding="utf-8")
    (tmp_path / "OTHER_1h.csv").write_text("timestamp\n", encoding="utf-8")

    assert [p.name for p in discover_label_set(tmp_path).orphan_csvs] == [
        "OTHER_1h.csv",
        backfilled,
    ]
    gold = discover_without_lower(tmp_path)
    assert [p.name for p in gold.orphan_csvs] == ["OTHER_1h.csv"]
    (entry,) = gold.entries
    assert entry.ok and entry.label_file is not None
    assert entry.label_file.lower_series is None


def test_needs_script_ignore_lower_flag(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_label(tmp_path)
    script = load_script("lower_tf_needs")
    assert script.main(["--dir", str(tmp_path), "--ignore-lower"]) == 0
    out = capsys.readouterr().out
    assert out == script.render(tmp_path, ignore_lower=True)
    assert json.loads(out)["labels"][0]["json"] == f"{STEM}.json"


def test_gold_report_ignore_lower_flag(tmp_path: Path) -> None:
    write_label(tmp_path)
    report = load_script("gold_report")
    out = tmp_path / "r.md"
    args = ["--dir", str(tmp_path), "--phase", "P18", "--ignore-lower", "--out", str(out)]
    assert report.main(args) == 0
    assert out.read_text(encoding="utf-8") == report.render_report(
        tmp_path, phase="P18", ignore_lower=True
    )
    assert "(alt 15m)" not in out.read_text(encoding="utf-8")
    assert "(alt 15m)" in report.render_report(tmp_path, phase="P18")
