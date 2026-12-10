"""P28.1: same-kind neighbours (HH/LL) in the lower timeframe pivots are R-PIV-2 ties.

The lower levels of R-FRC-5 come from the pivot detector, which keeps equal-wick double
tops/bottoms as one ``tie_group`` (R-PIV-2) instead of applying R-PIV-3 to them. The parser
collapses each tie run before parsing (``_sanitize_ties``, R-DEC-3: pivots unchanged), so the
sequence it parses alternates (R-PIV-3). Not a bug; report: ``docs/quality/P28_lower_pivots.md``.
"""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

import pytest

from elliottlens.api.service import analysis_levels
from elliottlens.labels.goldset import discover_label_set
from elliottlens.parser.recursive import _sanitize_ties
from elliottlens.pivots.scale_selection import select_pivot_scale

ROOT = Path(__file__).resolve().parent.parent
REAL_LABELS = ROOT / "data" / "labels"


def _real_lower_levels() -> list[tuple[str, int, tuple]]:
    gold = discover_label_set(REAL_LABELS)
    found = []
    for entry in gold.entries:
        label_file = entry.label_file
        if label_file is None or label_file.lower is None:
            continue
        series = label_file.analysis_series()
        lower = analysis_levels(series, select_pivot_scale(series), lower=label_file.lower).lower
        assert lower is not None
        found.extend(
            (entry.json_path.name, scale, level)
            for scale, level in zip(lower.scales, lower.levels, strict=True)
        )
    return found


@pytest.mark.skipif(not REAL_LABELS.is_dir(), reason="data/labels is not in git")
def test_every_same_kind_neighbour_in_the_lower_pivots_is_one_tie_group() -> None:
    levels = _real_lower_levels()
    assert levels
    ties = 0
    for name, scale, level in levels:
        for a, b in pairwise(level):
            if a.kind != b.kind:
                continue
            assert a.tie_group is not None and a.tie_group == b.tie_group, (name, scale, a, b)
            assert a.price == b.price  # R-PIV-2: exactly equal wicks (R-MEAS-1)
            ties += 1
    assert ties > 0  # e.g. SOLUSDT_5m c1 leg 3, scale 3: 61.94 at 18:16 and 18:17


@pytest.mark.skipif(not REAL_LABELS.is_dir(), reason="data/labels is not in git")
def test_the_parsed_lower_sequence_alternates() -> None:
    for name, scale, level in _real_lower_levels():
        parsed = _sanitize_ties(level, frozenset())
        for a, b in pairwise(parsed):
            # An outside candle (R-PIV-6) carries a high and a low pivot at one index.
            assert a.kind != b.kind, (name, scale, a, b)
