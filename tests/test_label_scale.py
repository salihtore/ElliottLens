"""P19.2: label-fit N (N_label) — the largest N in 2..30 at which every pivot of a gold count is
a detector pivot of the same kind. A measurement option, not a rule: audit (P17.3) and
comparison (P18.4, full and recent) also run with count scale N_label and the R-FRC-4 fine
scales N_label/2, N_label/4 (min 2).
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from labels_snapshot import label_snapshot
from script_loader import load_script
from strict_audit import audit_count

from elliottlens.labels.audit import AuditStatus
from elliottlens.labels.compare import (
    PRIMARY_MODE,
    SECONDARY_MODE,
    ComparisonCache,
    compare_gold_set,
    compare_gold_set_at_label_scale,
)
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.label_scale import (
    LABEL_SCALE_MAX,
    LABEL_SCALE_MIN,
    label_scale,
    label_scales,
)
from elliottlens.pivots.detector import extract_pivots

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"


@pytest.fixture(scope="module")
def fixture_set():  # type: ignore[no-untyped-def]
    return discover_label_set(FIXTURES)


def _count(gold, count_id: str):  # type: ignore[no-untyped-def]
    for key, label_file, count in gold.gold_counts():
        if key == f"{STEM}#{count_id}":
            return key, label_file, count
    raise AssertionError(count_id)


def _holds(series, count, n: int) -> bool:  # type: ignore[no-untyped-def]
    keys = {(p.index, p.kind) for p in extract_pivots(series, n)}
    return all((p.bar, p.kind) in keys for p in count.pivots)


def test_range_is_two_to_thirty() -> None:
    assert (LABEL_SCALE_MIN, LABEL_SCALE_MAX) == (2, 30)


def test_label_scale_is_the_largest_n_holding_every_pivot(fixture_set) -> None:  # type: ignore[no-untyped-def]
    for key, label_file, count in fixture_set.gold_counts():
        result = label_scale(label_file.series, count, key=key)
        holding = tuple(
            n for n in range(2, 31) if _holds(label_file.series, count, n)
        )
        assert result.candidates == holding
        assert result.n == (max(holding) if holding else None)
        assert result.reason is None
    _, lf, c1 = _count(fixture_set, "c1")
    assert label_scale(lf.series, c1, key="k").n == 4


def test_no_label_scale_when_a_pivot_is_on_the_last_candle(fixture_set) -> None:  # type: ignore[no-untyped-def]
    _, label_file, count = _count(fixture_set, "c1")
    last = len(label_file.series) - 1
    pivots = (*count.pivots[:-1], replace(count.pivots[-1], bar=last))
    result = label_scale(label_file.series, replace(count, pivots=pivots), key="k")
    assert result.n is None
    assert result.candidates == ()
    assert result.reason is not None
    label = count.pivots[-1].label
    assert f"{label}@{last}" in result.reason
    assert "veri sonuna 0 mum" in result.reason
    assert "R-PIV-1" in result.reason


def test_no_label_scale_when_a_pivot_is_no_extremum(fixture_set) -> None:  # type: ignore[no-untyped-def]
    _, label_file, count = _count(fixture_set, "c1")
    series = label_file.series
    target = count.pivots[2]
    raw = {(p.index, p.kind) for n in range(2, 31) for p in extract_pivots(series, n)}
    bar = next(
        b
        for b in range(3, len(series) - 3)
        if (b, target.kind) not in raw and b not in {p.bar for p in count.pivots}
    )
    pivots = (*count.pivots[:2], replace(target, bar=bar), *count.pivots[3:])
    result = label_scale(series, replace(count, pivots=pivots), key="k")
    assert result.n is None
    assert result.reason is not None
    assert f"{target.label}@{bar}" in result.reason
    assert "hiçbir N" in result.reason


def test_label_scales_cover_every_gold_count(fixture_set) -> None:  # type: ignore[no-untyped-def]
    scales = label_scales(fixture_set)
    assert list(scales) == [key for key, _, _ in fixture_set.gold_counts()]
    assert scales[f"{STEM}#c1"].n == 4


def test_audit_with_label_scale_uses_it_as_count_scale(fixture_set) -> None:  # type: ignore[no-untyped-def]
    key, label_file, count = _count(fixture_set, "c1")
    n = label_scale(label_file.series, count, key=key).n
    assert n == 4
    audit = audit_count(label_file.series, count, key=key, base_scale=n, count_scale=n)
    assert audit.base_scale == 4
    assert not audit.base_scale_auto
    assert audit.scales == (2, 4, 8, 16)  # fine 4/2 = 2, 4/4 -> min 2; count 4, 8, 16
    assert audit.count_scale == 4
    assert audit.status in (AuditStatus.VALID, AuditStatus.INVALID)


def test_audit_count_scale_that_does_not_hold_the_count(fixture_set) -> None:  # type: ignore[no-untyped-def]
    key, label_file, count = _count(fixture_set, "c1")
    audit = audit_count(label_file.series, count, key=key, base_scale=8, count_scale=8)
    assert not _holds(label_file.series, count, 8)
    assert audit.count_scale is None
    assert audit.status is AuditStatus.NOT_ON_SCALE


def test_compare_at_label_scale_full_and_recent(fixture_set) -> None:  # type: ignore[no-untyped-def]
    scales = label_scales(fixture_set)
    cache = ComparisonCache()
    rows = compare_gold_set_at_label_scale(fixture_set, scales, cache=cache)
    assert [r.key for r in rows] == [k for k, s in scales.items() if s.n is not None]
    for row in rows:
        assert row.pivot_scale == scales[row.key].n == row.base_scale
        assert not row.base_scale_auto
        assert row.mode == PRIMARY_MODE
        assert row.secondary is not None and row.secondary.mode == SECONDARY_MODE
    # Same analyses as the per-N comparison when N coincides (shared cache, no rerun).
    plain = compare_gold_set(fixture_set, scales=(4,), cache=cache)
    c1 = next(r for r in rows if r.key == f"{STEM}#c1")
    same = next(r for r in plain if r.key == f"{STEM}#c1")
    assert c1 == same


def test_report_label_scale_table(fixture_set) -> None:  # type: ignore[no-untyped-def]
    report = load_script("gold_report")
    table = report.render_label_scale_section(fixture_set, strict=True)
    lines = table.splitlines()
    header = next(line for line in lines if line.startswith("| Altın sayım |"))
    assert "Oto N" in header and "N_label" in header
    row = next(line for line in lines if f"{STEM}#c1" in line and line.startswith("|"))
    cells = [c.strip() for c in row.split("|")[1:-1]]
    assert cells[header.split("|")[1:-1].index(" N_label ")] == "4"


def test_real_gold_set_label_scales() -> None:
    # P31: condition pinning, not loosening: the expected scales are those of the 9 counts of the
    # P31 snapshot; a label saved to data/labels later does not change them.
    scales = label_scales(discover_label_set(label_snapshot("P31")))
    by_key = {k: s.n for k, s in scales.items()}
    assert by_key == {
        "AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1": None,
        "SOLUSDT_15m_20261203T1330Z_20261207T0115Z#c1": None,
        "SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c1": 16,
        "SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c2": 28,
        "SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1)#c3": None,
        "SOLUSDT_1m_20261206T1830Z_20261206T1952Z#c1": None,
        "SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c1": 5,
        "SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c2": 2,
        "SOLUSDT_5m_20261205T1535Z_20261206T2320Z#c3": 3,
    }
    for key, s in scales.items():
        assert (s.reason is None) == (s.n is not None), key
    assert "C@91" in str(scales["AVAXUSDT_1h_20261202T2100Z_20261206T1700Z#c1"].reason)
