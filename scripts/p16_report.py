#!/usr/bin/env python3
"""P16 impact report: G-DIA-1 ranking changes on the real XRP 5m CSV.

"Before" is ``docs/quality/P16_baseline.json`` (``scripts/run_summary.py`` on the pre-P16.2
checkout e1ca3c6, in a temporary git worktree); "after" is computed with the current code
the same way. Rendering is pure (tested); only ``main`` reads data and runs the analysis.

    .venv312/Scripts/python.exe scripts/p16_report.py [--no-timings]
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from elliottlens.scoring.config import load_scoring_config

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

DEFAULT_CSV = ROOT / "data" / "xrpusdt_5m.csv"
DEFAULT_OUT = ROOT / "docs" / "quality" / "P16_report.md"
DEFAULT_BASELINE = ROOT / "docs" / "quality" / "P16_baseline.json"
# P16.4: measured verify/pytest wall times (filled by hand from the logged runs).
DEFAULT_VERIFY_TIMINGS = ROOT / "docs" / "quality" / "P16_verify_timings.json"
BASELINE_COMMIT = "e1ca3c6"
REPORT_NS: tuple[int, ...] = (10, 15, 20)
TIE_REVIEW = 4
SECTION_HEADINGS: tuple[str, ...] = (
    "## 1) G-DIA-1 ağırlığı",
    "## 2) P16.2 sıralama: N=10, 15, 20 ilk 10 sayım önce/sonra",
    "## 3) N=10 #1–#4 `tie_group` bölünmesi",
    "## 4) P16.3 `end_provisional` (R-DEC-5 geçici bitiş): N=10, 15, 20 #1",
    "## 5) P16.4 verify süresi (önce/sonra)",
)

Entry = Mapping[str, Any]


def count_key(entry: Entry) -> tuple[str, str, str | None]:
    """Identity of a count across runs: root structure, root pivots, wave 1 structure."""
    return (str(entry["structure"]), str(entry["pivots"]), entry.get("wave1"))


def keyed(entries: Sequence[Entry]) -> dict[tuple[object, ...], Entry]:
    """Entries by ``count_key`` plus occurrence index.

    Distinct counts may share the key (they differ below wave 1); both runs order them the
    same deterministic way, so the k-th occurrence before is the k-th occurrence after.
    """
    seen: dict[tuple[str, str, str | None], int] = {}
    out: dict[tuple[object, ...], Entry] = {}
    for e in entries:
        key = count_key(e)
        out[(*key, seen.get(key, 0))] = e
        seen[key] = seen.get(key, 0) + 1
    return out


def _num(value: float | None, digits: int = 4) -> str:
    return "—" if value is None else f"{value:.{digits}f}".replace(".", ",")


def _tie(value: int | None) -> str:
    return "—" if value is None else str(value)


def ranking_change_table(before: Sequence[Entry], after: Sequence[Entry]) -> list[str]:
    """Table of the after top list with each count's rank and tie group before."""
    before_by_key = keyed(before)
    lines = [
        ("| sıra (sonra) | yapı | pivotlar | 1. dalga | puan | G-DIA-1 | tie_group "
        "| sıra (önce) | puan (önce) | tie_group (önce) |"),
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for key, e in keyed(after).items():
        old = before_by_key.get(key)
        old_cols = (
            f"| {old['rank']} | {_num(old['score'])} | {_tie(old['tie_group'])} |"
            if old is not None
            else "| ilk 10 dışı | — | — |"
        )
        lines.append(
            f"| {e['rank']} | {e['structure']} | {e['pivots']} | {e.get('wave1') or '—'} | "
            f"{_num(e['score'])} | {_num(e.get('diagonal_overlap'), 2)} | "
            f"{_tie(e['tie_group'])} {old_cols}"
        )
    return lines


def tie_split_table(before: Sequence[Entry], after: Sequence[Entry], *, top: int) -> list[str]:
    """Where each member of the before top ``top`` went (rank and tie group after)."""
    after_by_key = keyed(after)
    lines = [
        "| sıra (önce) | tie_group (önce) | yapı | 1. dalga | sıra (sonra) | tie_group (sonra) |",
        "|---|---|---|---|---|---|",
    ]
    for key, e in list(keyed(before).items())[:top]:
        new = after_by_key.get(key)
        new_cols = (
            f"{new['rank']} | {_tie(new['tie_group'])} |" if new is not None else "ilk 10 dışı | — |"
        )
        lines.append(
            f"| {e['rank']} | {_tie(e['tie_group'])} | {e['structure']} | "
            f"{e.get('wave1') or '—'} | {new_cols}"
        )
    return lines


def provisional_table(after: Sequence[Mapping[str, Any]]) -> list[str]:
    """``end_provisional`` of each run's #1 count with its ``in_progress`` tail."""
    lines = [
        "| N | #1 yapı | pivotlar | bitiş | kuyruk (bitiş → son mum, yön) | `end_provisional` |",
        "|---|---|---|---|---|---|",
    ]
    for run in after:
        top10 = run.get("top10") or []
        if not top10:
            lines.append(f"| {run['n']} | sayım yok | — | — | — | — |")
            continue
        first = top10[0]
        tail = (run.get("top") or {}).get("in_progress")
        tail_text = (
            f"{tail['start_bar']} → {tail['end_bar']}, {tail['direction']}" if tail else "—"
        )
        end_bar = str(first["pivots"]).split("-")[-1]
        flag = first.get("end_provisional")
        flag_text = "—" if flag is None else ("true" if flag else "false")
        lines.append(
            f"| {run['n']} | {first['structure']} | {first['pivots']} | {end_bar} | "
            f"{tail_text} | {flag_text} |"
        )
    return lines


def _secs(value: float | None, digits: int) -> str:
    return "—" if value is None else _num(value, digits)


def verify_timing_section(data: Mapping[str, Any]) -> list[str]:
    """P16.4 before/after verify times, slowest tests (serial) and skipped tests."""
    lines = [
        (f"Makine: {data['machine']}. Hiçbir test atlanmadı veya gevşetilmedi; atlanan 2 test "
        "P16.4 öncesinde de atlanıyordu (veri dosyası yok)."),
        "",
        "| düzen | komut | verify (sn) | pytest (sn) | geçen | atlanan |",
        "|---|---|---|---|---|---|",
    ]
    for run in data["runs"]:
        verify_s = "—" if run["verify_s"] is None else str(run["verify_s"])
        lines.append(
            f"| {run['setup']} | {run['command']} | {verify_s} | {_secs(run['pytest_s'], 1)} | "
            f"{run['passed']} | {run['skipped']} |"
        )
    lines += ["", "En yavaş testler (seri; önce → yalnızca önbellek):", "",
              "| test | önce (sn) | sonra (sn) |", "|---|---|---|"]
    for row in data["slowest_serial"]:
        after = _secs(row["after_s"], 2) if row["after_s"] is not None else row.get("note", "—")
        lines.append(f"| {row['test']} | {_secs(row['before_s'], 2)} | {after} |")
    lines += ["", "Atlanan testler:", "", *(f"- {s}" for s in data["skipped"])]
    return lines


def weight_section() -> list[str]:
    """G-DIA-1 weight: raw value in config/scoring.yaml and normalized share."""
    raw = load_scoring_config().weights
    # ScoringWeights normalizes the raw YAML values (0.50/0.30/0.20/0.20) to sum to 1.
    raw_values = {"fibonacci": 0.50, "alternation": 0.30, "time_ratio": 0.20, "G-DIA-1": 0.20}
    normalized = {
        "fibonacci": raw.fibonacci,
        "alternation": raw.alternation,
        "time_ratio": raw.time_ratio,
        "G-DIA-1": raw.diagonal_overlap,
    }
    lines = [
        ("G-DIA-1 bileşeni: ağaçtaki 5 alt dalgalı her diyagonal düğüm (kök ve iç, öncü ve "
        "bitiş) için 4. dalga 1. dalganın fiyat alanına giriyorsa 1, girmiyorsa 0; bileşen "
        "bunların ortalamasıdır. Ağaçta diyagonal yoksa 1 (yönerge yalnızca düşürür). Tam "
        "temas girmek sayılmaz (R-MEAS-1, R-IMP-3 ile aynı karşılaştırma). Bileşen diğer "
        "yönergeler gibi ağırlıklı toplama girer."),
        "",
        "| yönerge | ham ağırlık (`config/scoring.yaml`) | normalize |",
        "|---|---|---|",
    ]
    for name, value in raw_values.items():
        lines.append(f"| {name} | {_num(value, 2)} | {_num(normalized[name])} |")
    lines += [
        "",
        ("Ağırlık G-TIME-1 ile aynı (en küçük mevcut ağırlık). Örtüşmesiz tek diyagonallı bir "
        f"ağacın toplam puanı {_num(raw.diagonal_overlap)} düşer; diyagonalsiz ağaçların "
        "puanları ortak bir doğrusal dönüşümle değişir (aralarındaki sıra korunur)."),
    ]
    return lines


def _run(runs: Sequence[Mapping[str, Any]], n: int) -> Mapping[str, Any] | None:
    return next((r for r in runs if r["n"] == n), None)


def render(
    before: Sequence[Mapping[str, Any]],
    after: Sequence[Mapping[str, Any]],
    *,
    timings: bool,
    verify_timings: Mapping[str, Any] | None = None,
) -> str:
    """Markdown report from run summaries (deterministic when ``timings`` is False)."""
    out = [
        "# P16 etki raporu",
        "",
        (f"Önce: P16.2 öncesi kod ({BASELINE_COMMIT}, `docs/quality/P16_baseline.json`). "
        "Sonra: güncel kod. Veri: gerçek XRP 5 dk, recent, max_depth=2, top_k=10."),
        "",
        SECTION_HEADINGS[0],
        "",
        *weight_section(),
        "",
        SECTION_HEADINGS[1],
        "",
    ]
    for n in REPORT_NS:
        b, a = _run(before, n), _run(after, n)
        if b is None or a is None:
            continue
        out += [f"### N={n}", "", *ranking_change_table(b["top10"], a["top10"]), ""]
        if timings:
            out += [f"Süre: önce {b['seconds']} sn, sonra {a['seconds']} sn.", ""]
    out += [SECTION_HEADINGS[2], ""]
    b10, a10 = _run(before, 10), _run(after, 10)
    if b10 is not None and a10 is not None:
        out += [*tie_split_table(b10["top10"], a10["top10"], top=TIE_REVIEW), ""]
    out += [
        SECTION_HEADINGS[3],
        "",
        ("Bitiş pivotundan sonra fiyat sayım yönünde bitişi aştıysa (aşağı sayımda daha düşük "
        "low, yukarı sayımda daha yüksek high; eşitlik aşma değil) son dalga açıktır. Sayım "
        "geçerli kalır, geçersizleşme değildir, sıralamayı etkilemez."),
        "",
        *provisional_table([r for n in REPORT_NS if (r := _run(after, n)) is not None]),
        "",
    ]
    if verify_timings is not None:
        out += [SECTION_HEADINGS[4], "", *verify_timing_section(verify_timings), ""]
    return "\n".join(out).rstrip() + "\n"


def _load_run_summary() -> Any:
    spec = importlib.util.spec_from_file_location(
        "run_summary", ROOT / "scripts" / "run_summary.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    parser.add_argument("--baseline", default=str(DEFAULT_BASELINE))
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    parser.add_argument("--verify-timings", default=str(DEFAULT_VERIFY_TIMINGS))
    parser.add_argument("--no-timings", action="store_true")
    args = parser.parse_args(argv)
    if refuse_if_frozen(Path(args.out), "p16_report"):
        return 1
    from elliottlens.data.loader import load_csv

    rs = _load_run_summary()
    series = load_csv(Path(args.csv))
    before = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
    after = [rs.summarize(series, n) for n in REPORT_NS]
    timings_path = Path(args.verify_timings)
    verify_timings = (
        json.loads(timings_path.read_text(encoding="utf-8")) if timings_path.is_file() else None
    )
    Path(args.out).write_text(
        render(before, after, timings=not args.no_timings, verify_timings=verify_timings),
        "utf-8",
    )
    sys.stdout.buffer.write(f"wrote {args.out}\n".encode())
    return 0


if __name__ == "__main__":
    sys.exit(main())
