"""P27: the pinned label snapshot check (``tests/labels_snapshot.py``)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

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
