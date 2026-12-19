"""P33.4: every count of a label file is judged on the candles of its own timeframe (v2.4).

The audit, N_label, LBL-SHORT-LEG and the comparison read ``LabelFile.candles_of`` /
``lower_of``; ``/labels/check`` reports each count's timeframe and each pivot's normalized price.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import multi_tf_fixtures as multi
import pytest
from fastapi.testclient import TestClient
from script_loader import load_script

from elliottlens.api.app import create_app
from elliottlens.api.store import InMemoryCountStore
from elliottlens.labels.audit import (
    LABEL_SOURCE,
    AuditStatus,
    audit_count,
    audit_gold_set,
    audit_gold_set_at_scales,
)
from elliottlens.labels.check import LabelCheck, check_label_file
from elliottlens.labels.compare import compare_gold_set
from elliottlens.labels.goldset import GoldSet, label_set_of_file
from elliottlens.labels.label_scale import label_scale, label_scales
from elliottlens.labels.lower_needs import lower_tf_needs
from elliottlens.labels.short_leg import short_legs
from elliottlens.pivots.scale_selection import select_pivot_scale

STEM = multi.JSON_NAME.removesuffix(".json")
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "labels"
OLD_JSON = FIXTURES / "SYNUSDT_1h_20260101T0000Z_20260102T0700Z.json"


@pytest.fixture
def gold(tmp_path: Path) -> GoldSet:
    return label_set_of_file(multi.write(tmp_path))


# --- the modules ----------------------------------------------------------------------------


def test_the_audit_reads_each_counts_own_candles(gold: GoldSet) -> None:
    audits = {a.key.split("#")[1]: a for a in audit_gold_set(gold, inner=True)}
    r1, a1 = audits["r1"], audits["a1"]
    assert (r1.candle_count, a1.candle_count) == (len(multi.UPPER_SERIES), len(multi.LOWER_SERIES))
    assert r1.base_scale == select_pivot_scale(multi.UPPER_SERIES)
    assert a1.base_scale == select_pivot_scale(multi.LOWER_SERIES)
    assert a1.status is AuditStatus.VALID
    leg = r1.legs[0]
    assert (leg.source, leg.inner_count_id, leg.verified) == (LABEL_SOURCE, "a1", True)


def test_the_engine_only_audit_reads_them_too(gold: GoldSet) -> None:
    label_file = gold.entries[0].label_file
    assert label_file is not None
    r1, a1 = label_file.counts
    engine = {a.key.split("#")[1]: a for a in audit_gold_set(gold)}
    assert engine["a1"] == audit_count(multi.LOWER_SERIES, a1, key=f"{STEM}#a1")
    assert engine["r1"] == audit_count(
        label_file.upper_series, r1, key=f"{STEM}#r1", lower=label_file.lower
    )
    n = label_scales(gold)[f"{STEM}#a1"].n
    assert n is not None
    for inner in (False, True):
        fitted = audit_gold_set_at_scales(gold, {f"{STEM}#a1": n}, inner=inner)
        assert fitted[f"{STEM}#a1"].candle_count == len(multi.LOWER_SERIES)


def test_the_label_scale_is_found_on_the_counts_candles(gold: GoldSet) -> None:
    label_file = gold.entries[0].label_file
    assert label_file is not None
    r1, a1 = label_file.counts
    scales = label_scales(gold)
    assert scales[f"{STEM}#r1"] == label_scale(multi.UPPER_SERIES, r1, key=f"{STEM}#r1")
    assert scales[f"{STEM}#a1"] == label_scale(multi.LOWER_SERIES, a1, key=f"{STEM}#a1")


def test_short_legs_are_measured_on_the_counts_candles(gold: GoldSet) -> None:
    """a1's legs have 27 or more 1m candles; its 5m count of candles would be below 8."""
    label_file = gold.entries[0].label_file
    assert label_file is not None
    assert short_legs(label_file, label_file.counts[1]) == ()
    assert min(b - a for a, b in zip(multi.A_BARS, multi.A_BARS[1:], strict=False)) // 5 < 8


def test_the_comparison_reads_them_too(gold: GoldSet) -> None:
    rows = {row.key.split("#")[1]: row for row in compare_gold_set(gold, scales=(None,))}
    assert rows["a1"].base_scale == select_pivot_scale(multi.LOWER_SERIES)
    assert rows["r1"].base_scale == select_pivot_scale(multi.UPPER_SERIES)
    # The parent's bars are 5m candles: the 1m tree has no such leg to look up.
    assert rows["a1"].sub is None


def test_the_lower_data_need_is_that_of_the_files_timeframe(tmp_path: Path) -> None:
    """``scripts/lower_tf_needs.py``: a 1m count does not widen the 5m file's 1m range."""
    (with_inner,) = lower_tf_needs(label_set_of_file(multi.write(tmp_path)))["labels"]
    doc = multi.document()
    del doc["counts"][1]
    (alone,) = lower_tf_needs(label_set_of_file(multi.write(tmp_path, doc)))["labels"]
    assert (with_inner["start"], with_inner["end"]) == (alone["start"], alone["end"])


# --- check_label_file -----------------------------------------------------------------------


def _findings(check: LabelCheck) -> list[Any]:
    return [item for item in check.items if item.severity != "info"]


def test_the_drawing_does_not_change_the_findings(tmp_path: Path) -> None:
    exact_dir, free_dir = tmp_path / "exact", tmp_path / "free"
    exact_dir.mkdir()
    free_dir.mkdir()
    exact = check_label_file(multi.write(exact_dir))
    free = check_label_file(multi.write(free_dir, multi.document("free")))
    assert exact.ok and free.ok
    assert _findings(free) == _findings(exact)
    assert free.legs == exact.legs
    assert {i.code for i in free.items if i.severity == "info"} == {"LBL-PRICE"}


def test_the_check_lists_intervals_and_normalized_pivots(tmp_path: Path) -> None:
    check = check_label_file(multi.write(tmp_path, multi.document("free")))
    assert [(c.count_id, c.interval) for c in check.counts] == [("r1", "5m"), ("a1", "1m")]
    drawn = multi.document("free")["counts"]
    exact = multi.document("exact")["counts"]
    for count, as_drawn, as_audited in zip(check.counts, drawn, exact, strict=True):
        for pivot, mine, audit in zip(
            count.pivots, as_drawn["pivots"], as_audited["pivots"], strict=True
        ):
            assert (pivot.label, pivot.kind) == (mine["label"], mine["kind"])
            assert (multi.iso(pivot.time), pivot.price) == (mine["time"], mine["price"])
            assert (multi.iso(pivot.normalized_time), pivot.normalized_price) == (
                audit["time"],
                audit["price"],
            )


def test_an_old_file_lists_the_files_interval() -> None:
    check = check_label_file(OLD_JSON)
    assert {c.interval for c in check.counts} == {"1h"}
    for count in check.counts:
        for pivot in count.pivots:
            assert (pivot.normalized_time, pivot.normalized_price) == (pivot.time, pivot.price)


def test_a_file_that_does_not_import_lists_no_count() -> None:
    assert check_label_file(FIXTURES / "invalid" / OLD_JSON.name).counts == ()


# --- POST /labels/check ---------------------------------------------------------------------


def _post(body: dict[str, Any]) -> dict[str, Any]:
    res = TestClient(create_app(store=InMemoryCountStore())).post("/labels/check", json=body)
    assert res.status_code == 200, res.text
    return res.json()


def _body(scenario: str = "free", **changes: Any) -> dict[str, Any]:
    return {
        "label_file": multi.document(scenario),
        "candles_csv": multi.csv_text("5m"),
        "candles_csvs": {"1m": multi.csv_text("1m")},
        **changes,
    }


def test_labels_check_takes_one_csv_per_interval() -> None:
    body = _post(_body())
    assert body["ok"] is True
    r1, a1 = body["counts"]
    assert (r1["count_id"], r1["interval"]) == ("r1", "5m")
    assert (a1["count_id"], a1["interval"]) == ("a1", "1m")
    start = multi.document("exact")["counts"][1]["pivots"][0]
    drawn = multi.document("free")["counts"][1]["pivots"][0]
    assert a1["pivots"][0] == {
        "label": "0",
        "kind": "L",
        "time": drawn["time"],
        "price": drawn["price"],
        "normalized_time": start["time"],
        "normalized_price": start["price"],
    }


def test_labels_check_candles_csv_is_the_files_interval() -> None:
    """``candles_csv`` stays the file's own CSV; the map may repeat it."""
    body = _body(candles_csvs={"1m": multi.csv_text("1m"), "5m": "ignored"})
    assert _post(body) == _post(_body())


@pytest.mark.parametrize("csvs", [None, {}, {"15m": "x"}])
def test_labels_check_without_a_named_csv(csvs: dict[str, str] | None) -> None:
    body = _post(_body(candles_csvs=csvs))
    assert body["ok"] is False and body["counts"] == []
    assert [i["code"] for i in body["issues"]] == ["LBL-CANDLES"]


def test_labels_check_writes_only_plain_names() -> None:
    doc = multi.document()
    doc["candles_files"]["1m"] = "../MULTIUSDT_1m_x.csv"
    body = _post(_body(label_file=doc))
    assert body["ok"] is False
    assert {i["code"] for i in body["issues"]} <= {"LBL-SCHEMA", "LBL-CANDLES"}


def test_labels_check_lower_candles_csv_serves_the_same_name() -> None:
    """v2.1 fields next to ``candles_files``: the CSV need not be sent twice."""
    doc = multi.document()
    doc["lower_interval"] = "1m"
    doc["lower_candles_file"] = multi.csv_name("1m")
    body = _post(
        _body(label_file=doc, candles_csvs=None, lower_candles_csv=multi.csv_text("1m"))
    )
    assert body["ok"] is True


# --- scripts --------------------------------------------------------------------------------


def test_check_label_prints_the_timeframes(tmp_path: Path) -> None:
    text = load_script("check_label").render_check(multi.write(tmp_path))
    assert f"1m: {multi.csv_name('1m')}" in text
    assert "zaman dilimi 1m" in text and "zaman dilimi 5m" in text
    old = load_script("check_label").render_check(OLD_JSON)
    assert "zaman dilimi 1h" not in old  # one timeframe: the old text


def test_gold_report_resolutions_read_the_counts_candles(gold: GoldSet) -> None:
    report = load_script("gold_report")
    resolved = report.count_resolutions(gold, label_scales(gold))
    auto, _ = resolved[f"{STEM}#a1"]
    assert auto == report.count_resolution(
        multi.LOWER_SERIES, gold.entries[0].label_file.counts[1], key=f"{STEM}#a1"
    )
