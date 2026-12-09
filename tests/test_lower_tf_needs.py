"""P25.5/P26.1/P27.3/P28.4: the lower timeframe data each label needs.

The generated file is ``docs/quality/P28_lower_tf_needs.json`` since P28.4, made with the lower
data in ``data/labels`` (including the backfill after P27's approval). The P25, P26 and P27
files are frozen approved reports (history, ``tests/test_frozen_reports.py``); P26 is still
reproduced in its own condition (without lower data). P25 and P27 no longer: the data they were
made from was not kept (P28 blocker, human decision 2026-12-10).
"""

from __future__ import annotations

import json
from itertools import pairwise
from pathlib import Path

import pytest
from labels_snapshot import label_snapshot
from script_loader import load_script

from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.lower_needs import LOWER_INTERVAL_FOR, lower_tf_needs
from elliottlens.labels.short_leg import SHORT_LEG_MIN_CANDLES
from elliottlens.parser.lower_tf import check_intervals

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
#: P28.4: the current list (made with the lower data). The P26 and P27 files are frozen history.
NEEDS = ROOT / "docs" / "quality" / "P28_lower_tf_needs.json"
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
    assert label["lower_interval"] == "5m"
    assert label["margin_lower_candles"] == 3
    assert (label["start"], label["end"]) == ("2026-01-01T04:45:00Z", "2026-01-02T02:15:00Z")
    assert label["lower_candles"] == 21 * 12 + 2 * 3
    assert label["lower_candles_file"] == "SYNUSDT_5m_20260101T0445Z_20260102T0210Z.csv"
    assert label["reason"] is None
    assert [(c["id"], c["short_legs"]) for c in label["counts"]] == [
        ("c1", ["1", "2", "3", "4", "5"]),
        ("c2", ["A", "B", "C"]),
    ]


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
    script = load_script("lower_tf_needs")
    assert NEEDS_P26.read_text(encoding="utf-8") == script.render(
        REAL_LABELS, ignore_lower=True
    )


@pytest.mark.skipif(not REAL_LABELS.is_dir(), reason="data/labels is not in git")
def test_p28_file_is_generated_with_the_lower_data() -> None:
    # P27.3: new lists are made with the lower data (human decision at P27). P28.4: the
    # generation test moved from the P27 file (frozen history) to the P28 file. It runs from
    # the P28 snapshot (sha256 manifest), so the backfill this list asks for does not break it.
    script = load_script("lower_tf_needs")
    assert NEEDS.read_text(encoding="utf-8") == script.render(label_snapshot("P28"))


def test_each_list_names_the_same_labels_with_no_more_short_legs() -> None:
    docs = [json.loads(p.read_text(encoding="utf-8")) for p in (NEEDS_P26, NEEDS_P27, NEEDS)]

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
