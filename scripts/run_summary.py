#!/usr/bin/env python3
"""Summarize /analyze runs on the real XRP CSV for before/after reports (P15.7).

Uses only the public service API that exists since P14 (``run_analysis``, ``AnalyzeRequest``),
so the same file can summarize an older checkout:

    git worktree add <tmp> <commit>
    .venv312/Scripts/python.exe scripts/run_summary.py --src <tmp>/src --out before.json

Each run: N (``auto`` = R-PIV-5), status, total valid counts, the #1 count (structure,
pivots, coverage in bars, score) and its in-progress tail, plus the wall-clock seconds.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "data" / "xrpusdt_5m.csv"
SUMMARY_NS: tuple[int | None, ...] = (10, 15, 20, None)
TOP_K = 10
MAX_DEPTH = 2


def _tail(tail: Any) -> dict[str, Any] | None:
    """Normalize the in-progress tail of both API shapes (P10.3 and P15.2)."""
    if tail is None:
        return None
    data = tail if isinstance(tail, dict) else tail.model_dump()
    start = data.get("start_bar", data.get("start_index"))
    end = data.get("end_bar", data.get("end_index"))
    direction = data.get("direction")
    if direction is None:
        direction = "up" if data["current_price"] >= data["start_price"] else "down"
    return {"start_bar": start, "end_bar": end, "direction": direction}


def summarize(series: Any, n: int | None) -> dict[str, Any]:
    """One /analyze run (recent mode) summarized; ``n=None`` lets R-PIV-5 choose N."""
    from elliottlens.api.models import AnalyzeRequest, CandleIn
    from elliottlens.api.service import run_analysis

    request = AnalyzeRequest(
        candles=[
            CandleIn(
                timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
                volume=c.volume,
            )
            for c in series
        ],
        pivot_scale=n,
        max_depth=MAX_DEPTH,
        top_k=TOP_K,
        check_gaps=False,
    )
    started = time.perf_counter()
    response = run_analysis(request)
    seconds = time.perf_counter() - started
    top = response.ranked_counts[0] if response.ranked_counts else None
    return {
        "n": "auto" if n is None else n,
        "pivot_scale": response.pivot_scale,
        "status": response.status,
        "total_valid_counts": response.total_valid_counts,
        "top": None
        if top is None
        else {
            "structure": top.tree["structure"],
            "pivots": top.tree["pivot_indices"],
            "coverage": top.tree["end_pivot_index"] - top.tree["start_pivot_index"],
            "score": round(top.confidence, 4),
            "in_progress": _tail(top.in_progress),
        },
        "seconds": round(seconds, 1),
    }


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--src", default=str(ROOT / "src"), help="package source to import")
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    parser.add_argument("--out", required=True)
    args = parser.parse_args(argv)
    sys.path.insert(0, str(Path(args.src).resolve()))
    from elliottlens.data.loader import load_csv

    series = load_csv(Path(args.csv))
    runs = [summarize(series, n) for n in SUMMARY_NS]
    Path(args.out).write_text(json.dumps(runs, indent=1, ensure_ascii=False) + "\n", "utf-8")
    sys.stdout.buffer.write(f"wrote {args.out}\n".encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
