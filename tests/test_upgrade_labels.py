"""P27.1: rewrite v1 label files as v2 with the importer's v1 → v2 converter.

The converter is the one the importer already uses on read (contract "v1 → v2 farkları");
the upgrade only persists its result. A file is written only when the upgraded file loads to
exactly the same label content as the v1 file did; the original is kept as ``<name>.bak``.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from script_loader import load_script

from elliottlens.labels import load_label_file
from elliottlens.labels.importer import upgrade_v1_document

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
CSV_NAME = f"{STEM}.csv"
JSON_NAME = f"{STEM}.json"


def _v1_doc() -> dict[str, Any]:
    doc = json.loads((FIXTURES / JSON_NAME).read_text(encoding="utf-8"))
    assert doc["schema_version"] == 1
    doc["counts"][0]["root_structure"] = "leading_diagonal"
    doc["counts"][1]["degree"] = "Minute "
    return doc


def _write(folder: Path, doc: dict[str, Any]) -> Path:
    shutil.copy(FIXTURES / CSV_NAME, folder / CSV_NAME)
    path = folder / JSON_NAME
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def test_upgrade_v1_document_is_pure_and_returns_v2() -> None:
    doc = _v1_doc()
    before = json.dumps(doc)
    upgraded, warnings = upgrade_v1_document(doc, JSON_NAME)
    assert json.dumps(doc) == before
    assert upgraded["schema_version"] == 2
    assert list(upgraded) == list(doc)
    assert upgraded["counts"][0]["root_structure"] == "diagonal"
    assert upgraded["counts"][1]["degree"] == "minute"
    assert [w.code for w in warnings] == ["LBL-V1-DIAGONAL"]


def test_upgrade_v1_document_rejects_non_v1() -> None:
    doc = _v1_doc()
    doc["schema_version"] = 2
    with pytest.raises(ValueError, match="schema_version"):
        upgrade_v1_document(doc, JSON_NAME)


def test_script_upgrades_keeps_backup_and_same_content(tmp_path: Path) -> None:
    path = _write(tmp_path, _v1_doc())
    original = path.read_bytes()
    before = load_label_file(path)
    script = load_script("upgrade_labels")
    assert script.main(["--dir", str(tmp_path)]) == 0
    assert (tmp_path / f"{JSON_NAME}.bak").read_bytes() == original
    after = load_label_file(path)
    assert after.schema_version == 2
    assert after.warnings == ()
    assert after.counts == before.counts
    assert after.series == before.series
    text = path.read_text(encoding="utf-8")
    assert text.endswith("\n") and text.startswith('{\n  "schema_version": 2,')
    # Idempotent: a v2 file is left alone, the backup is not touched.
    assert script.main(["--dir", str(tmp_path)]) == 0
    assert path.read_text(encoding="utf-8") == text
    assert (tmp_path / f"{JSON_NAME}.bak").read_bytes() == original


def test_script_dry_run_writes_nothing(tmp_path: Path) -> None:
    path = _write(tmp_path, _v1_doc())
    original = path.read_bytes()
    script = load_script("upgrade_labels")
    assert script.main(["--dir", str(tmp_path), "--dry-run"]) == 0
    assert path.read_bytes() == original
    assert not (tmp_path / f"{JSON_NAME}.bak").exists()


def test_script_refuses_to_overwrite_an_existing_backup(tmp_path: Path) -> None:
    path = _write(tmp_path, _v1_doc())
    original = path.read_bytes()
    (tmp_path / f"{JSON_NAME}.bak").write_text("old", encoding="utf-8")
    script = load_script("upgrade_labels")
    assert script.main(["--dir", str(tmp_path)]) == 1
    assert path.read_bytes() == original
    assert (tmp_path / f"{JSON_NAME}.bak").read_text(encoding="utf-8") == "old"


def test_script_refuses_when_content_would_change(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = _write(tmp_path, _v1_doc())
    original = path.read_bytes()
    script = load_script("upgrade_labels")

    def drifting(doc: dict[str, Any], file_name: str) -> tuple[dict[str, Any], tuple[()]]:
        upgraded, _ = upgrade_v1_document(doc, file_name)
        upgraded["counts"][0]["confidence"] = "low"
        return upgraded, ()

    monkeypatch.setattr(script, "upgrade_v1_document", drifting)
    assert script.main(["--dir", str(tmp_path)]) == 1
    assert path.read_bytes() == original
    assert not (tmp_path / f"{JSON_NAME}.bak").exists()


def test_script_refuses_an_invalid_v1_file(tmp_path: Path) -> None:
    doc = _v1_doc()
    # v2.4: a price alone is free; an H pivot at its candle's low is still invalid (LBL-KIND).
    doc["counts"][0]["pivots"][1]["price"] = 109.5
    path = _write(tmp_path, doc)
    original = path.read_bytes()
    script = load_script("upgrade_labels")
    assert script.main(["--dir", str(tmp_path)]) == 1
    assert path.read_bytes() == original
