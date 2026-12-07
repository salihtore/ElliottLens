"""Gold count match-rank regression (P17.5).

The baseline (``tests/gold/baseline.json``) holds, per gold count and N, the best exact and
±2-bar match ranks and whether the analysis failed. A rank may improve; it must not get worse,
a match must not disappear, a gold count must not vanish, and a new analysis error is a
regression. The baseline is only rewritten with the human's approval.

P18.4: comparison rows are full-mode (primary) with a recent-mode ``secondary``. The baseline
file names its mode (``"mode"``); a baseline without one was recorded in P17.4's recent mode.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from elliottlens.labels.compare import (
    COMPARE_MODE,
    PRIMARY_MODE,
    CompareMode,
    Comparison,
    ComparisonCache,
    compare_gold_set,
    compare_gold_set_at_label_scale,
    shared_comparison_cache,
)
from elliottlens.labels.goldset import GoldSet
from elliottlens.labels.label_scale import LabelScale, label_scales

# Gold sets under regression, relative to the repository root. ``data/`` is git-ignored, so
# the synthetic regression set keeps the check meaningful where the real set is absent (CI).
BASELINE_SETS: tuple[str, ...] = ("data/labels", "tests/fixtures/labels/regression")
AUTO_KEY = "oto"
# P19.4: baseline key of the label-fit N comparison (never a number, so it cannot collide).
LABEL_KEY = "N_label"
_ENTRY_FIELDS: tuple[str, ...] = ("base_scale", "exact", "tolerant", "error")
# Mode of a baseline document without a ``"mode"`` key (P17.5 recorded recent-mode ranks).
LEGACY_BASELINE_MODE: CompareMode = COMPARE_MODE

Entry = dict[str, Any]


def scale_key(pivot_scale: int | None) -> str:
    """Baseline key of an N: ``"oto"`` for R-PIV-5, else the number as text."""
    return AUTO_KEY if pivot_scale is None else str(pivot_scale)


def _entry(row: Comparison) -> Entry:
    return {
        "base_scale": row.base_scale,
        "exact": None if row.exact is None else row.exact.rank,
        "tolerant": None if row.tolerant is None else row.tolerant.rank,
        "error": row.error,
    }


def baseline_entries(
    rows: Sequence[Comparison],
    *,
    label_rows: Sequence[Comparison] = (),
    label_scales: Mapping[str, LabelScale] | None = None,
) -> dict[str, dict[str, Entry]]:
    """``{gold key: {N key: {base_scale, exact, tolerant, error}}}`` from comparison rows.

    P19.4: with ``label_scales``, every gold count also gets a ``LABEL_KEY`` entry: the
    N_label comparison of ``label_rows`` (``base_scale`` = N_label), or all ``None`` when the
    count has no N_label.
    """
    out: dict[str, dict[str, Entry]] = {}
    for row in rows:
        out.setdefault(row.key, {})[scale_key(row.pivot_scale)] = _entry(row)
    if label_scales is not None:
        by_key = {row.key: row for row in label_rows}
        for key in label_scales:
            row = by_key.get(key)
            out.setdefault(key, {})[LABEL_KEY] = (
                _entry(row) if row is not None else dict.fromkeys(_ENTRY_FIELDS)
            )
    return {key: dict(sorted(value.items())) for key, value in sorted(out.items())}


@dataclass(frozen=True, slots=True)
class BaselineComparisons:
    """Everything a baseline records for one gold set (per-N rows and N_label rows)."""

    rows: tuple[Comparison, ...]
    label_rows: tuple[Comparison, ...]
    label_scales: dict[str, LabelScale]

    def entries(self) -> dict[str, dict[str, Entry]]:
        """Baseline entries in the primary (full) mode."""
        return baseline_entries(
            rows_in_mode(self.rows, PRIMARY_MODE),
            label_rows=rows_in_mode(self.label_rows, PRIMARY_MODE),
            label_scales=self.label_scales,
        )

    def regressions(
        self, baseline: Mapping[str, Mapping[str, Entry]], *, mode: CompareMode
    ) -> list[tuple[str, str]]:
        """``regressions`` of these comparisons against ``baseline`` recorded in ``mode``."""
        return regressions(
            baseline,
            self.rows,
            mode=mode,
            label_rows=self.label_rows,
            label_scales=self.label_scales,
        )


def baseline_comparisons(
    gold: GoldSet, *, cache: ComparisonCache | None = None
) -> BaselineComparisons:
    """Per-N comparisons (``COMPARE_SCALES``) and N_label comparisons sharing one cache."""
    cache = shared_comparison_cache() if cache is None else cache
    scales = label_scales(gold)
    return BaselineComparisons(
        compare_gold_set(gold, cache=cache),
        compare_gold_set_at_label_scale(gold, scales, cache=cache),
        scales,
    )


def _worse(before: int | None, after: int | None) -> bool:
    if before is None:
        return False
    return after is None or after > before


def rows_in_mode(rows: Sequence[Comparison], mode: CompareMode) -> list[Comparison]:
    """The comparisons of ``rows`` in ``mode`` (the row itself or its ``secondary``)."""
    picked: list[Comparison] = []
    for row in rows:
        chosen = row if row.mode == mode else row.secondary
        if chosen is None or chosen.mode != mode:
            raise ValueError(f"{row.key}: no {mode} comparison")
        picked.append(chosen)
    return picked


def baseline_mode(document: Mapping[str, Any]) -> CompareMode:
    """Mode a baseline document was recorded in."""
    mode = document.get("mode", LEGACY_BASELINE_MODE)
    if mode not in ("full", "recent"):
        raise ValueError(f"baseline mode {mode!r} is not full/recent")
    return mode  # type: ignore[no-any-return]


def regressions(
    baseline: Mapping[str, Mapping[str, Entry]],
    rows: Sequence[Comparison],
    *,
    mode: CompareMode = PRIMARY_MODE,
    label_rows: Sequence[Comparison] = (),
    label_scales: Mapping[str, LabelScale] | None = None,
) -> list[tuple[str, str]]:
    """Every regression as ``(kind, message)``; kinds: exact, tolerant, error, missing,
    label_scale (P19.4: a gold count's N_label changed or disappeared).

    ``mode`` is the mode the baseline was recorded in; the rows' comparison in that mode is
    checked. Gold counts or N values absent from the baseline are new and never a regression.
    """
    current = baseline_entries(
        rows_in_mode(rows, mode),
        label_rows=rows_in_mode(label_rows, mode),
        label_scales=label_scales,
    )
    found: list[tuple[str, str]] = []
    for key, by_scale in baseline.items():
        for n, before in by_scale.items():
            after = current.get(key, {}).get(n)
            if after is None:
                found.append(("missing", f"{key} N={n}: baseline'da var, altın kümede yok"))
                continue
            if n == LABEL_KEY and before["base_scale"] != after["base_scale"]:
                change = f"{before['base_scale']} → {after['base_scale']}"
                found.append(("label_scale", f"{key} N_label değişti {change}"))
                continue
            for field in ("exact", "tolerant"):
                if _worse(before[field], after[field]):
                    change = f"{before[field]} → {after[field]}"
                    found.append((field, f"{key} N={n}: {field} sırası kötüleşti {change}"))
            if before["error"] is None and after["error"] is not None:
                found.append(("error", f"{key} N={n}: yeni analiz hatası: {after['error']}"))
    return found


__all__ = [
    "AUTO_KEY",
    "BASELINE_SETS",
    "LABEL_KEY",
    "LEGACY_BASELINE_MODE",
    "BaselineComparisons",
    "baseline_comparisons",
    "baseline_entries",
    "baseline_mode",
    "regressions",
    "rows_in_mode",
    "scale_key",
]
