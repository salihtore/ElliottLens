"""P30: coarser lower candles (1s -> 5s/15s) for the 1m labels, measured only in a script.

``scripts/coarse_lower_report.py`` changes neither the engine nor the interval mapping (1m -> 1s)
nor the rules.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from labels_snapshot import label_snapshot
from rule_changes import with_rule_changes
from script_loader import load_script

from elliottlens.data.loader import load_csv
from elliottlens.data.schema import Candle, OHLCVSeries
from elliottlens.labels.audit import audit_count
from elliottlens.labels.goldset import discover_label_set
from elliottlens.parser.near_miss import (
    LegScaleDiagnosis,
    LegScaleStatus,
    NearMiss,
    NearMissViolation,
)
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
from elliottlens.validators.types import StructureKind

ROOT = Path(__file__).resolve().parent.parent
START = datetime(2026, 1, 1, tzinfo=UTC)

report = load_script("coarse_lower_report")

# P30 (human decision at the P30 gate): the whole P30 measurement file runs only with --full.
pytestmark = pytest.mark.slow


def _seconds(rows: dict[int, tuple[float, float, float, float]]) -> OHLCVSeries:
    """1s candles at the given second offsets (open, high, low, close), volume 1."""
    return OHLCVSeries(
        tuple(Candle(START + timedelta(seconds=s), *ohlc, 1.0) for s, ohlc in rows.items()),
        timeframe="1s",
    )


def _flat(offsets: range | list[int]) -> OHLCVSeries:
    return _seconds({s: (10.0, 10.0, 10.0, 10.0) for s in offsets})


def test_ohlc_aggregation() -> None:
    rows = {s: (10.0, 10.0, 10.0, 10.0) for s in range(10)}
    rows[0] = (9.0, 10.0, 8.5, 10.0)
    rows[3] = (10.0, 12.0, 7.0, 11.0)
    rows[4] = (11.0, 11.5, 10.0, 10.5)
    found = report.aggregate(_seconds(rows), 5)
    assert found.series.timeframe == "5s"
    assert found.series.candles == (
        Candle(START, 9.0, 12.0, 7.0, 10.5, 5.0),
        Candle(START + timedelta(seconds=5), 10.0, 10.0, 10.0, 10.0, 5.0),
    )
    assert found.missing == ()


def test_buckets_are_on_the_clock_grid_and_missing_seconds_are_named() -> None:
    # Starts at second 2: seconds 0 and 1 of the first bucket are missing too.
    found = report.aggregate(_flat([2, 3, 4, 5, 6, 8, 9]), 5)
    assert [c.timestamp for c in found.series] == [START, START + timedelta(seconds=5)]
    assert [(m - START).total_seconds() for m in found.missing] == [0, 1, 7]
    assert [c.volume for c in found.series] == [3.0, 4.0]


def test_a_bucket_without_any_second_gets_no_candle() -> None:
    found = report.aggregate(_flat([*range(5), *range(10, 15)]), 5)
    assert [(c.timestamp - START).total_seconds() for c in found.series] == [0, 10]
    assert len(found.missing) == 5


def test_csv_text_round_trips(tmp_path: Path) -> None:
    series = report.aggregate(_flat(range(10)), 5).series
    path = tmp_path / "x.csv"
    path.write_text(report.csv_text(series), encoding="utf-8", newline="\n")
    assert load_csv(path, timeframe="5s").candles == series.candles


def test_write_refuses_to_change_a_pinned_file(tmp_path: Path) -> None:
    report.write_candles(tmp_path, {"a.csv": "x\n"})
    report.write_candles(tmp_path, {"a.csv": "x\n"})
    with pytest.raises(SystemExit, match=r"a\.csv"):
        report.write_candles(tmp_path, {"a.csv": "y\n"})
    assert (tmp_path / "a.csv").read_text(encoding="utf-8") == "x\n"


def test_pinned_coarse_candles_are_reproducible() -> None:
    files = report.candle_files(label_snapshot("P29"))
    folder = label_snapshot("P30")
    assert sorted(files) == sorted(p.name for p in folder.iterdir())
    for name, text in files.items():
        assert (folder / name).read_bytes() == text.encode("utf-8"), name


def _level(status: str, *violations: tuple[str, str | None], scale: int = 8) -> LegScaleDiagnosis:
    """One diagnosed scale; ``violations`` are those of its only candidate (none: no candidate)."""
    candidates = ()
    if violations:
        found = tuple(NearMissViolation(RuleId(rule), "x", leg) for rule, leg in violations)
        candidates = (NearMiss(StructureKind.ZIGZAG, scale, 0, 9, (0, 9), (), found),)
    return LegScaleDiagnosis(scale, 5, LegScaleStatus(status), True, False, candidates)


@pytest.mark.parametrize(
    ("levels", "expected"),
    [
        ((_level("search_bound"), _level("search_bound", scale=4)), ("BOUND", "")),
        ((_level("outside_bar"), _level("search_bound", scale=4)), ("UNVERIFIED", "R-PIV-6")),
        (
            (_level("outside_bar"), _level("searched", ("R-ZZ-1", "C"), scale=4)),
            ("UNVERIFIED", "zigzag: R-ZZ-1(C)"),
        ),
        (  # the candidate with the fewest violations speaks, whatever its scale
            (
                _level("searched", ("R-FRC-3", "A"), ("R-FRC-3", "C")),
                _level("searched", ("R-FRC-3", "B"), scale=4),
            ),
            ("UNVERIFIED", "zigzag: R-FRC-3(B)"),
        ),
        ((_level("atomic"), _level("atomic", scale=4)), ("UNVERIFIED", "R-FRC-3 (atomik)")),
        ((_level("atomic"), _level("search_bound", scale=4)), ("BOUND", "")),
    ],
)
def test_outcome_of_an_unverified_leg(
    levels: tuple[LegScaleDiagnosis, ...], expected: tuple[str, str]
) -> None:
    outcome, rule = report.unverified_outcome(levels)
    assert (outcome.name, rule) == expected


def test_every_leg_is_measured_on_every_interval_with_the_frc4_numbers() -> None:
    legs = report.measured_legs(label_snapshot("P29"))
    assert len(legs) == 18  # two 1m labels: 3 x 5 legs and W-X-Y
    for leg in legs:
        assert list(leg.today) == ["1s", "5s", "15s"]
        expected = {8, 4} if leg.base_scale == 17 else {9, 4}  # N/2, N/4 in lower candles
        for result in leg.today.values():
            assert set(result.scales) == expected


def test_1s_results_are_the_audited_ones() -> None:
    """On 1s the measurement is today's engine: same verified legs as the label audit."""
    labels = label_snapshot("P29")
    audited = {
        (key, leg.label): leg.verified_timeframe is not None or leg.lower is None
        for key, label_file, count in discover_label_set(labels).gold_counts()
        if label_file.interval == "1m"
        for leg in audit_count(
            label_file.analysis_series(), count, key=key, lower=label_file.lower
        ).legs
    }
    measured = {
        (leg.key, leg.label): leg.today["1s"].verified or leg.upper_scale is not None
        for leg in report.measured_legs(labels)
    }
    assert measured == audited


def _pivots(*items: tuple[int, str, float]) -> tuple[Pivot, ...]:
    return tuple(Pivot(i, START + timedelta(seconds=i), price, kind, 4) for i, kind, price in items)


def test_run_reduction_keeps_one_pivot_of_neighbouring_equal_wicks() -> None:
    # Candle 4 is a high and a low; its high equals the neighbouring high of candle 2.
    level = _pivots((0, "L", 1), (2, "H", 5), (4, "H", 5), (4, "L", 3), (6, "H", 7))
    reduced = report.reduce_runs(level, frozenset({0, 6}))
    assert [(p.index, p.kind) for p in reduced] == [(0, "L"), (2, "H"), (4, "L"), (6, "H")]
    kept = report.reduce_runs(level, frozenset({0, 4, 6}))  # a coarser pivot wins its run
    assert [(p.index, p.kind) for p in kept][1] == (4, "H")


def test_group_reduction_also_joins_equal_wicks_across_the_other_kind() -> None:
    level = _pivots((0, "L", 1), (2, "H", 5), (3, "L", 3), (4, "H", 5), (4, "L", 2), (6, "H", 7))
    runs = report.reduce_runs(level, frozenset({0, 6}))
    assert len(runs) == len(level)  # a low lies between the equal highs: no run
    groups = report.reduce_groups(level, frozenset({0, 6}))
    assert [(p.index, p.kind) for p in groups] == [(0, "L"), (2, "H"), (4, "L"), (6, "H")]


def test_variant_verifier_without_reduction_is_the_engine() -> None:
    """The variants differ from today only by the reduction step."""
    labels = label_snapshot("P29")
    for label_file in report.second_label_files(discover_label_set(labels)):
        engine = report.verifiers_of(label_file)["15s"]
        same = report.TieReducedVerifier(
            engine.lower, engine.outside_bars, engine.max_depth, reduce=lambda level, _: level
        )
        for count in label_file.counts:
            for leg in report.label_legs(count):
                assert report.leg_result(same, *leg) == report.leg_result(engine, *leg)


def test_outside_candles_on_1s_are_those_of_p29() -> None:
    labels = label_snapshot("P29")
    p29 = {
        (leg.key, leg.label, scale): [(c.index, c.cls.name) for c in found]
        for leg in load_script("piv6_lower_report").measure(discover_label_set(labels))[0]
        if leg.lower.interval == "1s"
        for scale, found in leg.blocked.items()
    }
    mine = {
        (leg.key, leg.label, scale): [(c.index, c.cls.name) for c in found]
        for leg in report.measured_legs(labels)
        if leg.upper_scale is None  # P29 measured only the (d) legs
        for scale, found in leg.outside["1s"].items()
    }
    assert mine == p29


DURATIONS = """\
============================= slowest durations =============================
10.08s call     tests/test_a.py::test_x
0.50s setup    tests/test_a.py::test_x
2.00s call     tests/test_b.py::test_y[1]
1.25s call     tests/test_a.py::test_z
0.01s teardown tests/test_b.py::test_y[1]
=========== 2 failed, 1131 passed, 16 deselected in 81.20s (0:01:21) ===========
"""


def test_durations_are_summed_per_test_and_per_file() -> None:
    found = report.parse_durations(DURATIONS)
    assert found["tests"] == [
        {"test": "tests/test_a.py::test_x", "seconds": 10.58},
        {"test": "tests/test_b.py::test_y[1]", "seconds": 2.01},
        {"test": "tests/test_a.py::test_z", "seconds": 1.25},
    ]
    assert found["files"] == [
        {"file": "tests/test_a.py", "seconds": 11.83},
        {"file": "tests/test_b.py", "seconds": 2.01},
    ]
    assert found["summary"] == "2 failed, 1131 passed, 16 deselected in 81.20s (0:01:21)"
    quiet = report.parse_durations("1131 passed, 17 deselected, 16 warnings in 85.43s (0:01:25)")
    assert quiet["summary"] == "1131 passed, 17 deselected, 16 warnings in 85.43s (0:01:25)"


def test_slow_test_measurement_is_the_default_verify() -> None:
    """Same command as ``scripts/verify.py`` (slow excluded), with durations. The report's own
    reproduction test is left out: it reads the file this run writes."""
    command = report.slow_test_command("python")
    assert command == [
        *report.build_commands("python")[1],
        "--durations=0",
        "--durations-min=0",
        f"--deselect={report.SELF_TEST}",
    ]
    assert "not slow" in command


def test_slow_test_measurement_is_committed() -> None:
    """P30.4 only suggested; the marking is the human decision at the P30 gate (gold ranks,
    P19 report, this file). The other candidate stays in the default verify."""
    record = json.loads(report.SLOW_TESTS.read_text(encoding="utf-8"))
    assert len(record["tests"]) == len(record["files"]) == report.SLOWEST
    assert record["exit_code"] == 0
    assert "passed" in record["summary"]
    pruning = (ROOT / "tests" / "test_kind_mismatch_pruning.py").read_text(encoding="utf-8")
    assert "pytest.mark." + "slow" not in pruning


def test_committed_report_is_reproducible() -> None:
    """The frozen text plus exactly the recorded P31 rule changes (``rule_changes``)."""
    committed = (ROOT / "docs" / "quality" / "P30_coarse_lower.md").read_text(encoding="utf-8")
    expected = with_rule_changes("P30", committed)
    assert expected == report.render_report(label_snapshot("P29")), report.COMMAND
