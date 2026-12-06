#!/usr/bin/env python3
"""P14 diagnosis report: why legs stay unverified, near misses, verified_ratio, ranking.

Usage:
    .venv312/Scripts/python.exe scripts/diagnosis_report.py [--csv PATH] [--out PATH]

Sections (real XRP 5m CSV: ``--csv``, ``ELLIOTTLENS_XRP_CSV`` or ``data/xrpusdt_5m.csv``):
    1. P14.1 recursive near-miss of every leg rejected by R-FRC-3 in the N=15 near misses
       (recent, and starting at the global top), scale by scale (R-FRC-4, R-PIV-6), plus a control leg ending at the leg's
       extreme pivot when its endpoint kinds contradict its direction.
    2. P14.2 N=15 recent near misses with the P13 search bound (24) and the new one (40),
       variants merged, time budget and truncated flag.
    3. P14.3 verified_ratio before (all legs) / after (attempted legs) for N=10 and N=15.
    4. P14.4 every N=10 recent count grouped by root range + structure; top 5 compared;
       why #1 is #1 (validity, coverage, score, deterministic tie-break).
Output is UTF-8 Markdown. ``--no-timings`` drops wall-clock values (deterministic output).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from elliottlens.api.models import AnalyzeRequest, CandleIn
from elliottlens.api.service import RECENT_SCALE_MULTIPLIERS, run_analysis
from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCVSeries
from elliottlens.parser import WaveNode, analyze_pivots
from elliottlens.parser.decision import ParseOutcome
from elliottlens.parser.near_miss import (
    MAX_NEAR_MISS_PIVOTS,
    NEAR_MISS_CLOCK_CEILING_S,
    NEAR_MISS_STEP_BUDGET,
    LegDiagnosis,
    LegScaleStatus,
    NearMiss,
    diagnose_leg,
    find_near_misses,
    search_near_misses,
)
from elliottlens.parser.schema import wave_node_from_dict, wave_node_to_dict
from elliottlens.pivots import Pivot, extract_multiscale_pivots
from elliottlens.pivots.multiscale import fine_verification_scales
from elliottlens.quality import verification_summary
from elliottlens.scoring import rank_counts
from elliottlens.scoring.ranking import RankedCount, RankingOutcome
from elliottlens.validators.types import WavePosition

DEFAULT_OUT = ROOT / "docs" / "quality" / "P14_diagnosis_report.md"
CSV_CANDIDATES = (ROOT / "data" / "xrpusdt_5m.csv",)
MAX_DEPTH = 2
LEG_DIAGNOSIS_N = 15

SECTION_HEADINGS: tuple[str, ...] = (
    "## 1) P14.1 Doğrulanamayan bacak teşhisi",
    "## 2) P14.2 Near-miss: tekilleştirme, arama sınırı 24 → 40, süre bütçesi",
    "## 3) P14.3 verified_ratio: bütçe dışı yapraklar paydadan çıktı",
    "## 4) P14.4 Sıralama incelemesi (N=10 recent)",
)
RANKING_N = 10
TOP_REVIEW = 5
RATIO_SCALES: tuple[int, ...] = (10, 15)
TOP_K = 10
# Legs reported in docs/gates/P13.md (N=15, scale 30, 5th leg of the best near misses).
P13_GATE_LEGS: tuple[tuple[int, int, int, str], ...] = ((30, 682, 876, "5"), (30, 385, 876, "5"))
P13_NEAR_MISS_PIVOTS = 24

_STATUS_TEXT: dict[LegScaleStatus, str] = {
    LegScaleStatus.SEARCHED: "alt sayım adayları denendi",
    LegScaleStatus.ATOMIC: "atomik (iç pivot yok) → bir alt ölçeğe inilir",
    LegScaleStatus.OUTSIDE_BAR: "R-PIV-6: aynı mumda tepe+dip, bu ölçekte doğrulanmaz",
    LegScaleStatus.MISSING_ENDPOINT: "bacak uçlarından biri bu ölçekte pivot değil",
    LegScaleStatus.DEPTH_BUDGET: "derinlik bütçesi bitti (max_depth), 3/5 alt bacak değil",
    LegScaleStatus.SEARCH_BOUND: "arama sınırı (MAX_NEAR_MISS_PIVOTS) aşıldı, taranmadı",
}


def _find_csv(arg: str | None) -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    candidates = [Path(p) for p in (arg, env) if p] + list(CSV_CANDIDATES)
    return next((p for p in candidates if p.is_file()), None)


def levels_for(
    series: OHLCVSeries, n: int
) -> tuple[tuple[int, ...], dict[int, tuple[Pivot, ...]]]:
    """Count scales (N, 2N, 4N; R-PIV-4 filter) and fine scales (R-FRC-4), as the API."""
    scales = tuple(n * m for m in RECENT_SCALE_MULTIPLIERS)
    hierarchy = extract_multiscale_pivots(series, scales, significance_filter=True)
    levels = {s: hierarchy.at_scale(s) for s in scales}
    fine_scales = fine_verification_scales(n)
    fine = extract_multiscale_pivots(series, (*fine_scales, n))
    levels.update({s: fine.at_scale(s) for s in fine_scales})
    return scales, levels


def _position(label: str) -> WavePosition | None:
    base = label[0] if label.startswith("X") else label
    try:
        return WavePosition(base)
    except ValueError:
        return None


def _rejected_legs(items: Sequence[NearMiss]) -> list[tuple[int, int, int, str]]:
    """Distinct (scale, start, end, label) legs rejected by R-FRC-3, in near-miss order."""
    seen: dict[tuple[int, int, int], str] = {}
    for item in items:
        for leg in item.legs:
            if not leg.verified:
                seen.setdefault((item.scale, leg.start_bar, leg.end_bar), leg.label)
    return [(s, a, b, label) for (s, a, b), label in seen.items()]


def _extreme_bar(pivots: Sequence[Pivot], diag: LegDiagnosis) -> int | None:
    """Most extreme opposite-kind pivot inside a leg whose end kind contradicts its move."""
    wanted = "L" if diag.direction == "down" else "H"
    inside = [p for p in pivots if diag.start_bar < p.index < diag.end_bar and p.kind == wanted]
    if not inside:
        return None
    pick = min if diag.direction == "down" else max
    return pick(inside, key=lambda p: (p.price, p.index)).index


def _diagnosis_lines(diag: LegDiagnosis, title: str) -> list[str]:
    arrow = "aşağı" if diag.direction == "down" else "yukarı"
    lines = [
        f"### {title} (ölçek {diag.scale})",
        "",
        (f"- yön: {arrow}; uç türleri yönle uyumlu: "
        f"{'evet' if diag.endpoints_match_direction else 'hayır'} "
        f"({diag.start_kind}→{diag.end_kind}, {arrow}); kalan derinlik: {diag.remaining_depth}"),
        "",
        "| ölçek | alt bacak | ayrıştırıcı bu ölçeği kullanır | durum | doğrulandı |",
        "|---|---|---|---|---|",
    ]
    for level in diag.levels:
        lines.append(
            f"| {level.scale} | {level.sub_leg_count if level.sub_leg_count is not None else '—'} "
            f"| {'evet' if level.used_by_parser else 'hayır'} | {_STATUS_TEXT[level.status]} "
            f"| {'evet' if level.verified else 'hayır'} |"
        )
    lines.append("")
    for level in diag.levels:
        if level.status is not LegScaleStatus.SEARCHED:
            continue
        lines.append(f"Ölçek {level.scale}, en iyi {len(level.candidates)} alt sayım adayı:")
        lines.append("")
        if not level.candidates:
            lines += [
                (f"(aday yok: {level.sub_leg_count} alt bacak ne 3/5'tir ne de 3/5 bacağa "
                "gruplanabilir)"),
                "",
            ]
            continue
        lines += [
            "| # | yapı | pivotlar | ihlal | ihlaller (kural @ alt bacak) |",
            "|---|---|---|---|---|",
        ]
        for i, item in enumerate(level.candidates, start=1):
            violations = "; ".join(
                f"{v.rule_id.value} @ {v.leg if v.leg is not None else 'tüm yapı'}"
                for v in item.violations
            ) or "—"
            lines.append(
                f"| {i} | {item.structure.value} | "
                f"{'-'.join(str(b) for b in item.pivot_indices)} | {item.violation_count} | "
                f"{violations} |"
            )
        lines.append("")
    return lines


def leg_diagnosis_section(series: OHLCVSeries, *, timings: bool) -> list[str]:
    """Section 1 (P14.1): unverified legs of the N=15 recent near misses, scale by scale."""
    n = LEG_DIAGNOSIS_N
    scales, levels = levels_for(series, n)
    started = time.perf_counter()
    recent = find_near_misses(levels, max_depth=MAX_DEPTH, count_scales=scales)
    top_bar = max(range(len(series)), key=lambda i: (series[i].high, -i))
    from_top = find_near_misses(
        levels, max_depth=MAX_DEPTH, count_scales=scales, start_bars=(top_bar,)
    )
    lines = [
        SECTION_HEADINGS[0],
        "",
        (f"N={n} near-miss adaylarında (recent ve global tepeden başlayan) R-FRC-3 ile elenen "
         "her bacak, kendi "
         "ölçeğinden en ince doğrulama ölçeğine kadar incelendi (R-FRC-4). Ayrıştırıcı bir "
         "bacağı, bacağın atomik olmadığı ilk ölçekte doğrular; daha ince ölçekler yalnızca "
         "açıklama içindir. Her ölçekte en iyi 3 alt sayım adayı tüm ihlalleriyle verilir. "
         f"Kök bacağın kalan derinliği max_depth − 1 = {MAX_DEPTH - 1}."),
        "",
    ]
    for title, items in (
        ("Recent near-miss adayları (API ile aynı, en iyi 3)", recent),
        (f"Global tepeden (bar {top_bar}) başlayan near-miss adayları (en iyi 3)", from_top),
    ):
        lines += [f"{title}:", ""]
        for i, item in enumerate(items, start=1):
            bad = ", ".join(
                f"{leg.label} ({leg.start_bar}→{leg.end_bar})"
                for leg in item.legs
                if not leg.verified
            )
            lines.append(
                f"{i}. {item.structure.value} {'-'.join(str(b) for b in item.pivot_indices)} "
                f"(ölçek {item.scale}) — doğrulanamayan: {bad or 'yok'}"
            )
        lines += [""] if items else ["(aday yok)", ""]
    pinned = [
        (scale, start, end, label)
        for scale, start, end, label in P13_GATE_LEGS
        if n == LEG_DIAGNOSIS_N
        and scale in levels
        and {start, end} <= {p.index for p in levels[scale]}
    ]
    if pinned:
        lines += [
            ("P13 kapı raporundaki 5. bacaklar (ölçek 30, near-miss arama sınırı 24 iken) ayrıca "
            "incelenir."),
            "",
        ]
    legs = list(dict.fromkeys([*pinned, *_rejected_legs((*from_top, *recent))]))
    if not legs:
        return [*lines, "(R-FRC-3 ile elenen bacak yok)", ""]
    for scale, start, end, label in legs:
        diag = diagnose_leg(
            levels,
            start_bar=start,
            end_bar=end,
            scale=scale,
            remaining_depth=MAX_DEPTH - 1,
            wave_position=_position(label),
        )
        lines += _diagnosis_lines(diag, f"Bacak {start}→{end}")
        extreme = None if diag.endpoints_match_direction else _extreme_bar(levels[scale], diag)
        if extreme is not None:
            control = diagnose_leg(
                levels,
                start_bar=start,
                end_bar=extreme,
                scale=scale,
                remaining_depth=MAX_DEPTH - 1,
                wave_position=_position(label),
            )
            lines += _diagnosis_lines(control, f"Kontrol: {start}→{extreme}")
    if timings:
        lines += [f"Süre: {time.perf_counter() - started:.1f} sn", ""]
    return lines


def near_miss_section(series: OHLCVSeries, *, timings: bool) -> list[str]:
    """Section 2 (P14.2): N=15 recent near misses with the P13 and the P14.2 search bound."""
    n = LEG_DIAGNOSIS_N
    scales, levels = levels_for(series, n)
    lines = [
        SECTION_HEADINGS[1],
        "",
        ("Aynı yapı + bar aralığına sahip adaylar (iç pivot varyantları) tek adayda birleştirilir; "
         "en az ihlalli olan kalır, `varyant` birleşen aday sayısıdır. Adım bütçesi "
         f"{NEAR_MISS_STEP_BUDGET} aday (deterministik, P15.5), saat güvenlik tavanı "
         f"{NEAR_MISS_CLOCK_CEILING_S:g} sn; aşılırsa kısmi sonuç ve `truncated: true` döner."),
        "",
        "| arama sınırı | truncated | # | yapı | ölçek | pivotlar | varyant | ihlaller |"
        + (" süre |" if timings else ""),
        "|---|---|---|---|---|---|---|---|" + ("---|" if timings else ""),
    ]
    for bound in (P13_NEAR_MISS_PIVOTS, MAX_NEAR_MISS_PIVOTS):
        started = time.perf_counter()
        result = search_near_misses(
            levels, max_depth=MAX_DEPTH, count_scales=scales, max_range_pivots=bound
        )
        seconds = time.perf_counter() - started
        if not result.candidates:
            lines.append(
                f"| {bound} | {'evet' if result.truncated else 'hayır'} | — | (aday yok) | | | | |"
                + (f" {seconds:.1f} sn |" if timings else "")
            )
        for i, item in enumerate(result.candidates, start=1):
            violations = "; ".join(
                f"{v.rule_id.value} @ {v.leg if v.leg is not None else 'tüm yapı'}"
                for v in item.violations
            )
            lines.append(
                f"| {bound} | {'evet' if result.truncated else 'hayır'} | {i} | "
                f"{item.structure.value} | {item.scale} | "
                f"{'-'.join(str(b) for b in item.pivot_indices)} | {item.variant_count} | "
                f"{violations} |" + (f" {seconds:.1f} sn |" if timings else "")
            )
    lines.append("")
    return lines


def _request(series: OHLCVSeries, n: int) -> AnalyzeRequest:
    return AnalyzeRequest(
        candles=[
            CandleIn(
                timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
                volume=c.volume,
            )
            for c in series
        ],
        pivot_scale=n,
        analysis_mode="recent",
        check_gaps=False,
        top_k=TOP_K,
        max_depth=MAX_DEPTH,
    )


def _ratio_cell(verified: int, denominator: int) -> str:
    return f"{verified}/{denominator} = {verified / denominator:.2f}" if denominator else "—"


def verified_ratio_section(series: OHLCVSeries) -> list[str]:
    """Section 3 (P14.3): verified_ratio before (all legs) and after (attempted legs)."""
    lines = [
        SECTION_HEADINGS[2],
        "",
        ("Önce (P11.4): doğrulanmış / tüm bacaklar. Sonra (P14.3): doğrulanmış / denenen "
         "bacaklar; iç pivotu hâlâ bir ölçekte bulunan (R-PIV-6 engeli olmadan) ama ağacın "
         "derinlik bütçesinde (max_depth) hiç denenmemiş yapraklar `out_of_budget` olarak "
         "ayrı sayılır. `doğrulanamadı` = denenip başarısız (R-FRC-4 taban derece veya "
         "R-PIV-6). `recent`, max_depth=2, ilk 10 sayım."),
        "",
        ("| N | sıra | #1 yapı / aralık | önce | out_of_budget | doğrulanamadı | sonra "
        "| derinlik (doğrulanmış/toplam, bütçe dışı) |"),
        "|---|---|---|---|---|---|---|---|",
    ]
    for n in RATIO_SCALES:
        response = run_analysis(_request(series, n))
        _, levels = levels_for(series, n)
        if not response.ranked_counts:
            lines.append(f"| {n} | — | sayım yok | — | — | — | — | — |")
            continue
        for item in response.ranked_counts[:1]:
            tree = wave_node_from_dict(item.tree)
            summary = verification_summary(tree, levels)
            assert summary.ratio == item.verified_ratio  # same definition as the API
            oob = dict(summary.out_of_budget_by_degree)
            depths = "; ".join(f"d{d}: {v}/{t}, {oob.get(d, 0)}" for d, v, t in summary.by_degree)
            lines.append(
                f"| {n} | {item.rank} | {tree.structure.value} "
                f"{tree.start_pivot_index}–{tree.end_pivot_index} | "
                f"{_ratio_cell(summary.verified_legs, summary.total_legs)} | "
                f"{summary.out_of_budget_legs} | {summary.failed_legs} | "
                f"{_ratio_cell(summary.verified_legs, summary.total_legs - summary.out_of_budget_legs)}"
                f" | {depths} |"
            )
        ratios_before = [
            verification_summary(wave_node_from_dict(rc.tree)).ratio
            for rc in response.ranked_counts
        ]
        ratios_after = [rc.verified_ratio for rc in response.ranked_counts]
        lines.append(
            f"| {n} | ilk {len(ratios_after)} ort. | — | {sum(ratios_before) / len(ratios_before):.2f} "
            f"| {sum(rc.out_of_budget for rc in response.ranked_counts) / len(ratios_after):.1f} "
            f"| — | {sum(ratios_after) / len(ratios_after):.2f} | — |"
        )
    lines.append("")
    return lines


def rank_all_counts(series: OHLCVSeries, n: int) -> RankingOutcome:
    """Every valid recent count ranked exactly like the API (before deepening, R-DEC-5/6)."""
    scales, levels = levels_for(series, n)
    fine = sorted(s for s in levels if s < n)
    counts: dict[str, WaveNode] = {}
    for position, scale in enumerate(scales):
        outcome = analyze_pivots(
            levels[scale],
            mode="recent",
            max_depth=MAX_DEPTH,
            sub_scales=(
                *(levels[s] for s in reversed(scales[:position])),
                *(levels[s] for s in reversed(fine)),
            ),
        )
        for count in outcome.counts:
            counts.setdefault(json.dumps(wave_node_to_dict(count), sort_keys=True), count)
    if not counts:
        return rank_counts(
            ParseOutcome("corrective_or_uncertain", (), "düzeltici/belirsiz", False), ()
        )
    hierarchy = extract_multiscale_pivots(series, scales, significance_filter=True)
    return rank_counts(
        ParseOutcome("counted", tuple(counts.values()), None, False),
        hierarchy.highest_scale_pivots(),
        top_k=len(counts),
        candles=series.candles,
        last_pivot_bars=frozenset(levels[s][-1].index for s in scales if levels[s]),
    )


def _children_text(node: WaveNode) -> str:
    return ", ".join(f"{c.label}: {c.structure.value}" for c in node.children)


def _difference(item: RankedCount, top: RankedCount) -> str:
    if item.rank == top.rank:
        return "—"
    a, b = item.count, top.count
    parts: list[str] = []
    if a.structure is not b.structure:
        parts.append(f"kök yapı {a.structure.value} (≠ {b.structure.value})")
    if a.pivot_indices != b.pivot_indices:
        if len(a.pivot_indices) == len(b.pivot_indices):
            moved = [f"{y}→{x}" for x, y in zip(a.pivot_indices, b.pivot_indices) if x != y]
            parts.append("pivot " + ", ".join(moved))
        else:
            parts.append(f"pivotlar {'-'.join(map(str, a.pivot_indices))}")
    if [c.structure for c in a.children] != [c.structure for c in b.children] and len(
        a.children
    ) == len(b.children):
        changed = [
            f"{x.label}: {y.structure.value}→{x.structure.value}"
            for x, y in zip(a.children, b.children)
            if x.structure is not y.structure
        ]
        parts.append("alt yapı " + ", ".join(changed))
    delta = item.score_breakdown.total - top.score_breakdown.total
    parts.append("puan aynı" if abs(delta) < 1e-12 else f"puan {delta:+.4f}")
    return "; ".join(parts)


def ranking_section(series: OHLCVSeries) -> list[str]:
    """Section 4 (P14.4): group every N=10 recent count, compare the top 5, explain #1."""
    ranking = rank_all_counts(series, RANKING_N)
    ranked = ranking.ranked_counts
    lines = [
        SECTION_HEADINGS[3],
        "",
        ("Sıralama anahtarı (R-DEC-5, R-DEC-6, P5.5): 1) son fiyatla geçersizleşmemiş olan önce, "
         "2) kapsam (bar) büyük olan önce, 3) puan (toplam, sonra Fibonacci, alternasyon, süre), "
         "4) eşitlikte deterministik yapı anahtarı (kök yapı önceliği, pivotlar, alt yapılar). "
         "Tüm sayımlar ihlalsizdir: geçersiz aday sayım listesine hiç girmez (R-DEC-2)."),
        "",
    ]
    if not ranked:
        return [*lines, "(geçerli sayım yok)", ""]
    groups: dict[tuple[int, int, str], list[RankedCount]] = {}
    for item in ranked:
        c = item.count
        groups.setdefault((c.start_pivot_index, c.end_pivot_index, c.structure.value), []).append(
            item
        )
    lines += [
        f"Toplam {len(ranked)} sayım, kök aralığı + yapıya göre {len(groups)} grup.",
        "",
        ("| grup | kök aralığı | yapı | sayım | en iyi sıra | kapsam (bar) | en iyi puan "
        "| R-DEC-5 geçersiz |"),
        "|---|---|---|---|---|---|---|---|",
    ]
    for i, ((start, end, structure), items) in enumerate(groups.items(), start=1):
        best = items[0]
        lines.append(
            f"| {i} | {start}–{end} | {structure} | {len(items)} | {best.rank} | {end - start} "
            f"| {best.score_breakdown.total:.4f} | "
            f"{sum(item.invalidated_by_price for item in items)} |"
        )
    top = ranked[0]
    lines += [
        "",
        "### İlk 5 sayım",
        "",
        ("| sıra | yapı | pivotlar | kapsam | geçersiz | puan | fib | alt | süre | alt yapılar "
        "| #1'den farkı |"),
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for item in ranked[:TOP_REVIEW]:
        b = item.score_breakdown
        c = item.count
        lines.append(
            f"| {item.rank} | {c.structure.value} | {'-'.join(map(str, c.pivot_indices))} | "
            f"{c.end_pivot_index - c.start_pivot_index} | "
            f"{'evet' if item.invalidated_by_price else 'hayır'} | {b.total:.4f} | "
            f"{b.fibonacci:.4f} | {b.alternation:.4f} | {b.time_ratio:.4f} | "
            f"{_children_text(c)} | {_difference(item, top)} |"
        )
    top_cov = top.count.end_pivot_index - top.count.start_pivot_index
    same_cov = [r for r in ranked if r.count.end_pivot_index - r.count.start_pivot_index == top_cov]
    tied = [
        r
        for r in same_cov
        if r.invalidated_by_price == top.invalidated_by_price
        and abs(r.score_breakdown.total - top.score_breakdown.total) < 1e-12
        and abs(r.score_breakdown.fibonacci - top.score_breakdown.fibonacci) < 1e-12
        and abs(r.score_breakdown.alternation - top.score_breakdown.alternation) < 1e-12
        and abs(r.score_breakdown.time_ratio - top.score_breakdown.time_ratio) < 1e-12
    ]
    best_score = max(ranked, key=lambda r: r.score_breakdown.total)
    invalidated = sum(r.invalidated_by_price for r in ranked)
    lines += [
        "",
        "### #1 neden #1?",
        "",
        (f"- İhlalsizlik: {len(ranked)} sayımın tümü geçerli; son fiyatla geçersizleşen "
         f"(R-DEC-5) {invalidated} sayım var, #1 "
         f"{'geçersizleşmiş' if top.invalidated_by_price else 'geçersizleşmemiş'}."),
        (f"- Kapsam (R-DEC-6): #1 {top.count.start_pivot_index}–{top.count.end_pivot_index} "
         f"= {top_cov} bar, en geniş kapsam. Aynı kapsamda {len(same_cov)} sayım var."),
        (f"- Puan: bu {len(same_cov)} sayım içinde #1'in puanı {top.score_breakdown.total:.4f}; "
         f"tüm puan bileşenleri #1 ile birebir aynı olan {len(tied)} sayım var "
         f"(sıra {', '.join(str(r.rank) for r in tied)}). Bunların arasındaki sıra yönergelerden "
         "değil, deterministik yapı anahtarından gelir."),
        (f"- Karşılaştırma: tüm listedeki en yüksek puan {best_score.score_breakdown.total:.4f} "
         f"(sıra {best_score.rank}, {best_score.count.structure.value} "
         f"{best_score.count.start_pivot_index}–{best_score.count.end_pivot_index}, "
         f"{best_score.count.end_pivot_index - best_score.count.start_pivot_index} bar); kapsam "
         "puandan önce geldiği için daha aşağıda."),
        "",
    ]
    return lines


# --- P15.6: tied counts, wave 4 / wave 1 overlap and 1-3 / 2-4 trend lines (measurement) ------

RULES_DOC = ROOT / "docs" / "elliott_rules.md"
TIE_REVIEW = 4
TIE_RULE_IDS: tuple[str, ...] = ("R-IMP-3", "R-DIA-1", "R-DIA-2", "R-DIA-3")


class FiveWaveGeometry(NamedTuple):
    """Wave 4 vs wave 1 territory and the 1-3 / 2-4 trend lines of a 5-wave count.

    ``overlap`` > 0 means wave 4's end enters wave 1's price territory by that much
    (pivot wicks, R-MEAS-1); ``lines`` compares the gap of the two lines at the end of wave 1
    and at the end of wave 5: ``"daralıyor"`` (converging), ``"genişliyor"`` (expanding) or
    ``"paralel"``.
    """

    direction: str
    wave4_enters_wave1: bool
    overlap: float
    slope_13: float
    slope_24: float
    gap_start: float
    gap_end: float
    lines: str


def five_wave_geometry(bars: Sequence[int], prices: Sequence[float]) -> FiveWaveGeometry:
    """Measure a 5-wave count from its six boundary bars and prices (no rule applied)."""
    up = prices[5] > prices[0]
    overlap = (prices[1] - prices[4]) if up else (prices[4] - prices[1])

    def _line(i: int, j: int) -> tuple[float, float]:
        slope = (prices[j] - prices[i]) / (bars[j] - bars[i])
        return slope, prices[i] - slope * bars[i]

    s13, c13 = _line(1, 3)
    s24, c24 = _line(2, 4)
    gap_start = abs((s13 * bars[1] + c13) - (s24 * bars[1] + c24))
    gap_end = abs((s13 * bars[5] + c13) - (s24 * bars[5] + c24))
    lines = (
        "daralıyor" if gap_end < gap_start else "genişliyor" if gap_end > gap_start else "paralel"
    )
    return FiveWaveGeometry(
        direction="up" if up else "down",
        wave4_enters_wave1=overlap > 0,
        overlap=overlap,
        slope_13=s13,
        slope_24=s24,
        gap_start=gap_start,
        gap_end=gap_end,
        lines=lines,
    )


def rule_quotes(rule_ids: Sequence[str]) -> list[str]:
    """Verbatim lines of ``rule_ids`` from docs/elliott_rules.md (quoted, never edited)."""
    lines = RULES_DOC.read_text(encoding="utf-8").splitlines()
    return [
        f"> {line.removeprefix('- ')}"
        for rule_id in rule_ids
        for line in lines
        if line.startswith(f"- **{rule_id}**")
    ]


def tie_geometry_section(series: OHLCVSeries) -> list[str]:
    """P15.6: N=10 #1-#4 tie groups, wave 4 / wave 1 overlap and trend lines, R-DIA quote."""
    ranking = rank_all_counts(series, RANKING_N)
    _, levels = levels_for(series, RANKING_N)
    by_bar: dict[int, Pivot] = {}
    for scale in sorted(levels):
        by_bar.update({p.index: p for p in levels[scale]})
    lines = [
        (
            "| sıra | tie_group | yapı | pivotlar | 1. dalga alt yapısı | 4→1 alanı | örtüşme "
            "| 1-3 eğim | 2-4 eğim | aralık (1. sonu → 5. sonu) | çizgiler |"
        ),
        "|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for item in ranking.ranked_counts[:TIE_REVIEW]:
        node = item.count
        bars = node.pivot_indices
        if len(bars) != 6:
            continue
        g = five_wave_geometry(bars, [by_bar[b].price for b in bars])
        lines.append(
            f"| {item.rank} | {item.tie_group if item.tie_group is not None else '—'} | "
            f"{node.structure.value} | {'-'.join(str(b) for b in bars)} | "
            f"{node.children[0].structure.value} | "
            f"{'giriyor' if g.wave4_enters_wave1 else 'hayır'} | {g.overlap:+.4f} | "
            f"{g.slope_13:.3e} | {g.slope_24:.3e} | {g.gap_start:.4f} → {g.gap_end:.4f} | "
            f"{g.lines} |"
        )
    lines += ["", "Kural belgesinden alıntı (değiştirilmedi):", "", *rule_quotes(TIE_RULE_IDS), ""]
    return lines


def build_report(csv_path: Path | None, *, timings: bool = True) -> str:
    """Return the full Markdown report (or a note when no CSV is available)."""
    lines = ["# P14 Teşhis raporu", ""]
    if csv_path is None:
        lines += ["Gerçek XRP CSV bulunamadı (`data/xrpusdt_5m.csv` veya ELLIOTTLENS_XRP_CSV).", ""]
        return "\n".join(lines)
    series = load_csv(csv_path)
    lines += [
        (f"Veri: `{csv_path.name}`, {len(series)} mum. Üretim: "
        "`.venv312/Scripts/python.exe scripts/diagnosis_report.py`."),
        "",
    ]
    lines += leg_diagnosis_section(series, timings=timings)
    lines += near_miss_section(series, timings=timings)
    lines += verified_ratio_section(series)
    lines += ranking_section(series)
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=None)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--no-timings", action="store_true")
    args = parser.parse_args(argv)
    report = build_report(_find_csv(args.csv), timings=not args.no_timings)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    sys.stdout.buffer.write(f"wrote {out}\n".encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
