"""P18.3: the importer reads label files of schema_version 1 and 2 (docs/contracts/label_format.md).

v2: ``degree`` is an enum or null, ``diagonal`` replaces the two diagonal names (R-DIA-2),
``wxyxz`` uses the labels ``0 W X Y XX Z`` (R-WXY-1). v1 files are converted to v2 on import
exactly as the contract's "v1 → v2 farkları" section says, with a warning for each lossy step.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from labels_snapshot import label_snapshot

from elliottlens.labels import LabelIssue, load_label_file, validate_label_file
from elliottlens.labels.goldset import GoldSet, discover_label_set
from elliottlens.labels.importer import (
    LBL_LOWER_TICK,
    SCHEMA_PATHS,
    SUPPORTED_SCHEMA_VERSIONS,
    WAVE_DEGREES,
    normalize_v1_degree,
)

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
CSV_NAME = f"{STEM}.csv"
JSON_NAME = f"{STEM}.json"
REAL_LABELS = ROOT / "data" / "labels"
#: Bar and side of a LOWER_CANDLES_TICK message ("bar 101 (...): low 62.0 but ...").
_TICK_BAR_SIDE = re.compile(r"bar (\d+) \([^)]*\): (high|low) ")


def _v1_doc() -> dict[str, Any]:
    return json.loads((FIXTURES / JSON_NAME).read_text(encoding="utf-8"))


def _v2_doc() -> dict[str, Any]:
    """The fixture as a v2 file: c1 relabelled as a triple three, c2 under X, c3 a root count.

    P32.2: c3 was an incomplete child of XX; an inner count now has to span its whole leg
    (``LBL-INNER-ENDS``) and no zigzag fits the Y→XX leg of these candles, so c3 is an
    incomplete root alternative. XX as a parent leg: ``test_xx_is_not_a_leg_of_wxy`` and
    ``tests/test_inner_count_import.py``.
    """
    doc = _v1_doc()
    doc["schema_version"] = 2
    c1, c2 = doc["counts"]
    c1["root_structure"] = "wxyxz"
    c1["degree"] = "minor"
    for pivot, label in zip(c1["pivots"], ("0", "W", "X", "Y", "XX", "Z"), strict=True):
        pivot["label"] = label
    c2["degree"] = None
    c2["parent_label"] = "X"
    c3 = {
        "id": "c3",
        "root_structure": "zigzag",
        "degree": "minute",
        "confidence": "low",
        "is_primary": False,
        "parent_id": None,
        "parent_label": None,
        "pivots": [
            {"time": "2026-01-01T18:00:00Z", "price": 125.5, "kind": "H", "label": "0"},
            {"time": "2026-01-01T21:00:00Z", "price": 117.5, "kind": "L", "label": "A"},
        ],
        "note": "from Y, incomplete",
    }
    doc["counts"].append(c3)
    return doc


def _write(tmp_path: Path, doc: dict[str, Any]) -> Path:
    shutil.copy(FIXTURES / CSV_NAME, tmp_path / CSV_NAME)
    path = tmp_path / JSON_NAME
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _codes(issues: tuple[LabelIssue, ...]) -> list[str]:
    return [issue.code for issue in issues]


def test_both_schema_versions_have_their_contract_schema() -> None:
    assert SUPPORTED_SCHEMA_VERSIONS == (1, 2)
    contracts = ROOT / "docs" / "contracts"
    assert SCHEMA_PATHS[1] == contracts / "label_format.v1.schema.json"
    assert SCHEMA_PATHS[2] == contracts / "label_format.schema.json"
    for version, path in SCHEMA_PATHS.items():
        schema = json.loads(path.read_text(encoding="utf-8"))
        assert schema["properties"]["schema_version"] == {"const": version}


def test_degree_enum_matches_the_v2_schema() -> None:
    schema = json.loads(SCHEMA_PATHS[2].read_text(encoding="utf-8"))
    enum = schema["$defs"]["count"]["properties"]["degree"]["enum"]
    assert list(WAVE_DEGREES) == [d for d in enum if d is not None]
    # P32.1 (v2.3): TradingView's full list, 15 degrees (was 11); tests/test_label_format_v2_3.py.
    assert len(WAVE_DEGREES) == 15


def test_v2_file_loads_with_xx_wxyxz_and_null_degree(tmp_path: Path) -> None:
    label_file = load_label_file(_write(tmp_path, _v2_doc()))
    assert label_file.schema_version == 2
    # P32.2 (decision 3): the inner count c2 has a null degree, so its degree check is skipped.
    assert [(w.code, w.count_id) for w in label_file.warnings] == [
        ("LBL-INNER-DEGREE-UNKNOWN", "c2")
    ]
    c1, c2, c3 = label_file.counts
    assert c1.root_structure == "wxyxz"
    assert [p.label for p in c1.pivots] == ["0", "W", "X", "Y", "XX", "Z"]
    assert c1.is_complete
    assert c1.degree == "minor"
    assert (c2.parent_label, c2.degree) == ("X", None)
    assert (c3.parent_id, c3.degree) == (None, "minute")


def test_v2_child_must_align_with_the_x_leg(tmp_path: Path) -> None:
    # P32.2: LBL-ALIGN became LBL-INNER-ENDS (same candle, kind and price at both ends). The
    # child stays a well-formed count (a broken count's own errors come first) on the wrong leg.
    doc = _v2_doc()
    assert validate_label_file(_write(tmp_path, doc)) == ()
    doc["counts"][1]["parent_label"] = "Y"  # X→Y runs 13:00→18:00; c2 runs 08:00→13:00
    assert set(_codes(validate_label_file(_write(tmp_path, doc)))) == {"LBL-INNER-ENDS"}


def test_xx_is_not_a_leg_of_wxy(tmp_path: Path) -> None:
    doc = _v2_doc()
    c1 = doc["counts"][0]
    c1["root_structure"] = "wxy"
    c1["pivots"] = c1["pivots"][:4]
    doc["counts"].pop(2)
    issues = validate_label_file(_write(tmp_path, doc))
    assert issues == ()
    doc["counts"][1]["parent_label"] = "XX"
    assert "LBL-PARENT" in _codes(validate_label_file(_write(tmp_path, doc)))


def test_v2_diagonal_is_accepted(tmp_path: Path) -> None:
    doc = _v1_doc()
    doc["schema_version"] = 2
    doc["counts"][0]["root_structure"] = "diagonal"
    label_file = load_label_file(_write(tmp_path, doc))
    assert label_file.counts[0].root_structure == "diagonal"


@pytest.mark.parametrize("old", ["leading_diagonal", "ending_diagonal"])
def test_v2_rejects_the_old_diagonal_names(tmp_path: Path, old: str) -> None:
    doc = _v1_doc()
    doc["schema_version"] = 2
    doc["counts"][0]["root_structure"] = old
    assert "LBL-SCHEMA" in _codes(validate_label_file(_write(tmp_path, doc)))


def test_v2_rejects_free_text_degree(tmp_path: Path) -> None:
    doc = _v1_doc()
    doc["schema_version"] = 2
    doc["counts"][0]["degree"] = "Minor wave"
    assert "LBL-SCHEMA" in _codes(validate_label_file(_write(tmp_path, doc)))


def test_v1_rejects_v2_only_structures(tmp_path: Path) -> None:
    doc = _v2_doc()
    doc["schema_version"] = 1
    for count in doc["counts"]:
        count["degree"] = "minor"
    assert "LBL-SCHEMA" in _codes(validate_label_file(_write(tmp_path, doc)))


@pytest.mark.parametrize("version", [0, 3, "2"])
def test_unknown_schema_version_is_rejected(tmp_path: Path, version: object) -> None:
    doc = _v1_doc()
    doc["schema_version"] = version
    issues = validate_label_file(_write(tmp_path, doc))
    assert _codes(issues) == ["LBL-SCHEMA"]
    assert "schema_version" in issues[0].message


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("minor", "minor"),
        ("Minor", "minor"),
        ("Grand Supercycle", "grand_supercycle"),
        ("grand-supercycle", "grand_supercycle"),
        ("SUB MICRO", None),
        ("submicro", "submicro"),
        ("", None),
        ("minor wave", None),
    ],
)
def test_v1_degree_text_maps_case_insensitively(text: str, expected: str | None) -> None:
    assert normalize_v1_degree(text) == expected


def test_v1_file_is_converted_to_v2(tmp_path: Path) -> None:
    label_file = load_label_file(FIXTURES / JSON_NAME)
    assert label_file.schema_version == 1
    assert [c.degree for c in label_file.counts] == ["minor", "minute"]
    assert label_file.warnings == ()

    doc = _v1_doc()
    doc["counts"][0]["root_structure"] = "leading_diagonal"
    doc["counts"][0]["degree"] = "Grand Supercycle"
    doc["counts"][1]["degree"] = ""
    label_file = load_label_file(_write(tmp_path, doc))
    c1, c2 = label_file.counts
    assert c1.root_structure == "diagonal"
    assert c1.degree == "grand_supercycle"
    assert c2.degree is None
    warnings = {(w.code, w.count_id) for w in label_file.warnings}
    # P32.2 (decision 3): c2 is c1's inner count; its null degree skips the degree check.
    assert warnings == {
        ("LBL-V1-DIAGONAL", "c1"),
        ("LBL-V1-DEGREE", "c2"),
        ("LBL-INNER-DEGREE-UNKNOWN", "c2"),
    }
    assert all(w.file == JSON_NAME for w in label_file.warnings)
    diagonal = next(w for w in label_file.warnings if w.code == "LBL-V1-DIAGONAL")
    assert "leading_diagonal" in diagonal.message


def test_v1_warnings_do_not_make_the_file_invalid(tmp_path: Path) -> None:
    doc = _v1_doc()
    doc["counts"][0]["root_structure"] = "ending_diagonal"
    assert validate_label_file(_write(tmp_path, doc)) == ()


def _file_warnings(gold: GoldSet) -> list[tuple[str, LabelIssue]]:
    return [
        (entry.json_path.name, w)
        for entry in gold.entries
        if entry.label_file is not None
        for w in entry.label_file.warnings
    ]


def test_real_gold_set_is_all_v2_and_valid() -> None:
    # P27.1 (human decision): the real set was upgraded to v2 (scripts/upgrade_labels.py, the
    # originals kept as .bak); v1 import stays covered by the fixture tests above.
    if not REAL_LABELS.is_dir() or not any(REAL_LABELS.glob("*.json")):
        pytest.skip("data/labels/ not present (data/ is git-ignored).")
    gold = discover_label_set(REAL_LABELS)
    problems = [str(issue) for entry in gold.entries for issue in entry.issues]
    assert gold.ok, problems
    files = [entry.label_file for entry in gold.entries if entry.label_file is not None]
    assert {f.schema_version for f in files} == {2}
    # No v1 warning and no other kind: only one-tick data warnings (P27.2), whose exact rows are
    # pinned on the P28 snapshot below.
    assert not [w for _, w in _file_warnings(gold) if w.code != LBL_LOWER_TICK]
    structures = {c.root_structure for f in files for c in f.counts}
    assert not structures & {"leading_diagonal", "ending_diagonal"}
    assert not (ROOT / "data" / "labels_v2").exists()
    # The upgraded wxyxz label was a SOL count; P40 (human decision) moved every SOL label to
    # data/labels_archive/sol. Condition pinning: the upgrade is checked on the P37 snapshot,
    # the last set that holds it, with the same expectation.
    p37 = discover_label_set(label_snapshot("P37"))
    assert p37.ok
    assert "wxyxz" in {
        c.root_structure for e in p37.entries if e.label_file is not None for c in e.label_file.counts
    }


def test_p28_snapshot_has_exactly_the_pinned_tick_warnings() -> None:
    # P28 blocker (human decision 2026-12-10): the 1s backfill gives exactly these one-tick
    # data warnings (P27.2); a new or different tick warning, or any other warning, breaks it.
    # P28 gate (human decision): condition pinning, not loosening. Read from the P28 snapshot,
    # because a later backfill changes data/labels; the expected rows are unchanged.
    gold = discover_label_set(label_snapshot("P28"))
    assert gold.ok
    warnings = _file_warnings(gold)
    tick = [
        (name, *_TICK_BAR_SIDE.search(w.message).groups())  # type: ignore[union-attr]
        for name, w in warnings
        if w.code == LBL_LOWER_TICK
    ]
    assert tick == [
        ("SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1).json", "101", "low"),
        ("SOLUSDT_1m_20261206T1545Z_20261206T1952Z (1).json", "200", "high"),
        ("SOLUSDT_1m_20261206T1830Z_20261206T1952Z.json", "60", "low"),
    ]
    assert len(warnings) == len(tick)


def test_import_script_shows_version_degree_and_v1_warnings(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from script_loader import load_script

    doc = _v1_doc()
    doc["counts"][0]["root_structure"] = "leading_diagonal"
    doc["counts"][1]["degree"] = ""
    _write(tmp_path, doc)
    script = load_script("import_labels")
    assert script.main(["--dir", str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    (item,) = data["files"]
    assert item["schema_version"] == 1
    # P32.2 (decision 3): the null-degree inner count c2 adds LBL-INNER-DEGREE-UNKNOWN.
    assert [w.split(": ")[1] for w in item["warnings"]] == [
        "LBL-V1-DIAGONAL",
        "LBL-V1-DEGREE",
        "LBL-INNER-DEGREE-UNKNOWN",
    ]
    assert [c["degree"] for c in data["gold_counts"]] == ["minor", None]
    assert data["gold_counts"][0]["root_structure"] == "diagonal"

    assert script.main(["--dir", str(tmp_path)]) == 0
    text = capsys.readouterr().out
    assert "v1" in text
    assert "warning:" in text and "LBL-V1-DIAGONAL" in text
    assert "degree=" in text


def test_audit_places_the_xx_leg_in_an_x_position(tmp_path: Path) -> None:
    from elliottlens.labels.audit import audit_count, wave_position_for_label
    from elliottlens.validators import WavePosition

    assert wave_position_for_label("XX") is WavePosition.WAVE_X  # R-WXY-1
    assert wave_position_for_label("X") is WavePosition.WAVE_X
    assert wave_position_for_label("3") is WavePosition.WAVE_3
    label_file = load_label_file(_write(tmp_path, _v2_doc()))
    audit = audit_count(label_file.series, label_file.counts[0], key="c1", base_scale=4)
    assert [leg.label for leg in audit.legs] == ["W", "X", "Y", "XX", "Z"]


def test_old_complex_labels_mean_either_of_two_types() -> None:
    """R-WXY-1 (P31.1): ``wxy``/``wxyxz`` labels do not name the type, so both are judged."""
    from elliottlens.labels.types import STRUCTURE_LABELS, label_structures

    kinds = {name: [k.value for k in label_structures(name)] for name in STRUCTURE_LABELS}
    assert kinds["wxy"] == ["double_zigzag", "double_combo"]
    assert kinds["wxyxz"] == ["triple_zigzag", "triple_combo"]
    assert kinds["leading_diagonal"] == ["diagonal"]
    assert all(len(v) == 1 for name, v in kinds.items() if name not in ("wxy", "wxyxz"))
