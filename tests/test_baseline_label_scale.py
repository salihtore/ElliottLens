"""P19.4: the gold baseline also holds each gold count's N_label (P19.2) and its match ranks.

Regenerated once with the human's approval (Faz 19 instruction, 2026-12-07; PROGRESS note).
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from labels_snapshot import label_snapshot

from elliottlens.labels.compare import Comparison, CountMatch
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.label_scale import LabelScale, label_scales
from elliottlens.labels.regression import BASELINE_SETS, LABEL_KEY, baseline_entries, regressions

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "tests" / "gold" / "baseline.json"


def _row(n: int, exact: int | None) -> Comparison:
    match = None if exact is None else CountMatch(exact, "zigzag", (1, 2), None, False, (), True)
    return Comparison("k#c1", "zigzag", (1, 2), n, n, False, 1, match, match, None, None)


def _scales(n: int | None) -> dict[str, LabelScale]:
    return {"k#c1": LabelScale("k#c1", n, () if n is None else (n,), None if n else "x")}


def test_label_key_is_distinct_from_numeric_n() -> None:
    assert LABEL_KEY == "N_label"


def test_entries_hold_the_label_scale_row() -> None:
    entries = baseline_entries([], label_rows=[_row(16, 3)], label_scales=_scales(16))
    assert entries == {
        "k#c1": {LABEL_KEY: {"base_scale": 16, "exact": 3, "tolerant": 3, "error": None}}
    }


def test_count_without_label_scale_is_recorded_as_null() -> None:
    entries = baseline_entries([], label_rows=[], label_scales=_scales(None))
    assert entries == {
        "k#c1": {LABEL_KEY: {"base_scale": None, "exact": None, "tolerant": None, "error": None}}
    }


def test_label_scale_regressions() -> None:
    base = baseline_entries([], label_rows=[_row(16, 3)], label_scales=_scales(16))
    same = regressions(base, [], label_rows=[_row(16, 3)], label_scales=_scales(16))
    assert same == []
    worse = regressions(base, [], label_rows=[_row(16, 5)], label_scales=_scales(16))
    assert [kind for kind, _ in worse] == ["exact", "tolerant"]
    moved = regressions(base, [], label_rows=[_row(15, 3)], label_scales=_scales(15))
    assert [kind for kind, _ in moved] == ["label_scale"]
    gone = regressions(base, [], label_rows=[], label_scales=_scales(None))
    assert [kind for kind, _ in gone] == ["label_scale"]
    # A recent-mode row is picked through ``secondary`` exactly as for the per-N rows.
    recent = replace(_row(16, 3), mode="recent")
    assert regressions(
        base, [], label_rows=[replace(_row(16, 3), secondary=recent)],
        label_scales=_scales(16), mode="full",
    ) == []


def test_baseline_file_has_a_label_scale_entry_per_gold_count() -> None:
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    for name in BASELINE_SETS:
        for key, by_scale in data["sets"][name].items():
            assert LABEL_KEY in by_scale, f"{name} {key}"


def test_baseline_label_scales_match_the_gold_set() -> None:
    data = json.loads(BASELINE.read_text(encoding="utf-8"))
    for name in BASELINE_SETS:
        directory = ROOT / name
        if not directory.is_dir() or not any(directory.glob("*.json")):
            continue
        if name == "data/labels":
            # P31: condition pinning. The baseline covers the 9 counts of the P31 snapshot and is
            # not rewritten (human decision at the P31 gate); later labels are not in it.
            directory = label_snapshot("P31")
        scales = label_scales(discover_label_set(directory))
        recorded = {k: v[LABEL_KEY]["base_scale"] for k, v in data["sets"][name].items()}
        assert recorded == {k: s.n for k, s in scales.items()}, name


@pytest.mark.skipif(
    not (ROOT / "data" / "labels").is_dir(), reason="data/labels/ not present (git-ignored)."
)
def test_real_baseline_label_scales() -> None:
    data = json.loads(BASELINE.read_text(encoding="utf-8"))["sets"]["data/labels"]
    assert data["SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2"][LABEL_KEY]["base_scale"] == 28
    assert data["AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1"][LABEL_KEY]["base_scale"] is None
