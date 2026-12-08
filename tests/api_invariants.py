"""Contract invariants of an ``AnalyzeResponse`` shared by several tests (P24.4)."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from elliottlens.api.models import AnalyzeResponse


def _nodes(node: dict[str, Any]) -> Iterator[dict[str, Any]]:
    yield node
    for child in node.get("children", ()):
        yield from _nodes(child)


def tree_bars(result: AnalyzeResponse) -> set[int]:
    """Every ``pivot_indices`` bar of every ``ranked_counts[].tree`` node."""
    return {
        bar
        for rc in result.ranked_counts
        for node in _nodes(rc.tree)
        for bar in node["pivot_indices"]
    }


def missing_tree_pivots(result: AnalyzeResponse) -> set[int]:
    """P24.4: tree bars found in neither ``pivots`` nor ``verification_pivots`` (must be empty).

    Contract (docs/contracts/analysis_api.md): every ``pivot_indices`` bar of
    ``ranked_counts[].tree`` is in ``pivots`` or ``verification_pivots``, so a client without
    candles (``include_candles=false``) can read each tree pivot's price and kind.
    """
    listed = {p.index for p in result.pivots} | {p.index for p in result.verification_pivots}
    return tree_bars(result) - listed
