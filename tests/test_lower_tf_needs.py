"""P25.5/P26.1: the lower timeframe data each label needs.

The generated file is ``docs/quality/P26_lower_tf_needs.json`` since P26.1 (1m -> 1s). The P25
file is a frozen approved report (history, ``tests/test_frozen_reports.py``); it is no longer
regenerated.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from script_loader import load_script

from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.lower_needs import LOWER_INTERVAL_FOR, lower_tf_needs
from elliottlens.labels.short_leg import SHORT_LEG_MIN_CANDLES
from elliottlens.parser.lower_tf import check_intervals

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
NEEDS = ROOT / "docs" / "quality" / "P26_lower_tf_needs.json"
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
    assert label["lower_interval"] == "5m"
    assert (label["start"], label["end"]) == ("2026-01-01T05:00:00Z", "2026-01-02T02:00:00Z")
    assert label["lower_candles"] == 21 * 12
    assert label["lower_candles_file"] == "SYNUSDT_5m_20260101T0500Z_20260102T0155Z.csv"
    assert label["reason"] is None
    assert [(c["id"], c["short_legs"]) for c in label["counts"]] == [
        ("c1", ["1", "2", "3", "4", "5"]),
        ("c2", ["A", "B", "C"]),
    ]


def test_invalid_label_is_listed_with_a_reason() -> None:
    (label,) = lower_tf_needs(discover_label_set(FIXTURES / "invalid"))["labels"]
    assert label["reason"] == "içe aktarılamadı"


@pytest.mark.skipif(not REAL_LABELS.is_dir(), reason="data/labels is not in git")
def test_committed_file_is_the_generated_one() -> None:
    # P27: condition pinning, not loosening. The P26 file was made before the backfill added
    # lower timeframe CSVs to data/labels, so it is reproduced without them (ignore_lower);
    # the expected bytes (the frozen file) are unchanged.
    script = load_script("lower_tf_needs")
    assert NEEDS.read_text(encoding="utf-8") == script.render(REAL_LABELS, ignore_lower=True)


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
