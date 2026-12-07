"""Compare gold counts with the tool's ranking on the same candles (P17.4).

For each gold count the analysis runs on its CSV exactly as ``/analyze`` does by default
(recent mode, depth 2) with the R-PIV-5 automatic N and N = 10, 15, 20, but every valid
count is ranked (``/analyze`` returns at most 10). Nothing here affects counting or ranking.

Metrics:
    * exact: same root structure and every pivot bar equal; the best (lowest) rank.
    * tolerant: same root structure, same pivot count, every bar within ``BAR_TOLERANCE``.
    * nearest (only when there is no tolerant match): the closest ranked count and its bar
      differences.
    * nearest_rejected (only when the analysis has no valid count): the closest near-miss
      candidate (P13.2 search over every candidate, as ``/analyze`` explains an empty result)
      with every rule it violates.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from elliottlens.api.service import analysis_levels, rank_levels
from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.audit import DEFAULT_MAX_DEPTH
from elliottlens.labels.goldset import GoldSet
from elliottlens.labels.types import LabelCount
from elliottlens.parser.near_miss import NearMiss, search_near_misses
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.scoring.ranking import RankedCount
from elliottlens.validators.types import StructureKind

# P17.4 (human spec): Oto N (R-PIV-5) and N = 10, 15, 20.
COMPARE_SCALES: tuple[int | None, ...] = (None, 10, 15, 20)
# P17.4 (human spec): tolerant match allows each pivot to be at most 2 bars away.
BAR_TOLERANCE: int = 2
# ``/analyze`` default mode.
COMPARE_MODE: Literal["recent", "full"] = "recent"

BarDiffs = tuple[tuple[str, int], ...]


@dataclass(frozen=True, slots=True)
class CountMatch:
    """A ranked tool count matched to (or nearest to) a gold count.

    Attributes:
        rank: Rank in the full ranking (1 = first).
        structure: Root structure of the tool count.
        bars: Root pivot bars of the tool count.
        tie_group: P15.6 tie group of the tool count.
        end_provisional: R-DEC-5 open last wave of the tool count.
        bar_diffs: ``(gold label, tool bar - gold bar)``; only the first and last label when
            the pivot counts differ.
        same_structure: Whether the root structure equals the gold structure.
    """

    rank: int
    structure: str
    bars: tuple[int, ...]
    tie_group: int | None
    end_provisional: bool
    bar_diffs: BarDiffs
    same_structure: bool


@dataclass(frozen=True, slots=True)
class RejectedMatch:
    """The near-miss candidate closest to a gold count, with all its violations."""

    structure: str
    scale: int
    bars: tuple[int, ...]
    bar_diffs: BarDiffs
    same_structure: bool
    violations: tuple[str, ...]  # ``"R-ID (leg)"``


@dataclass(frozen=True, slots=True)
class Comparison:
    """One gold count against one analysis (one N).

    ``error`` holds the analysis exception (``"ValueError: ..."``) when the analysis itself
    fails on these candles; it is reported, never hidden, and the match fields are ``None``.
    """

    key: str
    gold_structure: str
    gold_bars: tuple[int, ...]
    pivot_scale: int | None
    base_scale: int
    base_scale_auto: bool
    total_valid_counts: int
    exact: CountMatch | None
    tolerant: CountMatch | None
    nearest: CountMatch | None
    error: str | None = None
    nearest_rejected: RejectedMatch | None = None


def _gold_structure(count: LabelCount) -> StructureKind:
    """Canonical structure of a gold count (R-DIA-2: old diagonal names are aliases)."""
    return StructureKind(count.root_structure)


def _match(item: RankedCount, count: LabelCount) -> CountMatch:
    bars = tuple(item.count.pivot_indices)
    diffs = _bar_diffs(bars, count)
    return CountMatch(
        rank=item.rank,
        structure=item.count.structure.value,
        bars=bars,
        tie_group=item.tie_group,
        end_provisional=item.end_provisional,
        bar_diffs=diffs,
        same_structure=item.count.structure is _gold_structure(count),
    )


def _bar_diffs(bars: Sequence[int], count: LabelCount) -> BarDiffs:
    gold = [p.bar for p in count.pivots]
    labels = [p.label for p in count.pivots]
    if len(bars) == len(gold):
        return tuple(
            (label, tool - mine) for label, tool, mine in zip(labels, bars, gold, strict=True)
        )
    return ((labels[0], bars[0] - gold[0]), (labels[-1], bars[-1] - gold[-1]))


def _rejected(item: NearMiss, count: LabelCount) -> RejectedMatch:
    return RejectedMatch(
        structure=item.structure.value,
        scale=item.scale,
        bars=tuple(item.pivot_indices),
        bar_diffs=_bar_diffs(item.pivot_indices, count),
        same_structure=item.structure is _gold_structure(count),
        violations=tuple(
            v.rule_id.value + (f" ({v.leg})" if v.leg else "") for v in item.violations
        ),
    )


def _distance(match: CountMatch | RejectedMatch) -> int:
    return sum(abs(delta) for _, delta in match.bar_diffs)


def compare_count(
    series: OHLCVSeries,
    count: LabelCount,
    *,
    key: str,
    pivot_scale: int | None,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> Comparison:
    """Rank every valid count of the analysis and locate the gold count in it.

    Args:
        series: The gold count's candles.
        count: The gold count.
        key: Gold count key.
        pivot_scale: Base scale N; ``None`` = R-PIV-5 automatic N.
        max_depth: Parser depth budget (``/analyze`` default 2).

    Returns:
        Exact / tolerant match (best rank) or, without a tolerant match, the nearest count.
    """
    base = select_pivot_scale(series) if pivot_scale is None else pivot_scale
    gold = tuple(p.bar for p in count.pivots)
    levels = analysis_levels(series, base)
    try:
        _, ranking = rank_levels(series, levels, mode=COMPARE_MODE, max_depth=max_depth, top_k=None)
    except ValueError as exc:
        return Comparison(
            key=key,
            gold_structure=count.root_structure,
            gold_bars=gold,
            pivot_scale=pivot_scale,
            base_scale=base,
            base_scale_auto=pivot_scale is None,
            total_valid_counts=0,
            exact=None,
            tolerant=None,
            nearest=None,
            error=f"{type(exc).__name__}: {exc}",
        )
    matches = [_match(item, count) for item in ranking.ranked_counts]
    exact = next(
        (m for m in matches if m.same_structure and m.bars == gold),
        None,
    )
    tolerant = next(
        (
            m
            for m in matches
            if m.same_structure
            and len(m.bars) == len(gold)
            and all(abs(delta) <= BAR_TOLERANCE for _, delta in m.bar_diffs)
        ),
        None,
    )
    nearest: CountMatch | None = None
    if tolerant is None and matches:
        nearest = min(
            matches,
            key=lambda m: (len(m.bars) != len(gold), not m.same_structure, _distance(m), m.rank),
        )
    nearest_rejected: RejectedMatch | None = None
    if not matches:
        # P13.2: recent mode -> every start; all candidates (limit=None), deterministic budget.
        search = search_near_misses(
            levels.pivots_by_scale,
            max_depth=max_depth,
            count_scales=levels.count_scales,
            limit=None,
        )
        rejected = [_rejected(item, count) for item in search.candidates]
        if rejected:
            nearest_rejected = min(
                rejected,
                key=lambda r: (
                    len(r.bars) != len(gold),
                    not r.same_structure,
                    _distance(r),
                    len(r.violations),
                    r.bars,
                    r.structure,
                ),
            )
    return Comparison(
        key=key,
        gold_structure=count.root_structure,
        gold_bars=gold,
        pivot_scale=pivot_scale,
        base_scale=base,
        base_scale_auto=pivot_scale is None,
        total_valid_counts=ranking.total_valid_counts,
        exact=exact,
        tolerant=tolerant,
        nearest=nearest,
        nearest_rejected=nearest_rejected,
    )


def compare_gold_set(
    gold: GoldSet,
    *,
    scales: Sequence[int | None] = COMPARE_SCALES,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> tuple[Comparison, ...]:
    """Compare every gold count under every N of ``scales``; gold-set order, then N order."""
    return tuple(
        compare_count(label_file.series, count, key=key, pivot_scale=n, max_depth=max_depth)
        for key, label_file, count in gold.gold_counts()
        for n in scales
    )


__all__ = [
    "BAR_TOLERANCE",
    "COMPARE_MODE",
    "COMPARE_SCALES",
    "Comparison",
    "CountMatch",
    "RejectedMatch",
    "compare_count",
    "compare_gold_set",
]
