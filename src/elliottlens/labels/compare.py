"""Compare gold counts with the tool's ranking on the same candles (P17.4, P18.4).

For each gold count the analysis runs on its CSV as ``/analyze`` does (depth 2) with the
R-PIV-5 automatic N and N = 10, 15, 20, but every valid count is ranked (``/analyze`` returns
at most 10). P18.4 (human decision): ``full`` mode (the whole CSV) is the primary result and
``recent`` is reported as the secondary one. A sub-count (``parent_id``) is also looked up in
the tool's tree as the sub-structure of the same parent leg. Nothing here affects counting or
ranking.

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

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal, Protocol

from elliottlens.api.service import analysis_levels, rank_levels
from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.audit import DEFAULT_MAX_DEPTH
from elliottlens.labels.goldset import GoldSet
from elliottlens.labels.label_scale import LabelScale
from elliottlens.labels.types import (
    STRUCTURE_LABELS,
    LabelCount,
    LabelFile,
    label_structures,
)
from elliottlens.parser.lower_tf import LowerTimeframeInput
from elliottlens.parser.near_miss import NearMiss, search_near_misses
from elliottlens.parser.recursive import WaveNode
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.scoring.ranking import RankedCount
from elliottlens.validators.types import StructureKind

# P17.4 (human spec): Oto N (R-PIV-5) and N = 10, 15, 20.
COMPARE_SCALES: tuple[int | None, ...] = (None, 10, 15, 20)
# P17.4 (human spec): tolerant match allows each pivot to be at most 2 bars away.
BAR_TOLERANCE: int = 2
CompareMode = Literal["recent", "full"]
# P18.4 (human decision): full (whole CSV) is the primary result, recent the secondary one.
PRIMARY_MODE: CompareMode = "full"
SECONDARY_MODE: CompareMode = "recent"
# P17.4 mode (``/analyze`` default); kept for the P17 baseline, which was recorded in it.
COMPARE_MODE: CompareMode = SECONDARY_MODE

BarDiffs = tuple[tuple[str, int], ...]
# Analysis cache key (P19.6): candle content, requested N (None = R-PIV-5), mode, depth.
# (candles, N, mode, depth) plus, only with R-FRC-5 lower candles (P25.4), the lower input.
AnalysisKey = (
    tuple[OHLCVSeries, int | None, CompareMode, int]
    | tuple[OHLCVSeries, int | None, CompareMode, int, LowerTimeframeInput]
)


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
class SubCountMatch:
    """A gold sub-count located in the tool's tree as the sub-structure of its parent leg.

    A tool node qualifies when it is a non-root node labelled ``parent_label`` (the leg's
    label in the tool's count), at any depth. ``rank``, ``tie_group`` and ``end_provisional``
    of a match are those of the ranked root count containing the node.

    Attributes:
        parent_key: Gold key of the parent count.
        parent_label: The parent leg this sub-count subdivides (contract ``parent_label``).
        leg_bars: ``(start, end)`` bars of that leg in the gold parent count.
        exact: Same structure and every sub-count bar equal; best rank.
        tolerant: Same structure, same pivot count, every bar within ``BAR_TOLERANCE``.
        nearest: Without a tolerant match, the node of that label whose endpoints are within
            ``BAR_TOLERANCE`` of the leg and closest to the sub-count (any structure).
    """

    parent_key: str
    parent_label: str
    leg_bars: tuple[int, int]
    exact: CountMatch | None
    tolerant: CountMatch | None
    nearest: CountMatch | None


@dataclass(frozen=True, slots=True)
class Comparison:
    """One gold count against one analysis (one N, one mode).

    ``error`` holds the analysis exception (``"ValueError: ..."``) when the analysis itself
    fails on these candles; it is reported, never hidden, and the match fields are ``None``.
    ``secondary`` (only on primary rows of ``compare_gold_set``) is the same comparison in
    ``SECONDARY_MODE``. ``degree`` is the gold count's degree (contract v2, ``None`` unknown).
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
    mode: CompareMode = PRIMARY_MODE
    degree: str | None = None
    sub: SubCountMatch | None = None
    secondary: Comparison | None = None


class _Ranked(Protocol):
    """The fields of a ``RankedCount`` the matching reads."""

    @property
    def rank(self) -> int: ...
    @property
    def count(self) -> WaveNode: ...
    @property
    def tie_group(self) -> int | None: ...
    @property
    def end_provisional(self) -> bool: ...


def _is_gold_structure(structure: StructureKind, count: LabelCount) -> bool:
    """Whether ``structure`` is what the gold count says (``label_structures``)."""
    return structure in label_structures(count.root_structure)


def _match(item: _Ranked, count: LabelCount, node: WaveNode | None = None) -> CountMatch:
    """Match of ``count`` against ``node`` (default: the ranked root) of ranked ``item``."""
    node = item.count if node is None else node
    bars = tuple(node.pivot_indices)
    diffs = _bar_diffs(bars, count)
    return CountMatch(
        rank=item.rank,
        structure=node.structure.value,
        bars=bars,
        tie_group=item.tie_group,
        end_provisional=item.end_provisional,
        bar_diffs=diffs,
        same_structure=_is_gold_structure(node.structure, count),
    )


def _is_tolerant(match: CountMatch, gold: tuple[int, ...]) -> bool:
    return (
        match.same_structure
        and len(match.bars) == len(gold)
        and all(abs(delta) <= BAR_TOLERANCE for _, delta in match.bar_diffs)
    )


def parent_leg_bars(parent: LabelCount, parent_label: str) -> tuple[int, int]:
    """``(start, end)`` bars of the parent leg ending at ``parent_label`` (contract)."""
    end = STRUCTURE_LABELS[parent.root_structure].index(parent_label)
    return parent.pivots[end - 1].bar, parent.pivots[end].bar


def _descendants(node: WaveNode) -> Iterator[WaveNode]:
    for child in node.children:
        yield child
        yield from _descendants(child)


def match_sub_count(
    ranked: Sequence[_Ranked],
    count: LabelCount,
    *,
    parent_key: str,
    parent: LabelCount,
) -> SubCountMatch:
    """Locate gold sub-count ``count`` as the sub-structure of its parent leg in the tool's trees.

    Args:
        ranked: The tool's ranked counts (rank order).
        count: Gold sub-count (``parent_label`` set).
        parent_key: Gold key of ``parent``.
        parent: The gold count ``count.parent_id`` refers to.
    """
    label = count.parent_label
    if label is None:
        raise ValueError(f"{count.id}: not a sub-count (parent_label is null)")
    leg = parent_leg_bars(parent, label)
    gold = tuple(p.bar for p in count.pivots)
    matches = [
        _match(item, count, node)
        for item in ranked
        for node in _descendants(item.count)
        if node.label == label
        and abs(node.start_pivot_index - leg[0]) <= BAR_TOLERANCE
        and abs(node.end_pivot_index - leg[1]) <= BAR_TOLERANCE
    ]
    exact = next((m for m in matches if m.same_structure and m.bars == gold), None)
    tolerant = next((m for m in matches if _is_tolerant(m, gold)), None)
    nearest = None
    if tolerant is None and matches:
        nearest = min(
            matches,
            key=lambda m: (len(m.bars) != len(gold), not m.same_structure, _distance(m), m.rank),
        )
    return SubCountMatch(parent_key, label, leg, exact, tolerant, nearest)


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
        same_structure=_is_gold_structure(item.structure, count),
        violations=tuple(
            v.rule_id.value + (f" ({v.leg})" if v.leg else "") for v in item.violations
        ),
    )


def _distance(match: CountMatch | RejectedMatch) -> int:
    return sum(abs(delta) for _, delta in match.bar_diffs)


@dataclass(frozen=True, slots=True)
class _Analysis:
    """One analysis (candles, N, mode) shared by every gold count of a file."""

    series: OHLCVSeries
    pivot_scale: int | None
    mode: CompareMode
    max_depth: int
    base: int
    ranked: tuple[RankedCount, ...]
    total_valid_counts: int
    error: str | None
    lower: LowerTimeframeInput | None = None
    wave_ends: bool = True  # R-UC-5; one value per ``ComparisonCache``

    @property
    def key(self) -> AnalysisKey:
        """Cache key: candle content, N as requested (``None`` = automatic), mode, depth.

        P25.4: the lower timeframe candles (R-FRC-5) are part of the key only when given.
        """
        key: AnalysisKey = (self.series, self.pivot_scale, self.mode, self.max_depth)
        return key if self.lower is None else (*key, self.lower)

    def rejected(self) -> tuple[NearMiss, ...]:
        """P13.2 near-miss candidates, searched as ``/analyze`` does for an empty result.

        The near-miss search does not use lower timeframe candles (P25 scope, as ``/analyze``).
        """
        levels = analysis_levels(self.series, self.base, wave_ends=self.wave_ends)
        scales = levels.count_scales
        start_bars = (
            None
            if self.mode == "recent"
            else tuple(
                pivots[0].index for pivots in map(levels.hierarchy.at_scale, scales) if pivots
            )
        )
        search = search_near_misses(
            levels.pivots_by_scale,
            max_depth=self.max_depth,
            count_scales=scales,
            start_bars=start_bars,
            limit=None,
            wicks=levels.wicks,
        )
        return tuple(search.candidates)


def _analyze(
    series: OHLCVSeries,
    pivot_scale: int | None,
    mode: CompareMode,
    max_depth: int,
    lower: LowerTimeframeInput | None = None,
    wave_ends: bool = True,
) -> _Analysis:
    base = select_pivot_scale(series) if pivot_scale is None else pivot_scale
    # lower checked on import (LBL-LOWER)
    levels = analysis_levels(series, base, lower=lower, wave_ends=wave_ends)
    try:
        _, ranking = rank_levels(series, levels, mode=mode, max_depth=max_depth, top_k=None)
    except ValueError as exc:
        error = f"{type(exc).__name__}: {exc}"
        return _Analysis(
            series, pivot_scale, mode, max_depth, base, (), 0, error, lower, wave_ends
        )
    return _Analysis(
        series,
        pivot_scale,
        mode,
        max_depth,
        base,
        tuple(ranking.ranked_counts),
        ranking.total_valid_counts,
        None,
        lower,
        wave_ends,
    )


def _compare(
    analysis: _Analysis,
    count: LabelCount,
    *,
    key: str,
    parent: tuple[str, LabelCount] | None,
    rejected_cache: dict[AnalysisKey, tuple[NearMiss, ...]] | None = None,
) -> Comparison:
    gold = tuple(p.bar for p in count.pivots)
    common = {
        "key": key,
        "gold_structure": count.root_structure,
        "gold_bars": gold,
        "pivot_scale": analysis.pivot_scale,
        "base_scale": analysis.base,
        "base_scale_auto": analysis.pivot_scale is None,
        "mode": analysis.mode,
        "degree": count.degree,
    }
    if analysis.error is not None:
        return Comparison(
            **common,  # type: ignore[arg-type]
            total_valid_counts=0,
            exact=None,
            tolerant=None,
            nearest=None,
            error=analysis.error,
        )
    matches = [_match(item, count) for item in analysis.ranked]
    exact = next((m for m in matches if m.same_structure and m.bars == gold), None)
    tolerant = next((m for m in matches if _is_tolerant(m, gold)), None)
    nearest: CountMatch | None = None
    if tolerant is None and matches:
        nearest = min(
            matches,
            key=lambda m: (len(m.bars) != len(gold), not m.same_structure, _distance(m), m.rank),
        )
    nearest_rejected: RejectedMatch | None = None
    if not matches:
        cache = {} if rejected_cache is None else rejected_cache
        candidates = cache.get(analysis.key)
        if candidates is None:
            candidates = cache[analysis.key] = analysis.rejected()
        rejected = [_rejected(item, count) for item in candidates]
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
    sub = None
    if parent is not None:
        parent_key, parent_count = parent
        sub = match_sub_count(analysis.ranked, count, parent_key=parent_key, parent=parent_count)
    return Comparison(
        **common,  # type: ignore[arg-type]
        total_valid_counts=analysis.total_valid_counts,
        exact=exact,
        tolerant=tolerant,
        nearest=nearest,
        nearest_rejected=nearest_rejected,
        sub=sub,
    )


def compare_count(
    series: OHLCVSeries,
    count: LabelCount,
    *,
    key: str,
    pivot_scale: int | None,
    max_depth: int = DEFAULT_MAX_DEPTH,
    mode: CompareMode = PRIMARY_MODE,
    parent: tuple[str, LabelCount] | None = None,
) -> Comparison:
    """Rank every valid count of the analysis and locate the gold count in it.

    Args:
        series: The gold count's candles.
        count: The gold count.
        key: Gold count key.
        pivot_scale: Base scale N; ``None`` = R-PIV-5 automatic N.
        max_depth: Parser depth budget (``/analyze`` default 2).
        mode: Analysis mode; ``full`` is the primary result (P18.4).
        parent: ``(gold key, gold count)`` of ``count.parent_id`` for a sub-count.

    Returns:
        Exact / tolerant match (best rank) or, without a tolerant match, the nearest count;
        for a sub-count also its match inside the tool's trees (``sub``).
    """
    analysis = _analyze(series, pivot_scale, mode, max_depth)
    return _compare(analysis, count, key=key, parent=parent)


@dataclass
class ComparisonCache:
    """Analyses shared between comparisons (P19.2, P19.6).

    Keyed by the candle content (``OHLCVSeries`` is a frozen value), N (``None`` = R-PIV-5
    automatic), mode and depth: the per-N comparison, the N_label comparison, a re-loaded gold
    set and every other caller in the process run each analysis once. An analysis is a pure
    function of that key, so a hit is identical to a recomputation. The near-miss search of
    an empty analysis is cached as well (keyed by the cached analysis, which stays alive here).

    ``wave_ends=False`` (P47) analyses without R-UC-5: the condition of the reports made before
    that rule.
    """

    wave_ends: bool = True
    analyses: dict[AnalysisKey, _Analysis] = field(default_factory=dict)
    rejected: dict[AnalysisKey, tuple[NearMiss, ...]] = field(default_factory=dict)

    def analysis(
        self,
        series: OHLCVSeries,
        n: int | None,
        mode: CompareMode,
        max_depth: int,
        lower: LowerTimeframeInput | None = None,
    ) -> _Analysis:
        """The analysis of ``series`` with base N ``n`` in ``mode`` (computed once).

        ``lower``: R-FRC-5 lower timeframe candles (P25.4), part of the key only when given.
        """
        cache_key: AnalysisKey = (series, n, mode, max_depth)
        if lower is not None:
            cache_key = (*cache_key, lower)
        found = self.analyses.get(cache_key)
        if found is None:
            found = self.analyses[cache_key] = _analyze(
                series, n, mode, max_depth, lower, self.wave_ends
            )
        return found


_SHARED_CACHE = ComparisonCache()
_SHARED_CACHE_BEFORE_P47 = ComparisonCache(wave_ends=False)


def shared_comparison_cache(*, wave_ends: bool = True) -> ComparisonCache:
    """The process-wide cache used when no ``cache`` is passed (P19.6).

    ``wave_ends=False``: the one of the reports made before R-UC-5 (P47).
    """
    return _SHARED_CACHE if wave_ends else _SHARED_CACHE_BEFORE_P47


def _parent(
    gold: GoldSet, label_file: LabelFile, count: LabelCount
) -> tuple[str, LabelCount] | None:
    """The parent of a sub-count, looked up in the tree of the sub-count's own analysis.

    ``None`` (no lookup) also when the parent is drawn on another timeframe (v2.4): its bars are
    not bars of that analysis.
    """
    if count.parent_id is None:
        return None
    keys_by_count = {id(c): key for key, _, c in gold.gold_counts()}
    parent_count = next(c for c in label_file.counts if c.id == count.parent_id)
    if label_file.interval_of(parent_count) != label_file.interval_of(count):
        return None
    return keys_by_count[id(parent_count)], parent_count


def _compare_modes(
    cache: ComparisonCache,
    label_file: LabelFile,
    count: LabelCount,
    *,
    key: str,
    n: int | None,
    parent: tuple[str, LabelCount] | None,
    max_depth: int,
) -> Comparison:
    by_mode: dict[CompareMode, Comparison] = {}
    for mode in (PRIMARY_MODE, SECONDARY_MODE):
        by_mode[mode] = _compare(
            cache.analysis(
                label_file.candles_of(count), n, mode, max_depth, label_file.lower_of(count)
            ),
            count,
            key=key,
            parent=parent,
            rejected_cache=cache.rejected,
        )
    return replace(by_mode[PRIMARY_MODE], secondary=by_mode[SECONDARY_MODE])


def compare_gold_set(
    gold: GoldSet,
    *,
    scales: Sequence[int | None] = COMPARE_SCALES,
    max_depth: int = DEFAULT_MAX_DEPTH,
    cache: ComparisonCache | None = None,
) -> tuple[Comparison, ...]:
    """Compare every gold count under every N of ``scales``; gold-set order, then N order.

    Rows are ``PRIMARY_MODE`` (full) comparisons whose ``secondary`` is the same comparison in
    ``SECONDARY_MODE`` (recent). Each analysis runs once per file, N and mode (``cache``).
    """
    cache = shared_comparison_cache() if cache is None else cache
    rows: list[Comparison] = []
    for key, label_file, count in gold.gold_counts():
        parent = _parent(gold, label_file, count)
        for n in scales:
            rows.append(
                _compare_modes(
                    cache, label_file, count, key=key, n=n, parent=parent, max_depth=max_depth
                )
            )
    return tuple(rows)


def compare_gold_set_at_label_scale(
    gold: GoldSet,
    label_scales: Mapping[str, LabelScale],
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
    cache: ComparisonCache | None = None,
) -> tuple[Comparison, ...]:
    """P19.2: compare each gold count with base N = its N_label (full, recent secondary).

    Counts without an N_label are left out (``label_scales[key].reason`` says why); gold-set
    order. Analyses are shared through ``cache`` with ``compare_gold_set``.
    """
    cache = shared_comparison_cache() if cache is None else cache
    rows: list[Comparison] = []
    for key, label_file, count in gold.gold_counts():
        n = label_scales[key].n
        if n is None:
            continue
        parent = _parent(gold, label_file, count)
        rows.append(
            _compare_modes(
                cache, label_file, count, key=key, n=n, parent=parent, max_depth=max_depth
            )
        )
    return tuple(rows)


__all__ = [
    "BAR_TOLERANCE",
    "COMPARE_MODE",
    "COMPARE_SCALES",
    "PRIMARY_MODE",
    "SECONDARY_MODE",
    "CompareMode",
    "Comparison",
    "ComparisonCache",
    "CountMatch",
    "RejectedMatch",
    "SubCountMatch",
    "compare_count",
    "compare_gold_set",
    "compare_gold_set_at_label_scale",
    "match_sub_count",
    "parent_leg_bars",
    "shared_comparison_cache",
]
