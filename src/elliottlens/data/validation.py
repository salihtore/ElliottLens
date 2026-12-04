"""Pure validation routines for OHLCV time series."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from datetime import timedelta

from elliottlens.data.schema import Candle, OHLCVSeries

TIMEFRAME_RE = re.compile(r"^(\d+)([smhdw])$")
TIMEFRAME_UNIT_SECONDS: dict[str, int] = {
    "s": 1,
    "m": 60,
    "h": 3600,
    "d": 86400,
    "w": 604800,
}
MIN_BARS_FOR_INFERRED_STEP: int = 3


@dataclass(frozen=True, slots=True)
class DataIssue:
    """Single data-integrity problem detected in an OHLCV series."""

    code: str
    index: int | None
    message: str

    def __str__(self) -> str:
        prefix = f"[{self.code}]"
        if self.index is not None:
            return f"{prefix} bar {self.index}: {self.message}"
        return f"{prefix} {self.message}"


class OHLCVValidationError(ValueError):
    """Raised when an OHLCV series fails integrity validation."""

    def __init__(self, issues: tuple[DataIssue, ...]) -> None:
        self.issues = issues
        summary = "; ".join(str(issue) for issue in issues)
        super().__init__(f"OHLCV validation failed ({len(issues)} issue(s)): {summary}")


def _parse_timeframe(timeframe: str | None) -> timedelta | None:
    if not timeframe:
        return None
    match = TIMEFRAME_RE.match(timeframe.strip().lower())
    if not match:
        return None
    count = int(match.group(1))
    unit_seconds = TIMEFRAME_UNIT_SECONDS[match.group(2)]
    if count <= 0:
        return None
    return timedelta(seconds=count * unit_seconds)


def _validate_candle_values(candle: Candle, index: int, issues: list[DataIssue]) -> None:
    numeric_fields = (
        ("open", candle.open),
        ("high", candle.high),
        ("low", candle.low),
        ("close", candle.close),
        ("volume", candle.volume),
    )
    non_finite = [name for name, val in numeric_fields if not math.isfinite(val)]
    if non_finite:
        issues.append(
            DataIssue(
                code="NON_FINITE",
                index=index,
                message=f"non-finite value(s) in {', '.join(non_finite)}",
            )
        )
        return

    if candle.volume < 0:
        issues.append(
            DataIssue(
                code="NEGATIVE_VOLUME",
                index=index,
                message=f"volume must be >= 0, got {candle.volume}",
            )
        )

    if min(candle.open, candle.high, candle.low, candle.close) < 0:
        issues.append(
            DataIssue(
                code="NEGATIVE_PRICE",
                index=index,
                message="OHLC prices must be >= 0",
            )
        )

    upper_bound = max(candle.open, candle.close, candle.low)
    if candle.high < upper_bound:
        issues.append(
            DataIssue(
                code="INVALID_HIGH",
                index=index,
                message=f"high ({candle.high}) < max(open, close, low) ({upper_bound})",
            )
        )

    lower_bound = min(candle.open, candle.close, candle.high)
    if candle.low > lower_bound:
        issues.append(
            DataIssue(
                code="INVALID_LOW",
                index=index,
                message=f"low ({candle.low}) > min(open, close, high) ({lower_bound})",
            )
        )


def validate_ohlcv(
    series: OHLCVSeries,
    *,
    expected_interval: timedelta | None = None,
    check_gaps: bool = True,
) -> OHLCVSeries:
    """Validate an OHLCV series for ordering, duplicates, gaps, and bar consistency.

    Args:
        series: Immutable OHLCV series to validate.
        expected_interval: Expected spacing between consecutive candles. If omitted,
            derived from ``series.timeframe`` when parseable, or inferred from the
            minimum positive delta when the series has at least 3 candles.
        check_gaps: Whether to flag missing candles / irregular spacing.

    Returns:
        The input ``series`` unchanged if valid.

    Raises:
        OHLCVValidationError: If one or more integrity issues are found.
    """
    issues: list[DataIssue] = []

    if len(series) == 0:
        issues.append(DataIssue(code="EMPTY_SERIES", index=None, message="OHLCV series is empty"))
        raise OHLCVValidationError(tuple(issues))

    candles = series.candles
    for idx, candle in enumerate(candles):
        _validate_candle_values(candle, idx, issues)

    positive_deltas: list[tuple[int, timedelta]] = []
    for idx in range(1, len(candles)):
        prev_ts = candles[idx - 1].timestamp
        curr_ts = candles[idx].timestamp
        delta = curr_ts - prev_ts
        if delta == timedelta(0):
            issues.append(
                DataIssue(
                    code="DUPLICATE_TIMESTAMP",
                    index=idx,
                    message=f"duplicate timestamp {curr_ts.isoformat()}",
                )
            )
        elif delta < timedelta(0):
            issues.append(
                DataIssue(
                    code="OUT_OF_ORDER",
                    index=idx,
                    message=(
                        f"timestamp {curr_ts.isoformat()} is out of order "
                        f"after {prev_ts.isoformat()}"
                    ),
                )
            )
        else:
            positive_deltas.append((idx, delta))

    if check_gaps and positive_deltas:
        step = expected_interval or _parse_timeframe(series.timeframe)
        if step is None and len(candles) >= MIN_BARS_FOR_INFERRED_STEP:
            step = min(delta for _, delta in positive_deltas)

        if step is not None:
            if step <= timedelta(0):
                raise ValueError("expected_interval must be positive")
            for idx, delta in positive_deltas:
                if delta > step:
                    missing = int(delta // step) - 1
                    issues.append(
                        DataIssue(
                            code="MISSING_CANDLE",
                            index=idx,
                            message=(
                                f"missing candle gap of {delta} (expected {step}, "
                                f"~{max(missing, 1)} missing bar(s)) between "
                                f"{candles[idx - 1].timestamp.isoformat()} and "
                                f"{candles[idx].timestamp.isoformat()}"
                            ),
                        )
                    )
                elif delta < step:
                    issues.append(
                        DataIssue(
                            code="IRREGULAR_INTERVAL",
                            index=idx,
                            message=(
                                f"interval {delta} is shorter than expected {step} "
                                f"at {candles[idx].timestamp.isoformat()}"
                            ),
                        )
                    )

    if issues:
        raise OHLCVValidationError(tuple(issues))

    return series


__all__ = ["DataIssue", "OHLCVValidationError", "validate_ohlcv"]
