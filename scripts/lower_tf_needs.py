#!/usr/bin/env python3
"""Write the lower timeframe data each gold label needs (P25.5).

    .venv312/Scripts/python.exe scripts/lower_tf_needs.py --out docs/quality/P29_lower_tf_needs.json

(The current list, made with the lower data in ``data/labels``; P28.6: its ranges have a margin
of N/2 lower candles on both sides; P29.4: rounded outwards to whole upper candles. The P25-P28
files are frozen history and ``frozen_guard`` refuses to overwrite them. ``--ignore-lower``
reproduces P26's condition, without margin; ``--partial-bars`` P28's, without rounding.)

Reads ``data/labels`` (``--dir``); without ``--out`` prints the JSON. crypto-chart fetches the
lower candles with this list. Deterministic: the same labels give the same bytes.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.lower_needs import discover_without_lower, lower_tf_needs

DEFAULT_DIR = ROOT / "data" / "labels"


def render(directory: Path, *, ignore_lower: bool = False, whole_bars: bool = True) -> str:
    """The needs JSON text of the label set in ``directory``.

    ``ignore_lower`` (P27): read the labels without their lower timeframe CSVs, the condition
    the P26 file was made in (before the backfill added lower data to ``data/labels``).
    ``whole_bars=False`` (P29.4): no rounding to whole upper candles, the P28 file's condition.
    """
    gold = discover_without_lower(directory) if ignore_lower else discover_label_set(directory)
    # P28.6: the margin is part of the current list; the P26 condition has none.
    needs = lower_tf_needs(gold, margin=not ignore_lower, whole_bars=whole_bars)
    return json.dumps(needs, ensure_ascii=False, indent=2) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Print or write the needs JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument(
        "--ignore-lower",
        action="store_true",
        help="read the labels without their lower timeframe CSVs (reproduce older lists)",
    )
    parser.add_argument(
        "--partial-bars",
        action="store_true",
        help="do not round the range to whole upper candles (reproduce the P28 list)",
    )
    args = parser.parse_args(argv)
    if args.out is not None and refuse_if_frozen(args.out, "lower_tf_needs"):
        return 1
    text = render(args.dir, ignore_lower=args.ignore_lower, whole_bars=not args.partial_bars)
    if args.out is None:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp125x
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
