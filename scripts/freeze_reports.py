#!/usr/bin/env python3
"""Freeze an approved phase's reports with sha256 (P20.0).

    .venv312/Scripts/python.exe scripts/freeze_reports.py --phase Pn

Run once, right after the human writes ``APPROVED: Pn`` in PROGRESS.md. The phase's reports
(``docs/quality/Pn_*`` and ``docs/gates/Pn.md``) are recorded in
``docs/quality/frozen_reports.json`` with the sha256 of their git-normalized (LF) bytes, so the
check is the same on a CRLF checkout. An unapproved phase is refused and a frozen phase is never
re-frozen: an approved report is history (P19.1). ``tests/test_frozen_reports.py`` checks that
every frozen file is unchanged and that every approved phase from P18 on is frozen.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MANIFEST = ROOT / "docs" / "quality" / "frozen_reports.json"
DEFAULT_PROGRESS = ROOT / "PROGRESS.md"
#: First phase whose approval requires a freeze (P17 has its own pinned sha256 since P19.1).
FREEZE_FROM = 18
APPROVED_RE = re.compile(r"^APPROVED:\s*(P\d+)\s*$")
PHASE_RE = re.compile(r"^P\d+$")
MANIFEST_NOTE = (
    "P20.0: onaylı faz raporları onay anında dondurulur (sha256, LF-normalize). "
    "Elle düzenlenmez; scripts/freeze_reports.py --phase Pn ile yalnızca yeni faz eklenir."
)


def normalized_sha256(data: bytes) -> str:
    """sha256 of ``data`` with CRLF normalized to LF (git's stored form)."""
    return hashlib.sha256(data.replace(b"\r\n", b"\n")).hexdigest()


def approved_phases(progress: Path) -> frozenset[str]:
    """Phases with an ``APPROVED: Pn`` line in ``progress`` (empty if the file is absent)."""
    if not progress.is_file():
        return frozenset()
    lines = progress.read_text(encoding="utf-8").splitlines()
    return frozenset(m.group(1) for line in lines if (m := APPROVED_RE.match(line.strip())))


def phase_report_files(root: Path, phase: str) -> list[str]:
    """Repo-relative POSIX paths of ``phase``'s reports, sorted.

    ``docs/quality/<phase>_*`` (any extension) and ``docs/gates/<phase>.md``.
    """
    quality = root / "docs" / "quality"
    files = sorted(quality.glob(f"{phase}_*")) if quality.is_dir() else []
    gate = root / "docs" / "gates" / f"{phase}.md"
    paths = [p for p in files if p.is_file()] + ([gate] if gate.is_file() else [])
    return sorted(p.relative_to(root).as_posix() for p in paths)


def phase_entry(root: Path, phase: str) -> dict[str, str]:
    """``{path: normalized sha256}`` for ``phase``'s reports."""
    return {rel: normalized_sha256((root / rel).read_bytes()) for rel in phase_report_files(root, phase)}


def verify_manifest(root: Path, data: Mapping[str, object]) -> list[str]:
    """Human-readable problems: frozen files that are missing or whose content changed."""
    problems: list[str] = []
    phases = data.get("phases", {})
    assert isinstance(phases, Mapping)
    for phase in sorted(phases):
        for rel, digest in sorted(phases[phase].items()):
            path = root / rel
            if not path.is_file():
                problems.append(f"{phase}: {rel} is frozen but missing")
            elif normalized_sha256(path.read_bytes()) != digest:
                problems.append(f"{phase}: {rel} changed after approval (frozen sha256 {digest})")
    return problems


def _load(manifest: Path) -> dict[str, object]:
    if not manifest.is_file():
        return {"note": MANIFEST_NOTE, "phases": {}}
    return json.loads(manifest.read_text(encoding="utf-8"))


def freeze_refusal(phase: str, approved: frozenset[str], frozen: Mapping[str, object]) -> str | None:
    """Why ``phase`` must not be frozen now, or ``None`` if it may."""
    if phase not in approved:
        return f"{phase} is not approved (no 'APPROVED: {phase}' in PROGRESS.md)"
    if phase in frozen:
        return f"{phase} is already frozen; frozen reports are history and are never re-frozen"
    return None


def main(argv: Sequence[str] | None = None) -> int:
    """Freeze one approved phase's reports into the manifest."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--progress", type=Path, default=DEFAULT_PROGRESS)
    args = parser.parse_args(argv)
    if not PHASE_RE.match(args.phase):
        parser.error(f"--phase must look like P20, got {args.phase!r}")
    data = _load(args.manifest)
    phases = data["phases"]
    assert isinstance(phases, dict)
    refusal = freeze_refusal(args.phase, approved_phases(args.progress), phases)
    if refusal is None and not phase_report_files(args.root, args.phase):
        refusal = f"{args.phase} has no reports under docs/quality/ or docs/gates/"
    if refusal is not None:
        sys.stderr.write(f"freeze_reports: refused: {refusal}\n")
        return 1
    phases[args.phase] = phase_entry(args.root, args.phase)
    data["phases"] = {p: phases[p] for p in sorted(phases, key=lambda p: int(p[1:]))}
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    args.manifest.write_text(text, encoding="utf-8", newline="\n")
    print(f"frozen {args.phase}: {len(phases[args.phase])} files -> {args.manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
