#!/usr/bin/env python3
"""List and validate the gold label set (P17.2; schema_version 1 and 2 since P18.3).

    .venv312/Scripts/python.exe scripts/import_labels.py [--dir data/labels] [--json]

Every ``*.json`` under ``--dir`` is imported with ``elliottlens.labels`` (contract:
``docs/contracts/label_format.md``). Exit code 0 when every file is valid, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from elliottlens.labels.complex_types import untyped_counts
from elliottlens.labels.goldset import GoldSet, discover_label_set

DEFAULT_DIR = ROOT / "data" / "labels"


def summarize(gold: GoldSet) -> dict[str, Any]:
    """JSON-ready summary of a gold set."""
    files = []
    for entry in gold.entries:
        label_file = entry.label_file
        files.append(
            {
                "json": entry.json_path.name,
                "csv": entry.csv_name,
                "ok": entry.ok,
                "symbol": None if label_file is None else label_file.symbol,
                "interval": None if label_file is None else label_file.interval,
                "candles": None if label_file is None else len(label_file.series),
                "counts": None if label_file is None else len(label_file.counts),
                "schema_version": None if label_file is None else label_file.schema_version,
                # P25.4 (v2.1): optional lower timeframe CSV (R-FRC-5), null without it.
                "lower_interval": None if label_file is None else label_file.lower_interval,
                "lower_csv": None if label_file is None else label_file.lower_candles_file,
                "lower_candles": None
                if label_file is None or label_file.lower_series is None
                else len(label_file.lower_series),
                "issues": [str(issue) for issue in entry.issues],
                "warnings": [] if label_file is None else [str(w) for w in label_file.warnings],
                # P33.2 (v2.4): pivots drawn off their wick (free price), nothing to fix.
                "infos": [] if label_file is None else [str(i) for i in label_file.infos],
            }
        )
    gold_counts = [
        {
            "key": key,
            "root_structure": count.root_structure,
            "degree": count.degree,
            "complete": count.is_complete,
            "parent": None
            if count.parent_id is None
            else f"{count.parent_id}:{count.parent_label}",
            "confidence": count.confidence,
            "pivots": [f"{p.label}@{p.bar}{p.kind}" for p in count.pivots],
        }
        for key, _, count in gold.gold_counts()
    ]
    return {
        "directory": str(gold.directory),
        "ok": gold.ok,
        "files": files,
        "orphan_csvs": [path.name for path in gold.orphan_csvs],
        "gold_counts": gold_counts,
        # P31.5 (R-WXY-1): old ``wxy``/``wxyxz`` labels, typed from the candles or reported.
        "old_complex_labels": [
            {
                "key": item.key,
                "root_structure": item.root_structure,
                "assigned": None if item.assigned is None else item.assigned.value,
                "possible": [kind.value for kind in item.possible],
                "reason": item.reason,
            }
            for item in untyped_counts(gold)
        ],
    }


def _print_text(summary: dict[str, Any]) -> None:
    print(f"Label directory: {summary['directory']}")
    for item in summary["files"]:
        status = "OK" if item["ok"] else f"ERROR ({len(item['issues'])})"
        detail = (
            f"v{item['schema_version']} {item['symbol']} {item['interval']}, "
            f"{item['candles']} candles, {item['counts']} counts"
            if item["ok"]
            else ""
        )
        print(f"- {item['json']} -> {item['csv']}: {status} {detail}".rstrip())
        if item["lower_csv"] is not None:
            print(
                f"    lower: {item['lower_csv']} ({item['lower_interval']}, "
                f"{item['lower_candles']} candles)"
            )
        for issue in item["issues"]:
            print(f"    {issue}")
        for warning in item["warnings"]:
            print(f"    warning: {warning}")
        for info in item["infos"]:
            print(f"    info: {info}")
    for name in summary["orphan_csvs"]:
        print(f"- orphan CSV (no JSON references it): {name}")
    print(f"Gold counts: {len(summary['gold_counts'])}")
    for count in summary["gold_counts"]:
        parent = f" parent={count['parent']}" if count["parent"] else ""
        complete = "" if count["complete"] else " (incomplete)"
        print(
            f"  {count['key']}: {count['root_structure']}{complete}{parent} "
            f"degree={count['degree'] or '-'} "
            f"[{' '.join(count['pivots'])}]"
        )
    if summary["old_complex_labels"]:
        print("Old complex labels (R-WXY-1; the files are not changed):")
    for item in summary["old_complex_labels"]:
        new = item["assigned"] or f"type open ({' / '.join(item['possible']) or 'none'})"
        print(f"  {item['key']}: {item['root_structure']} -> {new}; {item['reason']}")
    print("OK" if summary["ok"] else "FAILED")


def main(argv: Sequence[str] | None = None) -> int:
    """List and validate label files; return 0 when all are valid."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--json", action="store_true", help="print a JSON summary")
    args = parser.parse_args(argv)
    summary = summarize(discover_label_set(args.dir))
    if args.json:
        print(json.dumps(summary, indent=2, ensure_ascii=False))
    else:
        _print_text(summary)
    return 0 if summary["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
