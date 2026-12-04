"""Tests for OHLCV schema and CSV/Parquet loader (P1.1)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from elliottlens.data import Candle, OHLCVSeries, load_csv, load_ohlcv, load_parquet

SAMPLE_CSV = """timestamp,open,high,low,close,volume
2025-01-01T00:00:00Z,2.10,2.15,2.05,2.12,1500.5
2025-01-01T00:05:00Z,2.12,2.20,2.11,2.18,2300.0
2025-01-01T00:10:00Z,2.18,2.25,2.14,2.16,1800.25
"""


def test_load_csv_parses_candles_and_types(tmp_path: Path) -> None:
    """CSV with ISO-8601 UTC timestamps loads into OHLCVSeries with exact values."""
    csv_file = tmp_path / "xrp_5m.csv"
    csv_file.write_text(SAMPLE_CSV, encoding="utf-8")

    series = load_csv(csv_file, symbol="XRPUSDT", timeframe="5m")

    assert isinstance(series, OHLCVSeries)
    assert series.symbol == "XRPUSDT"
    assert series.timeframe == "5m"
    assert len(series) == 3

    first = series[0]
    assert isinstance(first, Candle)
    assert first.timestamp == datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    assert first.open == 2.10
    assert first.high == 2.15
    assert first.low == 2.05
    assert first.close == 2.12
    assert first.volume == 1500.5
    assert series[-1].close == 2.16


def test_load_csv_accepts_time_aliases_and_epoch_ms(tmp_path: Path) -> None:
    """Loader handles common column aliases (time/Open/...) and epoch milliseconds."""
    csv_file = tmp_path / "sol_5m.csv"
    csv_file.write_text(
        "time,Open,High,Low,Close,Volume\n"
        "1735689600000,190.0,195.0,188.0,192.5,500.0\n"
        "1735689900,192.5,196.0,191.0,194.0,620.0\n",
        encoding="utf-8",
    )

    series = load_ohlcv(csv_file)

    assert len(series) == 2
    assert series[0].timestamp == datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    assert series[1].timestamp == datetime(2025, 1, 1, 0, 5, tzinfo=UTC)
    assert series[1].high == 196.0


def test_load_parquet_and_auto_dispatch(tmp_path: Path) -> None:
    """Parquet file loads via load_parquet and auto-dispatches via load_ohlcv."""
    pq_file = tmp_path / "xrp_5m.parquet"
    table = pa.table(
        {
            "timestamp": pa.array(
                [
                    datetime(2025, 1, 1, 0, 0, tzinfo=UTC),
                    datetime(2025, 1, 1, 0, 5, tzinfo=UTC),
                ],
                type=pa.timestamp("us", tz="UTC"),
            ),
            "open": [2.10, 2.12],
            "high": [2.15, 2.20],
            "low": [2.05, 2.11],
            "close": [2.12, 2.18],
            "volume": [1500.5, 2300.0],
        }
    )
    pq.write_table(table, pq_file)

    direct = load_parquet(pq_file)
    dispatched = load_ohlcv(pq_file)

    assert direct == dispatched
    assert len(direct) == 2
    assert direct[0].timestamp == datetime(2025, 1, 1, 0, 0, tzinfo=UTC)
    assert direct[1].volume == 2300.0


def test_load_ohlcv_missing_required_column_raises(tmp_path: Path) -> None:
    """Missing OHLCV columns raise a descriptive ValueError."""
    csv_file = tmp_path / "bad.csv"
    csv_file.write_text("timestamp,open,high,low,close\n2025-01-01T00:00:00Z,1,2,0.5,1.5\n")

    with pytest.raises(ValueError, match="volume"):
        load_ohlcv(csv_file)


def test_load_ohlcv_unsupported_extension_raises(tmp_path: Path) -> None:
    """Unsupported file extension raises ValueError."""
    json_file = tmp_path / "data.json"
    json_file.write_text("[]", encoding="utf-8")

    with pytest.raises(ValueError, match="Unsupported"):
        load_ohlcv(json_file)


def test_load_ohlcv_missing_file_raises(tmp_path: Path) -> None:
    """Non-existent path raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_ohlcv(tmp_path / "missing.csv")
