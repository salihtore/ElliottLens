#!/usr/bin/env python3
"""Print (or, with the human's approval, write) the gold match-rank baseline (P17.5).

    .venv312/Scripts/python.exe scripts/gold_baseline.py            # print current ranks
    .venv312/Scripts/python.exe scripts/gold_baseline.py --write    # ONLY with human approval

``--write`` rewrites ``tests/gold/baseline.json``. The baseline is only updated with the
human's approval (note it in PROGRESS.md); never to make a failing regression test pass.
A gold set that is absent here (``data/`` is git-ignored) keeps its existing entries.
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
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.labels.compare import PRIMARY_MODE
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.regression import BASELINE_SETS, baseline_comparisons

BASELINE = ROOT / "tests" / "gold" / "baseline.json"
NOTE = (
    "P17.5 altın sayım eşleşme sıraları. Yalnızca insan onayıyla güncellenir "
    "(scripts/gold_baseline.py --write; PROGRESS.md'ye not). Testi geçirmek için düzenlenmez."
)


def build(existing: dict[str, Any] | None = None) -> dict[str, Any]:
    """Baseline document from the current ranks; absent sets keep ``existing`` entries.

    P18.4: ranks are recorded in the primary (full) mode, named by ``"mode"``. P19.4: each
    gold count also has an ``"N_label"`` entry (label-fit N, ``base_scale`` null without one).
    """
    sets: dict[str, Any] = {}
    for name in BASELINE_SETS:
        directory = ROOT / name
        if directory.is_dir() and any(directory.glob("*.json")):
            sets[name] = baseline_comparisons(discover_label_set(directory)).entries()
        else:
            sets[name] = (existing or {}).get("sets", {}).get(name, {})
    return {"note": NOTE, "mode": PRIMARY_MODE, "sets": sets}


def main(argv: Sequence[str] | None = None) -> int:
    """Print the baseline; ``--write`` stores it (human approval required)."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="rewrite the baseline file")
    args = parser.parse_args(argv)
    if args.write and refuse_if_frozen(BASELINE, "gold_baseline"):
        return 1
    existing = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.is_file() else None
    text = json.dumps(build(existing), indent=2, ensure_ascii=False) + "\n"
    if args.write:
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(text, encoding="utf-8", newline="\n")
    else:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
