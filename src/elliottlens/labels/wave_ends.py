"""R-UC-5 on hand-made counts (P47): their five-wave legs start and end at the extremes.

Each count is judged on the candles of its own timeframe: the whole count when it is an impulse
or a diagonal, and its legs that need a five and have no primary inner count (impulse 1, 3, 5;
zigzag A, C; flat C; diagonal 1, 3, 5 only when an inner count shows one of them to be a five,
R-DIA-3). A leg with a primary inner count is judged by that count, a count of the file itself.

Exception: wave B of a flat wave 4 may pass the end of wave 5 when wave 5 passes the end of
wave 3. Wave 4 is seen to be a flat only by its primary inner count.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.nesting import label_structure_kinds
from elliottlens.labels.types import LabelCount, LabelFile
from elliottlens.parser.recursive import FIVE_WAVE_SLOTS
from elliottlens.rules import RuleId
from elliottlens.validators.types import MOTIVE_STRUCTURES, StructureKind
from elliottlens.validators.wave_ends import WaveEndBreach, Wicks, wave_end_breaches

#: Messages give the user's clock time besides UTC.
LOCAL_TIME = timezone(timedelta(hours=3))
_DIAGONAL_FIVES = (0, 2, 4)
_THIRD_END, _FOURTH_END = 3, 4  # pivot indexes of an impulse


@dataclass(frozen=True, slots=True)
class LabelWaveEnd:
    """A point of a count that is not the extreme of its five-wave leg.

    Attributes:
        count_id: The count.
        pivot_index: The point (index in the count's pivots).
        label: Its label.
        time: Open time of the candle of the real extreme (the count's timeframe).
        price: The wick of that candle.
        message: Human-readable reason with the rule id.
    """

    count_id: str
    pivot_index: int
    label: str
    time: datetime
    price: float
    message: str


def label_wave_ends(label_file: LabelFile) -> tuple[LabelWaveEnd, ...]:
    """Every R-UC-5 violation of the counts of ``label_file``, in file order."""
    inner = {
        (count.parent_id, count.parent_label): count
        for count in reversed(label_file.counts)
        if count.parent_id is not None and count.is_primary
    }
    wicks: dict[str, Wicks] = {}
    found: list[LabelWaveEnd] = []
    for count in label_file.counts:
        interval, series = label_file.interval_of(count), label_file.candles_of(count)
        if interval not in wicks:
            wicks[interval] = Wicks.of(series.candles)
        own = {p.label: c for p in count.pivots if (c := inner.get((count.id, p.label)))}
        found.extend(_of_count(count, own, series, wicks[interval], interval))
    return tuple(found)


def _is_five(count: LabelCount | None) -> bool:
    return count is not None and label_structure_kinds(count.root_structure) <= MOTIVE_STRUCTURES


def _five_legs(count: LabelCount, inner: Mapping[str, LabelCount]) -> list[int]:
    """The legs of ``count`` that need a five and have no inner count."""
    kinds = label_structure_kinds(count.root_structure)
    slots: Sequence[int] = FIVE_WAVE_SLOTS.get(min(kinds), ()) if len(kinds) == 1 else ()
    labels = [p.label for p in count.pivots[1:]]
    if kinds == {StructureKind.DIAGONAL}:
        fives = any(i < len(labels) and _is_five(inner.get(labels[i])) for i in _DIAGONAL_FIVES)
        slots = _DIAGONAL_FIVES if fives else ()
    return [i for i in slots if i < len(labels) and labels[i] not in inner]


def _flat_fourth(
    count: LabelCount, inner: Mapping[str, LabelCount], series: OHLCVSeries, wicks: Wicks
) -> tuple[int, int] | None:
    """The bars of a flat wave 4 that may pass the end of wave 5, or ``None`` (exception)."""
    fourth = inner.get(count.pivots[_FOURTH_END].label)
    if fourth is None or not fourth.is_complete:
        return None
    if label_structure_kinds(fourth.root_structure) != {StructureKind.FLAT}:
        return None
    if not _passes_third(count, wicks):
        return None
    start = fourth.pivots[1].time  # the end of the flat's A = the start of its B
    bars = range(count.pivots[_THIRD_END].bar, count.pivots[_FOURTH_END].bar + 1)
    b_start = max(i for i in bars if i == bars[0] or series.candles[i].timestamp <= start)
    return b_start, count.pivots[_FOURTH_END].bar


def _wick(count: LabelCount, index: int, wicks: Wicks) -> float:
    pivot = count.pivots[index]
    return (wicks.highs if pivot.kind == "H" else wicks.lows)[pivot.bar]


def _passes_third(count: LabelCount, wicks: Wicks) -> bool:
    end, third = _wick(count, -1, wicks), _wick(count, _THIRD_END, wicks)
    return end > third if count.pivots[-1].kind == "H" else end < third


def _of_count(
    count: LabelCount,
    inner: Mapping[str, LabelCount],
    series: OHLCVSeries,
    wicks: Wicks,
    interval: str,
) -> list[LabelWaveEnd]:
    whole = _is_five(count) and count.is_complete
    is_impulse = label_structure_kinds(count.root_structure) == {StructureKind.IMPULSE}
    exempt = _flat_fourth(count, inner, series, wicks) if whole and is_impulse else None
    last = len(count.pivots) - 1
    spans = [(0, last, exempt)] if whole else []
    spans += [(i, i + 1, None) for i in _five_legs(count, inner)]
    found: dict[tuple[int, int], LabelWaveEnd] = {}
    for start, end, free in spans:
        a, b = count.pivots[start], count.pivots[end]
        for breach in wave_end_breaches(
            wicks,
            (a.bar, _wick(count, start, wicks)),
            (b.bar, _wick(count, end, wicks)),
            exempt=free,
        ):
            index = end if breach.end else start
            name = "5 dalgalı sayım" if (start, end) == (0, last) else f"{b.label}. bacak"
            message = _message(count, index, breach, name, series, interval)
            if (start, end) == (0, last) and is_impulse and breach.end and free is None:
                message += _flat_hint(count, inner, breach, wicks)
            found.setdefault(
                (index, breach.bar),
                LabelWaveEnd(
                    count.id,
                    index,
                    count.pivots[index].label,
                    series.candles[breach.bar].timestamp,
                    breach.price,
                    message,
                ),
            )
    return list(found.values())


def _clock(time: datetime) -> str:
    return f"{time:%Y-%m-%dT%H:%M:%SZ} (UTC+3 {time.astimezone(LOCAL_TIME):%d.%m.%Y %H:%M:%S})"


def _message(
    count: LabelCount,
    index: int,
    breach: WaveEndBreach,
    name: str,
    series: OHLCVSeries,
    interval: str,
) -> str:
    drawn = count.pivots[index]
    side = "bitmiyor" if breach.end else "başlamıyor"
    return (
        f"{RuleId.R_UC_5.value}: {count.id} sayımında {name} uçta {side}: {drawn.label} noktası "
        f"{_clock(series.candles[drawn.bar].timestamp)} mumunda, gerçek uç "
        f"{_clock(series.candles[breach.bar].timestamp)} {interval} mumunda, fiyatı {breach.price}"
    )


def _flat_hint(
    count: LabelCount, inner: Mapping[str, LabelCount], breach: WaveEndBreach, wicks: Wicks
) -> str:
    """How to use the exception, when only the missing inner count of wave 4 prevents it."""
    third, fourth = count.pivots[_THIRD_END], count.pivots[_FOURTH_END]
    if fourth.label in inner or not third.bar < breach.bar < fourth.bar:
        return ""
    if not _passes_third(count, wicks):
        return ""
    return ". 4. dalga flat ise bu uca izin verilir; flat'i 4. dalganın iç sayımı olarak çizin"


__all__ = ["LabelWaveEnd", "label_wave_ends"]
