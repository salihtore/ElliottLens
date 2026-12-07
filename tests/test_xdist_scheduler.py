"""P23.2: the idle-first loadfile scheduler falls back to xdist's own when its internals move.

``tests/conftest.py`` subclasses xdist's ``LoadFileScheduling`` and relies on private parts
(``_reschedule``, ``_pending_of``, ``_assign_work_unit``, ``workqueue``, ``assigned_work``).
When one of them is missing the hook warns once and returns ``None`` (xdist's default
loadfile scheduling); no test fails.
"""

from __future__ import annotations

import warnings
from collections import OrderedDict
from typing import Any

import conftest
import pytest
from xdist.scheduler import LoadFileScheduling


class _Config:
    def __init__(self, dist: str) -> None:
        self._dist = dist

    def getoption(self, name: str, default: Any = None) -> Any:
        return self._dist if name == "dist" else default


def _stub_init(self: Any, config: Any, log: Any = None) -> None:
    self.config = config
    self.workqueue = OrderedDict()
    self.assigned_work = {}


def _stub_init_without_workqueue(self: Any, config: Any, log: Any = None) -> None:
    self.config = config
    self.assigned_work = {}


@pytest.fixture(autouse=True)
def _fresh(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(conftest, "_fallback_warned", False)
    monkeypatch.setattr(LoadFileScheduling, "__init__", _stub_init)


def _make(dist: str = "loadfile") -> tuple[object | None, list[warnings.WarningMessage]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        sched = conftest.pytest_xdist_make_scheduler(_Config(dist), None)  # type: ignore[arg-type]
    return sched, list(caught)


def _remove(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    owner = next(c for c in LoadFileScheduling.__mro__ if name in vars(c))
    monkeypatch.delattr(owner, name)


def test_expected_internals_are_present_in_the_pinned_xdist() -> None:
    sched, caught = _make()
    assert caught == []
    assert isinstance(sched, LoadFileScheduling)
    assert type(sched) is not LoadFileScheduling


def test_other_dist_modes_are_left_to_xdist() -> None:
    assert _make("load") == (None, [])


@pytest.mark.parametrize("name", conftest.XDIST_INTERNAL_METHODS)
def test_missing_method_warns_and_falls_back(monkeypatch: pytest.MonkeyPatch, name: str) -> None:
    _remove(monkeypatch, name)
    sched, caught = _make()
    assert sched is None
    assert len(caught) == 1
    assert name in str(caught[0].message)
    assert "default loadfile" in str(caught[0].message)


def test_missing_workqueue_warns_and_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(LoadFileScheduling, "__init__", _stub_init_without_workqueue)
    sched, caught = _make()
    assert sched is None
    assert len(caught) == 1
    assert "workqueue" in str(caught[0].message)


def test_fallback_warns_only_once(monkeypatch: pytest.MonkeyPatch) -> None:
    _remove(monkeypatch, "_pending_of")
    first, caught_first = _make()
    second, caught_second = _make()
    assert first is None and second is None
    assert len(caught_first) + len(caught_second) == 1


def test_internal_api_list_names_every_private_part_used() -> None:
    assert set(conftest.XDIST_INTERNAL_METHODS) == {
        "_reschedule",
        "_pending_of",
        "_assign_work_unit",
    }
    assert set(conftest.XDIST_INTERNAL_ATTRS) == {"workqueue", "assigned_work"}
