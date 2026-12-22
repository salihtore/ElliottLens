"""The plain way to analyze equal-wick variants (R-PIV-2): one parse per variant, nothing shared.

``analyze_pivots`` searches all variants at once (P43, ``parser/variant_search.py``). This is the
definition its result is compared with; it is used by tests only.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from typing import Any, Literal

from elliottlens.parser import decision
from elliottlens.parser.candidates import limit_tie_variants
from elliottlens.parser.recursive import (
    COUNT_END_MESSAGE,
    DEFAULT_MAX_COUNTS_PER_SPAN,
    DEFAULT_MAX_DEPTH,
    THREE_LEG_COUNT,
    RecursiveParser,
    RuleRejectionStat,
    WaveNode,
    _node_sort_key,
    end_matches_last_move,
    without_outside_bars,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import StructureKind


def analyze_each_variant(
    pivots: Sequence[Pivot],
    *,
    mode: Literal["recent", "full"] = "full",
    max_depth: int = DEFAULT_MAX_DEPTH,
    max_counts_per_span: int = DEFAULT_MAX_COUNTS_PER_SPAN,
    position: Any = None,
    truncated_start: bool = False,
    sub_scales: Sequence[Sequence[Pivot]] = (),
    lower_verifier: Any = None,
    allow_root_triangle: bool = False,
    on_parsed: Callable[[Any, tuple[Pivot, ...]], None] | None = None,
    wicks: Any = None,
    tie_rules: Any = None,
    span: Any = None,
) -> decision.ParseOutcome:
    """``analyze_pivots`` as before the variants shared any work (below the variant limit)."""
    countable = without_outside_bars(pivots)
    if span is not None:
        countable = span.pin(countable)
    variants, truncated = limit_tie_variants(countable, decision.VARIANT_LIMIT)
    assert not truncated, "P52: above the limit one candle of every group is chosen"
    parser = RecursiveParser(
        max_depth=max_depth, max_counts_per_span=max_counts_per_span, sub_scales=sub_scales,
        lower_verifier=lower_verifier, allow_root_triangle=allow_root_triangle, wicks=wicks,
    )

    def mark(node: WaveNode) -> WaveNode:
        return decision._mark_tentative(node) if truncated_start else node

    counts: dict[tuple[object, ...], WaveNode] = {}
    partials: dict[tuple[object, ...], WaveNode] = {}
    attempted = 0
    rejected: Counter[RuleId] = Counter()
    messages: dict[RuleId, str] = {}
    def from_start(variant: tuple[Pivot, ...], *, position: Any) -> list[WaveNode]:
        """P53: every range from the first pivot, the widest first."""
        parser._reset(variant)
        last = len(variant) - 1
        ends = range(last, THREE_LEG_COUNT - 1, -1)
        if span.to_end_only:
            ends = ends[:1] if span.is_end(variant[last]) else ends[:0]
        found = []
        for end in ends:
            if variant[0].kind == variant[end].kind:
                continue
            raw = parser._parse_span(
                variant, parser._all_by_bar, start_pos=0, end_pos=end,
                remaining_depth=max_depth, position=position,
            )
            for root in parser._verified_roots(raw):
                if end_matches_last_move(root, parser._all_by_bar):
                    found.append(root)
                else:
                    parser._record(RuleId.R_DEC_5, COUNT_END_MESSAGE)
        return found

    for variant in variants:
        parse = parser.parse_recent if mode == "recent" else parser.parse
        if span is not None:
            parse = from_start  # type: ignore[assignment]
        for node in parse(variant, position=position):
            if node.structure is not StructureKind.UNKNOWN and node.children:
                counts.setdefault(_node_sort_key(node), mark(node))
        for node in parser.verified_substructures:
            if variant and node.end_pivot_index < variant[-1].index:
                partials.setdefault(_node_sort_key(node), mark(node))
        stats = parser.stats
        attempted += stats.attempted_groupings
        for item in stats.rejected_by_rule:
            rejected[item.rule_id] += item.count
            messages.setdefault(item.rule_id, item.message)
    if on_parsed is not None and variants:
        on_parsed(parser, tuple(variants[-1]))
    return decision.ParseOutcome(
        status="counted" if counts else "corrective_or_uncertain",
        counts=tuple(sorted(counts.values(), key=decision._decision_sort_key)),
        fallback_label=None if counts else decision.FALLBACK_LABEL,
        tentative=truncated_start,
        attempted_groupings=attempted,
        rejected_by_rule=tuple(
            RuleRejectionStat(r, rejected[r], messages[r])
            for r in sorted(rejected, key=lambda item: item.value)
        ),
        partial_counts=() if counts or span is not None else tuple(sorted(
            partials.values(),
            key=lambda n: (-n.end_pivot_index, n.start_pivot_index, _node_sort_key(n)),
        )),
        variants_truncated=truncated,
    )
