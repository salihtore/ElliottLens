"""Tests for OHLCV series validation (P1.2)."""

from __future__ import annotations

import math
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from elliottlens.data import (
    Candle,
    OHLCVSeries,
    OHLCVValidationError,
    load_ohlcv,
    validate_ohlcv,
)


def _candle(
    minute: int,
    open_: float = 10.0,
    high: float = 12.0,
    low: float = 9.0,
    close: float = 11.0,
    volume: float = 100.0,
) -> Candle:
    return Candle(
        timestamp=datetime(2025, 1, 1, 0, 0, tzinfo=UTC) + timedelta(minutes=minute),
        open=open_,
        high=high,
        low=low,
        close=close,
        volume=volume,
    )


def test_valid_series_passes_validation() -> None:
    """Well-formed chronologically ordered uniform OHLCV series passes."""
    series = OHLCVSeries(
        candles=(_candle(0), _candle(5), _candle(10)),
        symbol="XRPUSDT",
        timeframe="5m",
    )
    assert validate_ohlcv(series) == series


def test_empty_series_raises_validation_error() -> None:
    """Empty OHLCVSeries fails validation."""
    with pytest.raises(OHLCVValidationError, match="empty"):
        validate_ohlcv(OHLCVSeries(candles=()))


def test_unsorted_timestamps_raise_validation_error() -> None:
    """Out-of-order timestamps raise OHLCVValidationError."""
    series = OHLCVSeries(candles=(_candle(0), _candle(10), _candle(5)))
    with pytest.raises(OHLCVValidationError, match="out of order"):
        validate_ohlcv(series)


def test_duplicate_timestamps_raise_validation_error() -> None:
    """Duplicate consecutive timestamps raise OHLCVValidationError."""
    series = OHLCVSeries(candles=(_candle(0), _candle(5), _candle(5)))
    with pytest.raises(OHLCVValidationError, match="duplicate"):
        validate_ohlcv(series)


def test_missing_candle_gap_inferred_raises_validation_error() -> None:
    """A missing bar (gap) is detected automatically from the series interval."""
    series = OHLCVSeries(candles=(_candle(0), _candle(5), _candle(15)))
    with pytest.raises(OHLCVValidationError, match="missing"):
        validate_ohlcv(series)


def test_missing_candle_gap_with_explicit_interval_raises() -> None:
    """Missing bar is detected even for a 2-bar series when expected_interval is given."""
    series = OHLCVSeries(candles=(_candle(0), _candle(10)))
    with pytest.raises(OHLCVValidationError, match="missing"):
        validate_ohlcv(series, expected_interval=timedelta(minutes=5))


def test_high_below_open_close_or_low_raises() -> None:
    """high < max(open, close, low) raises OHLCVValidationError."""
    bad_high_open = OHLCVSeries(candles=(_candle(0, open_=13.0, high=12.0, low=9.0, close=11.0),))
    with pytest.raises(OHLCVValidationError, match="high"):
        validate_ohlcv(bad_high_open)

    bad_high_close = OHLCVSeries(candles=(_candle(0, open_=10.0, high=12.0, low=9.0, close=12.5),))
    with pytest.raises(OHLCVValidationError, match="high"):
        validate_ohlcv(bad_high_close)


def test_low_above_open_or_close_raises() -> None:
    """low > min(open, close, high) raises OHLCVValidationError."""
    bad_low = OHLCVSeries(candles=(_candle(0, open_=10.0, high=12.0, low=10.5, close=11.0),))
    with pytest.raises(OHLCVValidationError, match="low"):
        validate_ohlcv(bad_low)


def test_non_finite_or_negative_values_raise() -> None:
    """NaN/Inf prices or negative volume raise OHLCVValidationError."""
    nan_series = OHLCVSeries(candles=(_candle(0, close=math.nan),))
    with pytest.raises(OHLCVValidationError, match="finite"):
        validate_ohlcv(nan_series)

    neg_vol = OHLCVSeries(candles=(_candle(0, volume=-1.0),))
    with pytest.raises(OHLCVValidationError, match="volume"):
        validate_ohlcv(neg_vol)


def test_loader_runs_validation_by_default(tmp_path: Path) -> None:
    """load_ohlcv rejects corrupted OHLCV files by default."""
    bad_csv = tmp_path / "corrupt.csv"
    bad_csv.write_text(
        "timestamp,open,high,low,close,volume\n"
        "2025-01-01T00:00:00Z,10,9,8,10,100\n",
        encoding="utf-8",
    )
    with pytest.raises(OHLCVValidationError, match="high"):
        load_ohlcv(bad_csv)
