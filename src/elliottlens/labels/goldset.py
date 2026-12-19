"""The gold label set: every label file pair in a directory (P17.2).

A gold count is one ``counts[]`` entry of a valid label file, keyed ``{json stem}#{count id}``.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from elliottlens.labels.importer import inspect_label_file
from elliottlens.labels.types import LabelCount, LabelFile, LabelIssue


@dataclass(frozen=True, slots=True)
class GoldEntry:
    """One label JSON with its referenced candle CSV and import outcome."""

    json_path: Path
    csv_name: str | None
    issues: tuple[LabelIssue, ...]
    label_file: LabelFile | None

    @property
    def ok(self) -> bool:
        """Whether the file imported without issues."""
        return not self.issues and self.label_file is not None


@dataclass(frozen=True, slots=True)
class GoldSet:
    """All label files of a directory, sorted by file name."""

    directory: Path
    entries: tuple[GoldEntry, ...]
    orphan_csvs: tuple[Path, ...]

    @property
    def ok(self) -> bool:
        """Whether every label file imported without issues."""
        return all(entry.ok for entry in self.entries)

    def gold_counts(self) -> Iterator[tuple[str, LabelFile, LabelCount]]:
        """Yield ``(key, file, count)`` for every count of every valid file, in order."""
        for entry in self.entries:
            if entry.label_file is None:
                continue
            for count in entry.label_file.counts:
                yield f"{entry.json_path.stem}#{count.id}", entry.label_file, count


def _read_doc(json_path: Path) -> dict[str, object]:
    try:
        doc = json.loads(json_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def _referenced_csv(json_path: Path) -> str | None:
    name = _read_doc(json_path).get("candles_file")
    return name if isinstance(name, str) else None


def _referenced_csvs(json_path: Path) -> set[str]:
    """Every CSV the JSON names: ``candles_file``, ``lower_candles_file`` (v2.1, P25.4) and
    ``candles_files`` (v2.4, P33.1)."""
    doc = _read_doc(json_path)
    files = doc.get("candles_files")
    names = [doc.get("candles_file"), doc.get("lower_candles_file")]
    names.extend(files.values() if isinstance(files, dict) else ())
    return {name for name in names if isinstance(name, str)}


def discover_label_set(directory: str | Path, *, ignore_lower: bool = False) -> GoldSet:
    """Import every ``*.json`` label file directly under ``directory``.

    CSV files that no JSON references are reported as ``orphan_csvs`` (not an error).
    ``ignore_lower`` (P27): every file is read without its lower timeframe CSV, as before the
    lower data existed (``inspect_label_file``); a CSV named as ``lower_candles_file`` is still
    not an orphan (``lower_needs.discover_without_lower`` hides the rest of the lower data).
    """
    root = Path(directory)
    entries: list[GoldEntry] = []
    referenced: set[str] = set()
    for json_path in sorted(root.glob("*.json"), key=lambda p: p.name):
        csv_name = _referenced_csv(json_path)
        referenced |= _referenced_csvs(json_path)
        issues, label_file = inspect_label_file(json_path, ignore_lower=ignore_lower)
        entries.append(GoldEntry(json_path, csv_name, issues, label_file))
    orphans = tuple(
        path
        for path in sorted(root.glob("*.csv"), key=lambda p: p.name)
        if path.name not in referenced
    )
    return GoldSet(root, tuple(entries), orphans)


def label_set_of_file(json_path: str | Path) -> GoldSet:
    """A gold set holding the single label file ``json_path`` (P19.3 ``check_label.py``)."""
    path = Path(json_path)
    issues, label_file = inspect_label_file(path)
    entry = GoldEntry(path, _referenced_csv(path), issues, label_file)
    return GoldSet(path.parent, (entry,), ())


__all__ = ["GoldEntry", "GoldSet", "discover_label_set", "label_set_of_file"]
