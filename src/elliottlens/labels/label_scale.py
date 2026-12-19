"""Label-fit N (P19.2): the largest N at which every pivot of a gold count is a detector pivot.

A measurement option, not a rule (rules unchanged): the R-PIV-5 automatic N often does not hold
the hand-made pivots, so the audit (P17.3) and the comparison (P18.4) are also run with base
scale N_label. The pivots of scale N are those of the analysis levels' base scale: R-PIV-1
N-bar wick extrema (R-MEAS-1) with R-PIV-3 alternation and R-PIV-2 ties (``extract_pivots``),
matched by bar and kind. When no N of the range holds the count, the reason is given per
pivot (end of data, R-PIV-3 alternation, no N-bar extremum) or as "no common N".
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.goldset import GoldSet
from elliottlens.labels.types import LabelCount, LabelPivot
from elliottlens.pivots.detector import detect_extrema_pivots, extract_pivots

# P19.2 (human spec): N_label is searched among the integers 2..30 (measurement option).
LABEL_SCALE_MIN: int = 2
LABEL_SCALE_MAX: int = 30
LABEL_SCALE_RANGE: tuple[int, ...] = tuple(range(LABEL_SCALE_MIN, LABEL_SCALE_MAX + 1))

PivotKeys = frozenset[tuple[int, str]]


@dataclass(frozen=True, slots=True)
class ScalePivots:
    """Pivot keys ``(bar, kind)`` of one series for every N of ``LABEL_SCALE_RANGE``.

    ``pivots`` are after R-PIV-3 alternation (the detector's pivots); ``extrema`` are the raw
    R-PIV-1 N-bar extrema (used only to explain a missing pivot).
    """

    candle_count: int
    pivots: Mapping[int, PivotKeys]
    extrema: Mapping[int, PivotKeys]


@dataclass(frozen=True, slots=True)
class LabelScale:
    """N_label of one gold count.

    Attributes:
        key: Gold count key.
        n: Largest N of ``LABEL_SCALE_RANGE`` holding every pivot, ``None`` if none does.
        candidates: Every N of the range holding every pivot, ascending.
        reason: Why there is no N_label (``None`` when ``n`` is set).
    """

    key: str
    n: int | None
    candidates: tuple[int, ...]
    reason: str | None


def scale_pivots(series: OHLCVSeries) -> ScalePivots:
    """Pivot keys of ``series`` for every N of ``LABEL_SCALE_RANGE``; pure."""
    pivots = {
        n: frozenset((p.index, p.kind) for p in extract_pivots(series, n))
        for n in LABEL_SCALE_RANGE
    }
    extrema = {
        n: frozenset((p.index, p.kind) for p in detect_extrema_pivots(series, n))
        for n in LABEL_SCALE_RANGE
    }
    return ScalePivots(len(series), pivots, extrema)


def _ranges(ns: Sequence[int]) -> str:
    """``(2, 3, 4, 9)`` -> ``"2–4, 9"``."""
    parts: list[str] = []
    start = prev = ns[0]
    for n in (*ns[1:], None):
        if n is not None and n == prev + 1:
            prev = n
            continue
        parts.append(str(start) if start == prev else f"{start}–{prev}")
        if n is not None:
            start = prev = n
    return ", ".join(parts)


def _pivot_gap(pivot: LabelPivot, sp: ScalePivots) -> str:
    """Why ``pivot`` is a pivot at no N of the range."""
    name = f"{pivot.label}@{pivot.bar}"
    before, after = pivot.bar, sp.candle_count - 1 - pivot.bar
    if min(before, after) < LABEL_SCALE_MIN:
        side, bars = ("sonuna", after) if after <= before else ("başına", before)
        return (
            f"{name}: veri {side} {bars} mum (R-PIV-1 her yanda N mum ister, "
            f"en küçük N={LABEL_SCALE_MIN})"
        )
    raw = tuple(n for n in LABEL_SCALE_RANGE if (pivot.bar, pivot.kind) in sp.extrema[n])
    if raw:
        return (
            f"{name}: N={_ranges(raw)} için N-mum uç ama R-PIV-3 dönüşümünde eleniyor; "
            "hiçbir N'de pivot değil"
        )
    return (
        f"{name}: hiçbir N'de ({LABEL_SCALE_MIN}–{LABEL_SCALE_MAX}) N-mum uç değil (R-PIV-1)"
    )


def label_scale_from(sp: ScalePivots, count: LabelCount, *, key: str) -> LabelScale:
    """``label_scale`` with precomputed ``scale_pivots`` of the count's series."""
    per_pivot = [
        (p, tuple(n for n in LABEL_SCALE_RANGE if (p.bar, p.kind) in sp.pivots[n]))
        for p in count.pivots
    ]
    candidates = tuple(
        n for n in LABEL_SCALE_RANGE if all(n in ns for _, ns in per_pivot)
    )
    if candidates:
        return LabelScale(key, max(candidates), candidates, None)
    missing = [_pivot_gap(p, sp) for p, ns in per_pivot if not ns]
    if missing:
        reason = "; ".join(missing)
    else:
        reason = "ortak N yok: " + "; ".join(
            f"{p.label}@{p.bar}: N={_ranges(ns)}" for p, ns in per_pivot
        )
    return LabelScale(key, None, (), reason)


def label_scale(series: OHLCVSeries, count: LabelCount, *, key: str) -> LabelScale:
    """N_label of one gold count on its candles; pure and deterministic.

    Args:
        series: The count's candles.
        count: The hand-made count (pivots bound to bars).
        key: Gold count key.

    Returns:
        The largest N in 2..30 whose pivots hold every pivot of the count (same bar and kind),
        every such N, or the reason there is none.
    """
    return label_scale_from(scale_pivots(series), count, key=key)


def label_scales(gold: GoldSet) -> dict[str, LabelScale]:
    """N_label of every gold count on its own candles, in gold-set order.

    Pivots are extracted once per file and timeframe (P33.4: ``LabelFile.candles_of``).
    """
    by_file: dict[tuple[int, str], ScalePivots] = {}
    out: dict[str, LabelScale] = {}
    for key, label_file, count in gold.gold_counts():
        cache_key = (id(label_file), label_file.interval_of(count))
        sp = by_file.get(cache_key)
        if sp is None:
            sp = by_file[cache_key] = scale_pivots(label_file.candles_of(count))
        out[key] = label_scale_from(sp, count, key=key)
    return out


__all__ = [
    "LABEL_SCALE_MAX",
    "LABEL_SCALE_MIN",
    "LABEL_SCALE_RANGE",
    "LabelScale",
    "ScalePivots",
    "label_scale",
    "label_scale_from",
    "label_scales",
    "scale_pivots",
]
