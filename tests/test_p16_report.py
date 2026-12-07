"""P16 report rendering (scripts/p16_report.py): pure functions over run summaries.

The summaries come from ``scripts/run_summary.py`` (before: pre-P16.2 checkout, after: the
current code); the tests feed small hand-written summaries so they stay fast and need no data.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from script_loader import load_script

ROOT = Path(__file__).resolve().parent.parent
pr = load_script("p16_report")

PIV = "99-360-386-572-619-960"


def _entry(rank: int, structure: str, wave1: str, tie: int | None, **extra: Any) -> dict[str, Any]:
    return {
        "rank": rank,
        "structure": structure,
        "pivots": extra.pop("pivots", PIV),
        "wave1": wave1,
        "score": extra.pop("score", 0.589),
        "diagonal_overlap": extra.pop("diagonal_overlap", None),
        "tie_group": tie,
        "end_provisional": extra.pop("end_provisional", None),
    }


BEFORE = [
    {
        "n": 10,
        "top10": [
            _entry(1, "impulse", "leading_diagonal", 1),
            _entry(2, "impulse", "ending_diagonal", 1),
            _entry(3, "leading_diagonal", "leading_diagonal", 1),
            _entry(4, "leading_diagonal", "ending_diagonal", 1),
        ],
        "seconds": 5.0,
    }
]
AFTER = [
    {
        "n": 10,
        "top10": [
            _entry(1, "impulse", "leading_diagonal", 1, score=0.5742, diagonal_overlap=0.5),
            _entry(2, "impulse", "ending_diagonal", 1, score=0.5742, diagonal_overlap=0.5),
            _entry(3, "impulse", "leading_diagonal", 3, pivots="99-360-385-572-619-960"),
            _entry(4, "impulse", "ending_diagonal", 3, pivots="99-360-385-572-619-960"),
            _entry(5, "leading_diagonal", "leading_diagonal", 5, diagonal_overlap=0.3333),
            _entry(6, "leading_diagonal", "ending_diagonal", 5, diagonal_overlap=0.3333),
        ],
        "seconds": 5.1,
    }
]


TIMINGS: dict[str, Any] = {"machine": "m", "runs": [], "slowest_serial": [], "skipped": []}


def test_count_key_identifies_a_count_across_runs() -> None:
    a = _entry(1, "impulse", "leading_diagonal", 1)
    b = _entry(7, "impulse", "leading_diagonal", None, score=0.1)
    assert pr.count_key(a) == pr.count_key(b)
    assert pr.count_key(a) != pr.count_key(_entry(1, "impulse", "ending_diagonal", 1))


def test_duplicate_keys_are_matched_in_occurrence_order() -> None:
    before = [
        _entry(1, "flat", "corrective", 1, pivots="41-181-234-846"),
        _entry(2, "flat", "corrective", 1, pivots="41-181-234-846"),
    ]
    after = [
        _entry(1, "flat", "corrective", 1, pivots="41-181-234-846"),
        _entry(2, "flat", "corrective", 1, pivots="41-181-234-846"),
    ]
    lines = pr.ranking_change_table(before, after)
    assert next(x for x in lines if x.startswith("| 1 |")).split("|")[8].strip() == "1"
    assert next(x for x in lines if x.startswith("| 2 |")).split("|")[8].strip() == "2"


def test_ranking_table_shows_before_rank_of_every_after_count() -> None:
    lines = pr.ranking_change_table(BEFORE[0]["top10"], AFTER[0]["top10"])
    text = "\n".join(lines)
    # After #5 (leading_diagonal / leading_diagonal) was #3 before.
    row5 = next(line for line in lines if line.startswith("| 5 |"))
    assert "| 3 |" in row5
    # After #3 (385 variant) was not in the before top 4 -> marked.
    row3 = next(line for line in lines if line.startswith("| 3 |"))
    assert "ilk 10 dışı" in row3
    assert "leading_diagonal" in text


def test_tie_split_lists_where_each_old_member_went() -> None:
    lines = pr.tie_split_table(BEFORE[0]["top10"], AFTER[0]["top10"], top=4)
    text = "\n".join(lines)
    assert "| 3 | 1 | leading_diagonal | leading_diagonal | 5 | 5 |" in text
    assert "| 1 | 1 | impulse | leading_diagonal | 1 | 1 |" in text


def test_provisional_table_reports_the_first_count_of_each_run() -> None:
    runs = [
        {
            "n": 10,
            "top": {"in_progress": {"start_bar": 960, "end_bar": 999, "direction": "down"}},
            "top10": [_entry(1, "impulse", "leading_diagonal", 1, end_provisional=True)],
        },
        {"n": 15, "top": None, "top10": []},
    ]
    text = "\n".join(pr.provisional_table(runs))
    assert "| 10 | impulse | 99-360-386-572-619-960 | 960 | 960 → 999, down | true |" in text
    assert "| 15 | sayım yok |" in text


def test_verify_timing_section_renders_runs_slowest_tests_and_skips() -> None:
    data = {
        "machine": "m",
        "runs": [
            {"setup": "Önce", "command": "c", "verify_s": 150, "pytest_s": 148.5,
             "passed": 460, "skipped": 2},
            {"setup": "Sonra", "command": "c", "verify_s": None, "pytest_s": 59.2,
             "passed": 464, "skipped": 2},
        ],
        "slowest_serial": [
            {"test": "t1", "before_s": 47.06, "after_s": 21.88},
            {"test": "t2", "before_s": 5.59, "after_s": None, "note": "ilk 25 dışında"},
        ],
        "skipped": ["s1"],
    }
    text = "\n".join(pr.verify_timing_section(data))
    assert "| Önce | c | 150 | 148,5 | 460 | 2 |" in text
    assert "| Sonra | c | — | 59,2 | 464 | 2 |" in text
    assert "| t1 | 47,06 | 21,88 |" in text
    assert "| t2 | 5,59 | ilk 25 dışında |" in text
    assert "- s1" in text


def test_weight_section_states_raw_and_normalized_weight() -> None:
    text = "\n".join(pr.weight_section())
    assert "G-DIA-1" in text
    assert "0,20" in text  # raw weight in config/scoring.yaml
    assert "0,1667" in text  # normalized (0.20 / 1.20)


def test_render_is_deterministic_without_timings() -> None:
    a = pr.render(BEFORE, AFTER, timings=False, verify_timings=TIMINGS)
    b = pr.render(BEFORE, AFTER, timings=False, verify_timings=TIMINGS)
    assert a == b
    for heading in pr.SECTION_HEADINGS:
        assert heading in a
    assert " sn" not in a  # wall-clock seconds only with timings=True
    assert " sn" in pr.render(BEFORE, AFTER, timings=True, verify_timings=TIMINGS)
