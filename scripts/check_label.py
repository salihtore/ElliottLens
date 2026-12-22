#!/usr/bin/env python3
"""Check one label file right after saving it (P19.3).

    .venv312/Scripts/python.exe scripts/check_label.py data/labels/<file>.json [--strict]

Prints, for the file: the import outcome (contract ``docs/contracts/label_format.md``, v1 files
converted to v2 with warnings); for each count, with Oto N (R-PIV-5) and with N_label (P19.2,
the largest N in 2..30 holding every pivot): the rule audit (P17.3, R-FRC-3 causes P18.5), the
resolution indicator (P19.3) and the comparison with the tool (P18.4, full primary, recent
secondary). Rules are not changed; this only reports. P25.4: the label guideline
``LBL-SHORT-LEG`` (legs under 8 candles, see docs/contracts/label_format.md) per count, and the
file's lower timeframe CSV (v2.1) in the audit (R-FRC-5).

P35: the user is trusted on the inner structure of the legs without an inner count; ``--strict``
has the engine verify it (R-FRC-3/4/5), as before P35.

P35 gate: ``LBL-SHORT-LEG`` is a warning; ``LBL-PIVOT-SCALE`` (warning) names the pivots that are
a pivot on none of the tool's scales.

Exit codes: 0 imported (warnings do not count), 1 import issues, 2 file not found.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from gold_report import (
    FRC3_CAUSE_TEXT,
    NONE,
    STATUS_TEXT,
    _match_cell,
    _nearest_cell,
    group_violations,
)

from elliottlens.labels.audit import (
    LABEL_SOURCE,
    USER_SOURCE,
    CountAudit,
    audit_label_counts,
)
from elliottlens.labels.check import (
    LBL_PIVOT_SCALE,
    CheckLegSummary,
    leg_summary,
    pivot_scale_items,
    wave_end_items,
)
from elliottlens.labels.compare import (
    BAR_TOLERANCE,
    Comparison,
    compare_gold_set,
    compare_gold_set_at_label_scale,
    shared_comparison_cache,
)
from elliottlens.labels.goldset import label_set_of_file
from elliottlens.labels.label_scale import label_scales
from elliottlens.labels.resolution import CountResolution, count_resolution
from elliottlens.labels.short_leg import LBL_SHORT_LEG, SHORT_LEG_MIN_CANDLES, short_legs

CONDITION_TEXT = {
    False: "kullanıcıya güven (iç sayımı olmayan bacağın iç yapısı aranmaz)",
    True: "strict (iç sayımı olmayan bacağı motor doğrular, R-FRC-3/4/5)",
}


def _summary_line(summary: CheckLegSummary) -> str:
    return (
        f"Bacak özeti: kullanıcı {summary.user}, iç sayım {summary.label}, "
        f"motor {summary.engine}; reddedilen {summary.rejected}"
    )


def _audit_line(audit: CountAudit, strict: bool) -> str:
    if not strict:
        return (
            f"Denetim: {STATUS_TEXT[audit.status]}; "
            f"ihlaller: {group_violations(audit.violations)}"
        )
    causes = [leg.frc3_cause for leg in audit.legs if leg.frc3_cause is not None]
    cause_text = (
        ", ".join(f"{FRC3_CAUSE_TEXT[c]} {causes.count(c)}" for c in dict.fromkeys(causes))
        or "yok"
    )
    scale = NONE if audit.count_scale is None else str(audit.count_scale)
    return (
        f"Denetim: {STATUS_TEXT[audit.status]} (sayım ölçeği {scale}, ölçekler "
        f"{', '.join(map(str, audit.scales))}); ihlaller: {group_violations(audit.violations)}; "
        f"R-FRC-3 nedenleri: {cause_text}"
    )


def _legs_line(audit: CountAudit) -> str:
    """P32.3: who judged each leg: its primary inner count, the user (P35) or the engine."""
    parts = []
    for leg in audit.legs:
        if leg.source == LABEL_SOURCE:
            state = "geçerli" if leg.verified else "geçersiz"
            parts.append(f"{leg.label}: iç sayım {leg.inner_count_id} ({state})")
        else:
            who = "kullanıcı" if leg.source == USER_SOURCE else "motor"
            parts.append(f"{leg.label}: {who}")
    return "Bacak kaynağı: " + ", ".join(parts)


def _resolution_line(res: CountResolution) -> str:
    short = res.shortest
    return (
        f"Çözünürlük: en kısa bacak {short.candles} mum ({short.label}: {short.start_bar}→"
        f"{short.end_bar}); en ince ölçek {res.finest_scale}, iç pivot {short.interior_pivots}, "
        f"görülebilir {'evet' if short.visible else 'hayır'}; iç yapısı görülebilen bacak "
        f"{res.visible_legs}/{len(res.legs)}"
    )


def _mode_text(row: Comparison) -> str:
    if row.error is not None:
        return f"{row.mode} analiz hatası: {row.error}"
    return (
        f"{row.mode} geçerli {row.total_valid_counts}, birebir sıra {_match_cell(row.exact)}, "
        f"±{BAR_TOLERANCE} bar sıra {_match_cell(row.tolerant)}"
    )


def _compare_line(row: Comparison | None) -> str:
    if row is None:
        return f"Karşılaştırma: {NONE}"
    parts = [_mode_text(row)]
    if row.secondary is not None:
        parts.append(_mode_text(row.secondary))
    text = "Karşılaştırma: " + "; ".join(parts)
    nearest = _nearest_cell(row)
    if nearest != NONE:
        text += f"; en yakın (full): {nearest}"
    return text


def render_check(json_path: Path, *, strict: bool = False) -> str:
    """The whole check summary of one label file; deterministic."""
    return check_label(json_path, strict=strict)[0]


def check_label(json_path: Path, *, strict: bool = False) -> tuple[str, bool]:
    """``(summary, imported without issues and without check errors)``; deterministic."""
    gold = label_set_of_file(json_path)
    entry = gold.entries[0]
    lines = [f"Etiket dosyası: {json_path.name}"]
    if not entry.ok or entry.label_file is None:
        lines.append(f"İçe aktarma: HATA ({len(entry.issues)} sorun)")
        lines.extend(f"  {issue}" for issue in entry.issues)
        return "\n".join(lines) + "\n", False
    label_file = entry.label_file
    warnings = ", ".join(str(w) for w in label_file.warnings) or "yok"
    lines.append(
        f"İçe aktarma: OK (schema_version {label_file.schema_version}; uyarılar: {warnings})"
    )
    if label_file.infos:
        lines.append(
            f"  Serbest fiyat: {len(label_file.infos)} pivot mumun fitilinden uzakta çizilmiş; "
            "denetim fitili kullanır (LBL-PRICE, bilgi)"
        )
    lines.append(f"  CSV: {entry.csv_name}, {len(label_file.series)} mum")
    lower = label_file.lower
    if lower is not None:
        lines.append(
            f"  Alt zaman dilimi CSV: {label_file.lower_candles_file}, {lower.interval}, "
            f"{len(lower.series)} mum (R-FRC-5)"
        )
    # P33.4 (v2.4): every count is judged on the candles of its own timeframe.
    for other in label_file.other_intervals:
        if any(label_file.interval_of(c) == other.interval for c in label_file.counts):
            lines.append(
                f"  Zaman dilimi {other.interval}: {other.candles_file}, {len(other.series)} mum"
            )
    many = len({label_file.interval_of(c) for c in label_file.counts}) > 1
    candles = label_file.count_candles()
    warned = {LBL_SHORT_LEG: 0, LBL_PIVOT_SCALE: 0}
    scales = label_scales(gold)
    cache = shared_comparison_cache()
    auto_rows = {row.key: row for row in compare_gold_set(gold, scales=(None,), cache=cache)}
    fit_rows = {
        row.key: row for row in compare_gold_set_at_label_scale(gold, scales, cache=cache)
    }
    # P32.3: a leg with a primary inner count is judged by it, in both audits.
    stem = json_path.stem
    main_series = label_file.analysis_series()
    auto_audits = audit_label_counts(
        main_series, label_file.counts, key_prefix=stem, candles=candles, strict=strict
    )
    fit_audits = audit_label_counts(
        main_series,
        label_file.counts,
        key_prefix=stem,
        count_scales={c.id: scales[f"{stem}#{c.id}"].n for c in label_file.counts},
        candles=candles,
        strict=strict,
    )
    lines.append(f"  Denetim koşulu: {CONDITION_TEXT[strict]}")
    lines.append(f"  {_summary_line(leg_summary(auto_audits.values()))}")
    for key, _, count in gold.gold_counts():
        series = label_file.candles_of(count)
        frame = f", zaman dilimi {label_file.interval_of(count)}" if many else ""
        pivots = " ".join(f"{p.label}@{p.bar}{p.kind}" for p in count.pivots)
        parent = (
            "" if count.parent_id is None else f", üst {count.parent_id}:{count.parent_label}"
        )
        lines.append("")
        lines.append(
            f"Sayım {key}: {count.root_structure}, derece {count.degree or NONE}{parent}{frame}; "
            f"pivotlar {pivots}"
        )
        short = short_legs(label_file, count)
        warned[LBL_SHORT_LEG] += len(short)
        lines.append(
            f"  {LBL_SHORT_LEG} (en az {SHORT_LEG_MIN_CANDLES} mum): "
            + ("; ".join(f"UYARI {leg.message}" for leg in short) or "yok")
        )
        auto_audit = auto_audits[count.id]
        off_scale = pivot_scale_items(count, auto_audit)
        warned[LBL_PIVOT_SCALE] += len(off_scale)
        lines.append(
            f"  {LBL_PIVOT_SCALE}: "
            + ("; ".join(f"UYARI {item.message}" for item in off_scale) or "yok")
        )
        lines.append(f"  Oto N: {auto_audit.base_scale}")
        lines.append(f"    {_audit_line(auto_audit, strict)}")
        lines.append(f"    {_legs_line(auto_audit)}")
        lines.append(f"    {_resolution_line(count_resolution(series, count, key=key))}")
        lines.append(f"    {_compare_line(auto_rows.get(key))}")
        scale = scales[key]
        if scale.n is None:
            lines.append(f"  N_label: yok — {scale.reason}")
            continue
        n = scale.n
        lines.append(f"  N_label: {n} (adaylar: {', '.join(map(str, scale.candidates))})")
        fit_audit = fit_audits[count.id]
        lines.append(f"    {_audit_line(fit_audit, strict)}")
        lines.append(f"    {_legs_line(fit_audit)}")
        lines.append(
            f"    {_resolution_line(count_resolution(series, count, key=key, base_scale=n))}"
        )
        lines.append(f"    {_compare_line(fit_rows.get(key))}")
    lines.append("")
    # R-UC-5 (P47): the drawing is not saved with such a point.
    blocking = wave_end_items(label_file)
    if blocking:
        lines.append(f"Etiket kontrolü: HATA ({len(blocking)} sorun)")
        lines.extend(f"  {item.message}" for item in blocking)
        return "\n".join(lines) + "\n", False
    notes = ", ".join(f"{code} {n}" for code, n in warned.items() if n)
    lines.append("Etiket kontrolü: OK" + (f" (uyarı: {notes})" if notes else ""))
    return "\n".join(lines) + "\n", True


def main(argv: Sequence[str] | None = None) -> int:
    """Print the check summary of one label file."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json", type=Path, help="label JSON (its CSV next to it)")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="the engine verifies legs without an inner count (R-FRC-3/4/5, before P35)",
    )
    args = parser.parse_args(argv)
    path: Path = args.json
    if not path.is_file():
        sys.stderr.write(f"check_label: file not found: {path}\n")
        return 2
    text, ok = check_label(path, strict=args.strict)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp125x
    sys.stdout.write(text)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
