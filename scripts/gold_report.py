#!/usr/bin/env python3
"""Gold label set report (P17.3 rule audit, P17.4 comparison with the tool; P18 additions).

    .venv312/Scripts/python.exe scripts/gold_report.py --phase P17|P18 [--dir data/labels]
        [--out FILE]

P19.1: phase reports are history. ``--phase`` is required; ``--out`` never writes another
phase's report (``<Pn>_gold_report.md`` with Pn != ``--phase``) nor overwrites the existing
report of a phase approved in PROGRESS.md (``APPROVED: Pn``).

``--phase P18`` renders ``docs/quality/P18_gold_report.md``: the P17 format plus the P18.3
import table (schema_version 1/2, v1 -> v2 warnings); the P18.4/P18.5 sections are in both.

Each gold count (``scripts/import_labels.py``) is audited with the existing validators and the
R-FRC-3/4 verification on its own candles (``elliottlens.labels.audit``; base scale N from
R-PIV-5). P35: that is ``--strict``; by default the user is trusted on the legs without an inner
count (no R-FRC-3/4/5). Reports made before P35 reproduce with ``--strict``; the command in
their text stays as it was. Each gold count is then located in the tool's full ranking on the same CSV for
Oto N and N = 10, 15, 20 (``elliottlens.labels.compare``). Rules are not changed; the tables
only report.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCVSeries
from elliottlens.labels.audit import (
    LABEL_SOURCE,
    USER_SOURCE,
    AuditStatus,
    AuditViolation,
    CountAudit,
    Frc3Cause,
    LegAudit,
    LowerLegAudit,
    audit_gold_set,
    audit_gold_set_at_scales,
    frc3_cause_counts,
)
from elliottlens.labels.compare import (
    BAR_TOLERANCE,
    Comparison,
    ComparisonCache,
    CountMatch,
    SubCountMatch,
    compare_gold_set,
    compare_gold_set_at_label_scale,
    shared_comparison_cache,
)
from elliottlens.labels.goldset import GoldSet, discover_label_set
from elliottlens.labels.label_scale import LabelScale, label_scales
from elliottlens.labels.lower_needs import discover_without_lower
from elliottlens.labels.resolution import CountResolution, count_resolution
from elliottlens.pivots import extract_pivots
from elliottlens.pivots.multiscale import MIN_FINE_SCALE

DEFAULT_DIR = ROOT / "data" / "labels"
NONE = "—"
STATUS_TEXT: dict[AuditStatus, str] = {
    AuditStatus.VALID: "geçerli",
    AuditStatus.INVALID: "geçersiz",
    AuditStatus.NOT_ON_SCALE: "geçersiz (pivot ölçekte yok)",
    AuditStatus.INCOMPLETE: "eksik (kök kuralları uygulanmadı)",
}


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def group_violations(violations: Sequence[AuditViolation]) -> str:
    """``R-FRC-3 (1, 3); R-DIA-3`` — rules in first-seen order with their legs."""
    if not violations:
        return "yok"
    legs: dict[str, list[str]] = {}
    for violation in violations:
        items = legs.setdefault(violation.rule_id.value, [])
        if violation.leg is not None and violation.leg not in items:
            items.append(violation.leg)
    return "; ".join(
        f"{rule} ({', '.join(items)})" if items else rule for rule, items in legs.items()
    )


def pivot_note(
    *, bar: int, scales: Sequence[int], candle_count: int, min_scale: int = MIN_FINE_SCALE
) -> str:
    """Scales holding a hand-made pivot, or why none does (end of data, R-PIV-1)."""
    if scales:
        return ", ".join(str(s) for s in scales)
    after = candle_count - 1 - bar
    if after < min_scale:
        return f"yok (veri sonuna {after} mum)"
    return "yok"


LOWER_LEVEL_TEXT: dict[str, str] = {
    "atomic": "atomik",
    "outside_bar": "R-PIV-6 dış mum",
    "missing_endpoint": "uç yok",
    "depth_budget": "derinlik bütçesi",
    "search_bound": "arama sınırı",
}


def lower_reason(lower: LowerLegAudit) -> str:
    """P28.2: why the lower candles did not verify a leg either, scale by scale (cause (d))."""
    if not lower.levels and not lower.end_beyond_scales:
        return f"alt veri {lower.interval}: {lower.rule_id.value}"
    parts = [f"ölçek {s}: uç aşılıyor (R-PIV-3)" for s in lower.end_beyond_scales]
    parts.extend(
        f"ölçek {lv.scale}: {lv.best or LOWER_LEVEL_TEXT.get(lv.status, lv.status)}"
        for lv in lower.levels
    )
    return f"alt veri {lower.interval}: " + "; ".join(parts)


def leg_reason(leg: LegAudit) -> str:
    """Why a leg is (not) verified on the scales of the set (R-FRC-3, R-FRC-4, R-PIV-6).

    P28.2: for cause (d) the lower data's reason comes first, then the R-FRC-4 one.
    P32.3: a leg judged by its inner count names it (and its violations when invalid).
    P35: a trusted leg says so.
    """
    if leg.source == LABEL_SOURCE:
        return _inner_reason(leg)
    if leg.source == USER_SOURCE:
        return "kullanıcıya güvenildi (iç yapı aranmadı)"
    if leg.verified_scale is not None:
        return ""
    if leg.lower is not None:
        upper = _upper_reason(leg)
        return lower_reason(leg.lower) + (f" | üst: {upper}" if upper else "")
    return _upper_reason(leg)


def _inner_reason(leg: LegAudit) -> str:
    inner = leg.inner
    assert inner is not None
    text = f"iç sayım {leg.inner_count_id}: {STATUS_TEXT[inner.status]}"
    if inner.violations:
        text += f" ({group_violations(inner.violations)})"
    return text


def _upper_reason(leg: LegAudit) -> str:
    if leg.endpoint_scale is None:
        return "uç pivotlar hiçbir ölçekte birlikte yok"
    blocked = [lv.scale for lv in leg.levels if lv.status == "outside_bar"]
    searched = [f"ölçek {lv.scale}: {lv.best}" for lv in leg.levels if lv.best]
    parts: list[str] = []
    if blocked:
        parts.append(f"R-PIV-6 dış mum: ölçek {', '.join(map(str, blocked))}")
    parts.extend(searched)
    if not parts and all(lv.status == "atomic" for lv in leg.levels):
        finest = min(lv.scale for lv in leg.levels)
        parts.append(f"atomik (ölçek {finest} dahil hiçbir ölçekte iç pivot yok)")
    if not parts:
        parts.append(", ".join(f"ölçek {lv.scale}: {lv.status}" for lv in leg.levels))
    return "; ".join(parts)


# P18.5: R-FRC-3 cause categories (reporting only; rules unchanged).
FRC3_CAUSE_TEXT: dict[Frc3Cause, str] = {
    Frc3Cause.RESOLUTION_LIMIT: "(a) çözünürlük sınırı",
    Frc3Cause.OUTSIDE_BAR: "(b) R-PIV-6 dış mum",
    Frc3Cause.STRUCTURE_MISMATCH: "(c) gerçek yapı uyumsuzluğu",
    Frc3Cause.LOWER_UNVERIFIED: "(d) alt veride de doğrulanmadı",
    Frc3Cause.NO_ENDPOINT_SCALE: "diğer: uç pivotlar ortak ölçekte yok",
    Frc3Cause.OTHER: "diğer: alt ölçekte uç yok / bütçe",
}
FRC3_CAUSE_MEANING: dict[Frc3Cause, str] = {
    Frc3Cause.RESOLUTION_LIMIT: "bacak en ince R-FRC-4 ölçeğine kadar her ölçekte atomik "
    "(iç pivot yok)",
    Frc3Cause.OUTSIDE_BAR: "iç yapı hiçbir ölçekte aranamadı; en az bir ölçekte bacak R-PIV-6 "
    "dış mumuna dokunuyor (başladığı, bittiği ya da içerdiği mum)",
    Frc3Cause.STRUCTURE_MISMATCH: "en az bir ölçekte iç pivot var ve alt sayım arandı, ama "
    "3'lü/5'li olarak doğrulanmadı",
    Frc3Cause.LOWER_UNVERIFIED: "alt zaman dilimi mumları bacağın her mumunu kapsıyor; "
    "R-FRC-5 denendi, alt veride de doğrulanmadı (P28.2; neden bacak tablosunda)",
    Frc3Cause.NO_ENDPOINT_SCALE: "bacağın iki ucu aynı ölçekte (aynı türde) pivot değil",
    Frc3Cause.OTHER: "iniş, ince ölçekte eksik uç, derinlik bütçesi ya da arama sınırıyla durdu",
}


def render_frc3_cause_table(audits: Sequence[CountAudit]) -> str:
    """P18.5 summary: unverified legs (R-FRC-3) per cause; the three categories apart."""
    counts = frc3_cause_counts(audits)
    lines = ["| Neden | Bacak sayısı | Anlamı |", "| --- | --- | --- |"]
    lines.extend(
        f"| {FRC3_CAUSE_TEXT[cause]} | {n} | {FRC3_CAUSE_MEANING[cause]} |"
        for cause, n in counts.items()
    )
    lines.append(f"| toplam doğrulanamayan bacak | {sum(counts.values())} | |")
    return "\n".join(lines)


def _leg_scale_cell(leg: LegAudit) -> str:
    """Verification scale of an engine leg; ``iç cN`` (``✗`` if invalid) for an inner count;
    ``kullanıcı`` for a trusted leg (P35)."""
    if leg.source == LABEL_SOURCE:
        return f"iç {leg.inner_count_id}" + ("" if leg.verified else " ✗")
    if leg.source == USER_SOURCE:
        return USER_OUTCOME
    return NONE if leg.verified_scale is None else str(leg.verified_scale)


INNER_LEG_TEXT = (
    "Etiket formatı v2.3 (Faz 32): birincil iç sayımı olan bacak motorun aramasıyla değil, o iç "
    "sayımın özyinelemeli denetimiyle değerlendirilir (kaynak `label`). İç sayım geçerliyse "
    "bacak onun yapısıyla doğrulanır; geçersizse bacak doğrulanamaz (R-FRC-3) ve ihlaller iç "
    "sayımın satırındadır. İç sayımı olmayan bacak motorla denetlenir (kaynak `engine`, "
    "R-FRC-3/4/5). Tabloda yalnızca iç sayımla değerlendirilen bacaklar var."
)
#: P35: a leg without an inner count in the default condition (source ``user``).
USER_OUTCOME = "kullanıcı"
TRUST_TEXT = (
    "Denetim koşulu (P35): kullanıcıya güvenilir. İç sayımı olmayan bacağın iç yapısı aranmaz "
    "(kaynak `user`; R-FRC-3/4/5 uygulanmaz). Fiyat ve konum kuralları aynen uygulanır; bacağın "
    "türüne dayanan kurallar yalnızca türü geçerli bir iç sayımdan bilinen bacaklara uygulanır. "
    "`--strict` motorun doğrulamasıdır; P35 öncesi raporlar onunla yeniden üretilir."
)
TRUST_AUDIT_TEXT = (
    "Her altın sayım kendi mumlarında mevcut doğrulayıcılarla denetlenir; bacakların iç yapısı "
    "aranmaz (P35). 'Sayım ölçeği' ve pivot tablosu bilgidir, sonucu etkilemez. 'Yalnız fiyat "
    "kuralları' sütunu yapı doğrulayıcısını el pivotlarının fiyatlarıyla, alt yapıdan bağımsız "
    "uygular."
)
TRUST_INNER_LEG_TEXT = (
    "Birincil iç sayımı olan bacak o iç sayımın özyinelemeli denetimiyle değerlendirilir "
    "(kaynak `label`). İç sayım geçersizse üst sayımda o bacak için tek bir R-FRC-3 bulgusu "
    "çıkar ve ihlaller iç sayımın satırındadır. Diğer bacaklarda kullanıcıya güvenilir "
    "(kaynak `user`)."
)


def render_inner_leg_table(audits: Sequence[CountAudit]) -> str:
    """P32.3: every leg judged by its primary inner count, with that count's result."""
    lines = [
        "| Altın sayım | Bacak | Barlar | İç sayım | Konum | Sonuç | İç sayımın ihlalleri |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for audit in audits:
        for leg in audit.legs:
            if leg.source != LABEL_SOURCE or leg.inner is None:
                continue
            cells = [
                audit.key,
                leg.label,
                f"{leg.start_bar}→{leg.end_bar}",
                str(leg.inner_count_id),
                str(leg.inner.wave_position or NONE),
                STATUS_TEXT[leg.inner.status],
                group_violations(leg.inner.violations),
            ]
            lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    if len(lines) == 2:
        lines.append("| " + " | ".join([NONE] * 7) + " |")
    return "\n".join(lines)


def render_audit_table(audits: Sequence[CountAudit]) -> str:
    """P17.3 summary: one row per gold count."""
    lines = [
        (
            "| Altın sayım | Yapı | N | Sayım ölçeği | Sonuç | İhlaller (kural (bacak)) "
            "| Yalnız fiyat kuralları | Bacak: doğrulama ölçeği |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for audit in audits:
        n = f"{audit.base_scale}{' (oto)' if audit.base_scale_auto else ''}"
        legs = ", ".join(f"{leg.label}: {_leg_scale_cell(leg)}" for leg in audit.legs)
        cells = [
            audit.key,
            audit.root_structure,
            n,
            NONE if audit.count_scale is None else str(audit.count_scale),
            STATUS_TEXT[audit.status],
            group_violations(audit.violations),
            group_violations(audit.price_violations) if audit.complete else NONE,
            legs,
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return "\n".join(lines)


def render_leg_table(audits: Sequence[CountAudit]) -> str:
    """P17.3 detail: one row per leg, with the verification scale or the reason."""
    lines = [
        (
            "| Altın sayım | Bacak | Barlar | Uç ölçeği | Doğrulama ölçeği | Doğrulanan yapı "
            "| R-FRC-3 nedeni | Neden |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for audit in audits:
        for leg in audit.legs:
            cells = [
                audit.key,
                leg.label,
                f"{leg.start_bar}→{leg.end_bar}",
                NONE if leg.endpoint_scale is None else str(leg.endpoint_scale),
                _leg_scale_cell(leg),
                ", ".join(leg.verified_structures) or NONE,
                NONE if leg.frc3_cause is None else FRC3_CAUSE_TEXT[leg.frc3_cause],
                leg_reason(leg) or NONE,
            ]
            lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return "\n".join(lines)


def render_pivot_table(audits: Sequence[CountAudit]) -> str:
    """P17.3 detail: scales on which each hand-made pivot is a detector pivot."""
    lines = [
        "| Altın sayım | Ölçekler | Pivotlar (etiket@bar tür: ölçekler) |",
        "| --- | --- | --- |",
    ]
    for audit in audits:
        pivots = "; ".join(
            f"{p.label}@{p.bar} {p.kind}: "
            + pivot_note(
                bar=p.bar,
                scales=p.scales,
                candle_count=audit.candle_count,
                min_scale=min(audit.scales),
            )
            for p in audit.pivots
        )
        scales = ", ".join(map(str, audit.scales))
        lines.append(f"| {_cell(audit.key)} | {scales} | {_cell(pivots)} |")
    return "\n".join(lines)


def render_audit_section(audits: Sequence[CountAudit]) -> str:
    """Markdown of the whole P17.3 section."""
    return "\n\n".join(
        [
            render_audit_table(audits),
            render_leg_table(audits),
            render_pivot_table(audits),
        ]
    )


def _diffs(diffs: Sequence[tuple[str, int]]) -> str:
    return ", ".join(f"{label} {delta:+d}" for label, delta in diffs)


def _match_cell(match: CountMatch | None) -> str:
    return NONE if match is None else str(match.rank)


def _flag(match: CountMatch | None, field: str) -> str:
    if match is None:
        return NONE
    value = getattr(match, field)
    if field == "end_provisional":
        return "evet" if value else "hayır"
    return NONE if value is None else str(value)


def _n_cell(row: Comparison) -> str:
    return f"oto → {row.base_scale}" if row.base_scale_auto else str(row.base_scale)


def _nearest_cell(row: Comparison) -> str:
    if row.error is not None:
        return f"analiz hatası: {row.error}"
    if (row.exact or row.tolerant) is not None:
        return NONE
    if row.nearest is not None:
        near = row.nearest
        other = "" if near.same_structure else f" (yapı {near.structure})"
        return f"#{near.rank} {near.structure}{other}: {_diffs(near.bar_diffs)}"
    if row.nearest_rejected is not None:
        rej = row.nearest_rejected
        return (
            f"geçerli sayım yok; en yakın reddedilen aday {rej.structure} "
            f"(ölçek {rej.scale}, bar {'-'.join(map(str, rej.bars))}): "
            f"{_diffs(rej.bar_diffs)}; ihlaller {', '.join(rej.violations)}"
        )
    return "geçerli sayım ve aday yok"


def _secondary_cells(row: Comparison) -> list[str]:
    second = row.secondary
    if second is None:
        return [NONE, NONE, NONE]
    if second.error is not None:
        return ["hata", NONE, NONE]
    return [str(second.total_valid_counts), _match_cell(second.exact), _match_cell(second.tolerant)]


def _status_cell(audit: CountAudit | None) -> str:
    return NONE if audit is None else STATUS_TEXT[audit.status]


def render_label_scale_table(
    audits: Sequence[CountAudit],
    scales: Mapping[str, LabelScale],
    label_audits: Mapping[str, CountAudit],
    label_rows: Sequence[Comparison],
) -> str:
    """P19.2: Oto N and N_label side by side per gold count (audit and full/recent match)."""
    lines = [
        (
            "| Altın sayım | Yapı | Oto N | Oto N sonuç | N_label | N_label adayları "
            "| N_label sonuç | N_label ihlaller | full geçerli | full birebir sıra "
            f"| full ±{BAR_TOLERANCE} bar sıra | recent geçerli | recent birebir sıra "
            f"| recent ±{BAR_TOLERANCE} bar sıra | Not |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    rows = {row.key: row for row in label_rows}
    for audit in audits:
        scale = scales[audit.key]
        label_audit = label_audits.get(audit.key)
        row = rows.get(audit.key)
        if scale.n is None or row is None or label_audit is None:
            match_cells = [NONE] * 6
            note = scale.reason or NONE
        else:
            match_cells = [
                "hata" if row.error else str(row.total_valid_counts),
                _match_cell(row.exact),
                _match_cell(row.tolerant),
                *_secondary_cells(row),
            ]
            note = _nearest_cell(row)
        cells = [
            audit.key,
            audit.root_structure,
            str(audit.base_scale),
            STATUS_TEXT[audit.status],
            NONE if scale.n is None else str(scale.n),
            ", ".join(map(str, scale.candidates)) or NONE,
            _status_cell(label_audit),
            NONE if label_audit is None else group_violations(label_audit.violations),
            *match_cells,
            note,
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return "\n".join(lines)


def render_label_scale_section(
    gold: GoldSet,
    *,
    audits: Sequence[CountAudit] | None = None,
    cache: ComparisonCache | None = None,
    strict: bool = False,
) -> str:
    """P19.2 section: N_label per gold count, its audit and comparison next to Oto N."""
    audits = audit_gold_set(gold, strict=strict) if audits is None else audits
    scales = label_scales(gold)
    label_audits = audit_gold_set_at_scales(
        gold, {k: s.n for k, s in scales.items()}, strict=strict
    )
    label_rows = compare_gold_set_at_label_scale(gold, scales, cache=cache)
    return render_label_scale_table(audits, scales, label_audits, label_rows)


def _visible_cell(res: CountResolution) -> str:
    short = res.shortest
    verdict = "evet" if short.visible else "hayır"
    return f"{verdict} (iç pivot {short.interior_pivots}; {res.visible_legs}/{len(res.legs)} bacak)"


def render_resolution_table(
    gold: GoldSet,
    scales: Mapping[str, LabelScale] | None = None,
    resolved: Resolved | None = None,
) -> str:
    """P19.3: shortest leg in candles and whether its inner structure is visible on the
    finest scale (at least 2 interior pivots, R-FRC-4), for Oto N and N_label."""
    scales = label_scales(gold) if scales is None else scales
    resolved = count_resolutions(gold, scales) if resolved is None else resolved
    lines = [
        (
            "| Altın sayım | Yapı | En kısa bacak (mum) | Oto N | Oto N en ince ölçek "
            "| Oto N: en kısa bacak görülebilir | N_label | N_label en ince ölçek "
            "| N_label: en kısa bacak görülebilir |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for key, _, count in gold.gold_counts():
        auto, fit = resolved[key]
        short = auto.shortest
        n = scales[key].n
        cells = [
            key,
            count.root_structure,
            f"{short.candles} ({short.label}: {short.start_bar}→{short.end_bar})",
            str(auto.base_scale),
            str(auto.finest_scale),
            _visible_cell(auto),
            NONE if n is None else str(n),
            NONE if fit is None else str(fit.finest_scale),
            NONE if fit is None else _visible_cell(fit),
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return "\n".join(lines)


def render_compare_table(rows: Sequence[Comparison]) -> str:
    """P17.4/P18.4: rank of the gold count in the tool's full ranking, per N.

    ``full`` (whole CSV) is the primary result; ``recent`` is the secondary column.
    """
    lines = [
        (
            f"| Altın sayım | N | Derece | full geçerli | full birebir sıra "
            f"| full ±{BAR_TOLERANCE} bar sıra | tie_group | end_provisional | recent geçerli "
            f"| recent birebir sıra | recent ±{BAR_TOLERANCE} bar sıra "
            "| En yakın (full, eşleşme yoksa) |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        matched = row.exact or row.tolerant
        cells = [
            row.key,
            _n_cell(row),
            row.degree or NONE,
            str(row.total_valid_counts),
            _match_cell(row.exact),
            _match_cell(row.tolerant),
            _flag(matched, "tie_group"),
            _flag(matched, "end_provisional"),
            *_secondary_cells(row),
            _nearest_cell(row),
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return "\n".join(lines)


def _sub_nearest_cell(sub: SubCountMatch) -> str:
    if (sub.exact or sub.tolerant) is not None:
        return NONE
    if sub.nearest is None:
        return "araçta bu bacak yok"
    near = sub.nearest
    return (
        f"#{near.rank} {near.structure} ({'-'.join(map(str, near.bars))}): "
        f"{_diffs(near.bar_diffs)}"
    )


def render_sub_count_table(rows: Sequence[Comparison]) -> str:
    """P18.4: gold sub-counts (``parent_id``) as the sub-structure of the same leg in the tool.

    A tool node matches when it is the non-root node with the parent leg's label whose ends
    are within the bar tolerance of that leg; the rank is that of its root count.
    """
    lines = [
        (
            f"| Alt sayım | Üst sayım | Bacak | Derece | N | Yapı | full birebir sıra "
            f"| full ±{BAR_TOLERANCE} bar sıra | recent birebir sıra "
            f"| recent ±{BAR_TOLERANCE} bar sıra | Araçtaki bacağın alt yapısı "
            "(full, eşleşme yoksa) |"
        ),
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in rows:
        sub = row.sub
        if sub is None:
            continue
        second = row.secondary.sub if row.secondary is not None else None
        nearest = f"analiz hatası: {row.error}" if row.error is not None else _sub_nearest_cell(sub)
        cells = [
            row.key,
            sub.parent_key,
            f"{sub.parent_label} ({sub.leg_bars[0]}→{sub.leg_bars[1]})",
            row.degree or NONE,
            _n_cell(row),
            row.gold_structure,
            _match_cell(sub.exact),
            _match_cell(sub.tolerant),
            NONE if second is None else _match_cell(second.exact),
            NONE if second is None else _match_cell(second.tolerant),
            nearest,
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    if len(lines) == 2:
        lines.append("| " + " | ".join(["alt sayım yok", *[NONE] * 10]) + " |")
    return "\n".join(lines)


GOLDEN_XRP = ROOT / "tests" / "golden" / "xrp_c_5m_pixel_pivots_N25.json"
XRP_REPLACEMENT_TESTS: tuple[str, ...] = (
    "tests/test_golden_xrp_pivots.py::test_gold_counts_are_reproduced_by_their_count_scale_pivots",
    (
        "tests/test_fractal_verification.py::"
        "test_invariant_5_real_xrp_has_no_zigzag_with_three_leg_impulses (data/xrpusdt_5m.csv)"
    ),
    (
        "tests/test_fractal_verification.py::"
        "test_invariant_5_gold_set_has_no_zigzag_with_three_leg_impulses"
    ),
)
XRP_SKIPPED_TESTS: tuple[str, ...] = (
    "tests/test_golden_xrp_pivots.py::test_golden_xrp_real_ohlcv_when_provided_in_data_dir",
    (
        "tests/test_fractal_verification.py::"
        "test_invariant_5_real_xrp_has_no_zigzag_with_three_leg_impulses"
    ),
)


def golden_window_match(series: OHLCVSeries) -> bool:
    """Whether the N=25 pivots of ``series`` contain the screenshot-pixel golden structure.

    Same criterion as ``test_golden_xrp_real_ohlcv_when_provided_in_data_dir``: a contiguous
    pivot window with the golden kinds and the golden relative price order. Slicing the
    series cannot add N-bar extrema, so checking the whole series covers every sub-window.
    """
    payload = json.loads(GOLDEN_XRP.read_text(encoding="utf-8"))
    n = int(payload["N"])
    kinds = [str(item["type"]) for item in payload["pivots"]]
    # Pixel y grows downward: a smaller y is a higher price.
    heights = [-float(item["y"]) for item in payload["pivots"]]
    pivots = extract_pivots(series, n=n)

    def sign(a: float, b: float) -> int:
        return (a > b) - (a < b)

    for start in range(len(pivots) - len(kinds) + 1):
        window = pivots[start : start + len(kinds)]
        if [p.kind for p in window] != kinds:
            continue
        if all(
            sign(window[i].price, window[j].price) == sign(heights[i], heights[j])
            for i in range(len(kinds))
            for j in range(i + 1, len(kinds))
        ):
            return True
    return False


def render_xrp_section(root: Path = ROOT) -> str:
    """P17.6: can ``data/xrp_c_5m.csv`` be produced for the two skipped tests?"""
    target = root / "data" / "xrp_c_5m.csv"
    source = root / "data" / "xrpusdt_5m.csv"
    lines = ["P17'de atlanan testler (P18.6'da kaldırıldı):"]
    lines.extend(f"- `{name}`" for name in XRP_SKIPPED_TESTS)
    lines.append("")
    lines.append(
        "P18.6: aynı değişmezler kaynağı bilinen veriyle sınanıyor (atlanan test yok):"
    )
    lines.extend(f"- `{name}`" for name in XRP_REPLACEMENT_TESTS)
    if target.is_file():
        lines.append("")
        lines.append("`data/xrp_c_5m.csv` mevcut.")
        return "\n".join(lines)
    lines.append("")
    lines.append("`data/xrp_c_5m.csv` yok.")
    if not source.is_file():
        lines.append("`data/xrpusdt_5m.csv` de yok; üretilecek kaynak veri bulunmuyor.")
        return "\n".join(lines)
    series = load_csv(source)
    first, last = series.candles[0].timestamp, series.candles[-1].timestamp
    found = golden_window_match(series)
    lines.append(
        f"Elde tek XRP 5m verisi `data/xrpusdt_5m.csv`: {len(series)} mum, "
        f"{first:%Y-%m-%d %H:%M} – {last:%Y-%m-%d %H:%M} UTC. N=25 pivotlarında ekran "
        "görüntüsünden çıkarılan altın yapı (14 pivot, tür dizisi + göreli fiyat sırası): "
        + ("**bulundu**." if found else "**bulunamadı** (hiçbir alt pencerede).")
    )
    return "\n".join(lines)


def _display(path: Path) -> str:
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


def render_gold_set_table(gold: GoldSet) -> str:
    """Label files of the set (``scripts/import_labels.py``) and orphan CSVs."""
    lines = [
        "| JSON | CSV | Durum | Sembol | Aralık | Mum | Sayım |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for entry in gold.entries:
        lf = entry.label_file
        status = "geçerli" if entry.ok else "; ".join(str(i) for i in entry.issues)
        cells = [
            entry.json_path.name,
            entry.csv_name or NONE,
            status,
            NONE if lf is None else lf.symbol,
            # P25.4: "5m (alt 1m)" only for a file with a lower timeframe CSV (R-FRC-5).
            NONE
            if lf is None
            else lf.interval
            + ("" if lf.lower_interval is None else f" (alt {lf.lower_interval})"),
            NONE if lf is None else str(len(lf.series)),
            NONE if lf is None else str(len(lf.counts)),
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    if gold.orphan_csvs:
        names = ", ".join(f"`{p.name}`" for p in gold.orphan_csvs)
        lines.append("")
        lines.append(f"Hiçbir JSON'un göstermediği CSV (silinmedi): {names}.")
    return "\n".join(lines)


#: Warnings column of the import table: the frozen P18/P19 reports keep theirs; P28.3 uses
#: "Uyarılar" (file-level warnings such as LBL-LOWER-TICK are not v1 -> v2 warnings).
IMPORT_WARNINGS_HEADER = "Uyarılar (v1 → v2)"
P28_IMPORT_WARNINGS_HEADER = "Uyarılar"
#: P28.3: prefix of a warning that belongs to the file, not to a count (``count_id`` None).
FILE_WARNING_PREFIX = "dosya"


def render_import_table(gold: GoldSet, *, header: str = IMPORT_WARNINGS_HEADER) -> str:
    """P18.3: schema version, structures, degrees and warnings of each valid file.

    P28.3: a warning without a count (e.g. ``LBL-LOWER-TICK``) is written ``dosya: <code>``.
    """
    lines = [
        f"| JSON | Sürüm | Sayım | Yapılar | Dereceler | {header} |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for entry in gold.entries:
        lf = entry.label_file
        if lf is None:
            continue
        warnings = (
            "; ".join(
                f"{FILE_WARNING_PREFIX if w.count_id is None else w.count_id}: {w.code}"
                for w in lf.warnings
            )
            or "yok"
        )
        cells = [
            entry.json_path.name,
            str(lf.schema_version),
            str(len(lf.counts)),
            ", ".join(c.root_structure for c in lf.counts),
            ", ".join(c.degree or NONE for c in lf.counts),
            warnings,
        ]
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    return "\n".join(lines)


def _frc3_summary(audits: Sequence[CountAudit]) -> str:
    return ", ".join(
        f"{FRC3_CAUSE_TEXT[cause]} {n}" for cause, n in frc3_cause_counts(audits).items()
    )


def render_summary(
    gold: GoldSet,
    audits: Sequence[CountAudit],
    rows: Sequence[Comparison],
    *,
    strict: bool = False,
) -> str:
    """Computed headline numbers of the report (R-FRC-3 causes only with ``strict``)."""
    valid_files = sum(entry.ok for entry in gold.entries)
    statuses = Counter(STATUS_TEXT[a.status] for a in audits)
    rules = Counter(
        rule for a in audits for rule in dict.fromkeys(v.rule_id.value for v in a.violations)
    )
    errors = sorted({row.error for row in rows if row.error is not None})
    lines = [
        f"- Etiket dosyası: {len(gold.entries)} ({valid_files} geçerli); altın sayım: {len(audits)}.",
        "- P17.3 sonuç: "
        + (", ".join(f"{text} {n}" for text, n in sorted(statuses.items())) or NONE)
        + ".",
        *(
            [f"- R-FRC-3 nedenleri (doğrulanamayan bacak): {_frc3_summary(audits)}."]
            if strict
            else []
        ),
        "- P17.3 ihlal edilen kurallar (sayım adedi): "
        + (", ".join(f"{rule} {n}" for rule, n in sorted(rules.items())) or "yok")
        + ".",
        (
            f"- P17.4/P18.4 (full esas): {len(rows)} analiz (altın sayım × N); geçerli sayım "
            f"bulunan {sum(r.total_valid_counts > 0 for r in rows)}; birebir eşleşme "
            f"{sum(r.exact is not None for r in rows)}; ±{BAR_TOLERANCE} bar eşleşme "
            f"{sum(r.tolerant is not None for r in rows)}; analiz hatası "
            f"{sum(r.error is not None for r in rows)}."
        ),
    ]
    secondary = [r.secondary for r in rows if r.secondary is not None]
    if secondary:
        lines.append(
            f"- recent (ikincil): geçerli sayım bulunan "
            f"{sum(r.total_valid_counts > 0 for r in secondary)}; birebir eşleşme "
            f"{sum(r.exact is not None for r in secondary)}; ±{BAR_TOLERANCE} bar eşleşme "
            f"{sum(r.tolerant is not None for r in secondary)}; analiz hatası "
            f"{sum(r.error is not None for r in secondary)}."
        )
    subs = [r.sub for r in rows if r.sub is not None]
    if subs:
        lines.append(
            f"- Alt sayımlar (P18.4, full): {len(subs)} analiz; araç ağacında aynı bacakta "
            f"birebir {sum(s.exact is not None for s in subs)}, ±{BAR_TOLERANCE} bar "
            f"{sum(s.tolerant is not None for s in subs)}."
        )
    errors = sorted({*errors, *(r.error for r in secondary if r.error is not None)})
    lines.extend(f"  - Analiz hatası: `{error}`" for error in errors)
    return "\n".join(lines)


def render_frc3_cause_comparison(
    audits: Sequence[CountAudit], label_audits: Mapping[str, CountAudit]
) -> str:
    """P19.5: unverified legs per R-FRC-3 cause with Oto N (all counts, and the counts that have
    an N_label) and with N_label."""
    auto = frc3_cause_counts(audits)
    same = frc3_cause_counts([a for a in audits if a.key in label_audits])
    fit = frc3_cause_counts(list(label_audits.values()))
    n_all, n_fit = len(audits), len(label_audits)
    lines = [
        "| Neden | Oto N (tüm sayımlar) | Oto N (N_label'lı sayımlar) | N_label | Anlamı |",
        "| --- | --- | --- | --- | --- |",
        f"| sayım | {n_all} | {n_fit} | {n_fit} | denetlenen altın sayım |",
    ]
    # P28.2: (d) is listed only when some leg has it (frc3_cause_counts).
    lines.extend(
        f"| {FRC3_CAUSE_TEXT[cause]} | {auto.get(cause, 0)} | {same.get(cause, 0)} "
        f"| {fit.get(cause, 0)} | {FRC3_CAUSE_MEANING[cause]} |"
        for cause in Frc3Cause
        if cause in auto or cause in fit
    )
    lines.append(
        f"| toplam doğrulanamayan bacak | {sum(auto.values())} | {sum(same.values())} "
        f"| {sum(fit.values())} | |"
    )
    return "\n".join(lines)


Resolved = dict[str, tuple[CountResolution, CountResolution | None]]


def count_resolutions(gold: GoldSet, scales: Mapping[str, LabelScale]) -> Resolved:
    """P19.3 resolution of every gold count with Oto N and (if any) with N_label."""
    out: Resolved = {}
    for key, label_file, count in gold.gold_counts():
        n = scales[key].n
        out[key] = (
            count_resolution(label_file.candles_of(count), count, key=key),
            None
            if n is None
            else count_resolution(label_file.candles_of(count), count, key=key, base_scale=n),
        )
    return out


def render_p19_summary(
    scales: Mapping[str, LabelScale],
    label_audits: Mapping[str, CountAudit],
    label_rows: Sequence[Comparison],
    resolved: Resolved,
    *,
    strict: bool = False,
) -> str:
    """P19 headline lines (N_label, its audit and comparison, resolution)."""
    with_n = {k: s.n for k, s in scales.items() if s.n is not None}
    statuses = Counter(STATUS_TEXT[a.status] for a in label_audits.values())
    secondary = [r.secondary for r in label_rows if r.secondary is not None]
    fit_visible = [fit.shortest.visible for _, fit in resolved.values() if fit is not None]
    lines = [
        (
            f"- P19.2 N_label: {len(with_n)}/{len(scales)} sayımda var ("
            + (", ".join(f"{k} {n}" for k, n in with_n.items()) or NONE)
            + f"); yok {len(scales) - len(with_n)} (neden tabloda)."
        ),
        "- N_label denetimi: "
        + (", ".join(f"{text} {n}" for text, n in sorted(statuses.items())) or NONE)
        + (
            f"; R-FRC-3 nedenleri: {_frc3_summary(list(label_audits.values()))}" if strict else ""
        )
        + ".",
        (
            f"- N_label karşılaştırma (full esas): {len(label_rows)} analiz; geçerli sayım "
            f"bulunan {sum(r.total_valid_counts > 0 for r in label_rows)}; birebir "
            f"{sum(r.exact is not None for r in label_rows)}; ±{BAR_TOLERANCE} bar "
            f"{sum(r.tolerant is not None for r in label_rows)}; analiz hatası "
            f"{sum(r.error is not None for r in label_rows)}. recent: geçerli sayım bulunan "
            f"{sum(r.total_valid_counts > 0 for r in secondary)}; birebir "
            f"{sum(r.exact is not None for r in secondary)}; ±{BAR_TOLERANCE} bar "
            f"{sum(r.tolerant is not None for r in secondary)}."
        ),
        (
            "- P19.3 en kısa bacağın iç yapısı en ince ölçekte görülebilir: oto N "
            f"{sum(auto.shortest.visible for auto, _ in resolved.values())}/{len(resolved)}, "
            f"N_label {sum(fit_visible)}/{len(fit_visible)}."
        ),
    ]
    return "\n".join(lines)


REPORT_PHASES: tuple[str, ...] = ("P17", "P18", "P19", "P28")
P28_ADDITIONS = (
    "P28 ekleri (P19 biçimine): alt zaman dilimi verisiyle (R-FRC-5) üretilir. P28.5 insan "
    "kararıyla bacak uçları alt dizide pivottur. P28.2: R-FRC-3 nedenlerine (d) 'alt veride de "
    "doğrulanmadı' eklendi: alt mumlar bacağın her mumunu kapsıyorsa ve bacağı orada da "
    "doğrulamıyorsa (a)/(b)/(c) yerine (d) yazılır, nedeni alt ölçek bazında verilir."
)
P28_LOWER_TEXT = (
    "Her bacak tek bir satıra düşer: R-FRC-4 ile doğrulandı, R-FRC-5 (alt veri) ile doğrulandı "
    "ya da R-FRC-3 nedeni (oto N). (d) bacaklarında alt ölçek bazında durum: aranan ölçekte en "
    "iyi adayın yapısı ve düşen kuralları (kural(alt bacak)); 'R-PIV-6 dış mum' o ölçekte "
    "bacağın içinde tepe ve dibi aynı alt mumda olan bir mum var; 'uç aşılıyor (R-PIV-3)' "
    "ucun yanındaki aynı tür alt pivot uçtan daha uç (P28.5); 'arama sınırı' ölçekte 40'tan "
    "fazla pivot. Ölçekler alt mum birimindedir."
)
LEG_OUTCOMES: tuple[str, ...] = ("R-FRC-4", "R-FRC-5")
# P32.3: legs judged by their inner count (only in the inner count audit, ``--inner``).
INNER_OUTCOMES: tuple[str, ...] = ("iç sayım", "iç sayım geçersiz")


def leg_outcome(leg: LegAudit) -> str:
    """P28.2: how a leg ends: verified by R-FRC-4 or R-FRC-5, or its R-FRC-3 cause text.

    P32.3: a leg judged by its inner count: ``iç sayım`` (valid) or ``iç sayım geçersiz``.
    P35: a trusted leg is ``kullanıcı``.
    """
    if leg.source == LABEL_SOURCE:
        return INNER_OUTCOMES[0] if leg.verified else INNER_OUTCOMES[1]
    if leg.source == USER_SOURCE:
        return USER_OUTCOME
    if leg.verified_scale is not None:
        return "R-FRC-5" if leg.verified_timeframe is not None else "R-FRC-4"
    assert leg.frc3_cause is not None
    return FRC3_CAUSE_TEXT[leg.frc3_cause]


def render_leg_outcome_table(gold: GoldSet, audits: Sequence[CountAudit]) -> str:
    """P28.2: every leg of every label file per outcome (verified or R-FRC-3 cause)."""
    causes = [FRC3_CAUSE_TEXT[c] for c in Frc3Cause]
    columns = [*LEG_OUTCOMES, *INNER_OUTCOMES, USER_OUTCOME, *causes]
    by_file: dict[str, Counter[str]] = {}
    for audit in audits:
        name = audit.key.split("#", 1)[0]
        counter = by_file.setdefault(name, Counter())
        counter.update(leg_outcome(leg) for leg in audit.legs)
    shown = [c for c in columns if any(counter[c] for counter in by_file.values())]
    lower = {
        entry.json_path.stem: entry.label_file.lower_interval
        for entry in gold.entries
        if entry.label_file is not None
    }
    lines = [
        "| Etiket | Alt | Bacak sayısı | " + " | ".join(shown) + " |",
        "| --- | --- | --- | " + " | ".join("---" for _ in shown) + " |",
    ]
    total: Counter[str] = Counter()
    for name, counter in by_file.items():
        total.update(counter)
        cells = [name, lower.get(name) or NONE, str(sum(counter.values()))]
        cells.extend(str(counter[c]) for c in shown)
        lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    cells = ["toplam", "", str(sum(total.values())), *(str(total[c]) for c in shown)]
    lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def render_lower_unverified_table(audits: Sequence[CountAudit]) -> str:
    """P28.2: the (d) legs, the lower reason scale by scale."""
    lines = [
        "| Altın sayım | Bacak | Barlar | Alt | Neden (R-FRC-5) | Alt ölçekler |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for audit in audits:
        for leg in audit.legs:
            if leg.lower is None:
                continue
            reason = lower_reason(leg.lower).split(": ", 1)[1]
            cells = [
                audit.key,
                leg.label,
                f"{leg.start_bar}→{leg.end_bar}",
                leg.lower.interval,
                leg.lower.rule_id.value,
                reason,
            ]
            lines.append("| " + " | ".join(_cell(c) for c in cells) + " |")
    if len(lines) == 2:
        lines.append("| " + " | ".join([NONE] * 6) + " |")
    return "\n".join(lines)
P19_ADDITIONS = (
    "P19 ekleri (P18 biçimine): P19.2 etiket-uyumlu N (N_label: 2..30 içinde sayımın tüm "
    "pivotlarının pivot olduğu en büyük N; ölçüm seçeneği, kural değil) ile denetim ve "
    "karşılaştırma oto N'nin yanında, P19.3 çözünürlük göstergesi ve R-FRC-3 neden dağılımı "
    "her iki N için."
)
P19_LABEL_SCALE_TEXT = (
    "N_label: 2..30 tam sayılarından, sayımın tüm pivotlarının aynı bar ve türde ölçek-N "
    "pivotu olduğu (R-PIV-1 N-mum fitil ucu, R-PIV-3 dönüşüm) en büyük N. Denetimde sayım "
    "ölçeği N_label, doğrulama ölçekleri N_label/2, N_label/4 (en az 2); karşılaştırmada taban "
    "N = N_label (full esas, recent ikincil). Böyle bir N yoksa nedeni 'Not' sütunundadır. "
    "Kural değişmez; bu bir ölçüm seçeneğidir."
)
P19_RESOLUTION_TEXT = (
    "Bacak uzunluğu mum sayısıdır (iki uç mum dahil). 'Görülebilir': en kısa bacağın içinde, "
    "analiz seviyelerinin en ince ölçeğinde (R-FRC-4: N/2, N/4, en az 2) en az 2 pivot var, "
    "yani alt ölçekte en az 3 bacak görünebilir (R-FRC-1, R-FRC-4). Parantezde en kısa "
    "bacaktaki iç pivot sayısı ve iç yapısı görülebilen bacak sayısı."
)
P18_ADDITIONS = (
    "P18 ekleri (P17 biçimine): P18.3 içe aktarım tablosu (schema_version 1 ve 2, v1 → v2 "
    "uyarıları), P18.4 karşılaştırması (`full` esas, `recent` ikincil sütun, derece, alt "
    "sayımlar) ve P18.5 R-FRC-3 nedenleri. Diyagonal tek yapıdır (R-DIA-2), üçlü üç "
    "`wxyxz` W-X-Y-XX-Z'dir (R-WXY-5)."
)


def render_report(
    directory: Path,
    root: Path = ROOT,
    *,
    phase: str = "P17",
    ignore_lower: bool = False,
    shown_dir: str | None = None,
    inner: bool = False,
    strict: bool = False,
    wave_ends: bool = True,
) -> str:
    """The whole ``docs/quality/<phase>_gold_report.md`` for the gold set in ``directory``.

    ``ignore_lower`` (P27): read the labels without their lower timeframe CSVs (labels made
    before the backfill added lower data to ``data/labels``). New reports use the lower data.
    ``shown_dir`` (P27): the set's name in the text instead of ``directory``, so a pinned label
    snapshot (``data/labels_snapshots/<phase>``) reproduces a report made from ``data/labels``.
    ``inner`` (P32.3, ``--inner``): legs with a primary inner count are judged by it (label
    format v2.3) and a table lists them. Off by default: the phase reports were made with the
    engine-only audit and reproduce unchanged (P32 human decision 4).
    ``strict`` (P35, ``--strict``): the engine verifies the legs (R-FRC-3/4/5), as in every
    report made before P35; the text is theirs byte for byte, so its command line does not show
    the flag. By default the user is trusted: inner counts are always read (``inner`` has no
    effect) and the R-FRC-3 cause sections are left out.
    ``wave_ends=False`` (P47, ``--no-wave-ends``): the engine without R-UC-5, as in every report
    made before P47; like ``strict`` it is not shown in the text.
    """
    if phase not in REPORT_PHASES:
        raise ValueError(f"phase must be one of {REPORT_PHASES}, got {phase!r}")
    gold = discover_without_lower(directory) if ignore_lower else discover_label_set(directory)
    audits = audit_gold_set(gold, inner=inner, strict=strict)
    # P19.6: analyses shared within the process
    cache = shared_comparison_cache(wave_ends=wave_ends)
    rows = compare_gold_set(gold, cache=cache)
    p28 = phase == "P28"
    p19 = phase == "P19" or p28  # P28 is the P19 report plus the P28 additions
    p18 = phase == "P18" or p19  # P19 is the P18 report plus the P19 additions
    shown = shown_dir or _display(directory)
    intro = (
        "Üretim (yeniden üretilebilir, elle düzenlenmez):\n\n"
        "```\n.venv312/Scripts/python.exe scripts/gold_report.py "
        f"--phase {phase}{' --inner' if inner else ''} "
        f"--out docs/quality/{phase}_gold_report.md\n```\n\n"
        f"Altın küme: `{shown}` (biçim: `docs/contracts/label_format.md`, "
        "schema_version 1 ve 2; v1 içe aktarımda v2'ye dönüştürülür). Kural belgesi "
        "değiştirilmedi; tablolar yalnızca raporlar."
    )
    if not strict:
        intro += "\n\n" + TRUST_TEXT
    if p18:
        intro += "\n\n" + P18_ADDITIONS
    summary = render_summary(gold, audits, rows, strict=strict)
    p19_sections: list[str] = []
    cause_section = [
        "### R-FRC-3 nedenleri (P18.5)",
        (
            "Doğrulanamayan her bacak tek bir nedene ayrılır (yalnızca raporlama; kural "
            "değişmedi). Öncelik: alt sayım arandıysa (c); aranmadıysa ve R-PIV-6 engeli "
            "varsa (b); en ince ölçeğe kadar atomikse (a); kalanlar 'diğer'."
        ),
        render_frc3_cause_table(audits),
    ]
    if p19:
        intro += "\n\n" + P19_ADDITIONS
        scales = label_scales(gold)
        label_audits = audit_gold_set_at_scales(
            gold, {k: s.n for k, s in scales.items()}, inner=inner, strict=strict
        )
        label_rows = compare_gold_set_at_label_scale(gold, scales, cache=cache)
        resolved = count_resolutions(gold, scales)
        summary += "\n" + render_p19_summary(
            scales, label_audits, label_rows, resolved, strict=strict
        )
        p19_sections = [
            "## P19.2 — Etiket-uyumlu N: oto N ve N_label yan yana",
            P19_LABEL_SCALE_TEXT,
            render_label_scale_table(audits, scales, label_audits, label_rows),
            "## P19.3 — Çözünürlük göstergesi",
            P19_RESOLUTION_TEXT,
            render_resolution_table(gold, scales, resolved),
        ]
        cause_section = [
            "### R-FRC-3 nedenleri: oto N ve N_label (P19.5)",
            (
                "Doğrulanamayan her bacak tek bir nedene ayrılır (P18.5; yalnızca raporlama, "
                "kural değişmedi). Öncelik: alt sayım arandıysa (c); aranmadıysa ve R-PIV-6 "
                "engeli varsa (b); en ince ölçeğe kadar atomikse (a); kalanlar 'diğer'. "
                "N_label sütunu yalnızca N_label'ı olan sayımları içerir; aynı sayımların oto N "
                "değerleri ayrı sütundadır."
            ),
            render_frc3_cause_comparison(audits, label_audits),
        ]
    if p28:
        intro += "\n\n" + P28_ADDITIONS
        outcomes = [
            "### Bacak sonuçları (oto N, tüm etiketler)",
            render_leg_outcome_table(gold, audits),
        ]
        p19_sections += (
            [
                "## P28.2 — Alt veride de doğrulanmayan bacaklar (R-FRC-5)",
                P28_LOWER_TEXT,
                *outcomes,
                "### (d) bacakları: alt ölçek bazında neden",
                render_lower_unverified_table(audits),
            ]
            if strict
            else outcomes
        )
    if not strict:
        cause_section = []  # no leg was searched: there is no cause to list
    import_section = (
        [
            "## P18.3 — İçe aktarım (schema_version 1 ve 2)",
            (
                "v1 dosyaları sözleşmenin 'v1 → v2 farkları' bölümüne göre v2'ye dönüştürülür: "
                "derece metni listedeki bir adla eşleşmezse null (LBL-V1-DEGREE), "
                "`leading_diagonal` / `ending_diagonal` → `diagonal` (LBL-V1-DIAGONAL). "
                "Uyarılar içe aktarımı engellemez."
            ),
            render_import_table(
                gold, header=P28_IMPORT_WARNINGS_HEADER if p28 else IMPORT_WARNINGS_HEADER
            ),
        ]
        if p18
        else []
    )
    parts = [
        f"# {phase} — Altın etiket kümesi raporu",
        intro,
        "## Özet",
        summary,
        "## Altın küme",
        render_gold_set_table(gold),
        *import_section,
        *p19_sections,
        "## P17.3 — İnsan sayımlarının kural denetimi",
        (
            "Her altın sayım kendi mumlarında, aracın gördüğü ölçeklerde (R-PIV-5 oto N; sayım "
            "ölçekleri N, 2N, 4N ve R-FRC-4 doğrulama ölçekleri N/2, N/4) denetlenir. Sayım, tüm "
            "pivotlarını taşıyan en kaba ölçekte mevcut doğrulayıcılarla ve fraktal denetimle "
            "(her bacak için R-FRC-3, R-FRC-4 inişi; tüm bacaklar doğrulanırsa `check_wave_fractal`) "
            "değerlendirilir. Bir el pivotu hiçbir ölçekte pivot değilse düzeltilmez (R-DEC-3); "
            "sayım o zaman fiyat kurallarıyla ve bacak doğrulamasıyla raporlanır. 'Yalnız fiyat "
            "kuralları' sütunu yapı doğrulayıcısını el pivotlarının fiyatlarıyla, alt yapıdan "
            "bağımsız uygular."
        )
        if strict
        else TRUST_AUDIT_TEXT,
        "### Özet tablo",
        render_audit_table(audits),
        "### Bacaklar (R-FRC-3/4)" if strict else "### Bacaklar",
        render_leg_table(audits),
        *(
            [
                "### Bacak kaynağı: iç sayımlar (P32.3)",
                INNER_LEG_TEXT if strict else TRUST_INNER_LEG_TEXT,
                render_inner_leg_table(audits),
            ]
            if inner or not strict
            else []
        ),
        *cause_section,
        "### El pivotlarının ölçeklerdeki karşılığı",
        render_pivot_table(audits),
        "## P17.4 — Araçla karşılaştırma",
        (
            "P18.4 (insan kararı): esas sonuç `full` (tüm CSV), `recent` ikincil sütundur. Analiz "
            "`/analyze` ile aynıdır (derinlik 2) ama tüm geçerli sayımlar "
            "sıralanır (`/analyze` en fazla 10 döndürür). Birebir: aynı kök yapı ve tüm pivot "
            f"barları aynı. ±{BAR_TOLERANCE} bar: aynı kök yapı, aynı pivot adedi, her pivot en "
            f"fazla {BAR_TOLERANCE} bar farklı. Sıra, eşleşen en iyi sayımın sırasıdır. Eşleşme "
            "yoksa en yakın sayım ve bar farkları (araç − insan); hiç geçerli sayım yoksa en "
            "yakın reddedilen aday (P13.2 yakın-ıska araması) ve tüm ihlalleri verilir. "
            "tie_group, end_provisional ve en yakın sütunu full sonucuna aittir."
        ),
        render_compare_table(rows),
        "### Alt sayımlar (P18.4)",
        (
            "`parent_id` dolu her altın sayım, kök olarak karşılaştırılmasının yanında aracın "
            "ağacında da aranır: aynı üst bacağın (`parent_label`) alt yapısı, yani o etiketi "
            f"taşıyan, uçları üst bacağın uçlarına ±{BAR_TOLERANCE} bar içinde olan kök olmayan "
            "düğüm (her derinlikte). Birebir / ±2 bar ölçütleri kökteki gibidir; sıra, düğümü "
            "içeren kök sayımın sırasıdır."
        ),
        render_sub_count_table(rows),
        "## P17.6 — `data/xrp_c_5m.csv`",
        render_xrp_section(root),
    ]
    return "\n\n".join(parts) + "\n"


REPORT_NAME_RE = re.compile(r"^(P\d+)_gold_report\.md$")
APPROVED_RE = re.compile(r"^APPROVED:\s*(P\d+)\s*$")
DEFAULT_PROGRESS = ROOT / "PROGRESS.md"


def approved_phases(progress: Path) -> frozenset[str]:
    """Phases with an ``APPROVED: Pn`` line in ``progress`` (empty if the file is absent)."""
    if not progress.is_file():
        return frozenset()
    lines = progress.read_text(encoding="utf-8").splitlines()
    return frozenset(m.group(1) for line in lines if (m := APPROVED_RE.match(line.strip())))


def output_refusal(out: Path, phase: str, approved: frozenset[str]) -> str | None:
    """Why ``--phase phase --out out`` must not be written (P19.1), or ``None`` if it may.

    A file named ``<Pn>_gold_report.md`` belongs to phase Pn: another phase never writes it,
    and once Pn is approved its existing report is history and is not overwritten.
    """
    m = REPORT_NAME_RE.match(out.name)
    if m is None:
        return None
    owner = m.group(1)
    if owner != phase:
        return f"{out} is the {owner} report; --phase {phase} writes {phase}_gold_report.md"
    if phase in approved and out.exists():
        return f"{out} is the report of approved phase {phase} (history); not overwritten"
    return None


def main(argv: Sequence[str] | None = None) -> int:
    """Print (or write) the gold report of one phase (``--phase`` is required)."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--phase", choices=REPORT_PHASES, required=True)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--progress", type=Path, default=DEFAULT_PROGRESS)
    parser.add_argument(
        "--ignore-lower",
        action="store_true",
        help="read the labels without their lower timeframe CSVs (reproduce older reports)",
    )
    parser.add_argument(
        "--inner",
        action="store_true",
        help="with --strict: judge legs with a primary inner count by it (P32.3); always on "
        "without --strict",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="the engine verifies the legs (R-FRC-3/4/5); reproduces the reports before P35",
    )
    parser.add_argument(
        "--no-wave-ends",
        action="store_true",
        help="the engine without R-UC-5; reproduces the reports before P47",
    )
    args = parser.parse_args(argv)
    if args.out is not None:
        refusal = output_refusal(args.out, args.phase, approved_phases(args.progress))
        if refusal is not None:
            sys.stderr.write(f"gold_report: refused: {refusal}\n")
            return 1
        if refuse_if_frozen(args.out, "gold_report"):
            return 1
    text = render_report(
        args.dir,
        phase=args.phase,
        ignore_lower=args.ignore_lower,
        inner=args.inner,
        strict=args.strict,
        wave_ends=not args.no_wave_ends,
    )
    if args.out is None:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp125x
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
