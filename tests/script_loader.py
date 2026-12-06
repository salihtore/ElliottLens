"""Load a ``scripts/*.py`` module once per test session (P16.4).

Every test module used to exec its own copy of e.g. ``scripts/diagnosis_report.py``; module-level
memoization (``levels_for``, ``rank_all_counts``) was therefore never shared. One instance per
session lets the real-XRP tests reuse each other's pivot levels and rankings.
"""

from __future__ import annotations

import importlib.util
import sys
from functools import cache
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"


@cache
def load_script(name: str) -> ModuleType:
    """Return the single session instance of ``scripts/<name>.py``."""
    spec = importlib.util.spec_from_file_location(f"elliottlens_script_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
