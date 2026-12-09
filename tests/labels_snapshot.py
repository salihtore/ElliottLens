"""Pinned label snapshots for reproducing approved reports (P27).

A report is reproduced from the label state it was made from, not from the live
``data/labels`` (which later gained lower timeframe data and v2 upgrades). The snapshot lives
under ``data/`` (git-ignored); its sha256 manifest is in git (``tests/data/``). A missing, extra
or changed file fails the test with a clear message: this pins the condition, it never loosens
an expected value.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS = ROOT / "tests" / "data"


def snapshot_problems(manifest: dict[str, object], folder: Path) -> list[str]:
    """Why ``folder`` does not match ``manifest`` (empty list when it does)."""
    expected = manifest["files"]
    assert isinstance(expected, dict)
    if not folder.is_dir():
        return [f"snapshot klasörü yok: {folder}"]
    present = {p.name: p for p in folder.iterdir() if p.is_file()}
    problems = [f"eksik: {name}" for name in sorted(set(expected) - set(present))]
    problems += [f"fazla: {name}" for name in sorted(set(present) - set(expected))]
    for name in sorted(set(expected) & set(present)):
        digest = hashlib.sha256(present[name].read_bytes()).hexdigest()
        if digest != expected[name]:
            problems.append(f"değişmiş (sha256): {name}")
    return problems


def label_snapshot(phase: str) -> Path:
    """The verified snapshot folder of ``phase``; skip without ``data/``, fail if it differs."""
    manifest_path = MANIFESTS / f"labels_snapshot_{phase}.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not (ROOT / "data" / "labels").is_dir():
        pytest.skip("data/ not present (git-ignored); the label snapshot lives there.")
    folder = ROOT / manifest["directory"]
    problems = snapshot_problems(manifest, folder)
    if problems:
        pytest.fail(
            f"{phase} etiket snapshot'ı manifestle ({manifest_path.name}) uyuşmuyor: "
            + "; ".join(problems)
            + ". Snapshot bir kez kopyalanır ve değiştirilmez; manifest test geçsin diye "
            "düzenlenmez."
        )
    return folder
