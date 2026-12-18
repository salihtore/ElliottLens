"""P31.5: label format v2.2 (the four complex types) and the type of old ``wxy``/``wxyxz`` labels.

An old label gets a type only when the structures the candles verify for W, Y (and Z) leave one
possible type (R-MZZ-1, R-CMB-1, R-CMB-2). Otherwise it is reported with its file and count;
nothing is guessed and no label file is written.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from labels_snapshot import label_snapshot
from script_loader import load_script

from elliottlens.labels import load_label_file, validate_label_file
from elliottlens.labels.complex_types import possible_types, untyped_counts
from elliottlens.labels.goldset import discover_label_set
from elliottlens.labels.importer import SCHEMA_PATHS
from elliottlens.labels.types import STRUCTURE_LABELS, label_structures
from elliottlens.validators import StructureKind

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
CONTRACT = ROOT / "docs" / "contracts" / "label_format.md"
MIGRATION = ROOT / "docs" / "quality" / "P31_label_migration.md"
NEW_TYPES = {
    "double_zigzag": ("0", "W", "X", "Y"),
    "double_combo": ("0", "W", "X", "Y"),
    "triple_zigzag": ("0", "W", "X", "Y", "XX", "Z"),
    "triple_combo": ("0", "W", "X", "Y", "XX", "Z"),
}
DZ, DC = StructureKind.DOUBLE_ZIGZAG, StructureKind.DOUBLE_COMBO
TZ, TC = StructureKind.TRIPLE_ZIGZAG, StructureKind.TRIPLE_COMBO


def _write(tmp_path: Path, structure: str, *, version: int = 2) -> Path:
    doc: dict[str, Any] = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    doc["schema_version"] = version
    count = doc["counts"][0]
    labels = STRUCTURE_LABELS[structure]
    count["root_structure"] = structure
    count["degree"] = "minor"
    count["pivots"] = count["pivots"][: len(labels)]
    for pivot, label in zip(count["pivots"], labels, strict=True):
        pivot["label"] = label
    doc["counts"] = [count]
    shutil.copy(FIXTURES / f"{STEM}.csv", tmp_path / f"{STEM}.csv")
    path = tmp_path / f"{STEM}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


# --- format v2.2 ---------------------------------------------------------------------------


@pytest.mark.parametrize("structure", sorted(NEW_TYPES))
def test_new_types_are_imported(structure: str, tmp_path: Path) -> None:
    assert STRUCTURE_LABELS[structure] == NEW_TYPES[structure]
    (count,) = load_label_file(_write(tmp_path, structure)).counts
    assert count.root_structure == structure
    assert count.is_complete
    assert label_structures(structure) == (StructureKind(structure),)


@pytest.mark.parametrize("structure", ["double_zigzag", "double_combo"])
def test_a_double_has_no_xx_and_at_most_four_pivots(structure: str, tmp_path: Path) -> None:
    path = _write(tmp_path, "triple_combo")
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["counts"][0]["root_structure"] = structure
    path.write_text(json.dumps(doc), encoding="utf-8")
    assert {issue.code for issue in validate_label_file(path)} == {"LBL-SCHEMA"}


def test_v1_files_do_not_know_the_new_types(tmp_path: Path) -> None:
    issues = validate_label_file(_write(tmp_path, "double_combo", version=1))
    assert "LBL-SCHEMA" in {issue.code for issue in issues}


def test_schema_and_contract_name_the_types_and_the_version() -> None:
    schema = json.loads(SCHEMA_PATHS[2].read_text(encoding="utf-8"))
    enum = schema["$defs"]["count"]["properties"]["root_structure"]["enum"]
    assert set(enum) == set(STRUCTURE_LABELS) - {"leading_diagonal", "ending_diagonal"}
    assert "v2.2" in schema["description"]
    text = CONTRACT.read_text(encoding="utf-8")
    # P32.1: the title carries the current minor version (v2.3); the v2.2 section stays.
    assert "### Kompleks düzeltme türleri (v2.2)" in text
    for name in NEW_TYPES:
        assert f"| `{name}` |" in text


# --- type of an old label ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("root", "legs", "expected"),
    [
        ("wxy", (("zigzag",), ("zigzag",)), (DZ,)),
        ("wxy", (("zigzag",), ("flat",)), (DC,)),
        ("wxy", ((), ("flat",)), (DC,)),  # one certain flat decides, whatever W is
        ("wxy", ((), ("triangle",)), (DC,)),
        ("wxy", ((), ()), (DZ, DC)),
        ("wxy", (("zigzag",), ()), (DZ, DC)),
        ("wxy", (("zigzag", "flat"), ("zigzag",)), (DZ, DC)),
        ("wxy", (("corrective",), ("corrective",)), (DZ, DC)),  # generic: kind unknown
        ("wxy", (("impulse",), ("zigzag",)), ()),  # W is no single corrective pattern
        ("wxyxz", (("zigzag",),) * 3, (TZ,)),
        ("wxyxz", (("zigzag",), ("flat",), ("flat",)), (TC,)),
        ("wxyxz", (("zigzag",), ("zigzag",), ()), (TZ,)),  # two zigzags: no combo (R-CMB-2)
        ("wxyxz", (("zigzag",), ("zigzag",), ("flat",)), ()),
        ("wxyxz", ((), (), ("flat",)), (TC,)),
        ("wxyxz", ((), (), ()), (TZ, TC)),
    ],
)
def test_possible_types_follow_the_verified_legs(
    root: str, legs: tuple[tuple[str, ...], ...], expected: tuple[StructureKind, ...]
) -> None:
    assert possible_types(root, legs) == expected


def test_real_old_labels_are_listed_with_file_and_count() -> None:
    """The migration list: one line per old label, typed or with the reason it is not."""
    gold = discover_label_set(label_snapshot("P29"))
    found = untyped_counts(gold)
    assert [(item.key.split("#")[1], item.root_structure) for item in found] == [
        ("c1", "wxy"),
        ("c3", "wxyxz"),
    ]
    # Both have legs the candles do not verify as one pattern: reported, not guessed.
    assert [item.assigned for item in found] == [None, None]
    assert all(item.reason for item in found)


def test_committed_migration_list_is_reproducible(tmp_path: Path) -> None:
    script = load_script("label_migration")
    out = tmp_path / "list.md"
    assert script.main(["--dir", str(label_snapshot("P29")), "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == MIGRATION.read_text(encoding="utf-8")


def test_import_labels_reports_old_labels(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write(tmp_path, "wxyxz")
    before = (tmp_path / f"{STEM}.json").read_bytes()
    script = load_script("import_labels")
    assert script.main(["--dir", str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    (item,) = data["old_complex_labels"]
    assert item["key"] == f"{STEM}#c1"
    assert item["root_structure"] == "wxyxz"
    assert set(item) == {"key", "root_structure", "assigned", "possible", "reason"}
    assert script.main(["--dir", str(tmp_path)]) == 0
    assert f"{STEM}#c1: wxyxz" in capsys.readouterr().out
    assert (tmp_path / f"{STEM}.json").read_bytes() == before
