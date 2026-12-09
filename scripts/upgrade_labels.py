#!/usr/bin/env python3
"""Rewrite v1 label files as v2 with the importer's v1 → v2 converter (P27.1).

    .venv312/Scripts/python.exe scripts/upgrade_labels.py [--dir data/labels] [--dry-run]

For each ``*.json`` with ``schema_version`` 1 under ``--dir``: the file must import cleanly; it
is converted with ``upgrade_v1_document`` (contract "v1 → v2 farkları") and the upgraded file
must import to exactly the same labels (counts, candles, lower timeframe data). Only then the
original is copied to ``<name>.bak`` and the v2 file is written. An existing ``.bak`` is never
overwritten. v2 files are left alone. Exit code 0 when nothing failed, 1 otherwise.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from elliottlens.labels import LabelImportError, load_label_file
from elliottlens.labels.importer import upgrade_v1_document
from elliottlens.labels.types import LabelFile

DEFAULT_DIR = ROOT / "data" / "labels"
BACKUP_SUFFIX = ".bak"


def _content(label_file: LabelFile) -> tuple[Any, ...]:
    """Everything a label file means, apart from its path, version and v1 warnings."""
    return (
        label_file.symbol,
        label_file.interval,
        label_file.candles_file,
        label_file.labeler,
        label_file.created_at,
        label_file.counts,
        label_file.series,
        label_file.lower_interval,
        label_file.lower_candles_file,
        label_file.lower_series,
    )


def _render(doc: dict[str, Any]) -> str:
    return json.dumps(doc, indent=2, ensure_ascii=False) + "\n"


def _load_trial(path: Path, text: str) -> LabelFile:
    """Load ``text`` as if it were ``path``, next to copies of the CSVs it names."""
    doc = json.loads(text)
    with tempfile.TemporaryDirectory() as folder:
        trial = Path(folder) / path.name
        for key in ("candles_file", "lower_candles_file"):
            name = doc.get(key)
            if isinstance(name, str) and (path.parent / name).is_file():
                shutil.copy(path.parent / name, Path(folder) / name)
        trial.write_text(text, encoding="utf-8")
        return load_label_file(trial)


def upgrade_file(path: Path, *, dry_run: bool) -> str | None:
    """Upgrade one v1 file; return an error message, or ``None`` on success / nothing to do."""
    doc = json.loads(path.read_text(encoding="utf-8"))
    if doc.get("schema_version") != 1:
        return None
    try:
        before = load_label_file(path)
    except LabelImportError as exc:
        return f"v1 dosyası geçersiz, yükseltilmedi: {exc}"
    try:
        upgraded, _ = upgrade_v1_document(doc, path.name)
    except ValueError as exc:
        return f"dönüştürülemedi: {exc}"
    text = _render(upgraded)
    try:
        after = _load_trial(path, text)
    except LabelImportError as exc:
        return f"v2 hali geçersiz, yazılmadı: {exc}"
    if after.schema_version != 2 or _content(after) != _content(before):
        return "v2 hali farklı etiket içeriği veriyor, yazılmadı"
    backup = path.with_name(path.name + BACKUP_SUFFIX)
    if backup.exists():
        return f"yedek zaten var, üzerine yazılmaz: {backup.name}"
    if not dry_run:
        shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
    return None


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    failed = False
    for path in sorted(args.dir.glob("*.json")):
        before = json.loads(path.read_text(encoding="utf-8")).get("schema_version")
        error = upgrade_file(path, dry_run=args.dry_run)
        if error is not None:
            failed = True
            print(f"HATA {path.name}: {error}")
        elif before == 1:
            verb = "yükseltilebilir" if args.dry_run else "v1 -> v2 yazıldı (.bak alındı)"
            print(f"{path.name}: {verb}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
