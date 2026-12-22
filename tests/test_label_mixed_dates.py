"""LBL-DATES: a label file whose timeframes come from different dates is refused.

The drawing tool keeps the drawings of a symbol until they are deleted and saves all of them
together. On 2026-12-22 three archived SOL counts (1m, 6 December) were saved with a new count
(3m, 21 December): the file loaded without any issue and its 1m candles covered no 3m candle.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import multi_tf_fixtures as multi

from elliottlens.labels import validate_label_file

ROOT = Path(__file__).resolve().parent.parent
CONTRACT = ROOT / "docs" / "contracts" / "label_format.md"


def _moved(text: str, shift: timedelta) -> str:
    return multi.iso(datetime.fromisoformat(text) + shift)


def _with_1m_moved(folder: Path, shift: timedelta) -> Path:
    """The two-timeframe fixture, its 1m candles and its 1m count moved by ``shift``."""
    doc: dict[str, Any] = multi.unlinked()
    for pivot in doc["counts"][1]["pivots"]:
        pivot["time"] = _moved(pivot["time"], shift)
    header, *rows = multi.csv_text("1m").splitlines()
    moved = [",".join((_moved(row.split(",")[0], shift), *row.split(",")[1:])) for row in rows]
    return multi.write(folder, doc, csvs={"1m": "\n".join([header, *moved]) + "\n"})


def test_timeframes_of_different_dates_are_an_error(tmp_path: Path) -> None:
    (issue,) = validate_label_file(_with_1m_moved(tmp_path, timedelta(days=-15)))
    assert issue.code == "LBL-DATES"
    # The user has to find the old drawings: their ids and dates are in the message.
    old = multi.LOWER_SERIES.candles[0].timestamp - timedelta(days=15)
    assert "a1" in issue.message and "r1" not in issue.message
    assert f"{old:%Y-%m-%d %H:%M}" in issue.message
    assert "1m" in issue.message and "5m" in issue.message


def test_touching_ranges_do_not_overlap(tmp_path: Path) -> None:
    """The 1m candles end exactly where the first 5m candle starts."""
    length = multi.LOWER_SERIES.candles[-1].timestamp - multi.LOWER_SERIES.candles[0].timestamp
    path = _with_1m_moved(tmp_path, -(length + timedelta(minutes=1)))
    assert [issue.code for issue in validate_label_file(path)] == ["LBL-DATES"]


def test_same_dates_are_no_issue(tmp_path: Path) -> None:
    assert validate_label_file(_with_1m_moved(tmp_path, timedelta(0))) == ()


def test_the_contract_documents_the_code() -> None:
    assert "| `LBL-DATES` | hata |" in CONTRACT.read_text(encoding="utf-8")
