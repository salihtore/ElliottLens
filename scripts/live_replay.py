#!/usr/bin/env python3
"""Replay a candle CSV through a live session, candle by candle (P20.5).

    .venv312/Scripts/python.exe scripts/live_replay.py --out docs/quality/Pn_live_report.md
        [--csv data/xrpusdt_5m.csv] [--start 300] [--check-full]

``--out`` is required (P23.1): there is no default, and a frozen report (e.g. the approved
``docs/quality/P20_live_report.md``) is refused (``scripts/frozen_guard.py``). ``--out -``
prints to stdout.

A session (``SessionStore``, in process, no HTTP) is created with the first ``--start``
candles; each further candle is appended and the analysis read, exactly as crypto-chart
would. Per step: wall time of append + analysis, whether a new pivot was confirmed (the
structure changed: parsed or taken from the shared cache) and whether the parser ran, and the
#1 count. ``--check-full`` also runs the full analysis (``run_analysis``) of the same prefix at
every step and compares the whole response (P20.2 invariant; slow: seconds per step).
Timings depend on the machine and its load; counts and #1 changes are deterministic.
"""

from __future__ import annotations

import argparse
import math
import sys
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from elliottlens.api.models import (
    AnalyzeRequest,
    AnalyzeResponse,
    CandleIn,
    LiveCandleIn,
    SessionCreateRequest,
)
from elliottlens.api.service import run_analysis
from elliottlens.api.sessions import SessionConfig, SessionStore
from elliottlens.data.loader import load_ohlcv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

DEFAULT_CSV = ROOT / "data" / "xrpusdt_5m.csv"
#: ``--out`` value that prints the report instead of writing a file.
STDOUT = "-"
DEFAULT_START = 300
#: P20.5 target for a step without a new pivot.
NO_PIVOT_TARGET_MS = 200.0
TOP_K = 10
# Far after any replayed candle: every candle is closed for the session.
REPLAY_CLOCK = datetime(2100, 1, 1, tzinfo=UTC)


@dataclass(frozen=True, slots=True)
class StepRecord:
    """One analysis of the replay (``end`` candles)."""

    end: int
    timestamp: datetime
    seconds: float
    new_pivot: bool
    parsed: bool
    cache_hit: bool
    base_scale: int
    top1: str | None
    status: str
    equal_to_full: bool | None


@dataclass(frozen=True, slots=True)
class ReplayResult:
    """All steps of one replay and its settings."""

    symbol: str
    interval: str
    pivot_scale: int | None
    start: int
    total_candles: int
    steps: tuple[StepRecord, ...]


@dataclass(frozen=True, slots=True)
class Percentiles:
    """Count, p50, p95 and max of a list of durations (ms); ``None`` when empty."""

    count: int
    p50: float | None
    p95: float | None
    max: float | None


@dataclass(frozen=True, slots=True)
class ReplaySummary:
    """Stability and timing figures of a replay."""

    steps: int
    full_analyses: int
    cache_hits: int
    new_pivot_steps: int
    equal_steps: int
    checked_steps: int
    no_pivot_ms: Percentiles
    new_pivot_ms: Percentiles
    top1_changes: list[tuple[int, str | None, str | None]] = field(default_factory=list)

    @property
    def top1_change_count(self) -> int:
        """How often the #1 count changed."""
        return len(self.top1_changes)


def percentile(values: Sequence[float], q: float) -> float | None:
    """Nearest-rank percentile ``q`` (0-100) of ``values``; ``None`` when empty."""
    if not values:
        return None
    ordered = sorted(values)
    rank = max(1, math.ceil(q / 100 * len(ordered)))
    return ordered[rank - 1]


def _percentiles(values: Sequence[float]) -> Percentiles:
    return Percentiles(
        len(values), percentile(values, 50), percentile(values, 95), max(values, default=None)
    )


def top1_identity(response: AnalyzeResponse) -> str | None:
    """The #1 count as ``structure@pivots`` (``None`` without a count)."""
    if not response.ranked_counts:
        return None
    tree = response.ranked_counts[0].tree
    pivots = "-".join(str(i) for i in tree["pivot_indices"])
    return f"{tree['structure']}@{pivots}"


def top1_changes(
    ids: Sequence[str | None], first_end: int
) -> list[tuple[int, str | None, str | None]]:
    """(end, previous #1, new #1) at each step where the #1 count differs from the step before.

    ``ids[i]`` belongs to the step with ``first_end + i`` candles.
    """
    return [
        (first_end + i, ids[i - 1], ids[i]) for i in range(1, len(ids)) if ids[i] != ids[i - 1]
    ]


def _live(c: CandleIn) -> LiveCandleIn:
    return LiveCandleIn.model_validate(c.model_dump())


def replay(
    candles: Sequence[CandleIn],
    *,
    start: int,
    symbol: str,
    interval: str,
    pivot_scale: int | None = None,
    check_full: bool = False,
    clock: Callable[[], float] = time.perf_counter,
) -> ReplayResult:
    """Create a session with ``candles[:start]`` and append the rest one at a time."""
    store = SessionStore(SessionConfig(max_candles=max(len(candles), 1)), clock=lambda: REPLAY_CLOCK)
    steps: list[StepRecord] = []
    session_id: str | None = None
    for end in range(start, len(candles) + 1):
        t0 = clock()
        if session_id is None:
            session = store.create(
                SessionCreateRequest(
                    symbol=symbol,
                    interval=interval,
                    pivot_scale="auto" if pivot_scale is None else pivot_scale,
                    candles=[_live(c) for c in candles[:start]],
                    top_k=TOP_K,
                )
            )
            session_id = session.session_id
        else:
            store.append(session_id, [_live(candles[end - 1])])
        response = store.analysis(session_id)
        seconds = clock() - t0
        info = store.get(session_id).analyzer.last_step
        assert info is not None
        equal: bool | None = None
        if check_full:
            full = run_analysis(
                AnalyzeRequest(
                    candles=list(candles[:end]),
                    symbol=symbol,
                    timeframe=interval,
                    pivot_scale=pivot_scale,
                    top_k=TOP_K,
                )
            )
            equal = full.model_dump(mode="json") == response.model_dump(mode="json")
        steps.append(
            StepRecord(
                end=end,
                timestamp=candles[end - 1].timestamp,
                seconds=seconds,
                new_pivot=info.structure_changed,
                parsed=info.full,
                cache_hit=info.cache_hit,
                base_scale=info.base_scale,
                top1=top1_identity(response),
                status=response.status,
                equal_to_full=equal,
            )
        )
    return ReplayResult(symbol, interval, pivot_scale, start, len(candles), tuple(steps))


def summarize(result: ReplayResult) -> ReplaySummary:
    """Timing percentiles per step kind, parser runs, #1 changes and the equality check."""
    steps = result.steps
    checked = [s for s in steps if s.equal_to_full is not None]
    return ReplaySummary(
        steps=len(steps),
        full_analyses=sum(s.parsed for s in steps),
        cache_hits=sum(s.cache_hit for s in steps),
        new_pivot_steps=sum(s.new_pivot for s in steps),
        equal_steps=sum(bool(s.equal_to_full) for s in checked),
        checked_steps=len(checked),
        no_pivot_ms=_percentiles([s.seconds * 1000 for s in steps if not s.new_pivot]),
        new_pivot_ms=_percentiles([s.seconds * 1000 for s in steps if s.new_pivot]),
        top1_changes=top1_changes([s.top1 for s in steps], result.start),
    )


def _ms(value: float | None) -> str:
    return "—" if value is None else f"{value:.0f}"


def render_report(result: ReplayResult, *, source: str, command: str) -> str:
    """Markdown report of a replay (P20.5)."""
    s = summarize(result)
    by_end = {step.end: step for step in result.steps}
    scales = sorted({step.base_scale for step in result.steps})
    target_ok = s.no_pivot_ms.p95 is not None and s.no_pivot_ms.p95 < NO_PIVOT_TARGET_MS
    lines = [
        "# P20 — Canlı analiz tekrar oynatma raporu",
        "",
        (
            f"Kaynak: `{source}` ({result.total_candles} mum). Oturum ilk {result.start} mumla "
            f"açıldı, kalan {result.total_candles - result.start} mum tek tek eklendi; her "
            f"adımda analiz okundu (`SessionStore`, süreç içi, HTTP yok). N: "
            f"{'oto (R-PIV-5)' if result.pivot_scale is None else result.pivot_scale}, "
            f"top_k {TOP_K}, recent."
        ),
        "",
        (
            f"Yeniden üretim: `{command}`. Süreler makineye ve yüküne bağlıdır; sayımlar ve "
            "#1 değişimleri deterministiktir."
        ),
        "",
        "## Özet",
        "",
        "| Ölçü | Değer |",
        "| --- | --- |",
        f"| Adım (analiz) | {s.steps} |",
        f"| Yeni pivotlu adım (yapı değişti) | {s.new_pivot_steps} |",
        f"| Tam analiz (ayrıştırıcı çalıştı) | {s.full_analyses} |",
        f"| Önbellekten gelen yapı | {s.cache_hits} |",
        f"| Yeni pivotsuz adım (yalnız fiyat güncellemesi) | {s.steps - s.new_pivot_steps} |",
        f"| #1 sayım değişimi | {s.top1_change_count} |",
        f"| Kullanılan N | {', '.join(map(str, scales))} |",
        (
            f"| Hedef: yeni pivotsuz adım < {NO_PIVOT_TARGET_MS:.0f} ms (p95) | "
            f"{'karşılandı' if target_ok else 'karşılanmadı'} |"
        ),
        "",
        "## Adım süresi",
        "",
        "Mum ekleme + analiz okuma, milisaniye.",
        "",
        "| Adım türü | Adet | p50 | p95 | en çok |",
        "| --- | --- | --- | --- | --- |",
        (
            f"| yeni pivotsuz | {s.no_pivot_ms.count} | {_ms(s.no_pivot_ms.p50)} | "
            f"{_ms(s.no_pivot_ms.p95)} | {_ms(s.no_pivot_ms.max)} |"
        ),
        (
            f"| yeni pivotlu | {s.new_pivot_ms.count} | {_ms(s.new_pivot_ms.p50)} | "
            f"{_ms(s.new_pivot_ms.p95)} | {_ms(s.new_pivot_ms.max)} |"
        ),
        "",
        "İlk adım (oturum açılışı) yeni pivotlu sayılır.",
        "",
        "## #1 sayım kararlılığı",
        "",
        f"#1 sayım {s.top1_change_count} kez değişti (kimlik: yapı@pivot barları; `—` = sayım yok).",
        "",
    ]
    if s.top1_changes:
        lines += [
            "| Mum sayısı | Zaman (UTC) | Yeni pivot | Önceki #1 | Yeni #1 |",
            "| --- | --- | --- | --- | --- |",
        ]
        for end, before, after in s.top1_changes:
            step = by_end[end]
            lines.append(
                f"| {end} | {step.timestamp.isoformat().replace('+00:00', 'Z')} | "
                f"{'evet' if step.new_pivot else 'hayır'} | `{before or '—'}` | `{after or '—'}` |"
            )
        lines.append("")
    lines += ["## Artımlı = tam eşitliği", ""]
    if s.checked_steps:
        lines.append(
            f"Her adımda oturum yanıtı aynı önekteki `run_analysis` yanıtıyla tamamen "
            f"karşılaştırıldı (ilk 10, puanlar, tie_group dahil): "
            f"{s.equal_steps}/{s.checked_steps} adım birebir aynı."
        )
    else:
        lines.append("Bu çalıştırmada karşılaştırma yapılmadı (`--check-full` yok).")
    return "\n".join(lines) + "\n"


def _candles_in(path: Path) -> list[CandleIn]:
    return [
        CandleIn(
            timestamp=c.timestamp, open=c.open, high=c.high, low=c.low, close=c.close,
            volume=c.volume,
        )
        for c in load_ohlcv(path)
    ]


def main(argv: Sequence[str] | None = None) -> int:
    """Replay ``--csv`` and print (or write) the report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    parser.add_argument("--start", type=int, default=DEFAULT_START)
    parser.add_argument("--symbol", default="XRPUSDT")
    parser.add_argument("--interval", default="5m")
    parser.add_argument("--pivot-scale", type=int, default=None)
    parser.add_argument("--check-full", action="store_true")
    parser.add_argument(
        "--out", required=True, help=f"report file ({STDOUT!r} prints it); no default (P23.1)"
    )
    args = parser.parse_args(argv)
    out = None if args.out == STDOUT else Path(args.out)
    if out is not None and refuse_if_frozen(out, "live_replay"):
        return 1
    result = replay(
        _candles_in(args.csv),
        start=args.start,
        symbol=args.symbol,
        interval=args.interval,
        pivot_scale=args.pivot_scale,
        check_full=args.check_full,
    )
    try:
        source = args.csv.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        source = args.csv.as_posix()
    command = "scripts/live_replay.py " + " ".join(argv if argv is not None else sys.argv[1:])
    text = render_report(result, source=source, command=command.strip())
    if out is None:
        if hasattr(sys.stdout, "reconfigure"):
            sys.stdout.reconfigure(encoding="utf-8")
        sys.stdout.write(text)
    else:
        out.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
