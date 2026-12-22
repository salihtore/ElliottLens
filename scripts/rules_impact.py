#!/usr/bin/env python3
"""Impact of rule set v2 on the gold counts (P31.6).

    .venv312/Scripts/python.exe scripts/rules_impact.py [--dir DIR] [--out FILE]
    .venv312/Scripts/python.exe scripts/rules_impact.py --record FILE [--dir DIR]

Every gold count is audited (``elliottlens.labels.audit``) and located in the tool's ranking
(``elliottlens.labels.compare``) from the pinned labels ``data/labels_snapshots/P31``. The
report compares that with ``tests/data/gold_old_rules_P31.json``: the same measurement made by
this script with the old rules (``--record``, run from a copy of commit ``OLD_COMMIT``, the last
one before the rule changes). Labels, candles and measurement are the same on both sides, so
every difference comes from the rules.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.labels.audit import AuditViolation, audit_gold_set
from elliottlens.labels.compare import Comparison, shared_comparison_cache
from elliottlens.labels.goldset import GoldSet, discover_label_set
from elliottlens.labels.regression import LABEL_KEY, baseline_comparisons, scale_key

# P37.0: the P31 set as the report was made (SOL 15m c1 was later removed from ``P31``).
DEFAULT_DIR = ROOT / "data" / "labels_snapshots" / "P31_tam"
DEFAULT_OUT = ROOT / "docs" / "quality" / "P31_rules_impact.md"
OLD_RECORD = ROOT / "tests" / "data" / "gold_old_rules_P31.json"
# Last commit before the rule changes (P31.1 is the next one).
OLD_COMMIT = "3aba7a7"
MODES = ("full", "recent")

Record = dict[str, Any]


def _violation(item: AuditViolation) -> str:
    return item.rule_id.value + (f" ({item.leg})" if item.leg else "")


def _ranking(row: Comparison) -> Record:
    return {
        "valid_counts": row.total_valid_counts,
        "exact": None if row.exact is None else row.exact.rank,
        "tolerant": None if row.tolerant is None else row.tolerant.rank,
        "error": row.error,
    }


def measure(gold: GoldSet) -> dict[str, Record]:
    """``{gold key: audit and rankings}``, JSON-ready and deterministic."""
    out: dict[str, Record] = {}
    for audit in audit_gold_set(gold, strict=True):  # the condition of the P31 report
        out[audit.key] = {
            "structure": audit.root_structure,
            "valid": audit.valid,
            "price_violations": [_violation(v) for v in audit.price_violations],
            "price_messages": [v.message for v in audit.price_violations],
            "legs": {leg.label: list(leg.verified_structures) for leg in audit.legs},
            "violations": sorted({_violation(v) for v in audit.violations}),
            "rankings": {},
        }
    # The P31 rules: R-UC-5 (P47) came later.
    found = baseline_comparisons(gold, cache=shared_comparison_cache(wave_ends=False))
    keyed = [(scale_key(row.pivot_scale), row) for row in found.rows]
    keyed += [(LABEL_KEY, row) for row in found.label_rows]
    for n, row in keyed:
        modes = {"full": row}
        if row.secondary is not None:
            modes["recent"] = row.secondary
        out[row.key]["rankings"][n] = {mode: _ranking(item) for mode, item in modes.items()}
    return out


def _short(key: str) -> str:
    """``SOL 5m 1535Z c3`` from a gold key (the start time keeps the two SOL 1m sets apart)."""
    stem, count = key.rsplit("#", 1)
    symbol, interval, start = stem.split("_")[:3]
    return f"{symbol.removesuffix('USDT')} {interval} {start.split('T')[1]} {count}"


def _yes(value: bool | None) -> str:
    return "—" if value is None else "geçerli" if value else "geçersiz"


def _list(items: Sequence[str]) -> str:
    return ", ".join(items) or "yok"


def best_rank(record: Record, mode: str) -> int | None:
    """Best rank over every N where the tool finds the gold count (exact or ±2 bars)."""
    ranks = [
        rank
        for by_mode in record["rankings"].values()
        for rank in (by_mode[mode]["exact"], by_mode[mode]["tolerant"])
        if rank is not None
    ]
    return min(ranks, default=None)


def _ranks(record: Record) -> str:
    ranks = [best_rank(record, mode) for mode in MODES]
    return " / ".join("—" if rank is None else f"#{rank}" for rank in ranks)


def changing_rules(old: Record, new: Record) -> tuple[list[str], list[str]]:
    """``(violations that went away, new violations)``, each ``"R-ID (leg)"``."""
    before = set(old["violations"]) | set(old["price_violations"])
    after = set(new["violations"]) | set(new["price_violations"])
    return sorted(before - after), sorted(after - before)


def _change_row(key: str, old: Record, new: Record) -> str:
    gone, came = changing_rules(old, new)
    messages = [
        message
        for violation, message in zip(new["price_violations"], new["price_messages"], strict=True)
        if violation in came
    ]
    return (
        f"| {_short(key)} | {_yes(old['valid'])} → {_yes(new['valid'])} | {_list(gone)} | "
        f"{_list(came)} | {' · '.join(dict.fromkeys(messages)) or '—'} |"
    )


def _leg_rows(key: str, old: Record, new: Record) -> list[str]:
    return [
        f"| {_short(key)} | {label} | {'/'.join(old['legs'][label]) or 'doğrulanmadı'} | "
        f"{'/'.join(after) or 'doğrulanmadı'} |"
        for label, after in new["legs"].items()
        if old["legs"][label] != after
    ]


def _valid_count_rows(key: str, old: Record, new: Record) -> list[str]:
    rows = []
    for n, after in new["rankings"].items():
        before = old["rankings"][n]
        pairs = [(before[mode]["valid_counts"], after[mode]["valid_counts"]) for mode in MODES]
        if any(x != y for x, y in pairs):
            cells = " | ".join(f"{x} → {y}" for x, y in pairs)
            rows.append(f"| {_short(key)} | {n} | {cells} |")
    return rows


def _table(header: Sequence[str], rows: Sequence[str]) -> list[str]:
    empty = "| " + " | ".join("—" for _ in header) + " |"
    return [
        "| " + " | ".join(header) + " |",
        "|" + "---|" * len(header),
        *(rows or [empty]),
        "",
    ]


def render(old: Mapping[str, Record], new: Mapping[str, Record]) -> str:
    """The report as Markdown (pure)."""
    if set(old) != set(new):
        raise ValueError("old and new records hold different gold counts")
    keys = sorted(new)
    total = len(keys)
    valid = [sum(side[k]["valid"] is True for k in keys) for side in (old, new)]
    price = [sum(not side[k]["price_violations"] for k in keys) for side in (old, new)]
    changed = [k for k in keys if any(changing_rules(old[k], new[k]))]
    main_rows = [
        f"| {_short(k)} | {new[k]['structure']} | {_yes(old[k]['valid'])} | "
        f"{_yes(new[k]['valid'])} | {_ranks(old[k])} | {_ranks(new[k])} | "
        f"{_list(new[k]['violations'])} |"
        for k in keys
    ]
    lines = [
        "# P31.6 — Kural seti v2'nin altın sayımlara etkisi",
        "",
        (
            "`scripts/rules_impact.py` üretir; elle düzenlenmez. İki taraf da aynı etiketlerden "
            "(`data/labels_snapshots/P31`) ve aynı ölçümle çıkar. Eski taraf "
            f"`tests/data/gold_old_rules_P31.json`: `{OLD_COMMIT}` commit'inin kopyasında "
            "`--record` ile üretildi."
        ),
        "",
        "## Özet",
        "",
        f"- Geçerli altın sayım: eski {valid[0]}/{total}, yeni {valid[1]}/{total}.",
        (
            "- Bacakların iç yapısına bakmadan, yalnızca etiketin fiyatlarıyla ihlalsiz: "
            f"eski {price[0]}/{total}, yeni {price[1]}/{total}."
        ),
        f"- İhlal listesi değişen sayım: {len(changed)} ({_list([_short(k) for k in changed])}).",
        "",
        "## Sayım başına",
        "",
        (
            "Sıra: aracın sayımı bulduğu en iyi sıra, `full / recent` (birebir ya da ±2 mum; oto "
            "N, 10, 15, 20 ve N_label içinde). `—`: hiçbir N'de bulunmuyor. Parantez içi bacaktır."
        ),
        "",
        *_table(
            ("Sayım", "Yapı", "Eski", "Yeni", "Eski sıra", "Yeni sıra", "Yeni kurallarla ihlal"),
            main_rows,
        ),
        "## Değişimi yapan kural",
        "",
        *_table(
            ("Sayım", "Geçerlilik", "Kalkan ihlal", "Yeni ihlal", "Yeni ihlalin mesajı"),
            [_change_row(k, old[k], new[k]) for k in changed],
        ),
        "Doğrulanan yapısı değişen bacaklar:",
        "",
        *_table(
            ("Sayım", "Bacak", "Eski", "Yeni"),
            [row for k in keys for row in _leg_rows(k, old[k], new[k])],
        ),
        "## Aracın bulduğu geçerli sayım sayısı",
        "",
        "Altın sayımın mumlarında, N başına eski → yeni. Yalnızca değişen satırlar.",
        "",
        *_table(
            ("Sayım", "N", *MODES),
            [row for k in keys for row in _valid_count_rows(k, old[k], new[k])],
        ),
        *PINNING,
    ]
    return "\n".join(lines) + "\n"


PINNING = (
    "## Koşul sabitleme ve öneriler",
    "",
    (
        "- Yeni koşul `data/labels_snapshots/P31`; manifest "
        "`tests/data/labels_snapshot_P31.json`."
    ),
    (
        "- `tests/gold/baseline.json` yeniden yazılmadı. `data/labels` sıralarının hepsi eskiden "
        "de boştu; regresyon testi yeni kurallarla geçiyor. Yeniden yazmak insan kararıdır."
    ),
    (
        "- Dondurulmuş P18, P19, P28 ve P30 raporları değişmedi. Yeniden üretim testleri "
        "dondurulmuş metni `tests/data/rule_changes_P31.json`'daki satırlarla karşılaştırır."
    ),
    (
        "- Öneri: bir sonraki kural değişikliğinde bu satır listesi büyütülmesin. O zaman P18, "
        "P19, P28 ve P30'un yeniden üretim testleri kaldırılsın, yerlerine yeni kurallarla tek "
        "bir rapor konsun. Eski raporların değişmediğini `tests/test_frozen_reports.py` zaten "
        "sınıyor."
    ),
)


def main(argv: Sequence[str] | None = None) -> int:
    """Write the report (or a record); 0 on success, 1 on invalid labels or a frozen target."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--record", type=Path, help="write the measurement as JSON instead")
    args = parser.parse_args(argv)
    target = args.out if args.record is None else args.record
    if refuse_if_frozen(target, "rules_impact"):
        return 1
    gold = discover_label_set(args.dir)
    if not gold.ok:
        sys.stderr.write("rules_impact: geçersiz etiket dosyası var (import_labels.py)\n")
        return 1
    measured = measure(gold)
    if args.record is not None:
        text = json.dumps(measured, ensure_ascii=False, indent=1) + "\n"
    else:
        text = render(json.loads(OLD_RECORD.read_text(encoding="utf-8")), measured)
    target.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
