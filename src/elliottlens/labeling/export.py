"""Export human review decisions and their count snapshots."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

import pyarrow as pa
from pyarrow import parquet

EXPORT_COLUMNS = (
    "decision_id",
    "count_id",
    "decision",
    "reason",
    "decided_at",
    "count_created_at",
    "count_json",
)

EXPORT_SCHEMA = pa.schema(
    [
        ("decision_id", pa.int64()),
        ("count_id", pa.string()),
        ("decision", pa.string()),
        ("reason", pa.string()),
        ("decided_at", pa.string()),
        ("count_created_at", pa.string()),
        ("count_json", pa.string()),
    ]
)


def export_labels(database_path: str | Path, output_path: str | Path) -> int:
    """Export all saved decisions and count snapshots to CSV or Parquet.

    Returns the number of exported decision rows. File type is selected from the
    output extension, which must be ``.csv`` or ``.parquet``.
    """
    source = Path(database_path)
    target = Path(output_path)
    extension = target.suffix.lower()
    if extension not in {".csv", ".parquet"}:
        raise ValueError("Output path must end in .csv or .parquet")
    if not source.is_file():
        raise FileNotFoundError(source)

    with sqlite3.connect(source) as connection:
        connection.row_factory = sqlite3.Row
        rows = [
            dict(row)
            for row in connection.execute(
                """
                SELECT
                    d.decision_id,
                    c.count_id,
                    d.decision,
                    d.reason,
                    d.created_at AS decided_at,
                    c.created_at AS count_created_at,
                    c.payload_json AS count_json
                FROM decisions AS d
                JOIN counts AS c USING (count_id)
                ORDER BY d.created_at, d.decision_id
                """
            )
        ]

    target.parent.mkdir(parents=True, exist_ok=True)
    if extension == ".csv":
        with target.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=EXPORT_COLUMNS)
            writer.writeheader()
            writer.writerows(rows)
    else:
        table = pa.Table.from_pylist(rows, schema=EXPORT_SCHEMA)
        parquet.write_table(table, target)
    return len(rows)


__all__ = ["EXPORT_COLUMNS", "EXPORT_SCHEMA", "export_labels"]
