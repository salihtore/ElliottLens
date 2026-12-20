"""P27: the pinned label snapshot check (``tests/labels_snapshot.py``)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
from labels_snapshot import MANIFESTS, ROOT, snapshot_problems


def _manifest(folder: Path) -> dict[str, object]:
    files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in folder.iterdir()}
    return {"directory": str(folder), "files": files}


def test_matching_snapshot_has_no_problems(tmp_path: Path) -> None:
    (tmp_path / "a.json").write_text("{}", encoding="utf-8")
    (tmp_path / "a.csv").write_text("x\n", encoding="utf-8")
    assert snapshot_problems(_manifest(tmp_path), tmp_path) == []


def test_missing_extra_and_changed_files_are_named(tmp_path: Path) -> None:
    (tmp_path / "a.json").write_text("{}", encoding="utf-8")
    (tmp_path / "b.csv").write_text("x\n", encoding="utf-8")
    manifest = _manifest(tmp_path)
    (tmp_path / "b.csv").unlink()
    (tmp_path / "a.json").write_text('{"x": 1}', encoding="utf-8")
    (tmp_path / "c.csv").write_text("y\n", encoding="utf-8")
    assert snapshot_problems(manifest, tmp_path) == [
        "eksik: b.csv",
        "fazla: c.csv",
        "değişmiş (sha256): a.json",
    ]


def test_missing_folder_is_reported(tmp_path: Path) -> None:
    manifest = {"directory": "x", "files": {"a.json": "0" * 64}}
    assert snapshot_problems(manifest, tmp_path / "nope") == [
        f"snapshot klasörü yok: {tmp_path / 'nope'}"
    ]


def test_p29_manifest_differs_from_p28_only_in_the_lower_csvs() -> None:
    p28, p29 = (
        json.loads((MANIFESTS / f"labels_snapshot_{phase}.json").read_text(encoding="utf-8"))
        for phase in ("P28", "P29")
    )
    assert p29["directory"] == "data/labels_snapshots/P29"
    assert list(p29["files"]) == list(p28["files"])
    changed = [name for name in p29["files"] if p29["files"][name] != p28["files"][name]]
    assert changed == [  # the five lower timeframe CSVs (widened backfill)
        "AVAXUSDT_5m_20261204T2300Z_20261206T1655Z.csv",
        "SOLUSDT_1m_20261206T1635Z_20261206T2039Z.csv",
        "SOLUSDT_1s_20261206T1635Z_20261206T1920Z.csv",
        "SOLUSDT_1s_20261206T1920Z_20261206T1952Z.csv",
        "SOLUSDT_5m_20261206T1630Z_20261207T0110Z.csv",
    ]
    for report in p29["reports"]:
        assert (ROOT / report).is_file()


REMOVED = "SOLUSDT_15m_20261203T1330Z_20261207T0115Z.json"  # its only count is c1


def test_sol_15m_c1_is_out_of_the_p31_and_current_sets() -> None:
    """P37.0 (human decision): c1 contradicts R-DIA-3. The reports made with it keep their own
    unchanged copy (``P31_tam``); nothing else of the P31 set changed."""
    p31, p37 = (
        json.loads((MANIFESTS / f"labels_snapshot_{phase}.json").read_text(encoding="utf-8"))
        for phase in ("P31", "P37")
    )
    assert p31["directory"] == "data/labels_snapshots/P31_tam"
    assert REMOVED in p31["files"] and REMOVED not in p37["files"]
    assert p37["directory"] == "data/labels_snapshots/P37"
    if not (ROOT / "data" / "labels").is_dir():
        pytest.skip("data/ not present (git-ignored); the label snapshots live there.")
    kept = {name: digest for name, digest in p31["files"].items() if name != REMOVED}
    assert snapshot_problems({"files": kept}, ROOT / "data/labels_snapshots/P31") == []
    for manifest in (p31, p37):
        assert snapshot_problems(manifest, ROOT / manifest["directory"]) == []


def test_p28_manifest_shape() -> None:
    manifest = json.loads((MANIFESTS / "labels_snapshot_P28.json").read_text(encoding="utf-8"))
    assert manifest["directory"] == "data/labels_snapshots/P28"
    assert manifest["reports"] == [
        "docs/quality/P28_gold_report.md",
        "docs/quality/P28_lower_tf_needs.json",
    ]
    files = manifest["files"]
    assert sum(name.endswith(".json") for name in files) == 5
    assert not [name for name in files if ".bak" in name]
    assert all(len(digest) == 64 for digest in files.values())
    for report in manifest["reports"]:
        assert (ROOT / report).is_file()


def test_p19_manifest_shape() -> None:
    manifest = json.loads((MANIFESTS / "labels_snapshot_P19.json").read_text(encoding="utf-8"))
    assert manifest["directory"] == "data/labels_snapshots/P19"
    assert manifest["reports"] == [
        "docs/quality/P18_gold_report.md",
        "docs/quality/P19_gold_report.md",
    ]
    files = manifest["files"]
    assert sum(name.endswith(".json") for name in files) == 5
    assert all(len(digest) == 64 for digest in files.values())
    for report in manifest["reports"]:
        assert (ROOT / report).is_file()
