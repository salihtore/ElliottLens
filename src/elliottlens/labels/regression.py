"""Gold count match-rank regression (P17.5).

The baseline (``tests/gold/baseline.json``) holds, per gold count and N, the best exact and
±2-bar match ranks and whether the analysis failed. A rank may improve; it must not get worse,
a match must not disappear, a gold count must not vanish, and a new analysis error is a
regression. The baseline is only rewritten with the human's approval.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

from elliottlens.labels.compare import Comparison

# Gold sets under regression, relative to the repository root. ``data/`` is git-ignored, so
# the synthetic regression set keeps the check meaningful where the real set is absent (CI).
BASELINE_SETS: tuple[str, ...] = ("data/labels", "tests/fixtures/labels/regression")
AUTO_KEY = "oto"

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


def regressions(
    baseline: Mapping[str, Mapping[str, Entry]], rows: Sequence[Comparison]
) -> list[tuple[str, str]]:
    """Every regression as ``(kind, message)``; kinds: exact, tolerant, error, missing.

    Gold counts or N values absent from the baseline are new and never a regression.
    """
    current = baseline_entries(rows)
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


__all__ = ["AUTO_KEY", "BASELINE_SETS", "baseline_entries", "regressions", "scale_key"]
