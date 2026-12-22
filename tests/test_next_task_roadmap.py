"""Run scripts/next_task.py against the real ROADMAP.md to catch format drift."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

_spec = importlib.util.spec_from_file_location("next_task", ROOT / "scripts" / "next_task.py")
assert _spec is not None and _spec.loader is not None
nt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(nt)

ROADMAP = (ROOT / "ROADMAP.md").read_text(encoding="utf-8")


def _phases() -> dict[str, list[tuple[bool, str, str]]]:
    return dict(nt.parse_roadmap(ROADMAP))


def _approvals_before(phase_id: str) -> str:
    """APPROVED lines for every phase that precedes ``phase_id`` in ROADMAP order."""
    lines: list[str] = []
    for pid, _ in nt.parse_roadmap(ROADMAP):
        if pid == phase_id:
            break
        lines.append(f"APPROVED: {pid}")
    return "\n".join(lines) + "\n"


def test_roadmap_phase_11_and_12_tasks_are_parseable() -> None:
    phases = _phases()
    # File order is work order: P11.5-P11.9 (rules contract, fractal, WXY, truncated c,
    # R-DEC-5 warning) precede P11.1-P11.4.
    assert [tid for _, tid, _ in phases["P11"]] == [
        "P11.5",
        "P11.6",
        "P11.7",
        "P11.8",
        "P11.9",
        "P11.1",
        "P11.2",
        "P11.3",
        "P11.4",
    ]
    assert [tid for _, tid, _ in phases["P12"]] == [f"P12.{i}" for i in range(1, 8)]


def test_roadmap_phase_13_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P13"]] == ["P13.1", "P13.2", "P13.3"]


def test_roadmap_phase_14_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P14"]] == ["P14.1", "P14.2", "P14.3", "P14.4"]


def test_roadmap_phase_15_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P15"]] == [f"P15.{i}" for i in range(1, 8)]


def test_roadmap_phase_order_is_preserved() -> None:
    # Faz 13-20 are worked before Faz 12. Faz 22 (live API v1.4) follows Faz 20; Faz 23
    # (maintenance) follows Faz 22; Faz 24 (live API 1.5) follows Faz 23; Faz 25 (lower
    # timeframe verification) follows Faz 24; Faz 26-30 (maintenance, label upkeep, R-FRC-5
    # diagnosis, R-PIV-6 on the lower data, coarser lower data for 1m labels) and Faz 31
    # (rule set v2), Faz 32 (nested labels), Faz 33 (free labels, several timeframes), Faz 34
    # (flat B limit), Faz 35 (label audit trusts the user), Faz 36 (range analysis), Faz 37
    # (list of counts with an unverified inner structure) and Faz 38 (measurement: unverified
    # filters and an equal-wick variant bound) follow. Faz 39 (ranker feasibility, Faz 8
    # brought forward as a measurement) follows Faz 38 and precedes Faz 12. Faz 40
    # (measurement of two rule ideas, PIV and MONO) follows Faz 39 and precedes Faz 12.
    # Faz 41 (narrow variants of those ideas) follows Faz 40 and precedes Faz 12. Faz 42
    # (why PIV-K is slow) follows Faz 41, and Faz 43 (its speed-up in the engine) follows
    # Faz 42 and precedes Faz 12. Faz 45 (measurement of the "good count" findings) follows
    # Faz 43 and precedes Faz 12; there is no Faz 44. Faz 46 (measurement of balanced
    # corrections and of the state of a count's end) follows Faz 45 and precedes Faz 12.
    # Faz 47 (the approved ones in the engine) follows Faz 46 and precedes Faz 12.
    # Faz 48 (the fallback count) follows Faz 47 and precedes Faz 12.
    # All precede P21 (rule tuning, not yet in the file); number 21 is reserved for it.
    order = [pid for pid, _ in nt.parse_roadmap(ROADMAP)]
    assert order == [
        "P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "P10", "P11", "P13", "P14", "P15",
        "P16", "P17", "P18", "P19", "P20", "P22", "P23", "P24", "P25", "P26", "P27", "P28",
        "P29", "P30", "P31", "P32", "P33", "P34", "P35", "P36", "P37", "P38", "P39", "P40",
        "P41", "P42", "P43", "P45", "P46", "P47", "P48", "P12", "P9", "P8",
    ]


def test_roadmap_phase_47_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P47"]] == ["P47.1", "P47.2", "P47.3", "P47.4"]


def test_roadmap_phase_46_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P46"]] == ["P46.1", "P46.2"]


def test_roadmap_phase_45_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P45"]] == ["P45.1", "P45.2"]


def test_roadmap_phase_43_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P43"]] == ["P43.1", "P43.2", "P43.3"]


def test_roadmap_phase_42_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P42"]] == ["P42.1", "P42.2"]


def test_roadmap_phase_41_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P41"]] == ["P41.1", "P41.2"]


def test_roadmap_phase_40_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P40"]] == ["P40.1", "P40.2"]


def test_roadmap_phase_39_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P39"]] == ["P39.1", "P39.2"]


def test_roadmap_phase_38_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P38"]] == ["P38.1", "P38.2", "P38.3", "P38.4"]


def test_roadmap_phase_37_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P37"]] == ["P37.0", "P37.1", "P37.2"]


def test_roadmap_phase_36_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P36"]] == [f"P36.{i}" for i in range(1, 6)]


def test_after_p35_approval_next_step_is_in_p36() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P36"))
    open_p36 = [tid for done, tid, _ in _phases()["P36"] if not done]
    if open_p36:
        assert code == 0
        assert out.startswith(f"TASK {open_p36[0]} ")
    else:
        assert (out, code) == ("GATE P36", 2)


def test_roadmap_phase_35_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P35"]] == [f"P35.{i}" for i in range(1, 5)]


def test_after_p34_approval_next_step_is_in_p35() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P35"))
    open_p35 = [tid for done, tid, _ in _phases()["P35"] if not done]
    if open_p35:
        assert code == 0
        assert out.startswith(f"TASK {open_p35[0]} ")
    else:
        assert (out, code) == ("GATE P35", 2)


def test_roadmap_phase_34_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P34"]] == [f"P34.{i}" for i in range(1, 4)]


def test_after_p33_approval_next_step_is_in_p34() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P34"))
    open_p34 = [tid for done, tid, _ in _phases()["P34"] if not done]
    if open_p34:
        assert code == 0
        assert out.startswith(f"TASK {open_p34[0]} ")
    else:
        assert (out, code) == ("GATE P34", 2)


def test_roadmap_phase_31_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P31"]] == [f"P31.{i}" for i in range(1, 7)]


def test_roadmap_phase_32_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P32"]] == [f"P32.{i}" for i in range(1, 6)]


def test_after_p31_approval_next_step_is_in_p32() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P32"))
    open_p32 = [tid for done, tid, _ in _phases()["P32"] if not done]
    if open_p32:
        assert code == 0
        assert out.startswith(f"TASK {open_p32[0]} ")
    else:
        assert (out, code) == ("GATE P32", 2)


def test_roadmap_phase_33_tasks_are_parseable() -> None:
    # P33.6 and P33.7 were added by the human decisions of 2026-12-19; the gate draft is P33.8.
    assert [tid for _, tid, _ in _phases()["P33"]] == [f"P33.{i}" for i in range(1, 9)]


def test_after_p32_approval_next_step_is_in_p33() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P33"))
    open_p33 = [tid for done, tid, _ in _phases()["P33"] if not done]
    if open_p33:
        assert code == 0
        assert out.startswith(f"TASK {open_p33[0]} ")
    else:
        assert (out, code) == ("GATE P33", 2)


def test_roadmap_phase_29_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P29"]] == [f"P29.{i}" for i in range(1, 5)]


def test_roadmap_phase_30_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P30"]] == [f"P30.{i}" for i in range(1, 6)]


def test_roadmap_phase_19_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P19"]] == [f"P19.{i}" for i in range(1, 8)]


def test_after_p18_approval_next_step_is_in_p19() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P19"))
    open_p19 = [tid for done, tid, _ in _phases()["P19"] if not done]
    if open_p19:
        assert code == 0
        assert out.startswith(f"TASK {open_p19[0]} ")
    else:
        assert (out, code) == ("GATE P19", 2)


def test_roadmap_phase_18_tasks_are_in_human_execution_order() -> None:
    # Human order: contract-independent tasks first; P18.3 waits for the v2 contract.
    assert [tid for _, tid, _ in _phases()["P18"]] == [
        "P18.1", "P18.2", "P18.5", "P18.6", "P18.3", "P18.4", "P18.7", "P18.8",
    ]


def test_after_p17_approval_next_step_is_in_p18() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P18"))
    open_p18 = [tid for done, tid, _ in _phases()["P18"] if not done]
    if open_p18:
        assert code == 0
        assert out.startswith(f"TASK {open_p18[0]} ")
    else:
        assert (out, code) == ("GATE P18", 2)


def test_roadmap_phase_17_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P17"]] == [f"P17.{i}" for i in range(1, 8)]


def test_after_p16_approval_next_step_is_in_p17() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P17"))
    open_p17 = [tid for done, tid, _ in _phases()["P17"] if not done]
    if open_p17:
        assert code == 0
        assert out.startswith(f"TASK {open_p17[0]} ")
    else:
        assert (out, code) == ("GATE P17", 2)


def test_roadmap_phase_16_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P16"]] == [f"P16.{i}" for i in range(1, 6)]


def test_after_p15_approval_next_step_is_in_p16() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P16"))
    open_p16 = [tid for done, tid, _ in _phases()["P16"] if not done]
    if open_p16:
        assert code == 0
        assert out.startswith(f"TASK {open_p16[0]} ")
    else:
        assert (out, code) == ("GATE P16", 2)


def test_after_p14_approval_next_step_is_in_p15() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P15"))
    open_p15 = [tid for done, tid, _ in _phases()["P15"] if not done]
    if open_p15:
        assert code == 0
        assert out.startswith(f"TASK {open_p15[0]} ")
    else:
        assert (out, code) == ("GATE P15", 2)


def test_after_p13_approval_next_step_is_in_p14() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P14"))
    open_p14 = [tid for done, tid, _ in _phases()["P14"] if not done]
    if open_p14:
        assert code == 0
        assert out.startswith(f"TASK {open_p14[0]} ")
    else:
        assert (out, code) == ("GATE P14", 2)


def test_after_p11_approval_next_step_is_in_p13() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P13"))
    open_p13 = [tid for done, tid, _ in _phases()["P13"] if not done]
    if open_p13:
        assert code == 0
        assert out.startswith(f"TASK {open_p13[0]} ")
    else:
        assert (out, code) == ("GATE P13", 2)


def test_after_p10_approval_next_task_is_first_open_p11_task_in_file_order() -> None:
    # File order is work order: P11.5-P11.7 precede P11.1-P11.4.
    # Once every P11 task is done the same approvals must yield the P11 gate instead.
    open_p11 = [tid for done, tid, _ in _phases()["P11"] if not done]
    out, code = nt.decide(ROADMAP, _approvals_before("P11"))
    if open_p11:
        assert code == 0
        assert out.startswith(f"TASK {open_p11[0]} ")
    else:
        assert (out, code) == ("GATE P11", 2)


def test_with_nothing_done_in_p11_the_first_task_is_p11_5() -> None:
    fresh = ROADMAP.replace("- [x] P11.", "- [ ] P11.")
    out, code = nt.decide(fresh, _approvals_before("P11"))
    assert code == 0
    assert out.startswith("TASK P11.5 ")


def test_roadmap_phase_20_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P20"]] == [f"P20.{i}" for i in range(7)]


def test_roadmap_phase_22_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P22"]] == [f"P22.{i}" for i in range(1, 5)]


def test_after_p20_approval_next_step_is_in_p22() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P22"))
    open_p22 = [tid for done, tid, _ in _phases()["P22"] if not done]
    if open_p22:
        assert code == 0
        assert out.startswith(f"TASK {open_p22[0]} ")
    else:
        assert (out, code) == ("GATE P22", 2)


def test_roadmap_phase_23_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P23"]] == [f"P23.{i}" for i in range(1, 5)]


def test_after_p22_approval_next_step_is_in_p23() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P23"))
    open_p23 = [tid for done, tid, _ in _phases()["P23"] if not done]
    if open_p23:
        assert code == 0
        assert out.startswith(f"TASK {open_p23[0]} ")
    else:
        assert (out, code) == ("GATE P23", 2)


def test_roadmap_phase_24_tasks_are_parseable() -> None:
    assert [tid for _, tid, _ in _phases()["P24"]] == [f"P24.{i}" for i in range(1, 7)]


def test_after_p23_approval_next_step_is_in_p24() -> None:
    out, code = nt.decide(ROADMAP, _approvals_before("P24"))
    open_p24 = [tid for done, tid, _ in _phases()["P24"] if not done]
    if open_p24:
        assert code == 0
        assert out.startswith(f"TASK {open_p24[0]} ")
    else:
        assert (out, code) == ("GATE P24", 2)
