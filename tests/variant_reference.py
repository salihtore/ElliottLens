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
    DEFAULT_MAX_COUNTS_PER_SPAN,
    DEFAULT_MAX_DEPTH,
    RecursiveParser,
    RuleRejectionStat,
    WaveNode,
    _node_sort_key,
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
) -> decision.ParseOutcome:
    """``analyze_pivots`` as before the variants shared any work (below the variant limit)."""
    variants, truncated = limit_tie_variants(without_outside_bars(pivots), decision.VARIANT_LIMIT)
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
    for variant in variants:
        parse = parser.parse_recent if mode == "recent" else parser.parse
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
        partial_counts=() if counts else tuple(sorted(
            partials.values(),
            key=lambda n: (-n.end_pivot_index, n.start_pivot_index, _node_sort_key(n)),
        )),
        variants_truncated=truncated,
    )
