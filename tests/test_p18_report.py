"""P18.8: ``docs/quality/P18_gold_report.md`` — the P17 report format plus the P18 additions
(P18.3 import of v1/v2 files, P18.4 full/recent comparison and sub-counts, P18.5 R-FRC-3
causes), reproducible with ``scripts/gold_report.py --phase P18``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from labels_snapshot import label_snapshot
from rule_changes import with_rule_changes
from script_loader import load_script

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures" / "labels"
STEM = "SYNUSDT_1h_20260101T0000Z_20260102T0700Z"
COMMAND = "scripts/gold_report.py --phase P18 --out docs/quality/P18_gold_report.md"


@pytest.fixture(scope="module")
def report():  # type: ignore[no-untyped-def]
    return load_script("gold_report")


def test_p18_report_has_the_p17_sections_and_the_p18_additions(report) -> None:  # type: ignore[no-untyped-def]
    text = report.render_report(FIXTURES, phase="P18", strict=True)
    for heading in (
        "# P18 — Altın etiket kümesi raporu",
        "## Özet",
        "## Altın küme",
        "## P18.3 — İçe aktarım (schema_version 1 ve 2)",
        "## P17.3 — İnsan sayımlarının kural denetimi",
        "### R-FRC-3 nedenleri (P18.5)",
        "## P17.4 — Araçla karşılaştırma",
        "### Alt sayımlar (P18.4)",
        "## P17.6 — `data/xrp_c_5m.csv`",
    ):
        assert heading in text, heading
    assert COMMAND in text
    assert "# P17 — " not in text
    assert text.index("## P18.3") < text.index("## P17.3")


def test_p17_report_is_unchanged_by_the_phase_option(report) -> None:  # type: ignore[no-untyped-def]
    text = report.render_report(FIXTURES)
    assert text == report.render_report(FIXTURES, phase="P17")
    assert "## P18.3" not in text
    assert "scripts/gold_report.py --phase P17 --out docs/quality/P17_gold_report.md" in text


def test_import_table_lists_version_and_warnings(report) -> None:  # type: ignore[no-untyped-def]
    from elliottlens.labels.goldset import discover_label_set

    table = report.render_import_table(discover_label_set(FIXTURES))
    lines = table.splitlines()
    assert lines[0].startswith("| JSON | Sürüm |")
    row = next(line for line in lines if f"{STEM}.json" in line)
    assert "| 1 |" in row
    assert "| yok |" in row


def test_import_table_shows_v1_conversion_warnings(report, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    import json
    import shutil

    from elliottlens.labels.goldset import discover_label_set

    doc = json.loads((FIXTURES / f"{STEM}.json").read_text(encoding="utf-8"))
    doc["counts"][0]["root_structure"] = "ending_diagonal"
    doc["counts"][1]["degree"] = ""
    shutil.copy(FIXTURES / f"{STEM}.csv", tmp_path / f"{STEM}.csv")
    (tmp_path / f"{STEM}.json").write_text(json.dumps(doc), encoding="utf-8")
    table = report.render_import_table(discover_label_set(tmp_path))
    row = next(line for line in table.splitlines() if f"{STEM}.json" in line)
    assert "c1: LBL-V1-DIAGONAL" in row
    assert "c2: LBL-V1-DEGREE" in row


def test_main_accepts_the_phase(report, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    out = tmp_path / "r.md"
    assert report.main(["--dir", str(FIXTURES), "--phase", "P18", "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == report.render_report(FIXTURES, phase="P18")


def test_committed_p18_report_is_reproducible(report) -> None:  # type: ignore[no-untyped-def]
    # P27: condition pinning, not loosening. The report was made from data/labels as it was
    # then (v1 files, no lower timeframe data); data/labels later gained lower data and v2
    # upgrades. It is reproduced from the pinned snapshot of that state (sha256 manifest in
    # tests/data/labels_snapshot_P19.json); the expected text (the frozen file) is unchanged.
    labels = label_snapshot("P19")
    committed = (ROOT / "docs" / "quality" / "P18_gold_report.md").read_text(encoding="utf-8")
    # P35: strict is the audit the frozen report was made with (condition pinning); P47: so is
    # the engine without R-UC-5.
    rendered = report.render_report(
        labels, phase="P18", shown_dir="data/labels", strict=True, wave_ends=False
    )
    # P31: the frozen text plus the listed line changes of rule set v2 (``rule_changes.py``).
    assert with_rule_changes("P18", committed) == rendered, COMMAND
