"""Multi-count decision procedure implementing R-DEC-1..4."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

from elliottlens.parser.candidates import limit_tie_variants
from elliottlens.parser.count_span import CountSpan
from elliottlens.parser.recursive import (
    DEFAULT_MAX_COUNTS_PER_SPAN,
    DEFAULT_MAX_DEPTH,
    LegSource,
    LegVerifier,
    RuleRejectionStat,
    WaveNode,
    _node_sort_key,
    without_outside_bars,
)
from elliottlens.parser.variant_search import VariantSearch, select_tied_pivots
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import StructureKind, WavePosition, structures_alternate
from elliottlens.validators.wave_ends import Wicks

CountStatus = Literal["counted", "corrective_or_uncertain"]

APPLIED_RULES: tuple[RuleId, ...] = (
    RuleId.R_DEC_1,
    RuleId.R_DEC_2,
    RuleId.R_DEC_3,
    RuleId.R_DEC_4,
    RuleId.R_DEC_6,
)
FALLBACK_LABEL: str = "düzeltici/belirsiz"
MIN_CHILDREN_FOR_ALTERNATION: int = 5
# R-PIV-2 (P38): above this many equal-wick choices on one count scale only one candle of every
# group is taken (P52: ``select_tied_pivots``) and the outcome says ``variants_truncated``.
VARIANT_LIMIT: int = 1024


@dataclass(frozen=True, slots=True)
class ParseOutcome:
    """Decision-layer result of analyzing a pivot sequence.

    Attributes:
        status: ``"counted"`` if one or more valid counts exist, else
            ``"corrective_or_uncertain"`` (never forcing an invalid impulse, ``R-DEC-2``).
        counts: All valid ``WaveNode`` counts ordered deterministically (``R-DEC-1``).
        fallback_label: ``"düzeltici/belirsiz"`` when ``status == "corrective_or_uncertain"``,
            otherwise ``None``.
        tentative: True when input data has a truncated start (``R-DEC-4``).
        partial_counts: Validated multi-leg substructures when no full recent count exists.
        rules_applied: Canonical ``RuleId`` tuple applied by the decision procedure.
        variants_truncated: R-PIV-2 (P38): more than ``VARIANT_LIMIT`` equal-wick choices, so
            only one candle of every group was parsed (``select_tied_pivots``).
    """

    status: CountStatus
    counts: tuple[WaveNode, ...]
    fallback_label: str | None
    tentative: bool
    rules_applied: tuple[RuleId, ...] = APPLIED_RULES
    attempted_groupings: int = field(default=0, compare=False)
    rejected_by_rule: tuple[RuleRejectionStat, ...] = field(default=(), compare=False)
    partial_counts: tuple[WaveNode, ...] = ()
    variants_truncated: bool = field(default=False, compare=False)


def _has_alternation(node: WaveNode) -> bool:
    """True if an impulse's waves 2 and 4 are one sharp, one sideways (G-ALT-1, R-DEC-1)."""
    if (
        node.structure is not StructureKind.IMPULSE
        or len(node.children) < MIN_CHILDREN_FOR_ALTERNATION
    ):
        return False
    return structures_alternate(node.children[1].structure, node.children[3].structure)


def coverage(node: WaveNode) -> int:
    """Bar range a count covers (R-DEC-6: wider counts rank first)."""
    return node.end_pivot_index - node.start_pivot_index


def _decision_sort_key(node: WaveNode) -> tuple[object, ...]:
    # R-DEC-6: widest coverage first; R-DEC-1: then alternation and cleaner structures.
    alternation_rank = 0 if _has_alternation(node) else 1
    return (-coverage(node), alternation_rank, _node_sort_key(node))


def _mark_tentative(node: WaveNode) -> WaveNode:
    """Mark root and its leading child as tentative ('olası') per R-DEC-4."""
    if not node.children:
        return replace(node, tentative=True)
    updated_first = _mark_tentative(node.children[0])
    return replace(
        node,
        tentative=True,
        children=(updated_first, *node.children[1:]),
    )


def analyze_pivots(
    pivots: Sequence[Pivot],
    *,
    mode: Literal["recent", "full"] = "full",
    max_depth: int = DEFAULT_MAX_DEPTH,
    max_counts_per_span: int = DEFAULT_MAX_COUNTS_PER_SPAN,
    position: WavePosition | None = None,
    truncated_start: bool = False,
    sub_scales: Sequence[Sequence[Pivot]] = (),
    lower_verifier: LegVerifier | None = None,
    allow_root_triangle: bool = False,
    on_parsed: Callable[[LegSource, tuple[Pivot, ...]], None] | None = None,
    wicks: Wicks | None = None,
    tie_rules: tuple[LegVerifier | None, Wicks | None] | None = None,
    span: CountSpan | None = None,
) -> ParseOutcome:
    """Run the full rule-based Elliott Wave decision procedure over ``pivots``.

    Implements:
        - ``R-DEC-1``: Returns all valid counts, ordering alternation-compliant and cleaner
          counts first deterministically.
        - ``R-DEC-2``: Never forces an impulse when no count satisfies the rules; returns
          ``status="corrective_or_uncertain"`` with ``fallback_label="düzeltici/belirsiz"``.
        - ``R-DEC-3``: Pivots are never mutated; equal-wick ``tie_group`` candidates are
          expanded immutably via ``limit_tie_variants``.
        - ``R-PIV-2``: at most ``VARIANT_LIMIT`` choices are parsed, all of them; above it only
          one candle of every group: the one with more of its two neighbouring legs verified
          inside, the first one when equal; ``variants_truncated`` is set.
        - ``R-DEC-4``: Marks counts ``tentative=True`` ("olası") when ``truncated_start=True``.

    Args:
        pivots: Source immutable pivot sequence.
        max_depth: Maximum recursive parsing depth.
        max_counts_per_span: Upper bound on retained counts per structure per span.
        position: Optional parent ``WavePosition`` constraint.
        truncated_start: Set True when leading market history is cut off (R-DEC-4).
        sub_scales: Finer pivot scales (next finer first) that verify legs which are atomic on
            ``pivots`` (R-FRC-4). Without them, atomic legs stay base degree and unverified.
        lower_verifier: R-FRC-5 lower timeframe verifier for legs no R-FRC-4 scale verifies;
            ``None`` without lower candles.
        allow_root_triangle: R-TRI-2 range analysis exception (P36): a count itself may be a
            triangle.
        on_parsed: P37: called once, after everything of the outcome has been read, with the last
            equal-wick variant and its leg verifications (their memo is then reusable). The
            outcome does not depend on it.
        wicks: R-UC-5: wicks of the candles ``pivots`` count; ``None``: the rule is not applied.
        tie_rules: ``(lower_verifier, wicks)`` that judge the legs of the R-PIV-2 choice above
            the limit; ``None``: those of the parse. The fallback search (R-DEC-8) gives the
            ones of the main search, so both count the same pivots.
        span: R-PIV-5 range analysis (P53): only counts from the range's start are searched, in
            both modes: to its last pivot and to every earlier one. ``partial_counts`` stays
            empty (such a pattern is a count here).

    Returns:
        An immutable ``ParseOutcome``.
    """
    if mode not in {"recent", "full"}:
        raise ValueError(f"mode must be 'recent' or 'full', got {mode!r}")

    # R-PIV-6: an outside bar is no count boundary on this scale; its high and low would
    # otherwise become a zero-length leg inside a tie variant.
    countable = without_outside_bars(pivots)
    if span is not None:
        countable = span.pin(countable)
    variants, variants_truncated = limit_tie_variants(countable, VARIANT_LIMIT)
    if variants_truncated:
        tie_verifier, tie_wicks = (lower_verifier, wicks) if tie_rules is None else tie_rules
        chosen = select_tied_pivots(
            countable,
            max_depth=max_depth,
            max_counts_per_span=max_counts_per_span,
            sub_scales=sub_scales,
            lower_verifier=tie_verifier,
            wicks=tie_wicks,
        )
        variants = (chosen,)
    # P43: one search for all variants (no pivot at all: the empty sequence).
    search = VariantSearch(
        variants or ((),),
        max_depth=max_depth,
        max_counts_per_span=max_counts_per_span,
        sub_scales=sub_scales,
        lower_verifier=lower_verifier,
        allow_root_triangle=allow_root_triangle,
        wicks=wicks,
    )

    unique_counts: dict[tuple[object, ...], WaveNode] = {}
    for node in search.roots(mode, position, span):
        if node.structure is StructureKind.UNKNOWN or not node.children:
            continue
        final_node = _mark_tentative(node) if truncated_start else node
        unique_counts.setdefault(_node_sort_key(final_node), final_node)
    attempted_groupings = search.attempted_groupings
    rejected_by_rule = search.rejected_by_rule
    partial_counts = (
        ()
        if unique_counts or span is not None
        else tuple(
            _mark_tentative(node) if truncated_start else node
            for node in search.partial_counts()
        )
    )
    if on_parsed is not None and variants:
        on_parsed(search.last_variant(), variants[-1])

    if not unique_counts:
        return ParseOutcome(
            status="corrective_or_uncertain",
            counts=(),
            fallback_label=FALLBACK_LABEL,
            tentative=truncated_start,
            rules_applied=APPLIED_RULES,
            attempted_groupings=attempted_groupings,
            rejected_by_rule=rejected_by_rule,
            partial_counts=tuple(
                sorted(
                    partial_counts,
                    key=lambda node: (
                        -node.end_pivot_index,
                        node.start_pivot_index,
                        _node_sort_key(node),
                    ),
                )
            ),
            variants_truncated=variants_truncated,
        )

    ordered = tuple(sorted(unique_counts.values(), key=_decision_sort_key))
    return ParseOutcome(
        status="counted",
        counts=ordered,
        fallback_label=None,
        tentative=truncated_start,
        rules_applied=APPLIED_RULES,
        attempted_groupings=attempted_groupings,
        rejected_by_rule=rejected_by_rule,
        variants_truncated=variants_truncated,
    )


__all__ = [
    "APPLIED_RULES",
    "FALLBACK_LABEL",
    "CountStatus",
    "ParseOutcome",
    "analyze_pivots",
    "coverage",
]
