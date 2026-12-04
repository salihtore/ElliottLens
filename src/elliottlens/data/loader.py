"""CSV and Parquet loaders for OHLCV time series."""

from __future__ import annotations

import csv
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq

from elliottlens.data.schema import OHLCV_COLUMNS, Candle, OHLCVSeries
from elliottlens.data.validation import validate_ohlcv

TIME_COLUMN_ALIASES: tuple[str, ...] = ("timestamp", "time", "datetime", "date", "open_time")
CSV_EXTENSIONS: frozenset[str] = frozenset({".csv"})
PARQUET_EXTENSIONS: frozenset[str] = frozenset({".parquet", ".pq"})

EPOCH_MS_THRESHOLD: float = 1e11
EPOCH_US_THRESHOLD: float = 1e14
EPOCH_NS_THRESHOLD: float = 1e17
MS_PER_SECOND: float = 1e3
US_PER_SECOND: float = 1e6
NS_PER_SECOND: float = 1e9


TIMESTAMP_UNIT_DIVISORS: dict[str, float] = {
    "s": 1.0,
    "ms": MS_PER_SECOND,
    "us": US_PER_SECOND,
    "ns": NS_PER_SECOND,
}


def _extract_parquet_timestamps(column: pa.ChunkedArray) -> list[Any]:
    if pa.types.is_timestamp(column.type):
        divisor = TIMESTAMP_UNIT_DIVISORS[column.type.unit]
        ticks = column.cast(pa.int64()).to_pylist()
        return [
            None if tick is None else datetime.fromtimestamp(tick / divisor, tz=UTC)
            for tick in ticks
        ]
    return column.to_pylist()


def _epoch_to_utc(value: float) -> datetime:
    abs_val = abs(value)
    if abs_val >= EPOCH_NS_THRESHOLD:
        seconds = value / NS_PER_SECOND
    elif abs_val >= EPOCH_US_THRESHOLD:
        seconds = value / US_PER_SECOND
    elif abs_val >= EPOCH_MS_THRESHOLD:
        seconds = value / MS_PER_SECOND
    else:
        seconds = value
    return datetime.fromtimestamp(seconds, tz=UTC)


def _parse_timestamp(value: Any, row_index: int) -> datetime:
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return _epoch_to_utc(float(value))

    if isinstance(value, str):
        text = value.strip()
        if not text:
            raise ValueError(f"Row {row_index}: empty timestamp value")
        try:
            numeric = float(text)
        except ValueError:
            numeric = None
        if numeric is not None:
            return _epoch_to_utc(numeric)
        try:
            parsed = datetime.fromisoformat(text)
        except ValueError as exc:
            raise ValueError(f"Row {row_index}: invalid timestamp {value!r}") from exc
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=UTC)
        return parsed.astimezone(UTC)

    raise ValueError(f"Row {row_index}: unsupported timestamp type {type(value).__name__}")


def _parse_float(value: Any, field: str, row_index: int) -> float:
    if value is None or isinstance(value, bool):
        raise ValueError(f"Row {row_index}: invalid {field} value {value!r}")
    try:
        return float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Row {row_index}: invalid {field} value {value!r}") from exc


def _resolve_column_map(fieldnames: list[str]) -> dict[str, str]:
    normalized = {name.strip().lower(): name for name in fieldnames}
    resolved: dict[str, str] = {}

    for alias in TIME_COLUMN_ALIASES:
        if alias in normalized:
            resolved["timestamp"] = normalized[alias]
            break

    for col in OHLCV_COLUMNS:
        if col == "timestamp":
            continue
        if col in normalized:
            resolved[col] = normalized[col]

    missing = [col for col in OHLCV_COLUMNS if col not in resolved]
    if missing:
        raise ValueError(f"Missing required OHLCV columns: {', '.join(missing)}")
    return resolved


def load_csv(
    path: str | Path,
    *,
    symbol: str | None = None,
    timeframe: str | None = None,
    validate: bool = True,
    expected_interval: timedelta | None = None,
    check_gaps: bool = True,
) -> OHLCVSeries:
    """Load an OHLCV series from a CSV file.

    Args:
        path: Path to the CSV file.
        symbol: Optional ticker symbol metadata.
        timeframe: Optional timeframe label (e.g. ``"5m"``).
        validate: Whether to run ``validate_ohlcv`` before returning.
        expected_interval: Optional expected bar spacing passed to validation.
        check_gaps: Whether validation flags missing candle gaps.

    Returns:
        An immutable ``OHLCVSeries`` containing parsed candles.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"OHLCV file not found: {file_path}")

    with file_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError(f"CSV file has no header row: {file_path}")
        col_map = _resolve_column_map(list(reader.fieldnames))

        candles: list[Candle] = []
        for idx, row in enumerate(reader):
            candles.append(
                Candle(
                    timestamp=_parse_timestamp(row[col_map["timestamp"]], idx),
                    open=_parse_float(row[col_map["open"]], "open", idx),
                    high=_parse_float(row[col_map["high"]], "high", idx),
                    low=_parse_float(row[col_map["low"]], "low", idx),
                    close=_parse_float(row[col_map["close"]], "close", idx),
                    volume=_parse_float(row[col_map["volume"]], "volume", idx),
                )
            )

    series = OHLCVSeries(candles=tuple(candles), symbol=symbol, timeframe=timeframe)
    if validate:
        return validate_ohlcv(series, expected_interval=expected_interval, check_gaps=check_gaps)
    return series


def load_parquet(
    path: str | Path,
    *,
    symbol: str | None = None,
    timeframe: str | None = None,
    validate: bool = True,
    expected_interval: timedelta | None = None,
    check_gaps: bool = True,
) -> OHLCVSeries:
    """Load an OHLCV series from a Parquet file.

    Args:
        path: Path to the Parquet file.
        symbol: Optional ticker symbol metadata.
        timeframe: Optional timeframe label (e.g. ``"5m"``).
        validate: Whether to run ``validate_ohlcv`` before returning.
        expected_interval: Optional expected bar spacing passed to validation.
        check_gaps: Whether validation flags missing candle gaps.

    Returns:
        An immutable ``OHLCVSeries`` containing parsed candles.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"OHLCV file not found: {file_path}")

    table = pq.read_table(file_path)
    col_map = _resolve_column_map(list(table.column_names))

    ts_col = _extract_parquet_timestamps(table.column(col_map["timestamp"]))
    open_col = table.column(col_map["open"]).to_pylist()
    high_col = table.column(col_map["high"]).to_pylist()
    low_col = table.column(col_map["low"]).to_pylist()
    close_col = table.column(col_map["close"]).to_pylist()
    vol_col = table.column(col_map["volume"]).to_pylist()

    candles = tuple(
        Candle(
            timestamp=_parse_timestamp(ts_col[idx], idx),
            open=_parse_float(open_col[idx], "open", idx),
            high=_parse_float(high_col[idx], "high", idx),
            low=_parse_float(low_col[idx], "low", idx),
            close=_parse_float(close_col[idx], "close", idx),
            volume=_parse_float(vol_col[idx], "volume", idx),
        )
        for idx in range(table.num_rows)
    )

    series = OHLCVSeries(candles=candles, symbol=symbol, timeframe=timeframe)
    if validate:
        return validate_ohlcv(series, expected_interval=expected_interval, check_gaps=check_gaps)
    return series


def load_ohlcv(
    path: str | Path,
    *,
    symbol: str | None = None,
    timeframe: str | None = None,
    validate: bool = True,
    expected_interval: timedelta | None = None,
    check_gaps: bool = True,
) -> OHLCVSeries:
    """Load an OHLCV series from CSV or Parquet based on file extension.

    Args:
        path: Path to a ``.csv``, ``.parquet``, or ``.pq`` file.
        symbol: Optional ticker symbol metadata.
        timeframe: Optional timeframe label.
        validate: Whether to run ``validate_ohlcv`` before returning.
        expected_interval: Optional expected bar spacing passed to validation.
        check_gaps: Whether validation flags missing candle gaps.

    Returns:
        An immutable ``OHLCVSeries`` containing parsed candles.
    """
    file_path = Path(path)
    if not file_path.is_file():
        raise FileNotFoundError(f"OHLCV file not found: {file_path}")

    ext = file_path.suffix.lower()
    if ext in CSV_EXTENSIONS:
        return load_csv(
            file_path,
            symbol=symbol,
            timeframe=timeframe,
            validate=validate,
            expected_interval=expected_interval,
            check_gaps=check_gaps,
        )
    if ext in PARQUET_EXTENSIONS:
        return load_parquet(
            file_path,
            symbol=symbol,
            timeframe=timeframe,
            validate=validate,
            expected_interval=expected_interval,
            check_gaps=check_gaps,
        )

    raise ValueError(f"Unsupported OHLCV file format: {ext!r} (expected .csv or .parquet)")


__all__ = ["load_csv", "load_ohlcv", "load_parquet"]
