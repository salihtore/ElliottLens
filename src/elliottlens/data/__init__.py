"""Data layer: OHLCV schema, loaders, validation, and synthetic generator."""

from __future__ import annotations

from elliottlens.data.loader import load_csv, load_ohlcv, load_parquet
from elliottlens.data.schema import OHLCV_COLUMNS, Candle, OHLCVSeries
from elliottlens.data.synthetic import (
    KnownPivot,
    PivotKind,
    SyntheticDataset,
    generate_synthetic_ohlcv,
)
from elliottlens.data.validation import DataIssue, OHLCVValidationError, validate_ohlcv

__all__ = [
    "OHLCV_COLUMNS",
    "Candle",
    "DataIssue",
    "KnownPivot",
    "OHLCVSeries",
    "OHLCVValidationError",
    "PivotKind",
    "SyntheticDataset",
    "generate_synthetic_ohlcv",
    "load_csv",
    "load_ohlcv",
    "load_parquet",
    "validate_ohlcv",
]
