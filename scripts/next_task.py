#!/usr/bin/env python3
"""ROADMAP.md ve PROGRESS.md'den sıradaki adımı belirler (deterministik).

Çıktının ilk kelimesi: TASK | GATE | BLOCKED | DONE.
Çıkış kodları: TASK=0, DONE=0, GATE=2, BLOCKED=4.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

PHASE_RE = re.compile(r"^##\s+Faz\s+(\d+)\b")
TASK_RE = re.compile(r"^-\s+\[( |x)\]\s+(P\d+\.\d+)\s+(.*)$")
APPROVED_RE = re.compile(r"^APPROVED:\s*(P\d+)\s*$")
OPEN_RE = re.compile(r"^-\s+\[ \]\s+(.*)$")
SECTION_RE = re.compile(r"^##\s+(.*)$")
# Open items block only in these sections; "Ertelenen sorular" (human-deferred questions) and
# every other section never block.
BLOCK_SECTIONS = ("Engeller", "Kural soruları")


def parse_roadmap(text: str) -> list[tuple[str, list[tuple[bool, str, str]]]]:
    phases: list[tuple[str, list[tuple[bool, str, str]]]] = []
    for line in text.splitlines():
        m = PHASE_RE.match(line)
        if m:
            phases.append((f"P{m.group(1)}", []))
            continue
        t = TASK_RE.match(line)
        if t and phases:
            phases[-1][1].append((t.group(1) == "x", t.group(2), t.group(3).strip()))
    return phases


def parse_progress(text: str) -> tuple[set[str], list[str]]:
    approved: set[str] = set()
    open_items: list[str] = []
    section = ""
    for line in text.splitlines():
        a = APPROVED_RE.match(line.strip())
        if a:
            approved.add(a.group(1))
        s = SECTION_RE.match(line)
        if s:
            section = s.group(1).strip()
            continue
        if any(section.startswith(b) for b in BLOCK_SECTIONS):
            o = OPEN_RE.match(line.strip())
            if o:
                open_items.append(o.group(1))
    return approved, open_items


def decide(roadmap: str, progress: str) -> tuple[str, int]:
    phases = parse_roadmap(roadmap)
    approved, open_items = parse_progress(progress)
    if open_items:
        return "BLOCKED " + " | ".join(open_items), 4
    for pid, tasks in phases:
        if pid in approved:
            continue
        for done, tid, title in tasks:
            if not done:
                return f"TASK {tid} {title}", 0
        return f"GATE {pid}", 2
    return "DONE", 0


def write_utf8(text: str) -> None:
    """Write ``text`` + newline to stdout as UTF-8, independent of the console code page."""
    sys.stdout.flush()
    sys.stdout.buffer.write((text + "\n").encode("utf-8"))
    sys.stdout.buffer.flush()


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    out, code = decide(
        (root / "ROADMAP.md").read_text(encoding="utf-8"),
        (root / "PROGRESS.md").read_text(encoding="utf-8"),
    )
    write_utf8(out)
    return code


if __name__ == "__main__":
    sys.exit(main())
