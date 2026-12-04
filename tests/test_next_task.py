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


def test_closed_question_does_not_block():
    assert nt.decide(ROAD, "## Kural soruları\n- [x] R-FLT-2: eşik? cevap: 0.9\n")[1] == 0
