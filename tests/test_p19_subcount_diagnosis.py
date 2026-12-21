"""P19.7: why the gold sub-count SOL 5m c2 (wave 1 of c1, bars 300->314) is no node of the tool's
trees. Pins the facts of ``docs/quality/P19_subcount_diagnosis.md`` (rules unchanged):

* scale: c1's inner pivots (314, 318, 326, 329) are pivots only on R-FRC-4 verification scales
  for Oto N 7 and N = 10, 15, 20 (never on a count scale), so no count can have a leg ending
  at 314; c2's inner pivots (304, 306, 309, 310) exist only on scale 2;
* resolution: at c1's N_label 5 the leg 300->314 is verified on scale 2 as a diagonal with
  exactly c2's bars, but c1's legs 2-5 are atomic down to scale 2 (R-FRC-4 floor), so c1 is
  invalid and no count has a wave "1" from 300 to 314;
* max_depth: not the cause — c2 would be a depth-1 node; with depth 3 there is still none.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from labels_snapshot import label_snapshot
from strict_audit import audit_count

from elliottlens.api.service import analysis_levels, rank_levels
from elliottlens.labels.audit import Frc3Cause
from elliottlens.labels.goldset import discover_label_set
from elliottlens.parser.near_miss import diagnose_leg
from elliottlens.parser.recursive import WaveNode

ROOT = Path(__file__).resolve().parent.parent
# P40 (human decision) moved every SOL label out of data/labels. Condition pinning: the facts
# are read from the P37 snapshot (same SOL 5m file, sha256 checked by ``label_snapshot``).
GOLD = ROOT / "data" / "labels_snapshots" / "P37"
STEM = "SOLUSDT_5m_20261205T1535Z_20261206T2320Z"
NOTE = ROOT / "docs" / "quality" / "P19_subcount_diagnosis.md"
TOL = 2

pytestmark = pytest.mark.skipif(
    not (GOLD / f"{STEM}.json").is_file(), reason="data/ not present (git-ignored)."
)


@pytest.fixture(scope="module")
def sol5m():  # type: ignore[no-untyped-def]
    gold = discover_label_set(label_snapshot("P37"))
    counts = {c.id: (key, lf, c) for key, lf, c in gold.gold_counts() if key.startswith(STEM)}
    return counts


def _present(levels, bar: int, kind: str) -> tuple[int, ...]:  # type: ignore[no-untyped-def]
    return tuple(s for s in sorted(levels) if any(p.index == bar and p.kind == kind for p in levels[s]))


def _nodes(node: WaveNode):  # type: ignore[no-untyped-def]
    yield node
    for child in node.children:
        yield from _nodes(child)


def test_note_exists_and_names_the_three_suspects() -> None:
    text = NOTE.read_text(encoding="utf-8")
    for word in ("max_depth", "ölçek", "çözünürlük", "R-FRC-4", "300→314"):
        assert word in text, word


def test_scale_inner_pivots_are_never_count_scale_pivots(sol5m) -> None:  # type: ignore[no-untyped-def]
    _, lf, c1 = sol5m["c1"]
    _, _, c2 = sol5m["c2"]
    for n in (7, 10, 15, 20):
        levels = analysis_levels(lf.series, n)
        for p in c1.pivots[1:-1]:
            assert not set(_present(levels.pivots_by_scale, p.bar, p.kind)) & set(
                levels.count_scales
            ), (n, p.label)
    for n in (2, 5, 7, 10):
        levels = analysis_levels(lf.series, n).pivots_by_scale
        for p in c2.pivots[1:-1]:
            assert _present(levels, p.bar, p.kind) == (2,), (n, p.label)


def test_resolution_c1_fails_on_legs_2_to_5_while_leg_1_is_c2(sol5m) -> None:  # type: ignore[no-untyped-def]
    key, lf, c1 = sol5m["c1"]
    _, _, c2 = sol5m["c2"]
    audit = audit_count(lf.series, c1, key=key, base_scale=5, count_scale=5)
    leg1, *rest = audit.legs
    assert (leg1.start_bar, leg1.end_bar, leg1.verified_scale) == (300, 314, 2)
    assert leg1.verified_structures == ("diagonal",)
    assert all(leg.frc3_cause is Frc3Cause.RESOLUTION_LIMIT for leg in rest)
    levels = analysis_levels(lf.series, 5).pivots_by_scale
    diag = diagnose_leg(levels, start_bar=300, end_bar=314, scale=5, remaining_depth=1)
    level = next(lv for lv in diag.levels if lv.scale == 2)
    clean = [c for c in level.candidates if not c.violations]
    assert [(c.structure.value, c.pivot_indices) for c in clean] == [
        ("diagonal", tuple(p.bar for p in c2.pivots))
    ]


@pytest.mark.parametrize("n", [5, 7])
@pytest.mark.parametrize("mode", ["full", "recent"])
def test_max_depth_is_not_the_cause(sol5m, n: int, mode: str) -> None:  # type: ignore[no-untyped-def]
    _, lf, _ = sol5m["c1"]
    _, ranking = rank_levels(
        lf.series, analysis_levels(lf.series, n), mode=mode, max_depth=3, top_k=None
    )
    wave_one = [
        node
        for item in ranking.ranked_counts
        for node in _nodes(item.count)
        if node.label == "1"
        and abs(node.start_pivot_index - 300) <= TOL
        and abs(node.end_pivot_index - 314) <= TOL
    ]
    assert wave_one == []
