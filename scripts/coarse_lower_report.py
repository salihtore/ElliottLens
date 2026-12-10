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
import math
import sys
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import Enum
from functools import cache
from itertools import groupby, pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.api.service import analysis_levels
from elliottlens.data.schema import OHLCV_COLUMNS, Candle, OHLCVSeries
from elliottlens.labels.audit import (
    DEFAULT_MAX_DEPTH,
    LABEL_PIVOT_SCALE,
    audit_count,
    wave_position_for_label,
)
from elliottlens.labels.goldset import GoldSet, discover_label_set
from elliottlens.labels.types import LabelFile
from elliottlens.parser.lower_tf import LowerTimeframeInput, LowerTimeframeVerifier
from elliottlens.parser.near_miss import LegScaleDiagnosis, LegScaleStatus, NearMiss
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.pivots.types import Pivot
from elliottlens.rules import RuleId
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
    """

    key: str
    label: str
    bars: tuple[int, int]
    base_scale: int
    upper_scale: int | None
    today: dict[str, LegResult]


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


@cache
def measured_legs(directory: Path) -> tuple[MeasuredLeg, ...]:
    """Every leg of the 1m labels in ``directory`` on 1s, 5s and 15s (automatic N)."""
    gold = discover_label_set(directory)
    verifiers: dict[str, dict[str, LowerTimeframeVerifier]] = {}
    scales: dict[str, int] = {}
    for label_file in second_label_files(gold):
        series = label_file.analysis_series()
        name = label_file.path.name
        scales[name] = select_pivot_scale(series)
        verifiers[name] = {}
        for lower in lower_inputs(label_file):
            verifier = analysis_levels(series, scales[name], lower=lower).lower_verifier(
                DEFAULT_MAX_DEPTH
            )
            assert verifier is not None
            verifiers[name][lower.interval] = verifier
    legs: list[MeasuredLeg] = []
    for key, label_file, count in gold.gold_counts():
        name = label_file.path.name
        if name not in verifiers:
            continue
        upper = audit_count(label_file.analysis_series(), count, key=key)
        for audited, (a, b) in zip(upper.legs, pairwise(count.pivots), strict=True):
            start = Pivot(a.bar, a.time, a.price, a.kind, LABEL_PIVOT_SCALE)
            end = Pivot(b.bar, b.time, b.price, b.kind, LABEL_PIVOT_SCALE)
            position = wave_position_for_label(b.label)
            legs.append(
                MeasuredLeg(
                    key,
                    b.label,
                    (a.bar, b.bar),
                    scales[name],
                    audited.verified_scale,
                    {
                        interval: leg_result(verifier, start, end, position)
                        for interval, verifier in verifiers[name].items()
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


def _row(cells: Iterable[object]) -> str:
    return "| " + " | ".join(str(c) for c in cells) + " |"


def _table(header: Sequence[str], rows: Iterable[Iterable[object]]) -> str:
    return "\n".join([_row(header), _row("---" for _ in header), *(_row(r) for r in rows)])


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
    ]
    return "\n\n".join(sections) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """Write the coarser candles, or print or write the report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--write-candles", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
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
