"""P17.5: gold count match ranks must not get worse than ``tests/gold/baseline.json``.

The baseline is only updated with the human's approval (PROGRESS.md note); never edit it to
make this test pass.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path

import pytest
from labels_snapshot import label_snapshot
from rule_changes import with_rule_changes
from script_loader import load_script

from elliottlens.labels.compare import Comparison, CountMatch
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.regression import (
    BASELINE_SETS,
    baseline_comparisons,
    baseline_entries,
    baseline_mode,
    regressions,
)

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "tests" / "gold" / "baseline.json"


def _baseline() -> dict:
    return json.loads(BASELINE.read_text(encoding="utf-8"))


def _row(exact: int | None, tolerant: int | None, error: str | None = None) -> Comparison:
    def match(rank: int | None) -> CountMatch | None:
        if rank is None:
            return None
        return CountMatch(rank, "zigzag", (1, 2, 3, 4), None, False, (), True)

    return Comparison(
        "k#c1", "zigzag", (1, 2, 3, 4), 10, 10, False, 1, match(exact), match(tolerant), None, error
    )


def test_baseline_entry_shape() -> None:
    entries = baseline_entries([_row(2, 1), replace(_row(None, None), pivot_scale=None)])
    assert entries == {
        "k#c1": {
            "10": {"base_scale": 10, "exact": 2, "tolerant": 1, "error": None},
            "oto": {"base_scale": 10, "exact": None, "tolerant": None, "error": None},
        }
    }


@pytest.mark.parametrize(
    ("current", "expected"),
    [
        (_row(2, 1), []),
        (_row(1, 1), []),  # better is fine
        (_row(3, 1), ["exact"]),
        (_row(None, 1), ["exact"]),
        (_row(2, 2), ["tolerant"]),
        (_row(2, 1, "ValueError: x"), ["error"]),
    ],
)
def test_regressions_detect_worse_ranks(current: Comparison, expected: list[str]) -> None:
    baseline = baseline_entries([_row(2, 1)])
    found = regressions(baseline, [current])
    assert [kind for kind, _ in found] == expected
    assert all("k#c1" in message for _, message in found)


def test_missing_gold_count_is_a_regression() -> None:
    baseline = baseline_entries([_row(2, 1)])
    found = regressions(baseline, [])
    assert [kind for kind, _ in found] == ["missing"]


def test_new_gold_count_is_not_a_regression() -> None:
    assert regressions({}, [_row(2, 1)]) == []


def test_baseline_file_covers_the_configured_sets() -> None:
    data = _baseline()
    assert "insan onayı" in data["note"]
    assert set(data["sets"]) == set(BASELINE_SETS)
    regression = data["sets"]["tests/fixtures/labels/regression"]
    (entry,) = regression.values()
    assert entry["10"]["exact"] == 1


@pytest.mark.slow  # P30 (human decision at the P30 gate)
@pytest.mark.parametrize("set_name", BASELINE_SETS)
def test_gold_ranks_do_not_get_worse(set_name: str) -> None:
    directory = ROOT / set_name
    if not directory.is_dir() or not any(directory.glob("*.json")):
        pytest.skip(f"{set_name} not present (data/ is git-ignored).")
    if set_name == "data/labels":
        # P32 (human decision, 2026-12-18): condition pinning, not loosening. On 2026-12-18
        # crypto-chart's labels:extend lengthened three main CSVs in data/labels (PR #48), which
        # moved N_label of AVAX 1h c1 and SOL 15m c1 from None to 6. The baseline covers the 9
        # counts of the P31 snapshot, so it is checked against that snapshot; the expected
        # values are unchanged.
        directory = label_snapshot("P31")
    # P19.4: per-N rows and the N_label rows (and N_label itself) are checked.
    comparisons = baseline_comparisons(discover_label_set(directory))
    # P18.4: checked in the mode the baseline was recorded in (P17.5: recent).
    data = _baseline()
    found = comparisons.regressions(data["sets"][set_name], mode=baseline_mode(data))
    assert not found, "\n".join(message for _, message in found)


def test_baseline_is_recorded_in_the_primary_full_mode() -> None:
    """P18.7 (one-time human approval): regenerated after the v2 import and P18.1-P18.4."""
    from elliottlens.labels.compare import PRIMARY_MODE

    data = _baseline()
    assert baseline_mode(data) == PRIMARY_MODE == "full"
    # P31: condition pinning. The baseline covers the 9 counts of the P31 snapshot and is not
    # rewritten (human decision at the P31 gate); labels saved later are not in it.
    keys = {key for key, _, _ in discover_label_set(label_snapshot("P31")).gold_counts()}
    assert set(data["sets"]["data/labels"]) == keys


P19_COMMAND = "scripts/gold_report.py --phase P19 --out docs/quality/P19_gold_report.md"


@pytest.mark.slow  # P30 (human decision at the P30 gate)
def test_committed_p19_report_is_reproducible() -> None:
    """P19.5 (moved here in P20.0): same file as the regression test, so one xdist worker
    (``--dist loadfile``) computes the real-set N_label analyses once for both."""
    # P27: condition pinning, not loosening. The report was made from data/labels as it was
    # then (v1 files, no lower timeframe data); data/labels later gained lower data and v2
    # upgrades. It is reproduced from the pinned snapshot of that state (sha256 manifest in
    # tests/data/labels_snapshot_P19.json); the expected text (the frozen file) is unchanged.
    labels = label_snapshot("P19")
    report = load_script("gold_report")
    committed = (ROOT / "docs" / "quality" / "P19_gold_report.md").read_text(encoding="utf-8")
    # P35: strict is the audit the frozen reports were made with (condition pinning); P47: so is
    # the engine without R-UC-5.
    rendered = report.render_report(
        labels, phase="P19", shown_dir="data/labels", strict=True, wave_ends=False
    )
    # P31: the frozen text plus the listed line changes of rule set v2 (``rule_changes.py``).
    assert with_rule_changes("P19", committed) == rendered, P19_COMMAND


P28_COMMAND = "scripts/gold_report.py --phase P28 --out docs/quality/P28_gold_report.md"


@pytest.mark.slow
def test_committed_p28_report_is_reproducible() -> None:
    """P28.2: the report with the lower timeframe data and cause (d), from the P28 snapshot
    (the label set as the report was made; a later backfill changes data/labels, not this)."""
    labels = label_snapshot("P28")
    report = load_script("gold_report")
    committed = (ROOT / "docs" / "quality" / "P28_gold_report.md").read_text(encoding="utf-8")
    rendered = report.render_report(
        labels, phase="P28", shown_dir="data/labels", strict=True, wave_ends=False
    )
    # P31: the frozen text plus the listed line changes of rule set v2 (``rule_changes.py``).
    assert with_rule_changes("P28", committed) == rendered, P28_COMMAND


@pytest.mark.slow  # P31 (human decision at the P31 gate)
def test_committed_p31_rules_impact_is_reproducible() -> None:
    """P31.6: old rules (recorded) against the current ones, on the P31 snapshot. Here so that
    the analyses of the gold set are shared with the tests above."""
    script = load_script("rules_impact")
    old = json.loads(script.OLD_RECORD.read_text(encoding="utf-8"))
    rendered = script.render(old, script.measure(discover_label_set(label_snapshot("P31"))))
    assert script.DEFAULT_OUT.read_text(encoding="utf-8") == rendered, "scripts/rules_impact.py"
