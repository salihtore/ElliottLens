import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "next_task", Path(__file__).resolve().parent.parent / "scripts" / "next_task.py"
)
nt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nt)

ROAD = """## Faz 0 — A
- [x] P0.1 a
- [ ] P0.2 b
## Faz 1 — B
- [ ] P1.1 c
"""


def test_next_task_returns_first_unchecked():
    assert nt.decide(ROAD, "## Engeller\n- (yok)\n")[0] == "TASK P0.2 b"


def test_gate_when_phase_done_but_not_approved():
    road = ROAD.replace("- [ ] P0.2", "- [x] P0.2")
    assert nt.decide(road, "")[1] == 2


def test_next_phase_only_after_approval():
    road = ROAD.replace("- [ ] P0.2", "- [x] P0.2")
    assert nt.decide(road, "APPROVED: P0\n")[0] == "TASK P1.1 c"


def test_open_question_blocks():
    out, code = nt.decide(ROAD, "## Kural soruları\n- [ ] R-FLT-2: eşik?\n")
    assert code == 4 and out.startswith("BLOCKED")


def test_deferred_question_does_not_block():
    progress = (
        "## Kural soruları\n- [x] R-FLT-2: eşik? cevap: 0.9\n"
        "## Ertelenen sorular\n- [ ] R-FRC-5: alt aralık? Faz 21'e ertelendi.\n"
        "## Günlük\n"
    )
    assert nt.decide(ROAD, progress) == ("TASK P0.2 b", 0)
    assert nt.parse_progress(progress)[1] == []


def test_open_question_in_rule_questions_still_blocks_next_to_deferred():
    progress = (
        "## Kural soruları\n- [ ] R-FLT-2: eşik?\n"
        "## Ertelenen sorular\n- [ ] R-FRC-5: alt aralık?\n"
    )
    out, code = nt.decide(ROAD, progress)
    assert code == 4 and out == "BLOCKED R-FLT-2: eşik?"


def test_real_progress_keeps_the_faz21_question_deferred():
    text = (Path(__file__).resolve().parent.parent / "PROGRESS.md").read_text(encoding="utf-8")
    section = text.split("## Ertelenen sorular", 1)[1].split("\n## ", 1)[0]
    assert "- [ ] R-FRC-5 alt zaman dilimi, 1m etiketler" in section
    assert "Faz 21'e ertelendi" in section
    assert not any("R-FRC-5 alt zaman dilimi" in item for item in nt.parse_progress(text)[1])


def test_closed_question_does_not_block():
    assert nt.decide(ROAD, "## Kural soruları\n- [x] R-FLT-2: eşik? cevap: 0.9\n")[1] == 0


def test_main_writes_utf8_regardless_of_console_encoding(tmp_path):
    """Output must not depend on the console code page (no PYTHONIOENCODING needed)."""
    import os
    import shutil
    import subprocess
    import sys

    scripts = tmp_path / "scripts"
    scripts.mkdir()
    shutil.copy(Path(nt.__file__), scripts / "next_task.py")
    (tmp_path / "ROADMAP.md").write_text(
        "## Faz 0 — A\n- [ ] P0.1 Anlamlılık filtresi ve ölçek seçimi\n", encoding="utf-8"
    )
    (tmp_path / "PROGRESS.md").write_text("## Engeller\n", encoding="utf-8")
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    proc = subprocess.run(
        [sys.executable, str(scripts / "next_task.py")],
        capture_output=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    assert proc.stdout.decode("utf-8").strip() == (
        "TASK P0.1 Anlamlılık filtresi ve ölçek seçimi"
    )
