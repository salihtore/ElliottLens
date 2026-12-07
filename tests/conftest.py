"""Shared session fixtures (P16.4): the real XRP 5m series is loaded once per session."""

from __future__ import annotations

import os
import warnings
from pathlib import Path

import pytest

from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCVSeries

REAL_XRP_CSV = Path(__file__).resolve().parent.parent / "data" / "xrpusdt_5m.csv"


def real_xrp_csv() -> Path | None:
    """``ELLIOTTLENS_XRP_CSV`` if set and present, else ``data/xrpusdt_5m.csv`` if present."""
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    for candidate in (Path(env) if env else None, REAL_XRP_CSV):
        if candidate is not None and candidate.is_file():
            return candidate
    return None


#: P22.4 scheduling hint only: the 8 longest files of the default verify (measured, 8 workers),
#: longest first, one per worker, so no long file begins late. Not more than 8: a worker whose
#: file has a single test must get a second file at once (xdist holds the last test back), and
#: that second file should be a short one. A stale entry or a missing new long file only costs
#: balance, never correctness: every collected test still runs exactly once.
LONG_FILES_FIRST: tuple[str, ...] = (
    "tests/test_p15_report.py",
    "tests/test_kind_mismatch_pruning.py",
    "tests/test_gold_regression.py",
    "tests/test_diagnosis_report.py",
    "tests/test_fine_verification.py",
    "tests/test_live_replay.py",
    "tests/test_incremental_analysis.py",
    "tests/test_fractal_verification.py",
)


#: P23.2: xdist internals the idle-first scheduler relies on (pytest-xdist pinned >=3.6,<4).
#: Methods of ``LoadFileScheduling`` (inherited from ``LoadScopeScheduling``) ...
XDIST_INTERNAL_METHODS: tuple[str, ...] = ("_reschedule", "_pending_of", "_assign_work_unit")
#: ... and attributes its ``__init__`` sets.
XDIST_INTERNAL_ATTRS: tuple[str, ...] = ("workqueue", "assigned_work")
_fallback_warned = False


def _fall_back(missing: str) -> None:
    """Warn (once per process) that xdist's default loadfile scheduling is used instead."""
    global _fallback_warned
    if _fallback_warned:
        return
    _fallback_warned = True
    warnings.warn(
        f"P23.2: pytest-xdist internal {missing} not found; idle-first scheduling disabled, "
        "using xdist's default loadfile scheduling (same tests, only balance differs)",
        pytest.PytestWarning,
        stacklevel=2,
    )


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_make_scheduler(config: pytest.Config, log: object) -> object | None:
    """P22.4: ``--dist loadfile`` that starts long files first and feeds only idle workers.

    xdist's loadfile prefetches the next file while a worker still has two tests pending, so a
    file with a few long tests (e.g. a 45 s report test) collects more files behind it while
    other workers run dry; and it starts files with many tests first, so a long file with few
    tests may begin late. Here ``LONG_FILES_FIRST`` lead the queue and a worker gets the next
    file only when its held-back last test is all that is pending (xdist keeps one item back
    until it knows the next one). Same files, same tests, each file still on one worker; only
    the order and moment of the hand-out change.

    P23.2: if an expected internal (``XDIST_INTERNAL_METHODS``, ``XDIST_INTERNAL_ATTRS``) is
    missing, one warning is issued and ``None`` is returned: xdist then uses its own loadfile
    scheduling and every test still runs.
    """
    if config.getoption("dist", None) != "loadfile":
        return None
    from xdist.scheduler import LoadFileScheduling

    for name in XDIST_INTERNAL_METHODS:
        if not callable(getattr(LoadFileScheduling, name, None)):
            _fall_back(f"LoadFileScheduling.{name}")
            return None

    class IdleFirstLoadFileScheduling(LoadFileScheduling):
        _ordered = False

        def _assign_work_unit(self, node: object) -> None:
            if not self._ordered:
                self._ordered = True
                for scope in reversed(LONG_FILES_FIRST):
                    if scope in self.workqueue:
                        self.workqueue.move_to_end(scope, last=False)
            super()._assign_work_unit(node)  # type: ignore[arg-type]

        def _reschedule(self, node: object) -> None:
            if node.shutting_down:  # type: ignore[attr-defined]
                return
            if not self.workqueue:
                node.shutdown()  # type: ignore[attr-defined]
                return
            if self._pending_of(self.assigned_work[node]) > 1:  # type: ignore[index]
                return
            self._assign_work_unit(node)  # type: ignore[arg-type]

    scheduler = IdleFirstLoadFileScheduling(config, log)  # type: ignore[arg-type]
    for name in XDIST_INTERNAL_ATTRS:
        if not hasattr(scheduler, name):
            _fall_back(f"LoadFileScheduling.{name}")
            return None
    if not hasattr(scheduler.workqueue, "move_to_end"):
        _fall_back("LoadFileScheduling.workqueue.move_to_end (OrderedDict)")
        return None
    return scheduler


@pytest.fixture(scope="session")
def real_xrp_series() -> OHLCVSeries:
    """The git-ignored real XRP 5m series, loaded once per session; skip when absent."""
    path = real_xrp_csv()
    if path is None:
        pytest.skip("Real XRP 5m CSV not found (data/ is git-ignored).")
    return load_csv(path)
