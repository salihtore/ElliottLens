#!/usr/bin/env python3
"""P13.3 coverage experiment report (R-FRC-4 fine verification, near misses, global top).

Usage:
    .venv312/Scripts/python.exe scripts/coverage_report.py [--csv PATH] [--out PATH]

Sections (real XRP 5m CSV: ``--csv``, ``ELLIOTTLENS_XRP_CSV`` or ``data/xrpusdt_5m.csv``):
    1. Before/after fine verification (P13.1) for N=10 and N=15.
    2. Global top (highest wick) -> last pivot: valid counts, #1 coverage, near misses.
    3. Fractal proof of the new #1 count: every node's ``check_wave_fractal`` and own-leg
       invalidation result.
    4. Near misses of the recent analysis when no valid count exists.
Output is UTF-8 Markdown. ``--no-timings`` drops wall-clock columns (deterministic output).
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from collections.abc import Iterator, Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, CandleIn
from elliottlens.api.service import RECENT_SCALE_MULTIPLIERS, run_analysis
from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCVSeries
from elliottlens.parser import WaveNode, analyze_pivots, wave_node_to_wave
from elliottlens.parser.invalidation import invalidation_breached_by_own_legs
from elliottlens.parser.near_miss import NearMiss, find_near_misses
from elliottlens.parser.schema import wave_node_from_dict
from elliottlens.pivots import Pivot, extract_multiscale_pivots
from elliottlens.pivots.multiscale import fine_verification_scales
from elliottlens.quality import verification_summary
from elliottlens.scoring import rank_counts
from elliottlens.validators import check_wave_fractal

DEFAULT_OUT = ROOT / "docs" / "quality" / "P13_coverage_report.md"
CSV_CANDIDATES = (ROOT / "data" / "xrpusdt_5m.csv",)
SCALES_UNDER_TEST: tuple[int, ...] = (10, 15)
MAX_DEPTH = 2
TOP_K = 10


def _find_csv(arg: str | None) -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    candidates = [Path(p) for p in (arg, env) if p] + list(CSV_CANDIDATES)
    return next((p for p in candidates if p.is_file()), None)


def _request(series: OHLCVSeries, n: int, mode: str = "recent") -> AnalyzeRequest:
    return AnalyzeRequest(
        candles=[
            CandleIn(
                timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
                volume=c.volume,
            )
            for c in series
        ],
        pivot_scale=n,
        analysis_mode=mode,  # type: ignore[arg-type]
        check_gaps=False,
        top_k=TOP_K,
        max_depth=MAX_DEPTH,
    )


def _timed(series: OHLCVSeries, n: int, *, fine: bool) -> tuple[AnalyzeResponse, float]:
    start = time.perf_counter()
    response = run_analysis(_request(series, n), fine_verification=fine)
    return response, time.perf_counter() - start


def _walk(node: WaveNode, depth: int = 0) -> Iterator[tuple[WaveNode, int]]:
    yield node, depth
    for child in node.children:
        yield from _walk(child, depth + 1)


def _top_text(response: AnalyzeResponse) -> str:
    if not response.ranked_counts:
        return "—"
    tree = response.ranked_counts[0].tree
    start, end = tree["start_pivot_index"], tree["end_pivot_index"]
    return f"{tree['structure']} {start}–{end} ({end - start} bar)"


def _ratio_text(response: AnalyzeResponse) -> str:
    if not response.ranked_counts:
        return "—"
    summary = verification_summary(wave_node_from_dict(response.ranked_counts[0].tree))
    depths = "; ".join(f"d{d}: {v}/{t}" for d, v, t in summary.by_degree)
    return f"{summary.verified_legs}/{summary.total_legs} = {summary.ratio:.2f} ({depths})"


def comparison_section(series: OHLCVSeries, *, timings: bool) -> list[str]:
    """Section 1: P13.1 before/after table for N=10 and N=15."""
    lines = [
        "## 1) İnce doğrulama (P13.1) öncesi / sonrası",
        "",
        ("Sayım seviyeleri (N, 2N, 4N) ve pivotları iki koşuda birebir aynıdır; ince ölçekler "
        "(R-FRC-4: N/2, N/4, en az 2) yalnızca bacak doğrulamasında kullanılır."),
        "",
        "| N | koşu | sayım ölçeği pivotları | ince ölçek pivotları | geçerli sayım | #1 yapı / kapsam "
        "| #1 verified_ratio (derinlik) |" + (" süre |" if timings else ""),
        "|---|---|---|---|---|---|---|" + ("---|" if timings else ""),
    ]
    for n in SCALES_UNDER_TEST:
        fine_scales = fine_verification_scales(n)
        fine_levels = extract_multiscale_pivots(series, (*fine_scales, n))
        fine_text = ", ".join(f"{s}: {len(fine_levels.at_scale(s))}" for s in fine_scales)
        for fine in (False, True):
            response, seconds = _timed(series, n, fine=fine)
            scales = ", ".join(
                f"{k}: {v}" for k, v in response.diagnostics.pivot_counts_by_scale.items()
            )
            lines.append(
                f"| {n} | {'sonra' if fine else 'önce'} | {scales} | "
                f"{fine_text if fine else '—'} | {response.total_valid_counts} | "
                f"{_top_text(response)} | {_ratio_text(response)} |"
                + (f" {seconds:.1f} sn |" if timings else "")
            )
    lines.append("")
    return lines


def _levels(series: OHLCVSeries, n: int) -> tuple[tuple[int, ...], dict[int, tuple[Pivot, ...]]]:
    scales = tuple(n * m for m in RECENT_SCALE_MULTIPLIERS)
    hierarchy = extract_multiscale_pivots(series, scales, significance_filter=True)
    levels = {s: hierarchy.at_scale(s) for s in scales}
    fine_scales = fine_verification_scales(n)
    fine = extract_multiscale_pivots(series, (*fine_scales, n))
    levels.update({s: fine.at_scale(s) for s in fine_scales})
    return scales, levels


def _near_miss_rows(items: Sequence[NearMiss]) -> list[str]:
    if not items:
        return ["(aday yok)"]
    rows = ["| # | yapı | ölçek | pivotlar | ihlal | ihlaller (kural @ bacak) |", "|---|---|---|---|---|---|"]
    for i, item in enumerate(items, start=1):
        violations = "; ".join(
            f"{v.rule_id.value} @ {v.leg if v.leg is not None else 'tüm yapı'}"
            for v in item.violations
        )
        rows.append(
            f"| {i} | {item.structure.value} | {item.scale} | "
            f"{'-'.join(str(b) for b in item.pivot_indices)} | {item.violation_count} | "
            f"{violations} |"
        )
    return rows


def global_top_section(series: OHLCVSeries) -> list[str]:
    """Section 2: global top -> last pivot of every count scale where it is a pivot."""
    top_bar = max(range(len(series)), key=lambda i: (series[i].high, -i))
    lines = [
        f"## 2) Global tepe (bar {top_bar}, high {series[top_bar].high}) → son pivot",
        "",
        ("Her sayım ölçeğinde, tepe bu ölçeğin pivotuysa, tepeden ölçeğin son pivotuna kadar olan "
        "aralık `full` modda (ince doğrulama açık) ayrıştırıldı."),
        "",
        "| N | ölçek | aralık | pivot | geçerli sayım | #1 yapı / kapsam |",
        "|---|---|---|---|---|---|",
    ]
    near: dict[int, tuple[NearMiss, ...]] = {}
    for n in SCALES_UNDER_TEST:
        scales, levels = _levels(series, n)
        for scale in scales:
            pivots = levels[scale]
            positions = [i for i, p in enumerate(pivots) if p.index == top_bar]
            if not positions:
                lines.append(f"| {n} | {scale} | tepe bu ölçekte pivot değil | — | — | — |")
                continue
            span = pivots[positions[0] :]
            finer = tuple(levels[s] for s in sorted(levels, reverse=True) if s < scale)
            outcome = analyze_pivots(span, mode="full", max_depth=MAX_DEPTH, sub_scales=finer)
            # Same ordering as the API (R-DEC-5, then coverage, then score; R-DEC-6).
            by_bar = {p.index: p for s in sorted(levels) for p in levels[s]}
            by_bar.update({p.index: p for p in span})
            ranked = rank_counts(
                outcome, tuple(by_bar[b] for b in sorted(by_bar)), top_k=1,
                candles=series.candles,
            ).ranked_counts
            top = (
                f"{ranked[0].count.structure.value} "
                f"{ranked[0].count.start_pivot_index}–{ranked[0].count.end_pivot_index}"
                if ranked
                else "—"
            )
            lines.append(
                f"| {n} | {scale} | {top_bar}–{span[-1].index} | {len(span)} | "
                f"{len(outcome.counts)} | {top} |"
            )
        near[n] = find_near_misses(
            levels, max_depth=MAX_DEPTH, count_scales=scales, start_bars=(top_bar,)
        )
    lines.append("")
    for n in SCALES_UNDER_TEST:
        lines += [
            f"### Bar {top_bar} near-miss (N={n}; tepeden başlayan, ihlali olan en iyi 3 aday)",
            "",
            *_near_miss_rows(near[n]),
            "",
        ]
    lines += [
        ("Not: near-miss araması ölçek başına en çok 24 pivotluk aralıklarda yapılır; daha uzun "
        "aralıklar üst ölçekte daha az pivotla taranır."),
        "",
    ]
    return lines


def fractal_proof_section(series: OHLCVSeries, n: int) -> list[str]:
    """Section 3: every node of the new #1 passes check_wave_fractal and own invalidation."""
    response = run_analysis(_request(series, n))
    lines = [f"## 3) Yeni #1 sayımın fraktal denetimi (N={n})", ""]
    if not response.ranked_counts:
        return [*lines, "#1 yok.", ""]
    by_bar = {
        p.index: Pivot(p.index, p.timestamp, p.price, p.kind, p.scale)
        for p in (*response.verification_pivots, *response.pivots)
    }
    root = wave_node_from_dict(response.ranked_counts[0].tree)
    lines += [
        ("| derinlik | etiket | yapı | pivotlar | doğrulama ölçeği | check_wave_fractal | "
        "kendi geçersizleşmesi |"),
        "|---|---|---|---|---|---|---|",
    ]
    all_ok = True
    for node, depth in _walk(root):
        if not node.children:
            continue
        fractal = check_wave_fractal(wave_node_to_wave(node, by_bar))
        breach = invalidation_breached_by_own_legs(node, by_bar)
        all_ok = all_ok and fractal.valid and breach is None
        lines.append(
            f"| {depth} | {node.label} | {node.structure.value} | "
            f"{'-'.join(str(b) for b in node.pivot_indices)} | {node.verification_scale} | "
            f"{'geçti' if fractal.valid else fractal.rule_ids} | "
            f"{'geçti' if breach is None else breach.rule_id.value} |"
        )
    base_bars = {p.index for p in response.pivots}
    lines += [
        "",
        (f"Tüm düğümler geçti: {'evet' if all_ok else 'HAYIR'}. Kök sınırları sayım ölçeği "
        f"pivotları: {'evet' if set(root.pivot_indices) <= base_bars else 'HAYIR'}. "
        f"Ağaçta kullanılan ince ölçek pivotları: {len(response.verification_pivots)}."),
        "",
    ]
    return lines


def recent_near_miss_section(series: OHLCVSeries) -> list[str]:
    """Section 4: what `/analyze` shows as near misses when a recent analysis has no count."""
    lines = ["## 4) Recent analizde sayım yoksa gösterilen near-miss", ""]
    for n in SCALES_UNDER_TEST:
        response = run_analysis(_request(series, n))
        lines.append(f"### N={n}: {response.total_valid_counts} geçerli sayım")
        lines.append("")
        if response.ranked_counts:
            lines += ["Sayım var; near-miss gösterilmez.", ""]
            continue
        lines += [
            "| # | yapı | ölçek | pivotlar | ihlal | ihlaller (kural @ bacak) |",
            "|---|---|---|---|---|---|",
        ]
        for i, item in enumerate(response.near_misses, start=1):
            violations = "; ".join(
                f"{v.rule_id} @ {v.leg if v.leg is not None else 'tüm yapı'}"
                for v in item.violations
            )
            lines.append(
                f"| {i} | {item.structure} | {item.scale} | "
                f"{'-'.join(str(b) for b in item.pivot_indices)} | {item.violation_count} | "
                f"{violations} |"
            )
        lines.append("")
    return lines


def build_report(csv_path: Path | None, *, timings: bool = True) -> str:
    """Assemble the full Markdown report."""
    parts = [
        "# P13 Kapsam deneyi raporu",
        "",
        ("Üretici: `scripts/coverage_report.py`. Kurallar: R-FRC-4 (ince doğrulama ölçekleri), "
        "R-DEC-2 (near-miss yalnızca açıklama; sayım değildir), R-DEC-6 (kapsam önce)."),
        "",
    ]
    if csv_path is None:
        parts += ["Gerçek XRP CSV bulunamadı; rapor üretilmedi.", ""]
        return "\n".join(parts)
    series = load_csv(csv_path)
    parts += [f"Veri: `{csv_path.name}`, {len(series)} mum.", ""]
    parts += comparison_section(series, timings=timings)
    parts += global_top_section(series)
    parts += fractal_proof_section(series, SCALES_UNDER_TEST[0])
    parts += recent_near_miss_section(series)
    return "\n".join(parts) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=None)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--no-timings", action="store_true")
    args = parser.parse_args(argv)
    out = Path(args.out)
    if refuse_if_frozen(out, "coverage_report"):
        return 1
    report = build_report(_find_csv(args.csv), timings=not args.no_timings)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    sys.stdout.buffer.write(f"coverage report written: {out}\n".encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
