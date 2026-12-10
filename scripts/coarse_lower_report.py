#!/usr/bin/env python3
"""Measure R-FRC-5 on coarser lower candles (5s, 15s from 1s) for the 1m labels (P30).

    .venv312/Scripts/python.exe scripts/coarse_lower_report.py --write-candles
    .venv312/Scripts/python.exe scripts/coarse_lower_report.py --out docs/quality/P30_coarse_lower.md

``--write-candles`` aggregates the 1s lower CSVs of the 1m labels and writes them to
``data/labels_snapshots/P30`` (never to ``data/labels``); their sha256 values are pinned in
``tests/data/labels_snapshot_P30.json``.

Measurement only: the engine, the interval mapping (1m -> 1s) and the rules are not changed.
Without ``--out`` the report is printed. Deterministic: the same labels give the same bytes.
"""

from __future__ import annotations

import argparse
import math
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from itertools import groupby
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.data.schema import OHLCV_COLUMNS, Candle, OHLCVSeries
from elliottlens.labels.goldset import GoldSet, discover_label_set
from elliottlens.labels.types import LabelFile

#: The pinned label set (equal to ``data/labels`` on 2026-12-10).
DEFAULT_DIR = ROOT / "data" / "labels_snapshots" / "P29"
CANDLES_DIR = ROOT / "data" / "labels_snapshots" / "P30"
COMMAND = "scripts/coarse_lower_report.py --out docs/quality/P30_coarse_lower.md"
UPPER_INTERVAL = "1m"
SOURCE_INTERVAL = "1s"
#: Coarser lower intervals in seconds.
COARSE_SECONDS: tuple[int, ...] = (5, 15)
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
ONE_SECOND = timedelta(seconds=1)


@dataclass(frozen=True, slots=True)
class Aggregation:
    """1s candles as coarser candles.

    Attributes:
        series: The coarser candles; a bucket without any second has no candle.
        missing: Seconds without a 1s candle, from the first to the last bucket.
    """

    series: OHLCVSeries
    missing: tuple[datetime, ...]


def aggregate(series: OHLCVSeries, seconds: int) -> Aggregation:
    """OHLC aggregation of 1s candles into ``seconds``-long candles on the clock grid."""
    step = timedelta(seconds=seconds)
    out: list[Candle] = []
    for bucket, group in groupby(series.candles, key=lambda c: (c.timestamp - EPOCH) // step):
        chunk = tuple(group)
        out.append(
            Candle(
                timestamp=EPOCH + bucket * step,
                open=chunk[0].open,
                high=max(c.high for c in chunk),
                low=min(c.low for c in chunk),
                close=chunk[-1].close,
                volume=math.fsum(c.volume for c in chunk),
            )
        )
    present = set(series.timestamps)
    missing: list[datetime] = []
    if out:
        total = (out[-1].timestamp + step - out[0].timestamp) // ONE_SECOND
        grid = (out[0].timestamp + i * ONE_SECOND for i in range(total))
        missing = [moment for moment in grid if moment not in present]
    return Aggregation(OHLCVSeries(tuple(out), series.symbol, f"{seconds}s"), tuple(missing))


def csv_text(series: OHLCVSeries) -> str:
    """``series`` in the label CSV format (UTC ``Z`` times, 8 decimals)."""
    lines = [",".join(OHLCV_COLUMNS)]
    for c in series.candles:
        values = (c.open, c.high, c.low, c.close, c.volume)
        lines.append(
            ",".join((f"{c.timestamp:%Y-%m-%dT%H:%M:%SZ}", *(f"{v:.8f}" for v in values)))
        )
    return "\n".join(lines) + "\n"


def second_label_files(gold: GoldSet) -> tuple[LabelFile, ...]:
    """The 1m label files with 1s lower candles, in gold-set order."""
    files = {f.path.name: f for _, f, _ in gold.gold_counts()}
    return tuple(
        f
        for f in files.values()
        if f.interval == UPPER_INTERVAL and f.lower_interval == SOURCE_INTERVAL
    )


def coarse_name(label_file: LabelFile, seconds: int) -> str:
    """CSV name of the ``seconds`` candles made from the file's 1s CSV."""
    assert label_file.lower_candles_file is not None
    return label_file.lower_candles_file.replace(f"_{SOURCE_INTERVAL}_", f"_{seconds}s_")


def candle_files(directory: Path) -> dict[str, str]:
    """File name and text of every coarser lower CSV of the labels in ``directory``."""
    out: dict[str, str] = {}
    for label_file in second_label_files(discover_label_set(directory)):
        assert label_file.lower_series is not None
        for seconds in COARSE_SECONDS:
            out[coarse_name(label_file, seconds)] = csv_text(
                aggregate(label_file.lower_series, seconds).series
            )
    return out


def write_candles(directory: Path, files: Mapping[str, str]) -> None:
    """Write ``files`` once; an existing file with other content stops the script."""
    directory.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        path = directory / name
        if path.exists() and path.read_bytes() != text.encode("utf-8"):
            raise SystemExit(f"coarse_lower_report: refused: pinned {name} would change")
        path.write_text(text, encoding="utf-8", newline="\n")


def _row(cells: Iterable[object]) -> str:
    return "| " + " | ".join(str(c) for c in cells) + " |"


def _table(header: Sequence[str], rows: Iterable[Iterable[object]]) -> str:
    return "\n".join([_row(header), _row("---" for _ in header), *(_row(r) for r in rows)])


def render_candle_table(files: Sequence[LabelFile]) -> str:
    """Each 1s CSV and the coarser candles made from it, with the missing seconds."""
    rows = []
    for label_file in files:
        source = label_file.lower_series
        assert source is not None
        for seconds in COARSE_SECONDS:
            made = aggregate(source, seconds)
            missing = ", ".join(f"{m:%H:%M:%S}" for m in made.missing)
            rows.append(
                (
                    f"`{label_file.lower_candles_file}`",
                    len(source),
                    f"{seconds}s",
                    len(made.series),
                    f"{len(made.missing)}: {missing}" if made.missing else "0",
                )
            )
    return _table(("1s CSV", "1s mum", "Aralık", "Üretilen mum", "Eksik saniye"), rows)


CANDLES_TEXT = (
    "İki 1m etiketin 1s alt CSV'si saat ızgarasında toplandı: open ilk, close son saniyeden, "
    "high en yüksek, low en düşük fitil, hacim toplam. Girdi `data/labels_snapshots/P29` "
    "(2026-12-10'daki `data/labels` ile aynı), çıktı `data/labels_snapshots/P30` (git dışı; "
    "sha256: `tests/data/labels_snapshot_P30.json`). `data/labels`'a yazılmadı."
)


def render_report(directory: Path) -> str:
    """The whole ``docs/quality/P30_coarse_lower.md`` for the labels in ``directory``."""
    files = second_label_files(discover_label_set(directory))
    sections = [
        "# P30 — 1m etiketler için kaba alt veri (5s, 15s)",
        (
            "Üretim (yeniden üretilebilir, elle düzenlenmez):\n\n"
            f"```\n.venv312/Scripts/python.exe {COMMAND}\n```\n\n"
            "Yalnızca ölçüm: motor, API eşlemesi (1m→1s) ve kural belgesi değişmedi."
        ),
        "## P30.1 — Üretilen mumlar",
        CANDLES_TEXT,
        render_candle_table(files),
    ]
    return "\n\n".join(sections) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Write the coarser candles, or print or write the report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--write-candles", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.write_candles:
        write_candles(CANDLES_DIR, candle_files(args.dir))
        return 0
    if args.out is not None and refuse_if_frozen(args.out, "coarse_lower_report"):
        return 1
    text = render_report(args.dir)
    if args.out is None:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
