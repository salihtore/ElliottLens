"""Tests for CSV and Parquet exports of saved human review labels."""

from __future__ import annotations

import csv
from pathlib import Path

import pytest
from pyarrow import parquet

from elliottlens.labeling import SQLiteLabelStore
from elliottlens.labeling.export import EXPORT_COLUMNS, export_labels


def _seed_labels(database_path: Path) -> None:
    store = SQLiteLabelStore(database_path)
    store.save_count("count-1", '{"structure":"impulse"}')
    store.record_decision("count-1", "reject", "wrong_pivot")


def test_export_labels_writes_csv_with_documented_columns(tmp_path: Path) -> None:
    database_path = tmp_path / "labels.sqlite3"
    output_path = tmp_path / "labels.csv"
    _seed_labels(database_path)

    exported = export_labels(database_path, output_path)

    with output_path.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    assert exported == 1
    assert tuple(rows[0]) == EXPORT_COLUMNS
    assert rows[0]["count_id"] == "count-1"
    assert rows[0]["decision"] == "reject"
    assert rows[0]["reason"] == "wrong_pivot"
    assert rows[0]["count_json"] == '{"structure":"impulse"}'


def test_export_labels_writes_parquet_and_empty_csv_keeps_header(tmp_path: Path) -> None:
    database_path = tmp_path / "labels.sqlite3"
    parquet_path = tmp_path / "labels.parquet"
    empty_csv_path = tmp_path / "empty.csv"
    _seed_labels(database_path)

    assert export_labels(database_path, parquet_path) == 1
    table = parquet.read_table(parquet_path)
    assert tuple(table.column_names) == EXPORT_COLUMNS
    assert table.to_pylist()[0]["reason"] == "wrong_pivot"

    empty_store = SQLiteLabelStore(tmp_path / "empty.sqlite3")
    assert export_labels(empty_store.database_path, empty_csv_path) == 0
    with empty_csv_path.open(encoding="utf-8", newline="") as handle:
        assert next(csv.reader(handle)) == list(EXPORT_COLUMNS)


def test_export_labels_rejects_unsupported_file_extensions(tmp_path: Path) -> None:
    database_path = tmp_path / "labels.sqlite3"
    _seed_labels(database_path)

    with pytest.raises(ValueError, match=r"\.csv or \.parquet"):
        export_labels(database_path, tmp_path / "labels.json")


def test_export_columns_are_documented() -> None:
    documentation = Path(__file__).resolve().parents[1] / "docs" / "label_export.md"
    text = documentation.read_text(encoding="utf-8")

    assert all(f"`{column}`" in text for column in EXPORT_COLUMNS)
