#!/usr/bin/env python3
"""Export review labels to CSV or Parquet."""

from __future__ import annotations

import argparse
from pathlib import Path

from elliottlens.labeling import export_labels


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/labels.sqlite3"),
        help="SQLite review database (default: data/labels.sqlite3)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Destination ending in .csv or .parquet",
    )
    args = parser.parse_args()
    count = export_labels(args.database, args.output)
    print(f"{count} etiket {args.output} dosyasına aktarıldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
