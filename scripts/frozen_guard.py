"""Refuse to write over a frozen (approved) report (P23.1).

Every script that writes a file calls :func:`refuse_if_frozen` with the target path before it
does any work::

    if refuse_if_frozen(out, "live_replay"):
        return 1

A path is frozen when ``docs/quality/frozen_reports.json`` (written by
``scripts/freeze_reports.py``, P20.0) lists it under an approved phase. Frozen reports are
history; ``tests/test_frozen_reports.py`` fails when one changes, and this guard stops a script
from changing it in the first place.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT / "scripts"))

from freeze_reports import DEFAULT_MANIFEST, normalized_sha256

__all__ = ["MANIFEST", "ROOT", "frozen_refusal", "normalized_sha256", "refuse_if_frozen"]

#: The freeze manifest (module attribute so tests can point it at a temporary one).
MANIFEST = DEFAULT_MANIFEST


def _key(path: Path) -> str:
    """Case- and separator-normalized absolute form of ``path`` for comparison."""
    return os.path.normcase(str(path.resolve()))


def frozen_refusal(path: Path) -> str | None:
    """Why ``path`` must not be written (it is a frozen report), or ``None`` if it may.

    Relative paths are resolved against the current directory, as ``open`` would.
    A missing manifest freezes nothing.
    """
    if not MANIFEST.is_file():
        return None
    phases = json.loads(MANIFEST.read_text(encoding="utf-8")).get("phases", {})
    target = _key(path)
    for phase in sorted(phases):
        for rel in sorted(phases[phase]):
            if _key(ROOT / rel) == target:
                return (
                    f"{rel} is a frozen report of approved phase {phase} "
                    f"({MANIFEST.name}); approved reports are history and are not overwritten"
                )
    return None


def refuse_if_frozen(path: Path, script: str) -> bool:
    """``True`` (after writing ``<script>: refused: <reason>`` to stderr) if ``path`` is frozen."""
    refusal = frozen_refusal(path)
    if refusal is None:
        return False
    sys.stderr.write(f"{script}: refused: {refusal}\n")
    return True
