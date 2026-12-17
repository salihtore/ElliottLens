"""P25.5/P26.1/P27.3/P28.4/P29.4: the lower timeframe data each label needs.

The generated file is ``docs/quality/P29_lower_tf_needs.json`` since P29.4 (ranges of whole
upper candles), made with the lower data in ``data/labels``. The P25-P28 files are frozen
approved reports (history, ``tests/test_frozen_reports.py``); P26 (without lower data) and P28
(margin, partial upper candles) are still reproduced in their own conditions. P25 and P27 no
longer: the data they were made from was not kept (P28 blocker, human decision 2026-12-10).
"""

from __future__ import annotations

import json
import shutil
from datetime import datetime, timedelta
from itertools import pairwise
from pathlib import Path
from typing import Any

import pytest
from labels_snapshot import label_snapshot
from script_loader import load_script

from elliottlens.data.loader import load_csv
from elliottlens.labels import LabelIssue, validate_label_file
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.lower_needs import LOWER_INTERVAL_FOR, lower_tf_needs
from elliottlens.labels.short_leg import SHORT_LEG_MIN_CANDLES
from elliottlens.parser.lower_tf import check_intervals, interval_duration

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
#: P29.4: the current list (whole upper candles). The older files are frozen history.
NEEDS = ROOT / "docs" / "quality" / "P29_lower_tf_needs.json"
NEEDS_P28 = ROOT / "docs" / "quality" / "P28_lower_tf_needs.json"
NEEDS_P27 = ROOT / "docs" / "quality" / "P27_lower_tf_needs.json"
NEEDS_P26 = ROOT / "docs" / "quality" / "P26_lower_tf_needs.json"
REAL_LABELS = ROOT / "data" / "labels"


def test_mapping_is_crypto_charts_and_every_value_divides_its_key() -> None:
    # crypto-chart's mapping (P25.5) plus 1m -> 1s (P26.1).
    assert LOWER_INTERVAL_FOR == {
        "1m": "1s", "5m": "1m", "15m": "5m", "1h": "5m", "4h": "15m", "1d": "1h"
    }
    for upper, lower in LOWER_INTERVAL_FOR.items():
        check_intervals(upper, lower)  # R-FRC-5: proper divisor, else LowerTimeframeError


def test_fixture_needs() -> None:
    needs = lower_tf_needs(discover_label_set(FIXTURES))
    assert needs["short_leg_min_candles"] == SHORT_LEG_MIN_CANDLES
    (label,) = needs["labels"]
    # Pivots from 2026-01-01T05:00 (c1 "0") to 2026-01-02T01:00 (c1 "5"); 1h -> 5m.
    # P28.6: auto N = 7 (R-PIV-5), largest lower scale N/2 = 3 -> 3 lower candles (15 min)
    # added on both sides, so the R-FRC-5 ends can be lower pivots (R-PIV-1 needs neighbours).
    # P29.4: rounded outwards to whole 1h candles (04:45 -> 04:00, 02:15 -> 03:00).
    assert label["lower_interval"] == "5m"
    assert label["margin_lower_candles"] == 3
    assert (label["start"], label["end"]) == ("2026-01-01T04:00:00Z", "2026-01-02T03:00:00Z")
    assert label["lower_candles"] == 23 * 12
    assert label["lower_candles_file"] == "SYNUSDT_5m_20260101T0400Z_20260102T0255Z.csv"
    assert label["reason"] is None
    assert [(c["id"], c["short_legs"]) for c in label["counts"]] == [
        ("c1", ["1", "2", "3", "4", "5"]),
        ("c2", ["A", "B", "C"]),
    ]


def test_partial_bars_keeps_the_p28_range() -> None:
    # P29.4: the P28 condition (frozen file, --partial-bars), the margin without rounding.
    (label,) = lower_tf_needs(discover_label_set(FIXTURES), whole_bars=False)["labels"]
    assert label["margin_lower_candles"] == 3
    assert (label["start"], label["end"]) == ("2026-01-01T04:45:00Z", "2026-01-02T02:15:00Z")
    assert label["lower_candles"] == 21 * 12 + 2 * 3
    assert label["lower_candles_file"] == "SYNUSDT_5m_20260101T0445Z_20260102T0210Z.csv"


def _import_with_lower_range(tmp_path: Path, need: dict[str, Any]) -> tuple[LabelIssue, ...]:
    """Import issues of the fixture with the 5m candles of ``need``'s range.

    Every 1h bar is split into twelve 5m candles; the second holds its high, the third its low.
    """
    upper = load_csv(FIXTURES / f"{STEM}.csv", check_gaps=False)
    rows = ["timestamp,open,high,low,close,volume"]
    for bar in upper.candles:
        mid, quarter = (bar.high + bar.low) / 2, (bar.high - bar.low) / 4
        for i in range(12):
            stamp = (bar.timestamp + timedelta(minutes=5 * i)).strftime("%Y-%m-%dT%H:%M:%SZ")
            if need["start"] <= stamp < need["end"]:
                high = bar.high if i == 1 else mid + quarter
                low = bar.low if i == 2 else mid - quarter
                rows.append(f"{stamp},{mid:.8f},{high:.8f},{low:.8f},{mid:.8f},1.00000000")
    assert len(rows) - 1 == need["lower_candles"]
    shutil.copy(FIXTURES / f"{STEM}.csv", tmp_path / f"{STEM}.csv")
    (tmp_path / need["lower_candles_file"]).write_text(
        "\n".join(rows) + "\n", encoding="utf-8", newline=""
    )
    doc = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    doc.update(
        schema_version=2,
        lower_interval=need["lower_interval"],
        lower_candles_file=need["lower_candles_file"],
    )
    path = tmp_path / f"{STEM}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return validate_label_file(path)


def test_label_check_accepts_the_whole_bar_range_and_not_the_partial_one(tmp_path: Path) -> None:
    """P29.4: a partly covered upper candle lacks its extremes, so LBL-LOWER rejects it."""
    gold = discover_label_set(FIXTURES)
    (partial,) = lower_tf_needs(gold, whole_bars=False)["labels"]
    (issue,) = _import_with_lower_range(tmp_path, partial)
    assert issue.code == "LBL-LOWER"
    assert "LOWER_CANDLES_INCONSISTENT" in issue.message
    (whole,) = lower_tf_needs(gold)["labels"]
    assert _import_with_lower_range(tmp_path, whole) == ()


def _time(text: str) -> datetime:
    return datetime.fromisoformat(text)


def test_committed_ranges_are_whole_upper_candles_covering_the_margin() -> None:
    labels = json.loads(NEEDS.read_text(encoding="utf-8"))["labels"]
    assert len(labels) == 5
    for label in labels:
        step = interval_duration(label["interval"])
        lower_step = interval_duration(label["lower_interval"])
        assert step is not None and lower_step is not None
        first = min(_time(c["start"]) for c in label["counts"])
        close = max(_time(c["end_pivot"]) for c in label["counts"]) + step
        margin = label["margin_lower_candles"] * lower_step
        for gap in (first - _time(label["start"]), _time(label["end"]) - close):
            assert gap % step == timedelta(0)
            assert margin <= gap < margin + step  # the smallest whole-candle range


def test_widened_backfill_has_exactly_the_listed_ranges_and_is_accepted() -> None:
    """P29.4: the real lower CSVs of the P29 snapshot hold [start, end) and pass LBL-LOWER."""
    gold = discover_label_set(label_snapshot("P29"))
    assert gold.ok
    by_json = {e.json_path.name: e for e in gold.entries}
    for label in json.loads(NEEDS.read_text(encoding="utf-8"))["labels"]:
        entry = by_json[label["json"]]
        assert entry.label_file is not None and entry.label_file.lower_candles_file is not None
        lower = load_csv(
            entry.json_path.parent / entry.label_file.lower_candles_file, check_gaps=False
        )
        lower_step = interval_duration(label["lower_interval"])
        assert lower_step is not None
        assert lower.candles[0].timestamp == _time(label["start"])
        assert lower.candles[-1].timestamp + lower_step == _time(label["end"])
        assert len(lower) == label["lower_candles"]


def test_ignore_lower_keeps_the_range_without_margin() -> None:
    # P28.6: the P26 condition (frozen file, --ignore-lower) is the pivot range only.
    (label,) = lower_tf_needs(discover_label_set(FIXTURES), margin=False)["labels"]
    assert (label["start"], label["end"]) == ("2026-01-01T05:00:00Z", "2026-01-02T02:00:00Z")
    assert label["lower_candles"] == 21 * 12
    assert label["lower_candles_file"] == "SYNUSDT_5m_20260101T0500Z_20260102T0155Z.csv"
    assert "margin_lower_candles" not in label


def test_invalid_label_is_listed_with_a_reason() -> None:
    (label,) = lower_tf_needs(discover_label_set(FIXTURES / "invalid"))["labels"]
    assert label["reason"] == "içe aktarılamadı"


@pytest.mark.skipif(not REAL_LABELS.is_dir(), reason="data/labels is not in git")
@pytest.mark.skipif(not REAL_LABELS.is_dir(), reason="data/labels is not in git")
def test_p26_file_is_reproduced_without_lower_data() -> None:
    # P27: condition pinning, not loosening. The P26 file (frozen history) was made before the
    # backfill added lower timeframe CSVs to data/labels, so it is reproduced without them
    # (ignore_lower); the expected bytes are unchanged.
    # P31: from the P31 snapshot; a label saved to data/labels later is not in the P26 file.
    script = load_script("lower_tf_needs")
    assert NEEDS_P26.read_text(encoding="utf-8") == script.render(
        label_snapshot("P31"), ignore_lower=True
    )


@pytest.mark.skipif(not REAL_LABELS.is_dir(), reason="data/labels is not in git")
def test_p28_file_is_generated_with_the_lower_data() -> None:
    # P27.3: new lists are made with the lower data (human decision at P27). P28.4: the
    # generation test moved from the P27 file (frozen history) to the P28 file. It runs from
    # the P28 snapshot (sha256 manifest), so the backfill this list asks for does not break it.
    # P29.4: condition pinning, not loosening. The frozen P28 file has no whole-candle rounding
    # (``whole_bars=False``); the expected bytes are unchanged.
    script = load_script("lower_tf_needs")
    assert NEEDS_P28.read_text(encoding="utf-8") == script.render(
        label_snapshot("P28"), whole_bars=False
    )


def test_p29_file_is_generated_with_whole_upper_candles() -> None:
    script = load_script("lower_tf_needs")
    assert NEEDS.read_text(encoding="utf-8") == script.render(label_snapshot("P29"))


def test_each_list_names_the_same_labels_with_no_more_short_legs() -> None:
    docs = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in (NEEDS_P26, NEEDS_P27, NEEDS_P28, NEEDS)
    ]

    def short(doc: dict) -> int:
        return sum(len(c["short_legs"]) for label in doc["labels"] for c in label["counts"])

    for older, newer in pairwise(docs):
        assert [label["json"] for label in newer["labels"]] == [
            label["json"] for label in older["labels"]
        ]
        assert short(newer) <= short(older)
    # P28.4: the backfill after P27 left one short leg (SOLUSDT_5m c2 "4").
    assert short(docs[-1]) == 1


def test_committed_file_shape() -> None:
    needs = json.loads(NEEDS.read_text(encoding="utf-8"))
    assert needs["format_version"] == 1
    assert needs["lower_interval_for"] == LOWER_INTERVAL_FOR
    for label in needs["labels"]:
        if label["lower_interval"] is None:
            assert label["reason"]
            continue
        assert LOWER_INTERVAL_FOR[label["interval"]] == label["lower_interval"]
        assert label["start"] < label["end"]
        assert label["lower_candles"] > 0
        assert label["lower_candles_file"].startswith(
            f"{label['symbol']}_{label['lower_interval']}_"
        )
