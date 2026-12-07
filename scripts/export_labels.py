#!/usr/bin/env python3
"""Export review labels to CSV or Parquet."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.labeling import export_labels


def main(argv: Sequence[str] | None = None) -> int:
    """Export the review database to ``--output`` (a frozen report path is refused, P23.1)."""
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
    args = parser.parse_args(argv)
    if refuse_if_frozen(args.output, "export_labels"):
        return 1
    count = export_labels(args.database, args.output)
    print(f"{count} etiket {args.output} dosyasına aktarıldı.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
