"""P43.2: ``scripts/engine_compare.py`` answers requests completely and misses no difference."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from script_loader import load_script
from test_variant_sharing import CASES


@pytest.fixture(scope="module")
def script() -> Any:
    return load_script("engine_compare")


def _write(folder: Path, name: str, doc: object) -> Path:
    folder.mkdir(exist_ok=True)
    path = folder / f"{name}.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def test_an_answer_holds_the_response_and_what_is_behind_it(script: Any, tmp_path: Path) -> None:
    # A case with a count (P54): without one the fallback search adds its own three scales.
    request = {"symbol": "SOL", **CASES["recent_15m"], "include_unverified": True}
    path = _write(tmp_path, "a", {"kind": "analyze", "request": request})
    found = script.answer(str(path))
    assert json.loads(found["response"])["unverified_counts"]
    assert len(found["scales"]) == 3  # N, 2N, 4N
    assert len(found["ranked"]) == 1
    assert script.answer(str(path)) == found


def test_a_job_gives_the_response_of_analyze(script: Any, tmp_path: Path) -> None:
    request = {"symbol": "SOL", **CASES["range_n3"]}
    job = script.answer(str(_write(tmp_path, "j", {"kind": "job", "request": request})))
    direct = script.answer(str(_write(tmp_path, "a", {"kind": "analyze", "request": request})))
    assert job["status"] == "completed"
    assert job["result"] == json.loads(direct["response"])


def test_a_session_is_analyzed_after_every_append(script: Any, tmp_path: Path) -> None:
    rows = CASES["recent_15m"]["candles"]
    case = {
        "kind": "session",
        "request": {"symbol": "SOL", "interval": "15m", "candles": rows[:60]},
        "batches": [{"candles": rows[60:70]}, {"candles": rows[70:80]}],
    }
    first, *later = script.answer(str(_write(tmp_path, "s", case)))["analyses"]
    assert first["status"]
    assert [status for status, _ in later] == [200, 200]


def test_compare_reports_a_changed_field_and_a_missing_answer(script: Any, tmp_path: Path) -> None:
    requests, a, b = tmp_path / "requests", tmp_path / "a", tmp_path / "b"
    for name in ("same", "changed", "missing"):
        _write(requests, name, {})
        _write(a, name, {"response": 1, "scales": [2]})
    _write(b, "same", {"response": 1, "scales": [2]})
    _write(b, "changed", {"response": 1, "scales": [3]})
    assert script.compare(requests, a, b) == ["changed.json: scales", "missing.json: missing"]
    assert script.main(["compare", str(requests), str(a), str(a)]) == 0
    assert script.main(["compare", str(requests), str(a), str(b)]) == 1
