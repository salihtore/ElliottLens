#!/usr/bin/env python3
"""Measure R-FRC-5 on coarser lower candles (5s, 15s from 1s) for the 1m labels (P30).

    .venv312/Scripts/python.exe scripts/coarse_lower_report.py --write-candles
    .venv312/Scripts/python.exe scripts/coarse_lower_report.py --out docs/quality/P30_coarse_lower.md

``--write-candles`` aggregates the 1s lower CSVs of the 1m labels and writes them to
``data/labels_snapshots/P30`` (never to ``data/labels``); their sha256 values are pinned in
``tests/data/labels_snapshot_P30.json``.

Measurement only: the engine, the interval mapping (1m -> 1s) and the rules are not changed.
Without ``--out`` the report is printed. Deterministic: the same labels give the same bytes.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from enum import Enum
from functools import cache
from itertools import groupby, pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen
from piv6_lower_report import OutsideCandle, OutsideClass, _table, outside_candles
from verify import build_commands

from elliottlens.api.service import analysis_levels
from elliottlens.data.schema import OHLCV_COLUMNS, Candle, OHLCVSeries
from elliottlens.labels.audit import (
    DEFAULT_MAX_DEPTH,
    LABEL_PIVOT_SCALE,
    audit_count,
    wave_position_for_label,
)
from elliottlens.labels.goldset import GoldSet, discover_label_set
from elliottlens.labels.types import LabelCount, LabelFile
from elliottlens.parser.lower_tf import (
    LowerTimeframeInput,
    LowerTimeframeVerifier,
    anchored_level,
)
from elliottlens.parser.near_miss import LegScaleDiagnosis, LegScaleStatus, NearMiss
from elliottlens.parser.recursive import _sanitize_ties, same_bar_high_low_bars
from elliottlens.pivots.alternation import enforce_alternation
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.pivots.ties import mark_tie_groups
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId, Violation
from elliottlens.validators.types import WavePosition

#: The pinned label set (equal to ``data/labels`` on 2026-12-10).
DEFAULT_DIR = ROOT / "data" / "labels_snapshots" / "P29"
CANDLES_DIR = ROOT / "data" / "labels_snapshots" / "P30"
COMMAND = "scripts/coarse_lower_report.py --out docs/quality/P30_coarse_lower.md"
UPPER_INTERVAL = "1m"
SOURCE_INTERVAL = "1s"
#: Coarser lower intervals in seconds.
COARSE_SECONDS: tuple[int, ...] = (5, 15)
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
ONE_SECOND = timedelta(seconds=1)


@dataclass(frozen=True, slots=True)
class Aggregation:
    """1s candles as coarser candles.

    Attributes:
        series: The coarser candles; a bucket without any second has no candle.
        missing: Seconds without a 1s candle, from the first to the last bucket.
    """

    series: OHLCVSeries
    missing: tuple[datetime, ...]


def aggregate(series: OHLCVSeries, seconds: int) -> Aggregation:
    """OHLC aggregation of 1s candles into ``seconds``-long candles on the clock grid."""
    step = timedelta(seconds=seconds)
    out: list[Candle] = []
    for bucket, group in groupby(series.candles, key=lambda c: (c.timestamp - EPOCH) // step):
        chunk = tuple(group)
        out.append(
            Candle(
                timestamp=EPOCH + bucket * step,
                open=chunk[0].open,
                high=max(c.high for c in chunk),
                low=min(c.low for c in chunk),
                close=chunk[-1].close,
                volume=math.fsum(c.volume for c in chunk),
            )
        )
    present = set(series.timestamps)
    missing: list[datetime] = []
    if out:
        total = (out[-1].timestamp + step - out[0].timestamp) // ONE_SECOND
        grid = (out[0].timestamp + i * ONE_SECOND for i in range(total))
        missing = [moment for moment in grid if moment not in present]
    return Aggregation(OHLCVSeries(tuple(out), series.symbol, f"{seconds}s"), tuple(missing))


def csv_text(series: OHLCVSeries) -> str:
    """``series`` in the label CSV format (UTC ``Z`` times, 8 decimals)."""
    lines = [",".join(OHLCV_COLUMNS)]
    for c in series.candles:
        values = (c.open, c.high, c.low, c.close, c.volume)
        lines.append(
            ",".join((f"{c.timestamp:%Y-%m-%dT%H:%M:%SZ}", *(f"{v:.8f}" for v in values)))
        )
    return "\n".join(lines) + "\n"


def second_label_files(gold: GoldSet) -> tuple[LabelFile, ...]:
    """The 1m label files with 1s lower candles, in gold-set order."""
    files = {f.path.name: f for _, f, _ in gold.gold_counts()}
    return tuple(
        f
        for f in files.values()
        if f.interval == UPPER_INTERVAL and f.lower_interval == SOURCE_INTERVAL
    )


def coarse_name(label_file: LabelFile, seconds: int) -> str:
    """CSV name of the ``seconds`` candles made from the file's 1s CSV."""
    assert label_file.lower_candles_file is not None
    return label_file.lower_candles_file.replace(f"_{SOURCE_INTERVAL}_", f"_{seconds}s_")


def candle_files(directory: Path) -> dict[str, str]:
    """File name and text of every coarser lower CSV of the labels in ``directory``."""
    out: dict[str, str] = {}
    for label_file in second_label_files(discover_label_set(directory)):
        assert label_file.lower_series is not None
        for seconds in COARSE_SECONDS:
            out[coarse_name(label_file, seconds)] = csv_text(
                aggregate(label_file.lower_series, seconds).series
            )
    return out


def write_candles(directory: Path, files: Mapping[str, str]) -> None:
    """Write ``files`` once; an existing file with other content stops the script."""
    directory.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        path = directory / name
        if path.exists() and path.read_bytes() != text.encode("utf-8"):
            raise SystemExit(f"coarse_lower_report: refused: pinned {name} would change")
        path.write_text(text, encoding="utf-8", newline="\n")


class Outcome(Enum):
    """Result of R-FRC-5 for one leg on one lower interval."""

    VERIFIED = "doğrulandı"
    UNVERIFIED = "(d)"
    BOUND = "arama sınırı"


@dataclass(frozen=True, slots=True)
class LegResult:
    """One leg on one lower interval.

    Attributes:
        outcome: See ``Outcome``.
        detail: Verified structures and scale, or the failed rule; empty for ``BOUND``.
        scales: What happened on each lower scale (lower candle units), coarsest first.
    """

    outcome: Outcome
    detail: str
    scales: dict[int, str]

    @property
    def verified(self) -> bool:
        """Whether R-FRC-5 verified the leg."""
        return self.outcome is Outcome.VERIFIED

    @property
    def text(self) -> str:
        """Table cell."""
        return f"{self.outcome.value} {self.detail}".strip()


@dataclass(frozen=True, slots=True)
class MeasuredLeg:
    """One hand-made leg of a 1m label.

    Attributes:
        key: Gold count key.
        label: Leg label.
        bars: Start and end 1m bar.
        base_scale: Count scale N (R-PIV-5) of the label's candles.
        upper_scale: 1m scale that verifies the leg without lower data (R-FRC-4), or ``None``.
        today: Result per lower interval with the engine as it is.
        outside: Per lower interval, the R-PIV-6 outside candles of each blocked lower scale.
        variants: Per P30.3 variant, the result per lower interval.
    """

    key: str
    label: str
    bars: tuple[int, int]
    base_scale: int
    upper_scale: int | None
    today: dict[str, LegResult]
    outside: dict[str, dict[int, tuple[OutsideCandle, ...]]]
    variants: dict[str, dict[str, LegResult]]


def _candidate_text(candidate: NearMiss) -> str:
    rules = ", ".join(
        v.rule_id.value + (f"({v.leg})" if v.leg else "") for v in candidate.violations
    )
    return f"{candidate.structure.value}: {rules}"


def unverified_outcome(levels: Sequence[LegScaleDiagnosis]) -> tuple[Outcome, str]:
    """Outcome and failed rule of a leg no lower scale verified.

    Precedence as in the label audit (``classify_frc3_cause``): a searched scale (its candidate
    with the fewest violations), then an R-PIV-6 block, then the diagnosis search bound.
    """
    statuses = {lv.status for lv in levels}
    if LegScaleStatus.SEARCHED in statuses:
        candidates = [c for lv in levels for c in lv.candidates]
        if not candidates:
            return Outcome.UNVERIFIED, "R-FRC-3 (aday yok)"
        best = min(candidates, key=lambda c: c.violation_count)
        return Outcome.UNVERIFIED, _candidate_text(best)
    if LegScaleStatus.OUTSIDE_BAR in statuses:
        return Outcome.UNVERIFIED, RuleId.R_PIV_6.value
    if LegScaleStatus.SEARCH_BOUND in statuses:
        return Outcome.BOUND, ""
    return Outcome.UNVERIFIED, "R-FRC-3 (atomik)"


def _scale_text(level: LegScaleDiagnosis) -> str:
    if level.status is LegScaleStatus.SEARCHED:
        if level.verified:
            return f"doğrulandı ({level.candidates[0].structure.value})"
        return _candidate_text(level.candidates[0]) if level.candidates else "aday yok"
    if level.status is LegScaleStatus.SEARCH_BOUND:
        assert level.sub_leg_count is not None
        return f"arama sınırı ({level.sub_leg_count + 1} pivot)"
    return STATUS_TEXT[level.status]


STATUS_TEXT: dict[LegScaleStatus, str] = {
    LegScaleStatus.ATOMIC: "atomik",
    LegScaleStatus.OUTSIDE_BAR: "R-PIV-6",
    LegScaleStatus.MISSING_ENDPOINT: "uç pivot değil",
    LegScaleStatus.DEPTH_BUDGET: "derinlik bütçesi",
}


def leg_result(
    verifier: LowerTimeframeVerifier, start: Pivot, end: Pivot, position: WavePosition
) -> LegResult:
    """R-FRC-5 for one leg: the parser's verdict, explained by the leg diagnosis."""
    depth = DEFAULT_MAX_DEPTH - 1
    nodes, _ = verifier.verify(start, end, depth, position)
    found = verifier.diagnose(start, end, depth, position)
    levels = () if found.diagnosis is None else found.diagnosis.levels
    texts = {lv.scale: _scale_text(lv) for lv in levels}
    for scale in verifier.lower.scales:
        texts.setdefault(
            scale,
            "uç aşılıyor (R-PIV-3)"
            if scale in found.end_beyond_scales or found.reason is None
            else found.reason.rule_id.value,
        )
    scales = {scale: texts[scale] for scale in verifier.lower.scales}
    if nodes:
        names = "/".join(dict.fromkeys(node.structure.value for node in nodes))
        return LegResult(
            Outcome.VERIFIED, f"({names}, ölçek {nodes[0].verification_scale})", scales
        )
    assert found.reason is not None
    if found.diagnosis is None:
        return LegResult(Outcome.UNVERIFIED, found.reason.rule_id.value, scales)
    return LegResult(*unverified_outcome(levels), scales)


def lower_inputs(label_file: LabelFile) -> tuple[LowerTimeframeInput, ...]:
    """The file's 1s candles and their 5s and 15s aggregations."""
    assert label_file.lower is not None
    return (
        label_file.lower,
        *(
            LowerTimeframeInput(aggregate(label_file.lower.series, s).series, f"{s}s")
            for s in COARSE_SECONDS
        ),
    )


Reducer = Callable[[Sequence[Pivot], frozenset[int]], Sequence[Pivot]]


def reduce_runs(level: Sequence[Pivot], keep: frozenset[int]) -> tuple[Pivot, ...]:
    """The parser's equal-wick reduction (``_sanitize_ties``): one pivot per same-kind run.

    The member at a ``keep`` candle (a leg end or a pivot of the coarser scale) wins, else the
    first one.
    """
    return _sanitize_ties(level, keep)


def reduce_groups(level: Sequence[Pivot], keep: frozenset[int]) -> tuple[Pivot, ...]:
    """One pivot per R-PIV-2 equal-wick group, also across pivots of the other kind.

    The member at a ``keep`` candle wins, else the first one; the others leave and R-PIV-3 is
    applied again (the most extreme of a same-kind run stays).
    """
    marked = mark_tie_groups(level)
    chosen: dict[int, Pivot] = {}
    for pivot in marked:
        if pivot.tie_group is not None:
            current = chosen.get(pivot.tie_group)
            if current is None or (current.index not in keep and pivot.index in keep):
                chosen[pivot.tie_group] = pivot
    kept = [p for p in marked if p.tie_group is None or chosen[p.tie_group] is p]
    return enforce_alternation([replace(p, tie_group=None) for p in kept])


@dataclass(slots=True)
class TieReducedVerifier(LowerTimeframeVerifier):
    """R-FRC-5 with one measurement change: equal wicks are reduced before R-PIV-6 is read.

    Today the parser reads R-PIV-6 on the raw lower scale and reduces equal wicks afterwards.
    Here every anchored lower scale of a leg is reduced first (``reduce``; coarsest scale first,
    keeping the leg ends and the coarser scale's pivots), the leg ends are anchored again (P28),
    and then everything runs as today. Measurement only; not used by the engine.
    """

    reduce: Reducer = reduce_runs

    def _prepare(
        self, start: Pivot, end: Pivot
    ) -> tuple[int, int, dict[int, tuple[Pivot, ...] | None]] | Violation:
        prepared = LowerTimeframeVerifier._prepare(self, start, end)
        if isinstance(prepared, Violation):
            return prepared
        first, last, anchored = prepared
        keep = frozenset({first, last})
        reduced: dict[int, tuple[Pivot, ...] | None] = {}
        for scale, level in anchored.items():
            again = None
            if level is not None:
                again = anchored_level(
                    self.reduce(level, keep),
                    self.lower.candles,
                    start=(first, start.kind),
                    end=(last, end.kind),
                    scale=scale,
                )
            reduced[scale] = again
            if again is not None:
                keep = frozenset(p.index for p in again)
        if all(level is None for level in reduced.values()):
            return Violation(
                RuleId.R_PIV_3,
                f"R-PIV-3: no {self.lower.interval} scale keeps the ends of leg "
                f"{start.index}->{end.index} after the equal-wick reduction",
            )
        return first, last, reduced


#: Measurement variants of P30.3: name and reduction.
VARIANTS: tuple[tuple[str, Reducer], ...] = (
    ("V1 art arda eşit fitil", reduce_runs),
    ("V2 eşit fitil grubu", reduce_groups),
)

LegEnds = tuple[Pivot, Pivot, WavePosition]


def label_legs(count: LabelCount) -> tuple[LegEnds, ...]:
    """Each hand-made leg of ``count`` as pivots and its wave position."""
    return tuple(
        (
            Pivot(a.bar, a.time, a.price, a.kind, LABEL_PIVOT_SCALE),
            Pivot(b.bar, b.time, b.price, b.kind, LABEL_PIVOT_SCALE),
            wave_position_for_label(b.label),
        )
        for a, b in pairwise(count.pivots)
    )


def verifiers_of(label_file: LabelFile) -> dict[str, LowerTimeframeVerifier]:
    """Today's R-FRC-5 verifier per lower interval (automatic N)."""
    series = label_file.analysis_series()
    n = select_pivot_scale(series)
    out: dict[str, LowerTimeframeVerifier] = {}
    for lower in lower_inputs(label_file):
        levels = analysis_levels(series, n, lower=lower, wave_ends=False)  # measured before R-UC-5
        verifier = levels.lower_verifier(DEFAULT_MAX_DEPTH)
        assert verifier is not None
        out[lower.interval] = verifier
    return out


def leg_outside_candles(
    verifier: LowerTimeframeVerifier, start: Pivot, end: Pivot
) -> dict[int, tuple[OutsideCandle, ...]]:
    """R-PIV-6 outside candles of the leg on each lower scale where it has any (P29.2 classes).

    Empty when the lower data was not prepared for the leg (no candles, an analyzed outside
    bar, every end beyond), as in P29.2.
    """
    prepared = verifier._prepare(start, end)
    if isinstance(prepared, Violation):
        return {}
    first, last, anchored = prepared
    lower = verifier.lower
    out: dict[int, tuple[OutsideCandle, ...]] = {}
    for scale, level in zip(lower.scales, lower.levels, strict=True):
        found = anchored[scale]
        if found is not None and same_bar_high_low_bars(found):
            out[scale] = outside_candles(found, level, lower.candles, first=first, last=last)
    return out


@cache
def measured_legs(directory: Path) -> tuple[MeasuredLeg, ...]:
    """Every leg of the 1m labels in ``directory`` on 1s, 5s and 15s (automatic N)."""
    gold = discover_label_set(directory)
    verifiers = {f.path.name: verifiers_of(f) for f in second_label_files(gold)}
    # One verifier per file, interval and variant: counts sharing a leg share its memo.
    reduced = {
        file_name: {
            name: {
                interval: TieReducedVerifier(v.lower, v.outside_bars, v.max_depth, reduce=reducer)
                for interval, v in by_interval.items()
            }
            for name, reducer in VARIANTS
        }
        for file_name, by_interval in verifiers.items()
    }
    legs: list[MeasuredLeg] = []
    for key, label_file, count in gold.gold_counts():
        mine = verifiers.get(label_file.path.name)
        if mine is None:
            continue
        variants = reduced[label_file.path.name]
        upper = audit_count(label_file.analysis_series(), count, key=key, strict=True)
        for audited, ends in zip(upper.legs, label_legs(count), strict=True):
            legs.append(
                MeasuredLeg(
                    key,
                    audited.label,
                    (audited.start_bar, audited.end_bar),
                    upper.base_scale,
                    audited.verified_scale,
                    {interval: leg_result(v, *ends) for interval, v in mine.items()},
                    {
                        interval: leg_outside_candles(v, ends[0], ends[1])
                        for interval, v in mine.items()
                    },
                    {
                        name: {interval: leg_result(v, *ends) for interval, v in by.items()}
                        for name, by in variants.items()
                    },
                )
            )
    return tuple(legs)


def _name(key: str) -> str:
    """Short name of a gold count key: interval, start (and copy mark), count id."""
    stem, count = key.split("#", 1)
    _, interval, begin, rest = stem.split("_", 3)
    copy = " (1)" if rest.endswith("(1)") else ""
    return f"{interval} {begin}{copy}#{count}"


def render_summary_table(legs: Sequence[MeasuredLeg]) -> str:
    """Number of legs per outcome and lower interval."""
    rows = []
    for interval in legs[0].today:
        results = [leg.today[interval] for leg in legs]
        new = sum(leg.today[interval].verified and leg.upper_scale is None for leg in legs)
        rows.append(
            (
                interval,
                *(sum(r.outcome is outcome for r in results) for outcome in Outcome),
                sum(r.detail == RuleId.R_PIV_6.value for r in results),
                new,
            )
        )
    return _table(
        (
            "Alt aralık",
            "Doğrulandı",
            "(d)",
            "Arama sınırı",
            "(d) içinde R-PIV-6",
            "Doğrulananlardan 1m'de (R-FRC-4) doğrulanmamış olan",
        ),
        rows,
    )


def render_leg_table(legs: Sequence[MeasuredLeg]) -> str:
    """The comparison: one row per leg, one column per lower interval."""
    return _table(
        ("Altın sayım", "Bacak", "Barlar", "1m (R-FRC-4)", *legs[0].today),
        (
            (
                _name(leg.key),
                leg.label,
                f"{leg.bars[0]}→{leg.bars[1]}",
                "hayır" if leg.upper_scale is None else f"ölçek {leg.upper_scale}",
                *(r.text for r in leg.today.values()),
            )
            for leg in legs
        ),
    )


def render_scale_table(legs: Sequence[MeasuredLeg]) -> str:
    """What happened on each lower scale of each leg."""
    return _table(
        ("Altın sayım", "Bacak", *legs[0].today),
        (
            (
                _name(leg.key),
                leg.label,
                *(
                    "; ".join(f"{scale}: {text}" for scale, text in r.scales.items())
                    for r in leg.today.values()
                ),
            )
            for leg in legs
        ),
    )


def render_outside_table(legs: Sequence[MeasuredLeg]) -> str:
    """R-PIV-6 outside candles of all legs per lower interval, in the P29.2 classes."""
    rows = []
    for interval in legs[0].today:
        pairs = [found for leg in legs for found in leg.outside[interval].values()]
        found = [c for pair in pairs for c in pair]
        rows.append(
            (
                interval,
                len(pairs),
                sum(bool(leg.outside[interval]) for leg in legs),
                len(found),
                *(sum(c.cls is cls for c in found) for cls in OutsideClass),
                sum(c.both_after_ties for c in found),
            )
        )
    return _table(
        (
            "Alt aralık",
            "Engelli (bacak, ölçek)",
            "En az bir ölçekte engelli bacak",
            "Dış mum geçişi",
            *(cls.value for cls in OutsideClass),
            "Art arda eşit fitil indirgemesinden sonra da tepe+dip",
        ),
        rows,
    )


def render_variant_table(legs: Sequence[MeasuredLeg]) -> str:
    """Verified legs today and with each variant, per lower interval."""
    rows = []
    for interval in legs[0].today:
        today = [leg.today[interval] for leg in legs]
        rows.append(
            (
                "bugün",
                interval,
                sum(r.verified for r in today),
                "",
                "",
                sum(r.verified and leg.upper_scale is None for r, leg in zip(today, legs)),
                sum(text == RuleId.R_PIV_6.value for r in today for text in r.scales.values()),
            )
        )
    for name, _ in VARIANTS:
        for interval in legs[0].today:
            pairs = [(leg.today[interval], leg.variants[name][interval]) for leg in legs]
            rows.append(
                (
                    name,
                    interval,
                    sum(v.verified for _, v in pairs),
                    sum(v.verified and not t.verified for t, v in pairs),
                    sum(t.verified and not v.verified for t, v in pairs),
                    sum(
                        leg.variants[name][interval].verified and leg.upper_scale is None
                        for leg in legs
                    ),
                    sum(
                        text == RuleId.R_PIV_6.value
                        for _, v in pairs
                        for text in v.scales.values()
                    ),
                )
            )
    return _table(
        (
            "Varyant",
            "Alt aralık",
            "Doğrulanan bacak",
            "Bugüne göre yeni",
            "Bugüne göre kaybedilen",
            "Doğrulananlardan 1m'de (R-FRC-4) doğrulanmamış olan",
            "R-PIV-6 engelli (bacak, ölçek)",
        ),
        rows,
    )


def render_change_table(legs: Sequence[MeasuredLeg]) -> str:
    """Each (leg, lower interval) whose result some variant changes."""
    rows = []
    for leg in legs:
        for interval, today in leg.today.items():
            results = [leg.variants[name][interval] for name, _ in VARIANTS]
            if all(r.text == today.text for r in results):
                continue
            rows.append(
                (
                    _name(leg.key),
                    leg.label,
                    interval,
                    today.text,
                    *(r.text for r in results),
                )
            )
    if not rows:
        return "Hiçbir varyant hiçbir bacağın sonucunu değiştirmedi."
    return _table(
        ("Altın sayım", "Bacak", "Alt aralık", "Bugün", *(name for name, _ in VARIANTS)), rows
    )


def render_candle_table(files: Sequence[LabelFile]) -> str:
    """Each 1s CSV and the coarser candles made from it, with the missing seconds."""
    rows = []
    for label_file in files:
        source = label_file.lower_series
        assert source is not None
        for seconds in COARSE_SECONDS:
            made = aggregate(source, seconds)
            missing = ", ".join(f"{m:%H:%M:%S}" for m in made.missing)
            rows.append(
                (
                    f"`{label_file.lower_candles_file}`",
                    len(source),
                    f"{seconds}s",
                    len(made.series),
                    f"{len(made.missing)}: {missing}" if made.missing else "0",
                )
            )
    return _table(("1s CSV", "1s mum", "Aralık", "Üretilen mum", "Eksik saniye"), rows)


CANDLES_TEXT = (
    "İki 1m etiketin 1s alt CSV'si saat ızgarasında toplandı: open ilk, close son saniyeden, "
    "high en yüksek, low en düşük fitil, hacim toplam. Girdi `data/labels_snapshots/P29` "
    "(2026-12-10'daki `data/labels` ile aynı), çıktı `data/labels_snapshots/P30` (git dışı; "
    "sha256: `tests/data/labels_snapshot_P30.json`). `data/labels`'a yazılmadı."
)


LEGS_TEXT = (
    "İki 1m etiketin 4 sayımındaki 18 bacağın hepsi, her alt aralıkta ayrı ayrı bugünkü R-FRC-5 "
    "ile denendi (1m'de R-FRC-4 ile doğrulananlar da). Oto N; alt ölçekler N/2 ve N/4, alt mum "
    "biriminde (N=17: 8 ve 4; N=18: 9 ve 4). Sonuç ayrıştırıcının kararıdır. '(d)': "
    "doğrulanmadı, yanında düşen kural (en az ihlalli aday; aranan ölçek yoksa R-PIV-6). "
    "'Arama sınırı': ayrıştırıcı doğrulamadı, ama teşhis 40'tan fazla pivotu aramadığı için "
    "düşen kural bilinmiyor. Aynı bar aralığı birden çok sayımda bulunabilir."
)


OUTSIDE_TEXT = (
    "Dış mum ve sınıflar P29.2'deki gibi: o alt ölçekte bacağın (uçları pivot sayılan, P28) "
    "dizisinde hem tepe hem dip pivotu olan alt mum; öncelik (iii), (ii), (i). Burada 18 bacağın "
    "hepsi sayıldı (P29.2 yalnızca (d) bacaklarını saymıştı; 1s'te o bacaklar için sayılar "
    "P29.2 ile aynı, test eder). Aynı mum her bacak ve ölçekte ayrı sayılır."
)
VARIANT_TEXT = (
    "Varyant (yalnızca bu betikte; motor değişmedi): bugün ayrıştırıcı R-PIV-6'yı ham alt "
    "ölçekte okur, eşit fitilleri sonra indirger. Varyantta her alt ölçek önce indirgenir "
    "(kaba ölçekten inceye; bacak uçları ve bir üst ölçeğin pivotları korunur), uçlar yeniden "
    "pivot yapılır (P28), sonra R-FRC-5 bugünkü gibi çalışır. 'Eşit fitil' iki türlü "
    "okunabildiği için iki varyant ölçüldü. V1: ayrıştırıcının bugünkü indirgemesi "
    "(`_sanitize_ties`): art arda gelen, aynı tür eşit fiyatlı pivotlardan biri kalır. V2: "
    "R-PIV-2 eşit fitil grubundan (`tie_group`, aralarında karşı tür pivot olabilir) biri kalır, "
    "sonra R-PIV-3 yeniden uygulanır. Korunan üye yoksa ilk üye kalır."
)


#: P30.4: durations of the default verify, written by ``--slow-tests`` (machine dependent).
SLOW_TESTS = ROOT / "docs" / "quality" / "P30_slow_tests.json"
#: This report's reproduction test reads ``SLOW_TESTS``; the measurement run leaves it out.
SELF_TEST = "tests/test_coarse_lower_report.py::test_committed_report_is_reproducible"
SLOWEST = 10
DURATION_RE = re.compile(r"^(\d+(?:\.\d+)?)s\s+(setup|call|teardown)\s+(\S+)$")
#: The final pytest line, with (``-v``) or without (``-q``) its ``=`` banner.
SUMMARY_RE = re.compile(r"^=*\s*(\d+ (?:passed|failed)\b.*\bin [\d.]+s\b.*?)\s*=*$")


def slow_test_command(python: str) -> list[str]:
    """The default verify's pytest command with every duration printed."""
    return [
        *build_commands(python)[1],
        "--durations=0",
        "--durations-min=0",
        f"--deselect={SELF_TEST}",
    ]


def parse_durations(output: str) -> dict[str, object]:
    """pytest ``--durations`` output: per test and per file (setup + call + teardown)."""
    tests: dict[str, float] = {}
    summary = ""
    for line in output.splitlines():
        match = DURATION_RE.match(line.strip())
        if match is not None:
            tests[match.group(3)] = tests.get(match.group(3), 0.0) + float(match.group(1))
        found = SUMMARY_RE.match(line.strip())
        if found is not None:
            summary = found.group(1)
    files: dict[str, float] = {}
    for test, seconds in tests.items():
        name = test.split("::", 1)[0]
        files[name] = files.get(name, 0.0) + seconds
    return {
        "summary": summary,
        "tests": [
            {"test": t, "seconds": round(s, 2)}
            for t, s in sorted(tests.items(), key=lambda item: (-item[1], item[0]))
        ],
        "files": [
            {"file": f, "seconds": round(s, 2)}
            for f, s in sorted(files.items(), key=lambda item: (-item[1], item[0]))
        ],
    }


def measure_slow_tests() -> int:
    """Run the default verify's tests once and write their durations to ``SLOW_TESTS``."""
    if refuse_if_frozen(SLOW_TESTS, "coarse_lower_report"):
        return 1
    command = slow_test_command(sys.executable)
    done = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    found = parse_durations(done.stdout)
    record = {
        "command": "scripts/coarse_lower_report.py --slow-tests",
        "pytest": " ".join(["python", *command[1:]]),
        "summary": found["summary"],
        "exit_code": done.returncode,
        "tests": found["tests"][:SLOWEST],  # type: ignore[index]
        "files": found["files"][:SLOWEST],  # type: ignore[index]
    }
    SLOW_TESTS.write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return 0


def render_slow_tests() -> str:
    """The P30.4 tables from ``SLOW_TESTS``."""
    record = json.loads(SLOW_TESTS.read_text(encoding="utf-8"))
    tests = _table(
        ("#", "Test", "Süre (sn)"),
        ((i, f"`{t['test']}`", f"{t['seconds']:.2f}") for i, t in enumerate(record["tests"], 1)),
    )
    files = _table(
        ("#", "Dosya", "Toplam (sn)"),
        ((i, f"`{f['file']}`", f"{f['seconds']:.2f}") for i, f in enumerate(record["files"], 1)),
    )
    return "\n\n".join(
        [
            (
                f"Ölçüm: `{record['command']}` (pytest: `{record['pytest']}`). Sonuç: "
                f"{record['summary']}, çıkış kodu {record['exit_code']}. Süreler pytest'in "
                "setup + call + teardown toplamı; paralel koşuda (xdist) ölçüldü, makineye bağlı."
            ),
            "### En yavaş 10 test",
            tests,
            "### En yavaş 10 dosya (bir dosya tek işçide koşar, `--dist loadfile`)",
            files,
            SLOW_TEXT,
        ]
    )


SLOW_TEXT = (
    "Öneri (uygulanmadı; karar insanın). Varsayılan verify bu ölçümde 81,2 sn, 80 sn hedefinin "
    "üstünde (P29 kapısında 77,3 sn). Duvar süresini en yavaş dosya belirler; o da "
    "`test_gold_regression.py` (76 sn, dosyanın P28 rapor testi zaten `slow`). `slow` adayları, "
    "kazanç sırasıyla:\n\n"
    "1. `test_gold_regression.py::test_gold_ranks_do_not_get_worse[data/labels]` (52 sn): canlı "
    "`data/labels` ile sıra gerilemesi. En büyük kazanç; dosya 76 sn'den yaklaşık 24 sn'ye iner.\n"
    "2. `test_kind_mismatch_pruning.py::test_real_xrp_valid_count_sets_equal_with_and_without_"
    "pruning` (N=10 35 sn, N=15 11 sn): P15.4 budamasının eşitlik ispatı, gerçek XRP; budama "
    "kodu değişmedikçe sonucu değişmez.\n"
    "3. `test_gold_regression.py::test_committed_p19_report_is_reproducible` (24 sn): dondurulmuş "
    "P19 raporu. P28 rapor testi gibi `slow` olabilir.\n"
    "4. `test_coarse_lower_report.py` (P30, 25 sn): süre `measured_legs` önbelleğini ilk dolduran "
    "teste yazılır (19 sn). Ölçüm betiğinin testleri motoru korumaz; birim testleri hariç gerçek "
    "veri testleri `slow` olabilir.\n\n"
    "1 ve 3 aynı dosyada; ikisi birlikte işaretlenirse o dosya kritik yoldan çıkar. "
    "`tests/test_verify_script.py`'deki `slow` listesine yeni dosya eklenmesi de karar ister "
    "(2 ve 4)."
)


def render_report(directory: Path) -> str:
    """The whole ``docs/quality/P30_coarse_lower.md`` for the labels in ``directory``."""
    files = second_label_files(discover_label_set(directory))
    legs = measured_legs(directory)
    sections = [
        "# P30 — 1m etiketler için kaba alt veri (5s, 15s)",
        (
            "Üretim (yeniden üretilebilir, elle düzenlenmez):\n\n"
            f"```\n.venv312/Scripts/python.exe {COMMAND}\n```\n\n"
            "Yalnızca ölçüm: motor, API eşlemesi (1m→1s) ve kural belgesi değişmedi."
        ),
        "## P30.1 — Üretilen mumlar",
        CANDLES_TEXT,
        render_candle_table(files),
        "## P30.2 — R-FRC-5: 1s, 5s, 15s",
        LEGS_TEXT,
        render_summary_table(legs),
        "### Bacak bacak karşılaştırma",
        render_leg_table(legs),
        "### Alt ölçekler",
        render_scale_table(legs),
        "## P30.3 — R-PIV-6 dış mumları ve eşit fitil indirgemesi",
        OUTSIDE_TEXT,
        render_outside_table(legs),
        VARIANT_TEXT,
        render_variant_table(legs),
        "### Sonucu değişen (bacak, alt aralık)",
        render_change_table(legs),
        "## P30.4 — Varsayılan verify'da en yavaş testler",
        render_slow_tests(),
    ]
    return "\n\n".join(sections) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Write the coarser candles, or print or write the report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--write-candles", action="store_true")
    parser.add_argument("--slow-tests", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.slow_tests:
        return measure_slow_tests()
    if args.write_candles:
        write_candles(CANDLES_DIR, candle_files(args.dir))
        return 0
    if args.out is not None and refuse_if_frozen(args.out, "coarse_lower_report"):
        return 1
    text = render_report(args.dir)
    if args.out is None:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
        sys.stdout.write(text)
    else:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
