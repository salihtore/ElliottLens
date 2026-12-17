#!/usr/bin/env python3
"""Write the migration list of old ``wxy``/``wxyxz`` labels (P31.5, R-WXY-1).

    .venv312/Scripts/python.exe scripts/label_migration.py [--dir data/labels] [--out FILE]

Reads the label files only; nothing under ``--dir`` is changed. Each old label gets the type
the candles leave possible, or the reason why a human must name it.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.labels.complex_types import OldComplexLabel, untyped_counts
from elliottlens.labels.goldset import discover_label_set

DEFAULT_DIR = ROOT / "data" / "labels"
DEFAULT_OUT = ROOT / "docs" / "quality" / "P31_label_migration.md"


def render(items: Sequence[OldComplexLabel]) -> str:
    """The migration list as Markdown (pure)."""
    lines = [
        "# P31.5 — Eski `wxy` / `wxyxz` etiketlerinin geçiş listesi",
        "",
        (
            "`scripts/label_migration.py` üretir; etiket dosyalarını değiştirmez. Tür, mumların W, Y "
            "ve Z bacakları için doğruladığı yapılardan çıkar (R-MZZ-1, R-CMB-1, R-CMB-2). Tek tür "
            "kalmıyorsa tahmin edilmez; türü etiketleyen kişi seçer."
        ),
        "",
        "| Dosya | Sayım | Eski ad | Yeni tür | Dayanak |",
        "|---|---|---|---|---|",
    ]
    for item in items:
        stem, count_id = item.key.rsplit("#", 1)
        choices = " / ".join(f"`{kind.value}`" for kind in item.possible) or "yok"
        new = (
            f"`{item.assigned.value}`"
            if item.assigned is not None
            else f"**insan seçer** ({choices})"
        )
        lines.append(
            f"| {stem}.json | {count_id} | `{item.root_structure}` | {new} | {item.reason} |"
        )
    if not items:
        lines.append("| — | — | — | — | eski etiket yok |")
    typed = sum(item.assigned is not None for item in items)
    lines += ["", f"Toplam {len(items)}; türü çıkan {typed}, insana kalan {len(items) - typed}."]
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Write the list; 0 on success, 1 when a file is invalid or the target is frozen."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    if refuse_if_frozen(args.out, "label_migration"):
        return 1
    gold = discover_label_set(args.dir)
    if not gold.ok:
        sys.stderr.write("label_migration: geçersiz etiket dosyası var (import_labels.py)\n")
        return 1
    args.out.write_text(render(untyped_counts(gold)), encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
