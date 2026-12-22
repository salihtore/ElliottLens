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


SOL_LABELS = (  # P40 (human decision, 2026-12-21): every SOL count is faulty
    "SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1).json",
    "SOLUSDT_1m_20261206T1830Z_20261206T1952Z.json",
    "SOLUSDT_5m_20261205T1535Z_20261206T2320Z.json",
    "SOLUSDT_5m_20261205T1535Z_20261207T0515Z.json",
)


# P47 (human decision, 2026-12-22): moved to data/labels_archive/eth, its CSV stays.
ETH_LABEL = "ETHUSDT_5m_20261217T0140Z_20261219T0055Z.json"


def test_sol_labels_are_out_of_the_current_set() -> None:
    """P40: the SOL label files left data/labels for data/labels_archive/sol (moved, not
    deleted). The P37 snapshot keeps them; P40 is P37 without them, nothing else changed.

    Human decision 2026-12-22: this holds for those old files only. New labels, SOL included,
    may be added to data/labels; the P40 files stay there unchanged, except ``ETH_LABEL``
    (P47, next test)."""
    p37, p40 = (
        json.loads((MANIFESTS / f"labels_snapshot_{phase}.json").read_text(encoding="utf-8"))
        for phase in ("P37", "P40")
    )
    assert p40["directory"] == "data/labels_snapshots/P40"
    assert set(SOL_LABELS) <= set(p37["files"])
    assert not [name for name in p40["files"] if name.startswith("SOL") and name.endswith(".json")]
    assert {n: d for n, d in p37["files"].items() if n not in SOL_LABELS} == p40["files"]
    if not (ROOT / "data" / "labels").is_dir():
        pytest.skip("data/ not present (git-ignored); the label snapshots live there.")
    archive = ROOT / "data" / "labels_archive" / "sol"
    for name in SOL_LABELS:
        assert hashlib.sha256((archive / name).read_bytes()).hexdigest() == p37["files"][name]
    live = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (ROOT / "data" / "labels").iterdir()
        if p.is_file() and ".bak" not in p.name
    }
    assert not set(SOL_LABELS) & set(live)
    kept = {name: digest for name, digest in p40["files"].items() if name != ETH_LABEL}
    assert {name: live.get(name) for name in kept} == kept
    for manifest in (p37, p40):
        assert snapshot_problems(manifest, ROOT / manifest["directory"]) == []


def test_the_eth_5m_label_is_archived_unchanged() -> None:
    """P47: moved, not deleted; P47 is P40 without it plus the user's new SOL files."""
    p40, p47 = (
        json.loads((MANIFESTS / f"labels_snapshot_{phase}.json").read_text(encoding="utf-8"))
        for phase in ("P40", "P47")
    )
    assert p47["directory"] == "data/labels_snapshots/P47"
    assert ETH_LABEL in p40["files"] and ETH_LABEL not in p47["files"]
    kept = {name: digest for name, digest in p40["files"].items() if name != ETH_LABEL}
    assert {name: p47["files"].get(name) for name in kept} == kept
    added = sorted(set(p47["files"]) - set(kept))
    assert len(added) == 6 and all(name.startswith("SOLUSDT_") for name in added)
    if not (ROOT / "data" / "labels").is_dir():
        pytest.skip("data/ not present (git-ignored); the label snapshots live there.")
    archived = ROOT / "data" / "labels_archive" / "eth" / ETH_LABEL
    assert hashlib.sha256(archived.read_bytes()).hexdigest() == p40["files"][ETH_LABEL]
    assert not (ROOT / "data" / "labels" / ETH_LABEL).exists()
    assert snapshot_problems(p47, ROOT / p47["directory"]) == []


def test_p49_is_p47_plus_the_sol_8h_label() -> None:
    """P49 (human decision, 2026-12-22): the linked SOL 8h label and its candles were added."""
    p47, p49 = (
        json.loads((MANIFESTS / f"labels_snapshot_{phase}.json").read_text(encoding="utf-8"))
        for phase in ("P47", "P49")
    )
    assert p49["directory"] == "data/labels_snapshots/P49"
    assert {name: p49["files"].get(name) for name in p47["files"]} == p47["files"]
    added = set(p49["files"]) - set(p47["files"])
    assert len(added) == 5 and all(name.startswith("SOLUSDT_") for name in added)
    if not (ROOT / "data" / "labels").is_dir():
        pytest.skip("data/ not present (git-ignored); the label snapshots live there.")
    assert snapshot_problems(p49, ROOT / p49["directory"]) == []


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
