"""P30: coarser lower candles (1s -> 5s/15s) for the 1m labels, measured only in a script.

``scripts/coarse_lower_report.py`` changes neither the engine nor the interval mapping (1m -> 1s)
nor the rules.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from labels_snapshot import label_snapshot
from script_loader import load_script

from elliottlens.data.loader import load_csv
from elliottlens.data.schema import Candle, OHLCVSeries

ROOT = Path(__file__).resolve().parent.parent
START = datetime(2026, 1, 1, tzinfo=UTC)

report = load_script("coarse_lower_report")


def _seconds(rows: dict[int, tuple[float, float, float, float]]) -> OHLCVSeries:
    """1s candles at the given second offsets (open, high, low, close), volume 1."""
    return OHLCVSeries(
        tuple(Candle(START + timedelta(seconds=s), *ohlc, 1.0) for s, ohlc in rows.items()),
        timeframe="1s",
    )


def _flat(offsets: range | list[int]) -> OHLCVSeries:
    return _seconds({s: (10.0, 10.0, 10.0, 10.0) for s in offsets})


def test_ohlc_aggregation() -> None:
    rows = {s: (10.0, 10.0, 10.0, 10.0) for s in range(10)}
    rows[0] = (9.0, 10.0, 8.5, 10.0)
    rows[3] = (10.0, 12.0, 7.0, 11.0)
    rows[4] = (11.0, 11.5, 10.0, 10.5)
    found = report.aggregate(_seconds(rows), 5)
    assert found.series.timeframe == "5s"
    assert found.series.candles == (
        Candle(START, 9.0, 12.0, 7.0, 10.5, 5.0),
        Candle(START + timedelta(seconds=5), 10.0, 10.0, 10.0, 10.0, 5.0),
    )
    assert found.missing == ()


def test_buckets_are_on_the_clock_grid_and_missing_seconds_are_named() -> None:
    # Starts at second 2: seconds 0 and 1 of the first bucket are missing too.
    found = report.aggregate(_flat([2, 3, 4, 5, 6, 8, 9]), 5)
    assert [c.timestamp for c in found.series] == [START, START + timedelta(seconds=5)]
    assert [(m - START).total_seconds() for m in found.missing] == [0, 1, 7]
    assert [c.volume for c in found.series] == [3.0, 4.0]


def test_a_bucket_without_any_second_gets_no_candle() -> None:
    found = report.aggregate(_flat([*range(5), *range(10, 15)]), 5)
    assert [(c.timestamp - START).total_seconds() for c in found.series] == [0, 10]
    assert len(found.missing) == 5


def test_csv_text_round_trips(tmp_path: Path) -> None:
    series = report.aggregate(_flat(range(10)), 5).series
    path = tmp_path / "x.csv"
    path.write_text(report.csv_text(series), encoding="utf-8", newline="\n")
    assert load_csv(path, timeframe="5s").candles == series.candles


def test_write_refuses_to_change_a_pinned_file(tmp_path: Path) -> None:
    report.write_candles(tmp_path, {"a.csv": "x\n"})
    report.write_candles(tmp_path, {"a.csv": "x\n"})
    with pytest.raises(SystemExit, match=r"a\.csv"):
        report.write_candles(tmp_path, {"a.csv": "y\n"})
    assert (tmp_path / "a.csv").read_text(encoding="utf-8") == "x\n"


def test_pinned_coarse_candles_are_reproducible() -> None:
    files = report.candle_files(label_snapshot("P29"))
    folder = label_snapshot("P30")
    assert sorted(files) == sorted(p.name for p in folder.iterdir())
    for name, text in files.items():
        assert (folder / name).read_bytes() == text.encode("utf-8"), name


def test_committed_report_is_reproducible() -> None:
    committed = (ROOT / "docs" / "quality" / "P30_coarse_lower.md").read_text(encoding="utf-8")
    assert committed == report.render_report(label_snapshot("P29")), f"regenerate: {report.COMMAND}"
