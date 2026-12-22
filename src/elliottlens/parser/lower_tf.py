"""R-FRC-5: verify legs with lower timeframe candles (P25.2).

A leg that none of the R-FRC-4 scales verifies (or that R-PIV-6 blocks there) is verified on
the candles of one lower timeframe, when they are given:

- the lower interval is a proper divisor of the analyzed interval (one lower timeframe only);
- the leg's ends are, inside each end bar, the lower candle holding the bar's extreme (H: the
  highest high, L: the lowest low); on an equal extreme the earliest candle;
- the interior is verified between those two candles with the R-FRC-4 numbers (N/2, N/4,
  rounded down, at least 2; N = count scale) in lower candle units: 5 inside a 5-wave leg,
  3 inside a 3-wave leg;
- P28 (human decision 2026-12-10, recorded in ``PROGRESS.md``; the rule text is unchanged):
  the two end candles are pivots of every lower scale by definition (``anchored_level``),
  also where they are no N-candle extreme (e.g. at the edge of the lower data). An interior
  pivot of an end's kind next to it that is not more extreme than the end is dropped (R-PIV-3:
  the extreme one is kept); one more extreme leaves the leg unverified on that scale;
- the verified leg carries ``verified_timeframe`` and ``verified_scale``; degree and labels
  do not change;
- R-PIV-6: for a bar that is both a high and a low pivot (outside bar), the block is lifted
  only when the lower candles order its high and low; when they share a lower candle the
  block stays, and when their order contradicts the leg the leg is not verified;
- without lower candles, or when the lower candles do not verify the leg, R-FRC-3 holds.

The lower candles must be consistent with the analyzed ones: every analyzed bar that has
lower candles has its high equal to their highest high and its low equal to their lowest
low. P27.2: a difference of at most ``LOWER_TICK_TOLERANCE`` price tick is accepted as data
rounding and reported as a ``LOWER_CANDLES_TICK`` warning; more is the
``LOWER_CANDLES_INCONSISTENT`` error. This is a data consistency check of the input, not an
Elliott rule: prices are still measured on the analyzed wicks without tolerance (R-MEAS-1).
The tick is ``price_tick``: one unit of the finest decimal place among the prices (trailing
zeros dropped). Everything here is pure and deterministic.
"""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal

from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.data.validation import TIMEFRAME_UNIT_SECONDS
from elliottlens.parser.near_miss import LegDiagnosis, diagnose_leg
from elliottlens.parser.recursive import (
    DEFAULT_MAX_COUNTS_PER_SPAN,
    DEFAULT_MAX_DEPTH,
    RecursiveParser,
    WaveNode,
    same_bar_high_low_bars,
)
from elliottlens.parser.wave_end_report import tree_pivots, wave_end_warnings
from elliottlens.pivots.multiscale import (
    MIN_FINE_SCALE,
    extract_multiscale_pivots,
    fine_verification_scales,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import StructureKind, WavePosition
from elliottlens.validators.wave_ends import WaveEndWarning, Wicks

#: Error codes of ``LowerTimeframeError`` (API: 422 with this code).
LOWER_INTERVAL_INVALID = "LOWER_INTERVAL_INVALID"
LOWER_INTERVAL_NOT_DIVISOR = "LOWER_INTERVAL_NOT_DIVISOR"
LOWER_CANDLES_MISALIGNED = "LOWER_CANDLES_MISALIGNED"
LOWER_CANDLES_INCONSISTENT = "LOWER_CANDLES_INCONSISTENT"
#: Warning code (P27.2): a bar's high/low is within one tick of its lower candles' extreme.
LOWER_CANDLES_TICK = "LOWER_CANDLES_TICK"
#: P27.2 data consistency tolerance in price ticks (not an Elliott rule; human decision at
#: the P26 gate). A larger difference stays ``LOWER_CANDLES_INCONSISTENT``.
LOWER_TICK_TOLERANCE = 1

# Case-sensitive on purpose, like the session intervals: "1M" (month) is not supported.
INTERVAL_RE = re.compile(r"^([1-9]\d*)([smhdw])$")


class LowerTimeframeError(ValueError):
    """Lower timeframe candles that R-FRC-5 cannot use; ``code`` is machine readable."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = f"R-FRC-5: {message}"
        super().__init__(self.message)


def interval_duration(interval: str | None) -> timedelta | None:
    """``"5m"``, ``"1h"``... as a duration; ``None`` for anything else."""
    if interval is None:
        return None
    match = INTERVAL_RE.match(interval)
    if match is None:
        return None
    return timedelta(seconds=int(match.group(1)) * TIMEFRAME_UNIT_SECONDS[match.group(2)])


@dataclass(frozen=True, slots=True)
class LowerTimeframeInput:
    """Validated lower timeframe candles as given (before alignment, R-FRC-5)."""

    series: OHLCVSeries
    interval: str


@dataclass(frozen=True, slots=True)
class TickMismatch:
    """A bar whose high or low is within the tick tolerance of its lower extreme (P27.2).

    Attributes:
        bar: Analyzed bar index.
        timestamp: Its open time.
        side: ``"high"`` or ``"low"``.
        price: The bar's high/low.
        lower_price: Its lower candles' highest high / lowest low.
        tick: The price tick (``price_tick``).
        interval: Lower interval.
    """

    bar: int
    timestamp: datetime
    side: Literal["high", "low"]
    price: float
    lower_price: float
    tick: Decimal
    interval: str

    @property
    def code(self) -> str:
        """``LOWER_CANDLES_TICK``."""
        return LOWER_CANDLES_TICK

    @property
    def message(self) -> str:
        """Human readable warning (R-FRC-5 input check)."""
        return (
            f"R-FRC-5: bar {self.bar} ({self.timestamp.isoformat()}): {self.side} "
            f"{self.price} but its {self.interval} candles reach {self.lower_price}; "
            f"1 tick ({self.tick}) apart, accepted as data rounding (data consistency check, "
            "not an Elliott rule)"
        )


@dataclass(frozen=True, slots=True)
class LowerCheck:
    """Lower candles checked against the analyzed ones (P27.2, ``check_lower_candles``).

    Attributes:
        candles: Lower candles inside the analyzed bars, in time order.
        bar_ranges: Per analyzed bar, the ``[start, stop)`` range of its lower candles.
        tick: The price tick used.
        tick_mismatches: Bars within the tolerance but not equal (warnings), in bar order.
    """

    candles: tuple[Candle, ...]
    bar_ranges: tuple[tuple[int, int], ...]
    tick: Decimal
    tick_mismatches: tuple[TickMismatch, ...]


def _decimal(price: float) -> Decimal:
    """``price`` as its shortest decimal text (``repr``), exactly."""
    return Decimal(repr(price))


def _decimal_places(price: float) -> int:
    exponent = _decimal(price).normalize().as_tuple().exponent
    return max(0, -exponent) if isinstance(exponent, int) else 0


def price_tick(*series: OHLCVSeries) -> Decimal:
    """One unit of the finest decimal place among the open/high/low/close prices (P27.2).

    Decimal places are counted with trailing zeros dropped (a CSV's ``5.41000000`` has 2), so
    the tick is the price step the data actually uses. Without any fractional price it is 1.
    """
    prices = {p for s in series for c in s.candles for p in (c.open, c.high, c.low, c.close)}
    places = max(map(_decimal_places, prices), default=0)
    return Decimal(1).scaleb(-places)


@dataclass(frozen=True, slots=True)
class LowerTimeframe:
    """Lower timeframe candles aligned to the analyzed candles (R-FRC-5).

    Attributes:
        interval: Lower interval (e.g. ``"1m"``).
        candles: Lower candles inside the analyzed bars, in time order (their own index space).
        bar_ranges: Per analyzed bar, the ``[start, stop)`` range of its lower candles
            (empty when the bar has none).
        scales: R-FRC-4 numbers in lower candle units, coarsest first (N/2, N/4, ...).
        levels: Lower pivots of each scale, in the order of ``scales``.
        tick_mismatches: P27.2 one-tick warnings (information only; not in ``signature``).
    """

    interval: str
    candles: tuple[Candle, ...]
    bar_ranges: tuple[tuple[int, int], ...]
    scales: tuple[int, ...]
    levels: tuple[tuple[Pivot, ...], ...]
    tick_mismatches: tuple[TickMismatch, ...] = ()

    @property
    def signature(self) -> tuple[object, ...]:
        """Everything of the lower data the structural analysis reads (P20.2 equality)."""
        return (self.interval, self.candles, self.bar_ranges, self.scales, self.levels)

    def structural(self, last_bar: int) -> LowerTimeframe:
        """The lower data up to analyzed bar ``last_bar`` (the last count pivot, P20.2).

        Every leg ends at a count pivot, so R-FRC-5 reads only the lower candles and pivots of
        bars up to the last count pivot; later lower candles are dropped here so a full and an
        incremental analysis read the same lower data.
        """
        stop = self.bar_ranges[last_bar][1] if 0 <= last_bar < len(self.bar_ranges) else 0
        return LowerTimeframe(
            self.interval,
            self.candles[:stop],
            self.bar_ranges[: max(last_bar + 1, 0)],
            self.scales,
            tuple(tuple(p for p in level if p.index < stop) for level in self.levels),
            tuple(m for m in self.tick_mismatches if m.bar <= last_bar),
        )


def check_intervals(
    upper_interval: str | None, lower_interval: str
) -> tuple[timedelta, timedelta]:
    """Durations of both intervals; the lower one must properly divide the analyzed one.

    Raises:
        LowerTimeframeError: ``LOWER_INTERVAL_INVALID`` or ``LOWER_INTERVAL_NOT_DIVISOR``.
    """
    upper = interval_duration(upper_interval)
    lower = interval_duration(lower_interval)
    if lower is None:
        raise LowerTimeframeError(
            LOWER_INTERVAL_INVALID,
            f"lower interval {lower_interval!r} is not <count><s|m|h|d|w> (e.g. 1m, 15m)",
        )
    if upper is None:
        raise LowerTimeframeError(
            LOWER_INTERVAL_INVALID,
            f"analyzed timeframe {upper_interval!r} is not <count><s|m|h|d|w>; lower candles "
            "need it to be known",
        )
    if lower >= upper or upper % lower != timedelta(0):
        raise LowerTimeframeError(
            LOWER_INTERVAL_NOT_DIVISOR,
            f"lower interval {lower_interval} is not a proper divisor of the analyzed "
            f"timeframe {upper_interval}",
        )
    return upper, lower


def align_lower_timeframe(
    upper: OHLCVSeries,
    lower: OHLCVSeries,
    lower_interval: str,
    *,
    base_scale: int,
    range_analysis: bool = False,
) -> LowerTimeframe:
    """Align validated ``lower`` candles to the analyzed ``upper`` candles (R-FRC-5).

    Lower candles outside the analyzed bars (before the first, after the last, or in a gap)
    are ignored. Analyzed bars may have no lower candle (partial lower data); a leg touching
    such a bar is not verified on the lower timeframe.

    Args:
        upper: Analyzed candles; ``upper.timeframe`` is their interval.
        lower: Lower candles (validated: sorted, no duplicate).
        lower_interval: Interval of ``lower``.
        base_scale: Count scale N; the lower scales are its R-FRC-4 numbers.
        range_analysis: P36: with N = 2 the lower scale is 2 (R-FRC-5: N/2, at least 2).
            Elsewhere N = 2 has no lower scale, as before P36.

    Raises:
        LowerTimeframeError: ``LOWER_INTERVAL_INVALID``, ``LOWER_INTERVAL_NOT_DIVISOR``,
            ``LOWER_CANDLES_MISALIGNED`` (a lower candle not on the lower grid of its bar or
            crossing a bar boundary) or ``LOWER_CANDLES_INCONSISTENT`` (a bar's high/low is
            more than ``LOWER_TICK_TOLERANCE`` tick from its lower candles' extreme; within
            it, the bar is in ``tick_mismatches``).
    """
    check = check_lower_candles(upper, lower, lower_interval)
    kept, ranges = check.candles, check.bar_ranges
    scales = tuple(sorted(fine_verification_scales(base_scale), reverse=True))
    if range_analysis and not scales:
        scales = (MIN_FINE_SCALE,)
    levels: tuple[tuple[Pivot, ...], ...] = ()
    if scales and kept:
        hierarchy = extract_multiscale_pivots(
            OHLCVSeries(candles=kept, symbol=upper.symbol, timeframe=lower_interval),
            tuple(sorted(scales)),
        )
        levels = tuple(hierarchy.at_scale(scale) for scale in scales)
    return LowerTimeframe(
        lower_interval, kept, ranges, scales, levels, check.tick_mismatches
    )


def align_candles(
    upper: OHLCVSeries, lower: OHLCVSeries, lower_interval: str
) -> tuple[tuple[Candle, ...], tuple[tuple[int, int], ...]]:
    """The lower candles inside the analyzed bars and each bar's range of them (R-FRC-5).

    The consistency check is ``check_lower_candles`` (one-tick tolerance, P27.2).

    Raises:
        LowerTimeframeError: see ``align_lower_timeframe`` (every code but the pivots).
    """
    check = check_lower_candles(upper, lower, lower_interval)
    return check.candles, check.bar_ranges


def check_lower_candles(
    upper: OHLCVSeries, lower: OHLCVSeries, lower_interval: str | None = None
) -> LowerCheck:
    """Align ``lower`` to ``upper`` and check their consistency (R-FRC-5 input, P27.2).

    The one check the engine, the label import and ``/labels/check`` share. Every analyzed
    bar with lower candles must have its high/low within ``LOWER_TICK_TOLERANCE`` tick
    (``price_tick`` of both series) of its lower candles' highest high / lowest low; a
    non-zero difference within it is a ``TickMismatch`` (warning). ``lower_interval``
    defaults to ``lower.timeframe``.

    Raises:
        LowerTimeframeError: ``LOWER_INTERVAL_*``, ``LOWER_CANDLES_MISALIGNED`` or
            ``LOWER_CANDLES_INCONSISTENT`` (more than the tolerance).
    """
    if lower_interval is None:
        lower_interval = lower.timeframe
    upper_step, lower_step = check_intervals(upper.timeframe, lower_interval)
    starts = [c.timestamp for c in upper.candles]
    kept: list[Candle] = []
    owner: list[int] = []
    for candle in lower.candles:
        bar = bisect_right(starts, candle.timestamp) - 1
        if bar < 0 or candle.timestamp >= starts[bar] + upper_step:
            continue
        offset = candle.timestamp - starts[bar]
        if offset % lower_step != timedelta(0) or offset + lower_step > upper_step:
            raise LowerTimeframeError(
                LOWER_CANDLES_MISALIGNED,
                f"lower candle at {candle.timestamp.isoformat()} is not aligned to the "
                f"{lower_interval} grid of bar {bar} ({starts[bar].isoformat()})",
            )
        kept.append(candle)
        owner.append(bar)

    ranges: list[tuple[int, int]] = []
    mismatches: list[TickMismatch] = []
    tick: Decimal | None = None  # computed on the first difference only (exact data: never)
    position = 0
    for bar, candle in enumerate(upper.candles):
        begin = position
        while position < len(owner) and owner[position] == bar:
            position += 1
        ranges.append((begin, position))
        if begin == position:
            continue
        chunk = kept[begin:position]
        high = max(c.high for c in chunk)
        low = min(c.low for c in chunk)
        sides: tuple[tuple[Literal["high", "low"], float, float], ...] = (
            ("high", candle.high, high),
            ("low", candle.low, low),
        )
        for side, price, lower_price in sides:
            if price == lower_price:
                continue
            if tick is None:
                tick = price_tick(upper, lower)
            difference = abs(_decimal(price) - _decimal(lower_price))
            if difference > tick * LOWER_TICK_TOLERANCE:
                raise LowerTimeframeError(
                    LOWER_CANDLES_INCONSISTENT,
                    f"bar {bar} ({candle.timestamp.isoformat()}): high/low {candle.high}/"
                    f"{candle.low} but its {lower_interval} candles reach {high}/{low} "
                    f"({side} differs by {difference}, more than {LOWER_TICK_TOLERANCE} "
                    f"tick = {tick})",
                )
            mismatches.append(
                TickMismatch(bar, candle.timestamp, side, price, lower_price, tick, lower_interval)
            )
    if tick is None:
        tick = price_tick(upper, lower)
    return LowerCheck(tuple(kept), tuple(ranges), tick, tuple(mismatches))


def _extreme(candles: Sequence[Candle], begin: int, stop: int, kind: str) -> int:
    """Earliest lower candle in ``[begin, stop)`` holding the H (highest high) or L extreme."""
    if kind == "H":
        best = max(candles[i].high for i in range(begin, stop))
        return next(i for i in range(begin, stop) if candles[i].high == best)
    best = min(candles[i].low for i in range(begin, stop))
    return next(i for i in range(begin, stop) if candles[i].low == best)


def leg_lower_candle_count(
    candles: Sequence[Candle],
    bar_ranges: Sequence[tuple[int, int]],
    *,
    start_bar: int,
    start_kind: str,
    end_bar: int,
    end_kind: str,
) -> int | None:
    """Lower candles of the leg ``start_bar -> end_bar``, both end candles included.

    The ends are the R-FRC-5 lower ends: inside each end bar, the earliest lower candle holding
    the bar's extreme of the pivot kind. ``None`` when a bar of the leg has no lower candle
    (the leg cannot be measured on the lower timeframe).
    """
    bars = range(start_bar, end_bar + 1)
    if not bars or any(bar >= len(bar_ranges) for bar in bars):
        return None
    if any(bar_ranges[bar][0] == bar_ranges[bar][1] for bar in bars):
        return None
    first = _extreme(candles, *bar_ranges[start_bar], start_kind)
    last = _extreme(candles, *bar_ranges[end_bar], end_kind)
    return last - first + 1


VerifyKey = tuple[int, int, str, str, int, WavePosition | None]


@dataclass(frozen=True, slots=True)
class LowerLegDiagnosis:
    """R-FRC-5 verification of one leg explained (P28.2; reporting only).

    Attributes:
        interval: Lower interval.
        verified: Whether ``verify`` verified the leg.
        reason: ``verify``'s reason when not verified: R-FRC-5 (no lower candle for a bar of
            the leg; the lower data was not tried), R-PIV-6, R-PIV-3 (every scale has a pivot
            beyond an end, P28) or R-FRC-3 (no verified 3/5 parse); ``None`` when verified.
        end_beyond_scales: Lower scales left out because a pivot next to an end goes beyond
            it (R-PIV-3, P28).
        diagnosis: ``diagnose_leg`` on the other (anchored) lower scales, in lower candle
            indices; ``None`` when the leg was not parsed (``reason`` R-FRC-5/R-PIV-6/R-PIV-3).
    """

    interval: str
    verified: bool
    reason: Violation | None
    end_beyond_scales: tuple[int, ...]
    diagnosis: LegDiagnosis | None

    @property
    def tried(self) -> bool:
        """Whether the lower candles cover the leg (the lower data was tried)."""
        return self.reason is None or self.reason.rule_id is not RuleId.R_FRC_5


@dataclass(frozen=True, slots=True)
class _LowerLeg:
    """One leg ready to be verified: its lower ends and a parser prepared on its lower scales."""

    parser: RecursiveParser
    start: Pivot
    end: Pivot


@dataclass(slots=True)
class LowerTimeframeVerifier:
    """R-FRC-5 verifier shared by a parser chain (``RecursiveParser(lower_verifier=...)``).

    Attributes:
        lower: Aligned lower timeframe.
        outside_bars: Analyzed bars that are both a high and a low pivot on a scale of the
            analysis (R-PIV-6 scope).
        max_depth: Parser depth budget of the lower parse.
        max_counts_per_span: Parser bound per structure and span.
        wave_ends: R-UC-5 on the lower candles for every five-wave leg found there, the
            verified leg itself included.
        note_wave_ends: R-DEC-8 (fallback search, ``wave_ends`` off): a leg is verified as
            without R-UC-5 and carries its breaches (``WaveNode.lower_wave_ends``).
        every_leg: Range analysis (P54): the three-wave and unseen legs hold R-UC-5 there in both
            searches; ``note_wave_ends`` then forgives only the fives that are seen.
    """

    lower: LowerTimeframe
    outside_bars: frozenset[int] = frozenset()
    max_depth: int = DEFAULT_MAX_DEPTH
    max_counts_per_span: int = DEFAULT_MAX_COUNTS_PER_SPAN
    wave_ends: bool = False
    note_wave_ends: bool = False
    every_leg: bool = False
    _noted: Wicks | None = field(init=False, default=None, repr=False)
    _wicks: Wicks | None = field(init=False, default=None, repr=False)
    _memo: dict[VerifyKey, tuple[tuple[WaveNode, ...], Violation | None]] = field(
        default_factory=dict
    )
    # P43: a leg is asked for several depths and wave positions; its lower pivots and the
    # parser's memo are the same for all of them.
    _legs: dict[tuple[int, int, str, str], _LowerLeg | Violation] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """Read the lower wicks once (shared by every leg's parser)."""
        if self.wave_ends or self.every_leg:
            self._wicks = Wicks.of(
                self.lower.candles, every_leg=self.every_leg, seen_fives=self.wave_ends
            )
        if self.note_wave_ends:
            self._noted = Wicks.of(self.lower.candles)

    def verify(
        self,
        start: Pivot,
        end: Pivot,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[tuple[WaveNode, ...], Violation | None]:
        """Verified parses of the leg ``start -> end`` on the lower candles, or the reason."""
        key = (start.index, end.index, start.kind, end.kind, remaining_depth, position)
        found = self._memo.get(key)
        if found is None:
            found = self._verify(start, end, remaining_depth, position)
            self._memo[key] = found
        return found

    def _prepare(
        self, start: Pivot, end: Pivot
    ) -> tuple[int, int, dict[int, tuple[Pivot, ...] | None]] | Violation:
        """The lower ends and each scale's anchored pivots of a leg, or why there are none.

        Shared by ``verify`` and ``diagnose``: no lower candle for a bar of the leg (R-FRC-5),
        an R-PIV-6 block, or every scale having a pivot beyond an end (R-PIV-3, P28).
        """
        lower = self.lower
        ranges = lower.bar_ranges
        if not lower.scales or any(
            ranges[bar][0] == ranges[bar][1] for bar in range(start.index, end.index + 1)
        ):
            return Violation(
                RuleId.R_FRC_5,
                f"R-FRC-5: no {lower.interval} candles for every bar of leg "
                f"{start.index}->{end.index} (R-FRC-3 holds)",
            )
        candles = lower.candles
        first = _extreme(candles, *ranges[start.index], start.kind)
        last = _extreme(candles, *ranges[end.index], end.kind)
        blocked = self._outside_bar_block(start, end, first, last)
        if blocked is not None:
            return blocked
        # P28: the ends are pivots of every lower scale; a scale with a same-kind pivot beyond
        # an end next to it does not verify the leg (R-PIV-3) and leaves the chain.
        anchored = {
            scale: anchored_level(
                _between(level, first, last),
                candles,
                start=(first, start.kind),
                end=(last, end.kind),
                scale=scale,
            )
            for scale, level in zip(lower.scales, lower.levels, strict=True)
        }
        if all(level is None for level in anchored.values()):
            return Violation(
                RuleId.R_PIV_3,
                f"R-PIV-3: R-FRC-5: on every {lower.interval} scale a lower pivot next to an "
                f"end of leg {start.index}->{end.index} goes beyond that end (R-FRC-3 holds)",
            )
        return first, last, anchored

    def inner_levels(
        self, start: Pivot, end: Pivot
    ) -> tuple[int, tuple[tuple[Pivot, ...], ...]] | Violation:
        """What the leg ``start -> end`` looks like on the lower candles (P37, reporting only).

        The number of lower candles between its ends and its anchored pivots on every usable
        lower scale; a violation when the lower data cannot be used for it (``_prepare``).
        """
        prepared = self._prepare(start, end)
        if isinstance(prepared, Violation):
            return prepared
        first, last, anchored = prepared
        return last - first + 1, tuple(v for v in anchored.values() if v is not None)

    def diagnose(
        self,
        start: Pivot,
        end: Pivot,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> LowerLegDiagnosis:
        """Why the leg ``start -> end`` is (not) verified on the lower candles (P28.2).

        Reporting only, like ``diagnose_leg`` (which it runs on the anchored lower scales,
        the coarsest usable one as the leg's scale): nothing here changes ``verify``.
        """
        nodes, reason = self.verify(start, end, remaining_depth, position)
        prepared = self._prepare(start, end)
        if isinstance(prepared, Violation):
            return LowerLegDiagnosis(self.lower.interval, bool(nodes), prepared, (), None)
        first, last, anchored = prepared
        usable = {scale: level for scale, level in anchored.items() if level is not None}
        blocked = tuple(scale for scale, level in anchored.items() if level is None)
        diagnosis = diagnose_leg(
            usable,
            start_bar=first,
            end_bar=last,
            scale=max(usable),
            remaining_depth=remaining_depth,
            wave_position=position,
        )
        return LowerLegDiagnosis(self.lower.interval, bool(nodes), reason, blocked, diagnosis)

    def _verify(
        self,
        start: Pivot,
        end: Pivot,
        remaining_depth: int,
        position: WavePosition | None,
    ) -> tuple[tuple[WaveNode, ...], Violation | None]:
        key = (start.index, end.index, start.kind, end.kind)
        leg = self._legs.get(key)
        if leg is None:
            leg = self._legs[key] = self._lower_leg(start, end)
        if isinstance(leg, Violation):
            return (), leg
        nodes = leg.parser.verify_leg(
            leg.start, leg.end, remaining_depth=remaining_depth, position=position
        )
        interval = self.lower.interval
        if not nodes:
            return (), Violation(
                RuleId.R_FRC_3,
                f"R-FRC-5: leg {start.index}->{end.index} is not verified on the "
                f"{interval} candles either (R-FRC-3 holds)",
            )
        lifted = [
            replace(
                _lifted(node, start, end, interval),
                lower_b_start=self._b_start(node),
                lower_wave_ends=self._breaches(node, leg),
            )
            for node in nodes
        ]
        # Two readings of a leg may look the same once lifted: the one with fewer breaches
        # first (nothing is noted outside the fallback search, so its order is unchanged).
        lifted.sort(key=lambda node: len(node.lower_wave_ends))
        return tuple(lifted), None

    def _bar_of(self, index: int) -> int:
        """The analyzed bar the lower candle ``index`` is in."""
        return bisect_right(self.lower.bar_ranges, index, key=lambda r: r[0]) - 1

    def _b_start(self, node: WaveNode) -> int | None:
        """The analyzed bar a flat's wave B starts in (R-UC-5 exceptions); ``None`` otherwise."""
        if node.structure not in (StructureKind.FLAT, StructureKind.CORRECTIVE):
            return None
        return self._bar_of(node.pivot_indices[1])

    def _breaches(self, node: WaveNode, leg: _LowerLeg) -> tuple[WaveEndWarning, ...]:
        """R-DEC-8: the R-UC-5 breaches of ``node`` on the lower candles (analyzed bars)."""
        if self._noted is None:
            return ()
        candles = self.lower.candles
        pivots = tree_pivots(node, candles, leg.start.kind)
        pivots.update({pivot.index: pivot for pivot in (leg.start, leg.end)})
        return tuple(
            replace(
                item,
                bar=self._bar_of(item.bar),
                extreme_bar=self._bar_of(item.extreme_bar),
                interval=self.lower.interval,
            )
            for item in wave_end_warnings(node, pivots, candles, self._noted)
        )

    def _lower_leg(self, start: Pivot, end: Pivot) -> _LowerLeg | Violation:
        """The leg ``start -> end`` on the lower candles, or why they cannot verify it."""
        prepared = self._prepare(start, end)
        if isinstance(prepared, Violation):
            return prepared
        first, last, anchored = prepared
        usable = tuple(level for level in anchored.values() if level is not None)
        parser = RecursiveParser(
            max_depth=self.max_depth,
            max_counts_per_span=self.max_counts_per_span,
            sub_scales=usable,
            wicks=self._wicks,
        )
        candles, scale = self.lower.candles, usable[0][0].scale
        ends = (
            _lower_pivot(start, first, candles, scale),
            _lower_pivot(end, last, candles, scale),
        )
        parser.prepare(ends)
        return _LowerLeg(parser, *ends)

    def _outside_bar_block(
        self, start: Pivot, end: Pivot, first: int, last: int
    ) -> Violation | None:
        """R-PIV-6 on the lower candles for the leg's outside bars (lifted, stays, contradicts)."""
        candles = self.lower.candles
        up = end.price > start.price
        for bar in range(start.index, end.index + 1):
            if bar not in self.outside_bars:
                continue
            begin, stop = self.lower.bar_ranges[bar]
            if _extreme(candles, begin, stop, "H") == _extreme(candles, begin, stop, "L"):
                return Violation(
                    RuleId.R_PIV_6,
                    f"R-PIV-6: bar {bar}'s high and low are in the same {self.lower.interval} "
                    "candle; the intra-bar order stays unknown (R-FRC-5)",
                )
            inside = range(max(begin, first), min(stop, last + 1))
            if any(_breaks_leg(candles[i], start, end, up) for i in inside):
                return Violation(
                    RuleId.R_PIV_6,
                    f"R-PIV-6: the {self.lower.interval} order of bar {bar}'s high and low is "
                    f"the reverse of what leg {start.index}->{end.index} needs (R-FRC-5)",
                )
        return None


def _breaks_leg(candle: Candle, start: Pivot, end: Pivot, up: bool) -> bool:
    """A lower candle inside the leg beyond its start or end price (equality allowed, R-MEAS-1)."""
    if up:
        return candle.low < start.price or candle.high > end.price
    return candle.high > start.price or candle.low < end.price


def _end_pivot(index: int, kind: str, candles: Sequence[Candle], scale: int) -> Pivot:
    """The R-FRC-5 end candle as a pivot of ``scale`` (its wick, R-MEAS-1)."""
    candle = candles[index]
    return Pivot(
        index=index,
        timestamp=candle.timestamp,
        price=candle.high if kind == "H" else candle.low,
        kind=kind,  # type: ignore[arg-type]
        scale=scale,
    )


def _between(level: Sequence[Pivot], first: int, last: int) -> Sequence[Pivot]:
    """The pivots of ``level`` (in candle order) on the candles ``first..last``."""
    begin = bisect_left(level, first, key=lambda p: p.index)
    return level[begin : bisect_right(level, last, lo=begin, key=lambda p: p.index)]


def _beyond(pivot: Pivot, end: Pivot) -> bool:
    """``pivot`` (of ``end``'s kind) is more extreme than ``end``; equality is not (R-MEAS-1)."""
    return pivot.price > end.price if end.kind == "H" else pivot.price < end.price


def _trim_next_to(pivots: Sequence[Pivot], end: Pivot) -> list[Pivot] | None:
    """Drop the run of ``end``'s kind at the front of ``pivots`` (R-PIV-3), or ``None``.

    ``None`` when a pivot of the run is more extreme than ``end``.
    """
    kept = list(pivots)
    while kept and kept[0].kind == end.kind:
        if _beyond(kept[0], end):
            return None
        kept.pop(0)
    return kept


def anchored_level(
    level: Sequence[Pivot],
    candles: Sequence[Candle],
    *,
    start: tuple[int, str],
    end: tuple[int, str],
    scale: int,
) -> tuple[Pivot, ...] | None:
    """One lower scale's pivots of the leg ``start -> end``, its ends being pivots (P28).

    Human decision 2026-12-10 (``PROGRESS.md``, rule text unchanged): the R-FRC-5 end candles
    (``(lower index, kind)``) are pivots by definition. The result is the start end, the
    scale's pivots strictly between the two end candles, then the end end. A pivot of the
    other kind on an end candle stays (outside candle, R-PIV-6 decides). An interior pivot of
    an end's kind next to it (no other kind between) is dropped when it is not more extreme
    than the end (R-PIV-3: the extreme one is kept); when one is more extreme the scale does
    not verify the leg: ``None``. Pure; ``level`` is not changed.
    """
    first, first_kind = start
    last, last_kind = end
    head = _end_pivot(first, first_kind, candles, scale)
    tail = _end_pivot(last, last_kind, candles, scale)
    on_first = [p for p in level if p.index == first and p.kind != first_kind]
    on_last = [p for p in level if p.index == last and p.kind != last_kind]
    interior = [p for p in level if first < p.index < last]
    front = _trim_next_to([*on_first, *interior], head)
    if front is None:
        return None
    # From the end backwards: its candle's other-kind pivots first, then the interior.
    back = _trim_next_to([*reversed(on_last), *reversed(front)], tail)
    if back is None:
        return None
    return (head, *reversed(back), tail)


def _lower_pivot(pivot: Pivot, index: int, candles: Sequence[Candle], scale: int) -> Pivot:
    return Pivot(
        index=index,
        timestamp=candles[index].timestamp,
        price=pivot.price,
        kind=pivot.kind,
        scale=scale,
    )


def _lifted(node: WaveNode, start: Pivot, end: Pivot, interval: str) -> WaveNode:
    """``node`` (lower index space) as a leg of the analyzed candles' tree (R-FRC-5)."""
    return WaveNode(
        structure=node.structure,
        degree=0,
        label=node.label,
        start_pivot_index=start.index,
        end_pivot_index=end.index,
        pivot_indices=(start.index, end.index),
        rules_used=tuple(dict.fromkeys((*node.rules_used, RuleId.R_FRC_5))),
        verified=True,
        verification_scale=node.verification_scale,
        diagonal_variant=node.diagonal_variant,
        verified_timeframe=interval,
        lower_subwave_count=len(node.children),
        triangle_ended=node.is_triangle_ended,  # R-CMB-4: the children stay in lower bars
    )


def outside_bars_of(levels: Iterable[Sequence[Pivot]]) -> frozenset[int]:
    """Bars that are both a high and a low pivot on any of ``levels`` (R-PIV-6 scope)."""
    bars: set[int] = set()
    for pivots in levels:
        bars |= same_bar_high_low_bars(pivots)
    return frozenset(bars)


__all__ = [
    "LOWER_CANDLES_INCONSISTENT",
    "LOWER_CANDLES_MISALIGNED",
    "LOWER_CANDLES_TICK",
    "LOWER_INTERVAL_INVALID",
    "LOWER_INTERVAL_NOT_DIVISOR",
    "LOWER_TICK_TOLERANCE",
    "LowerCheck",
    "LowerLegDiagnosis",
    "LowerTimeframe",
    "LowerTimeframeError",
    "LowerTimeframeInput",
    "LowerTimeframeVerifier",
    "TickMismatch",
    "align_candles",
    "align_lower_timeframe",
    "anchored_level",
    "check_intervals",
    "check_lower_candles",
    "interval_duration",
    "leg_lower_candle_count",
    "outside_bars_of",
    "price_tick",
]
