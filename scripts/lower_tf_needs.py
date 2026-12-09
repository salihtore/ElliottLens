#!/usr/bin/env python3
"""Write the lower timeframe data each gold label needs (P25.5).

    .venv312/Scripts/python.exe scripts/lower_tf_needs.py --out docs/quality/P26_lower_tf_needs.json

(P26.1: the current list; ``docs/quality/P25_lower_tf_needs.json`` is frozen history and
``frozen_guard`` refuses to overwrite it.)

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
from elliottlens.labels.lower_needs import lower_tf_needs

DEFAULT_DIR = ROOT / "data" / "labels"


def render(directory: Path) -> str:
    """The needs JSON text of the label set in ``directory``."""
    needs = lower_tf_needs(discover_label_set(directory))
    return json.dumps(needs, ensure_ascii=False, indent=2) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Print or write the needs JSON."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.out is not None and refuse_if_frozen(args.out, "lower_tf_needs"):
        return 1
    text = render(args.dir)
    if args.out is None:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp125x
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
