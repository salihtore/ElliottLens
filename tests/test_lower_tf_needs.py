"""P25.5/P26.1/P27.3: the lower timeframe data each label needs.

The generated file is ``docs/quality/P27_lower_tf_needs.json`` since P27.3, made with the lower
data the backfill added to ``data/labels``. The P25 and P26 files are frozen approved reports
(history, ``tests/test_frozen_reports.py``); P26 is still reproduced in its own condition
(without lower data), P25 no longer.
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
#: P27.3: the current list (made with the lower data). The P26 file is frozen history.
NEEDS = ROOT / "docs" / "quality" / "P27_lower_tf_needs.json"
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
def test_p27_file_is_generated_with_the_lower_data() -> None:
    # P27.3: new lists are made with the lower data (human decision at P27).
    script = load_script("lower_tf_needs")
    assert NEEDS.read_text(encoding="utf-8") == script.render(REAL_LABELS)


def test_p27_file_lists_every_label_with_lower_data_and_fewer_short_legs() -> None:
    p26 = json.loads(NEEDS_P26.read_text(encoding="utf-8"))
    p27 = json.loads(NEEDS.read_text(encoding="utf-8"))
    assert [label["json"] for label in p27["labels"]] == [label["json"] for label in p26["labels"]]

    def short(doc: dict) -> int:
        return sum(len(c["short_legs"]) for label in doc["labels"] for c in label["counts"])

    assert short(p27) <= short(p26)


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
