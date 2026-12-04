"""Immutable OHLCV data schema types."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from typing import overload

OHLCV_COLUMNS: tuple[str, ...] = ("timestamp", "open", "high", "low", "close", "volume")


@dataclass(frozen=True, slots=True)
class Candle:
    """Single OHLCV candlestick bar with a UTC-aware timestamp."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True, slots=True)
class OHLCVSeries:
    """Immutable ordered collection of OHLCV candles."""

    candles: tuple[Candle, ...]
    symbol: str | None = None
    timeframe: str | None = None

    def __len__(self) -> int:
        return len(self.candles)

    def __iter__(self) -> Iterator[Candle]:
        return iter(self.candles)

    @overload
    def __getitem__(self, index: int) -> Candle: ...

    @overload
    def __getitem__(self, index: slice) -> tuple[Candle, ...]: ...

    def __getitem__(self, index: int | slice) -> Candle | tuple[Candle, ...]:
        return self.candles[index]

    @property
    def timestamps(self) -> tuple[datetime, ...]:
        """Return candle timestamps in order."""
        return tuple(c.timestamp for c in self.candles)

    @property
    def opens(self) -> tuple[float, ...]:
        """Return open prices in order."""
        return tuple(c.open for c in self.candles)

    @property
    def highs(self) -> tuple[float, ...]:
        """Return high prices (upper wicks) in order."""
        return tuple(c.high for c in self.candles)

    @property
    def lows(self) -> tuple[float, ...]:
        """Return low prices (lower wicks) in order."""
        return tuple(c.low for c in self.candles)

    @property
    def closes(self) -> tuple[float, ...]:
        """Return close prices in order."""
        return tuple(c.close for c in self.candles)

    @property
    def volumes(self) -> tuple[float, ...]:
        """Return bar volumes in order."""
        return tuple(c.volume for c in self.candles)


__all__ = ["OHLCV_COLUMNS", "Candle", "OHLCVSeries"]
