"""P25.4: label format v2.1 — optional lower timeframe CSV and the LBL-SHORT-LEG check.

The 1h fixture (``tests/fixtures/labels``) gets a synthetic 15m CSV: each 1h bar is split into
four 15m candles whose highest high / lowest low are the bar's high / low (R-FRC-5
consistency). A pivot bar's extreme sits at a chosen 15m position, so the leg lengths in 15m
candles (R-FRC-5 lower ends, end candles included) are known.
"""

from __future__ import annotations

import json
import shutil
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from script_loader import load_script
from strict_audit import audit_count

from elliottlens.api.app import create_app
from elliottlens.api.store import InMemoryCountStore
from elliottlens.data.loader import load_csv
from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.check import check_label_file
from elliottlens.labels.checks import parse_utc
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.importer import LBL_LOWER
from elliottlens.labels.short_leg import LBL_SHORT_LEG, SHORT_LEG_MIN_CANDLES, short_legs

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
LOWER_NAME = "SYNUSDT_15m_20260101T0000Z_20260102T0745Z.csv"
LOWER_STEP = timedelta(minutes=15)
PER_BAR = 4
#: Pivot bar -> 15m position of its extreme. c2's legs are 8->10, 10->11, 11->13: with these
#: positions they span 9, 8 and 9 15m candles (c1's legs are longer).
GOOD_POSITIONS: dict[int, int] = {5: 0, 8: 0, 10: 0, 11: 3, 13: 3, 18: 0, 21: 0, 25: 0}
#: Bar 10's low last and bar 11's high first: leg 10->11 spans 2 15m candles.
SHORT_POSITIONS: dict[int, int] = {**GOOD_POSITIONS, 10: 3, 11: 0}


def _pivot_kinds() -> dict[int, str]:
    series = load_csv(FIXTURES / f"{STEM}.csv", check_gaps=False)
    by_time = {c.timestamp: i for i, c in enumerate(series.candles)}
    doc = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    return {
        by_time[parse_utc(p["time"])]: p["kind"] for c in doc["counts"] for p in c["pivots"]
    }


def lower_csv(positions: Mapping[int, int]) -> str:
    """Synthetic 15m CSV text consistent with the 1h fixture (extremes at ``positions``)."""
    series = load_csv(FIXTURES / f"{STEM}.csv", check_gaps=False)
    kinds = _pivot_kinds()
    rows = ["timestamp,open,high,low,close,volume"]
    for bar, candle in enumerate(series.candles):
        kind, place = kinds.get(bar), positions.get(bar)
        if kind is None or place is None:
            high_at, low_at = 1, 2
        else:
            other = PER_BAR - 1 if place == 0 else 0
            high_at, low_at = (place, other) if kind == "H" else (other, place)
        mid = (candle.high + candle.low) / 2
        quarter = (candle.high - candle.low) / 4
        for i in range(PER_BAR):
            high = candle.high if i == high_at else mid + quarter
            low = candle.low if i == low_at else mid - quarter
            stamp = (candle.timestamp + i * LOWER_STEP).strftime("%Y-%m-%dT%H:%M:%SZ")
            rows.append(f"{stamp},{mid:.8f},{high:.8f},{low:.8f},{mid:.8f},250.00000000")
    return "\n".join(rows) + "\n"


def _doc(**extra: Any) -> dict[str, Any]:
    doc = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    doc["schema_version"] = 2  # degrees "minor" / "minute" are v2 enum values
    doc.update(extra)
    return doc


def write_label(
    tmp_path: Path, positions: Mapping[int, int] | None = GOOD_POSITIONS, **extra: Any
) -> Path:
    """The fixture as a v2.1 file in ``tmp_path`` (with a 15m CSV unless ``positions`` is None)."""
    shutil.copy(FIXTURES / f"{STEM}.csv", tmp_path / f"{STEM}.csv")
    fields: dict[str, Any] = {}
    if positions is not None:
        fields = {"lower_interval": "15m", "lower_candles_file": LOWER_NAME}
        (tmp_path / LOWER_NAME).write_text(lower_csv(positions), encoding="utf-8", newline="")
    fields.update(extra)
    path = tmp_path / f"{STEM}.json"
    path.write_text(json.dumps(_doc(**fields)), encoding="utf-8")
    return path


def _codes(path: Path) -> list[str]:
    return [issue.code for issue in validate_label_file(path)]


# --- import (schema, contract) ----------------------------------------------------------


def test_v2_1_file_loads_the_lower_csv(tmp_path: Path) -> None:
    label_file = load_label_file(write_label(tmp_path))
    assert (label_file.lower_interval, label_file.lower_candles_file) == ("15m", LOWER_NAME)
    assert label_file.lower is not None
    assert len(label_file.lower.series) == PER_BAR * len(label_file.series)
    assert label_file.lower.series.timeframe == "15m"
    assert label_file.analysis_series().timeframe == "1h"


def test_v2_file_without_lower_csv_is_unchanged(tmp_path: Path) -> None:
    label_file = load_label_file(write_label(tmp_path, None))
    assert label_file.lower is None and label_file.lower_interval is None
    assert label_file.analysis_series() is label_file.series


@pytest.mark.parametrize("field", ["lower_interval", "lower_candles_file"])
def test_lower_fields_come_together(tmp_path: Path, field: str) -> None:
    value = "15m" if field == "lower_interval" else LOWER_NAME
    assert _codes(write_label(tmp_path, None, **{field: value})) == ["LBL-SCHEMA"]


def test_lower_fields_are_not_v1(tmp_path: Path) -> None:
    path = write_label(tmp_path, schema_version=1)
    assert "LBL-SCHEMA" in _codes(path)


def test_lower_interval_must_divide_the_interval(tmp_path: Path) -> None:
    issues = validate_label_file(write_label(tmp_path, lower_interval="7m"))
    assert [i.code for i in issues] == [LBL_LOWER]
    assert "LOWER_INTERVAL_NOT_DIVISOR" in issues[0].message


def test_missing_lower_csv_is_an_import_error(tmp_path: Path) -> None:
    path = write_label(tmp_path)
    (tmp_path / LOWER_NAME).unlink()
    issues = validate_label_file(path)
    assert [i.code for i in issues] == [LBL_LOWER]
    assert "lower_candles_file" in issues[0].message


def test_inconsistent_lower_csv_is_an_import_error(tmp_path: Path) -> None:
    path = write_label(tmp_path)
    lines = (tmp_path / LOWER_NAME).read_text(encoding="utf-8").splitlines()
    cells = lines[1].split(",")
    cells[2] = f"{float(cells[2]) + 5:.8f}"  # bar 0's first 15m high above the 1h high
    lines[1] = ",".join(cells)
    (tmp_path / LOWER_NAME).write_text("\n".join(lines) + "\n", encoding="utf-8")
    issues = validate_label_file(path)
    assert [i.code for i in issues] == [LBL_LOWER]
    assert "LOWER_CANDLES_INCONSISTENT" in issues[0].message


CONTRACT = (ROOT / "docs" / "contracts" / "label_format.md").read_text(encoding="utf-8")
SCHEMA = json.loads(
    (ROOT / "docs" / "contracts" / "label_format.schema.json").read_text(encoding="utf-8")
)


def test_contract_describes_v2_1_and_the_short_leg_threshold() -> None:
    for term in (
        "## Alt zaman dilimi CSV'si (v2.1)",
        "`lower_interval`",
        "`lower_candles_file`",
        "`LBL-LOWER`",
        "| `LBL-SHORT-LEG` | uyarı |",  # P35 gate (human decision)
        "**Eşik: 8 mum.**",
        "`short_leg_min_candles`",
    ):
        assert term in CONTRACT, term
    assert SCHEMA["properties"]["schema_version"] == {"const": 2}
    assert SCHEMA["dependentRequired"] == {
        "lower_interval": ["lower_candles_file"],
        "lower_candles_file": ["lower_interval"],
    }
    assert "lower_interval" not in SCHEMA["required"]


def test_short_leg_is_no_rule_id() -> None:
    rules = (ROOT / "docs" / "elliott_rules.md").read_text(encoding="utf-8")
    assert LBL_SHORT_LEG not in rules


# --- LBL-SHORT-LEG --------------------------------------------------------------------------


def test_threshold_is_eight_candles() -> None:
    assert SHORT_LEG_MIN_CANDLES == 8
    assert LBL_SHORT_LEG == "LBL-SHORT-LEG"


def test_short_legs_without_lower_data(tmp_path: Path) -> None:
    label_file = load_label_file(write_label(tmp_path, None))
    c1, c2 = label_file.counts
    legs = short_legs(label_file, c1)
    assert [(leg.label, leg.leg_index, leg.candles) for leg in legs] == [
        ("1", 0, 4),
        ("2", 1, 6),
        ("3", 2, 6),
        ("4", 3, 4),
        ("5", 4, 5),
    ]
    assert all(leg.lower_candles is None and not leg.lower_given for leg in legs)
    assert "alt zaman dilimi verisi yok" in legs[0].message
    assert [leg.candles for leg in short_legs(label_file, c2)] == [3, 2, 3]


def test_lower_data_lifts_short_legs(tmp_path: Path) -> None:
    label_file = load_label_file(write_label(tmp_path))
    for count in label_file.counts:
        assert short_legs(label_file, count) == ()


def test_leg_short_on_both_timeframes_stays_an_error(tmp_path: Path) -> None:
    label_file = load_label_file(write_label(tmp_path, SHORT_POSITIONS))
    c2 = label_file.counts[1]
    (leg,) = short_legs(label_file, c2)
    assert (leg.label, leg.leg_index, leg.candles, leg.lower_candles) == ("B", 1, 2, 2)
    assert "alt zaman diliminde de 2 mum < 8" in leg.message


def test_partial_lower_data_does_not_lift(tmp_path: Path) -> None:
    path = write_label(tmp_path)
    lines = (tmp_path / LOWER_NAME).read_text(encoding="utf-8").splitlines()
    kept = [line for n, line in enumerate(lines) if not 1 + 9 * PER_BAR <= n < 1 + 10 * PER_BAR]
    (tmp_path / LOWER_NAME).write_text("\n".join(kept) + "\n", encoding="utf-8")
    label_file = load_label_file(path)  # bar 9 has no 15m candle: allowed (partial data)
    legs = short_legs(label_file, label_file.counts[1])
    assert [(leg.label, leg.lower_candles) for leg in legs] == [("A", None)]
    assert "kapsamıyor" in legs[0].message


def test_check_reports_short_legs_as_warnings_with_the_threshold(tmp_path: Path) -> None:
    # P35 gate (human decision): a warning, no effect on ``ok`` (an error before).
    result = check_label_file(write_label(tmp_path, None))
    assert result.short_leg_min_candles == 8
    assert result.ok
    short = [i for i in result.items if i.code == LBL_SHORT_LEG]
    assert all(i.severity == "warning" for i in short)
    assert len(short) == 8


def test_check_with_lower_data_is_ok(tmp_path: Path) -> None:
    result = check_label_file(write_label(tmp_path))
    assert result.ok
    assert not [i for i in result.items if i.severity == "error"]


def test_audit_with_lower_data_is_deterministic(tmp_path: Path) -> None:
    label_file = load_label_file(write_label(tmp_path))
    c1 = label_file.counts[0]
    args = (label_file.analysis_series(), c1)
    a = audit_count(*args, key="k", lower=label_file.lower)
    assert a == audit_count(*args, key="k", lower=label_file.lower)
    # Legs verified on the lower timeframe say so; the others keep an R-FRC-3 cause.
    for leg in a.legs:
        assert (leg.verified_timeframe is None) or (
            leg.verified_timeframe == "15m" and leg.frc3_cause is None
        )
    # c1 leg "1" (bars 5->8) is not verified on the 1h scales; the 15m candles verify it
    # (R-FRC-5) and its R-FRC-3 finding disappears.
    leg1 = a.legs[0]
    assert (leg1.label, leg1.verified_timeframe, leg1.verified_scale) == ("1", "15m", 2)
    without = audit_count(label_file.series, c1, key="k")
    assert without.legs[0].verified_scale is None
    assert any(v.rule_id.value == "R-FRC-3" and v.leg == "1" for v in without.violations)
    assert not any(v.rule_id.value == "R-FRC-3" and v.leg == "1" for v in a.violations)


# --- scripts and API ------------------------------------------------------------------------


def test_check_label_script_passes_with_lower_data(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    check = load_script("check_label")
    code = check.main([str(write_label(tmp_path))])
    out = capsys.readouterr().out
    assert code == 0, out
    assert f"Alt zaman dilimi CSV: {LOWER_NAME}, 15m, {PER_BAR * 32} mum (R-FRC-5)" in out
    assert "LBL-SHORT-LEG (en az 8 mum): yok" in out
    assert "Etiket kontrolü: OK" in out


def test_import_script_lists_the_lower_csv(tmp_path: Path, capsys) -> None:  # type: ignore[no-untyped-def]
    script = load_script("import_labels")
    write_label(tmp_path)
    (item,) = script.summarize(discover_label_set(tmp_path))["files"]
    assert (item["lower_interval"], item["lower_csv"], item["lower_candles"]) == (
        "15m",
        LOWER_NAME,
        PER_BAR * 32,
    )
    # The lower CSV is referenced (lower_candles_file), so it is no orphan CSV.
    assert discover_label_set(tmp_path).orphan_csvs == ()


def test_gold_report_shows_the_lower_interval(tmp_path: Path) -> None:
    report = load_script("gold_report")
    write_label(tmp_path)
    table = report.render_gold_set_table(discover_label_set(tmp_path))
    assert "| 1h (alt 15m) |" in table


def _post(tmp_path: Path, path: Path, lower: str | None) -> dict[str, Any]:
    client = TestClient(create_app(store=InMemoryCountStore()))
    body: dict[str, Any] = {
        "label_file": json.loads(path.read_text(encoding="utf-8")),
        "candles_csv": (tmp_path / f"{STEM}.csv").read_text(encoding="utf-8"),
    }
    if lower is not None:
        body["lower_candles_csv"] = lower
    res = client.post("/labels/check", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def test_labels_check_endpoint_reads_the_lower_csv(tmp_path: Path) -> None:
    path = write_label(tmp_path)
    body = _post(tmp_path, path, lower_csv(GOOD_POSITIONS))
    assert body["ok"] is True, body
    assert body["short_leg_min_candles"] == 8
    short = _post(tmp_path, path, lower_csv(SHORT_POSITIONS))
    found = [(i["count_id"], i["label"], i["leg_index"], i["code"]) for i in short["issues"]]
    assert ("c2", "B", 1, "LBL-SHORT-LEG") in found
    assert short["ok"] is True  # P35 gate: a warning


def test_labels_check_endpoint_without_the_named_lower_csv(tmp_path: Path) -> None:
    body = _post(tmp_path, write_label(tmp_path), None)
    assert body["ok"] is False
    assert [i["code"] for i in body["issues"]] == [LBL_LOWER]
