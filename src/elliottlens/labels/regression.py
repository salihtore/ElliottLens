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
from typing import Any

from elliottlens.labels.compare import COMPARE_MODE, PRIMARY_MODE, CompareMode, Comparison

# Gold sets under regression, relative to the repository root. ``data/`` is git-ignored, so
# the synthetic regression set keeps the check meaningful where the real set is absent (CI).
BASELINE_SETS: tuple[str, ...] = ("data/labels", "tests/fixtures/labels/regression")
AUTO_KEY = "oto"
# Mode of a baseline document without a ``"mode"`` key (P17.5 recorded recent-mode ranks).
LEGACY_BASELINE_MODE: CompareMode = COMPARE_MODE

Entry = dict[str, Any]


def scale_key(pivot_scale: int | None) -> str:
    """Baseline key of an N: ``"oto"`` for R-PIV-5, else the number as text."""
    return AUTO_KEY if pivot_scale is None else str(pivot_scale)


def baseline_entries(rows: Sequence[Comparison]) -> dict[str, dict[str, Entry]]:
    """``{gold key: {N key: {base_scale, exact, tolerant, error}}}`` from comparison rows."""
    out: dict[str, dict[str, Entry]] = {}
    for row in rows:
        out.setdefault(row.key, {})[scale_key(row.pivot_scale)] = {
            "base_scale": row.base_scale,
            "exact": None if row.exact is None else row.exact.rank,
            "tolerant": None if row.tolerant is None else row.tolerant.rank,
            "error": row.error,
        }
    return {key: dict(sorted(value.items())) for key, value in sorted(out.items())}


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
) -> list[tuple[str, str]]:
    """Every regression as ``(kind, message)``; kinds: exact, tolerant, error, missing.

    ``mode`` is the mode the baseline was recorded in; the rows' comparison in that mode is
    checked. Gold counts or N values absent from the baseline are new and never a regression.
    """
    current = baseline_entries(rows_in_mode(rows, mode))
    found: list[tuple[str, str]] = []
    for key, by_scale in baseline.items():
        for n, before in by_scale.items():
            after = current.get(key, {}).get(n)
            if after is None:
                found.append(("missing", f"{key} N={n}: baseline'da var, altın kümede yok"))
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
    "LEGACY_BASELINE_MODE",
    "baseline_entries",
    "baseline_mode",
    "regressions",
    "rows_in_mode",
    "scale_key",
]
