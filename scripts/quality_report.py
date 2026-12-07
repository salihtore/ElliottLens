#!/usr/bin/env python3
"""P11.4 quality report: golden #1 agreement (CI-tracked) + real XRP 5m diagnostics.

Usage:
    .venv312/Scripts/python.exe scripts/quality_report.py [--csv PATH] [--out PATH]

The golden section always runs. The real-data section runs when an XRP 5m CSV is found
(``--csv``, ``ELLIOTTLENS_XRP_CSV``, ``data/xrpusdt_5m.csv``). Output is UTF-8 Markdown.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.api.models import AnalyzeRequest, AnalyzeResponse, CandleIn
from elliottlens.api.service import RECENT_SCALE_MULTIPLIERS, run_analysis
from elliottlens.data.loader import load_csv
from elliottlens.data.schema import OHLCVSeries
from elliottlens.parser.schema import wave_node_from_dict
from elliottlens.pivots import extract_multiscale_pivots
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.quality import (
    RangeDiagnostic,
    diagnose_range,
    diagnose_recent_ranges,
    evaluate_golden_cases,
    render_golden_section,
    verification_summary,
)

GOLDEN = ROOT / "tests" / "golden" / "verified_wave_counts.json"
DEFAULT_OUT = ROOT / "docs" / "quality" / "P11.4_quality_report.md"
CSV_CANDIDATES = (ROOT / "data" / "xrpusdt_5m.csv", ROOT / "data" / "xrp_c_5m.csv")
MAX_DEPTH = 2
TOP_K = 10


def _find_csv(arg: str | None) -> Path | None:
    env = os.environ.get("ELLIOTTLENS_XRP_CSV")
    candidates = [Path(p) for p in (arg, env) if p] + list(CSV_CANDIDATES)
    return next((p for p in candidates if p.is_file()), None)


def _candles(series: OHLCVSeries) -> list[CandleIn]:
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in series
    ]


def _run(series: OHLCVSeries, n: int | None, *, significance: bool) -> AnalyzeResponse:
    return run_analysis(
        AnalyzeRequest(
            candles=_candles(series), pivot_scale=n, analysis_mode="recent", check_gaps=False,
            top_k=TOP_K, max_depth=MAX_DEPTH,
        ),
        significance_filter=significance,
    )


def _rules(diag: RangeDiagnostic, limit: int) -> str:
    return ", ".join(f"{r.rule_id.value}×{r.count}" for r in diag.top_rejections[:limit]) or "—"


def _range_rows(diags: Sequence[RangeDiagnostic], limit: int) -> list[str]:
    rows = [
        "| ölçek | başlangıç barı | bitiş barı | pivot | aday grup | geçerli sayım | ilk ret nedenleri |",
        "|---|---|---|---|---|---|---|",
    ]
    rows += [
        f"| {d.scale} | {d.start_bar} | {d.end_bar} | {d.pivot_count} | "
        f"{d.attempted_groupings} | {d.valid_counts} | {_rules(d, limit)} |"
        for d in diags
    ]
    return rows


def _summary_row(label: str, resp: AnalyzeResponse) -> str:
    scales = ", ".join(f"{k}: {v}" for k, v in resp.diagnostics.pivot_counts_by_scale.items())
    if resp.ranked_counts:
        tree = resp.ranked_counts[0].tree
        top = (
            f"{tree['structure']} {tree['start_pivot_index']}–{tree['end_pivot_index']} "
            f"({tree['end_pivot_index'] - tree['start_pivot_index']} bar)"
        )
    else:
        top = "—"
    return (
        f"| {label} | {resp.pivot_scale}{' (oto)' if resp.pivot_scale_auto else ''} | "
        f"{scales} | {resp.total_valid_counts} | {top} |"
    )


def real_data_section(csv_path: Path) -> str:
    """Sections 4a-4d on the real XRP 5m CSV."""
    series = load_csv(csv_path)
    highs = [c.high for c in series]
    top_bar = max(range(len(highs)), key=lambda i: (highs[i], -i))
    lines = [f"## Gerçek XRP 5 dk ({csv_path.name}, {len(series)} mum)", ""]

    # 4a: why #1 (N=10 recent) starts where it does; ranges starting at the global top.
    resp10 = _run(series, 10, significance=True)
    scales10 = tuple(10 * m for m in RECENT_SCALE_MULTIPLIERS)
    hierarchy10 = extract_multiscale_pivots(series, scales10, significance_filter=True)
    by_scale10 = {s: hierarchy10.at_scale(s) for s in scales10}
    top_ranges = [
        d for s in scales10
        if (d := diagnose_range(by_scale10, scale=s, start_bar=top_bar, max_depth=MAX_DEPTH))
    ]
    all10 = diagnose_recent_ranges(by_scale10, max_depth=MAX_DEPTH)
    first_valid = min((d.start_bar for d in all10 if d.valid_counts), default=None)
    head = resp10.ranked_counts[0].tree if resp10.ranked_counts else None
    lines += [
        "### 4a) #1 sayım neden bu barda başlıyor? (N=10, recent)",
        "",
        f"#1: {head['structure']} bar {head['start_pivot_index']}–{head['end_pivot_index']}."
        if head else "#1 yok.",
        (
            f"Global tepe: bar {top_bar}, {highs[top_bar]}. Bu bar şu ölçeklerde pivot: "
            f"{', '.join(str(d.scale) for d in top_ranges) or 'yok'}."
        ),
        f"Geçerli sayım veren en erken başlangıç barı (tüm ölçekler): {first_valid}.",
        "",
        (
            "Global tepeyle başlayan aralıklar (ret sayıları alt aralıklar dahil tüm "
            "denemelerin toplamıdır):"
        ),
        "",
        *_range_rows(top_ranges, 5),
        "",
        "N=10'da global tepe ile #1 başlangıcı arasındaki aralıklar:",
        "",
        *_range_rows(
            [d for d in all10 if top_bar <= d.start_bar <= (first_valid or top_bar)], 3
        ),
        "",
    ]

    # 4b: N=15 -> which ranges failed by which rule.
    scales15 = tuple(15 * m for m in RECENT_SCALE_MULTIPLIERS)
    hierarchy15 = extract_multiscale_pivots(series, scales15, significance_filter=True)
    all15 = diagnose_recent_ranges(
        {s: hierarchy15.at_scale(s) for s in scales15}, max_depth=MAX_DEPTH
    )
    lines += [
        "### 4b) N=10 ile N=15 farkı: N=15'te aralıklar hangi kuralla elendi?",
        "",
        (
            f"N=10 pivotları: {resp10.diagnostics.pivot_counts_by_scale}; N=15 pivotları: {{"
            + ", ".join(f"{s}: {len(hierarchy15.at_scale(s))}" for s in scales15)
            + "}."
        ),
        (
            f"N=15'te {len(all15)} recent aralığın {sum(1 for d in all15 if d.valid_counts)} "
            "tanesi geçerli sayım verdi."
        ),
        "",
        *_range_rows(all15, 3),
        "",
    ]

    # 4c: verified vs unverified legs of #1.
    lines += ["### 4c) #1 sayımda doğrulanmış / doğrulanmamış bacak oranı", ""]
    if resp10.ranked_counts:
        summary = verification_summary(wave_node_from_dict(resp10.ranked_counts[0].tree))
        lines += [
            (
                f"verified_ratio = {summary.verified_legs}/{summary.total_legs} = "
                f"{summary.ratio:.2f} (API'de `ranked_counts[].verified_ratio`; "
                "puana katılmaz)."
            ),
            "",
            "| derinlik | doğrulanmış | toplam |",
            "|---|---|---|",
            *[f"| {d} | {v} | {t} |" for d, v, t in summary.by_degree],
            "",
        ]
    else:
        lines += ["#1 yok.", ""]

    # 4d: before vs after R-PIV-4 / R-PIV-5.
    auto_n = select_pivot_scale(series)
    lines += [
        "### 4d) R-PIV-4 / R-PIV-5 öncesi ve sonrası",
        "",
        "| koşu | N | ölçek başına pivot | sayım | #1 yapı / kapsam |",
        "|---|---|---|---|---|",
        _summary_row("önce: N=10, filtre yok", _run(series, 10, significance=False)),
        _summary_row("sonra: N=10, R-PIV-4", resp10),
        _summary_row("önce: N=15, filtre yok", _run(series, 15, significance=False)),
        _summary_row("sonra: N=15, R-PIV-4", _run(series, 15, significance=True)),
        _summary_row("sonra: N verilmedi (R-PIV-5)", _run(series, None, significance=True)),
        "",
        f"R-PIV-5 seçimi: N={auto_n}.",
        "",
    ]
    return "\n".join(lines)


def build_report(csv_path: Path | None) -> str:
    """Assemble the full Markdown report."""
    cases = json.loads(GOLDEN.read_text(encoding="utf-8"))["cases"]
    parts = [
        "# P11.4 Kalite raporu",
        "",
        (
            "Üretici: `scripts/quality_report.py`. Altın bölüm CI'da "
            "`tests/test_quality_report.py` ile `tests/golden/quality_baseline.json` "
            "tabanına karşı regresyon olarak izlenir."
        ),
        "",
        render_golden_section(evaluate_golden_cases(cases)),
        "",
    ]
    if csv_path is None:
        parts.append("Gerçek XRP CSV bulunamadı; gerçek veri bölümü atlandı.")
    else:
        parts.append(real_data_section(csv_path))
    return "\n".join(parts) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=None)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args(argv)
    out = Path(args.out)
    if refuse_if_frozen(out, "quality_report"):
        return 1
    report = build_report(_find_csv(args.csv))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(report, encoding="utf-8")
    sys.stdout.buffer.write(f"quality report written: {out}\n".encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
