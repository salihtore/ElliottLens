#!/usr/bin/env python3
"""Measure the R-PIV-6 outside candles that block (d) legs on the lower data (P29.2).

    .venv312/Scripts/python.exe scripts/piv6_lower_report.py --out docs/quality/P29_piv6_lower.md

For every (leg, lower scale) of a cause (d) leg (R-FRC-5 tried, not verified) whose status is
"R-PIV-6 outside candle", the outside candles are put into disjoint classes: (iii) flat
(high == low), else (ii) at least one of the two pivots is in an R-PIV-2 equal-wick group, else
(i) a real single-candle high and low. Then it measures, only here, which legs would lose the
block if a class were not counted and what the leg's diagnosis would be.

Measurement only: the engine, the pivots and the rules are not changed. Without ``--out`` the
report is printed. Deterministic: the same labels give the same bytes.
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from enum import Enum
from itertools import pairwise
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from frozen_guard import refuse_if_frozen

from elliottlens.api.service import analysis_levels
from elliottlens.data.schema import Candle
from elliottlens.labels.audit import (
    DEFAULT_MAX_DEPTH,
    LABEL_PIVOT_SCALE,
    audit_count,
    wave_position_for_label,
)
from elliottlens.labels.goldset import GoldSet, discover_label_set
from elliottlens.parser.lower_tf import LowerTimeframe, anchored_level
from elliottlens.parser.near_miss import LegScaleStatus, diagnose_leg
from elliottlens.parser.recursive import _sanitize_ties, same_bar_high_low_bars
from elliottlens.pivots.alternation import enforce_alternation
from elliottlens.pivots.scale_selection import select_pivot_scale
from elliottlens.pivots.types import Pivot
from elliottlens.validators.types import WavePosition

DEFAULT_DIR = ROOT / "data" / "labels"
COMMAND = "scripts/piv6_lower_report.py --out docs/quality/P29_piv6_lower.md"
EXAMPLES_PER_CLASS = 3


class OutsideClass(Enum):
    """Class of an outside candle (disjoint; FLAT before TIED before SINGLE)."""

    SINGLE = "(i) gerçek tek mum tepe+dip"
    TIED = "(ii) eşit fitil grubu üyesi (R-PIV-2)"
    FLAT = "(iii) düz mum (high == low)"


SCENARIOS: tuple[tuple[str, frozenset[OutsideClass]], ...] = (
    ("(ii) sayılmasa", frozenset({OutsideClass.TIED})),
    ("(iii) sayılmasa", frozenset({OutsideClass.FLAT})),
    ("(ii) ve (iii) sayılmasa", frozenset({OutsideClass.TIED, OutsideClass.FLAT})),
)
#: The scenario of the per-leg outcome table.
BOTH = SCENARIOS[-1][1]


@dataclass(frozen=True, slots=True)
class OutsideCandle:
    """One lower candle that is both a high and a low pivot inside a leg on one scale.

    Attributes:
        index: Lower candle index.
        candle: The candle.
        high_tied: Its high pivot is in an R-PIV-2 group of the scale.
        low_tied: Its low pivot is in an R-PIV-2 group of the scale.
        at_end: It is one of the leg's two R-FRC-5 end candles.
        both_after_ties: It still carries both kinds after the parser's tie reduction.
    """

    index: int
    candle: Candle
    high_tied: bool
    low_tied: bool
    at_end: bool
    both_after_ties: bool

    @property
    def cls(self) -> OutsideClass:
        """The candle's class."""
        return classify_outside_candle(
            self.candle, high_tied=self.high_tied, low_tied=self.low_tied
        )


@dataclass(frozen=True, slots=True)
class MeasuredLeg:
    """A (d) leg that R-PIV-6 blocks on at least one lower scale.

    Attributes:
        key: Gold count key.
        label: Leg label.
        bars: Analyzed start and end bar.
        lower: Aligned lower timeframe.
        start: Lower index and kind of the start end.
        end: Lower index and kind of the end end.
        position: Wave position of the leg.
        statuses: Today's status of every usable lower scale, coarsest first.
        blocked: The outside candles of each blocked scale, coarsest first.
    """

    key: str
    label: str
    bars: tuple[int, int]
    lower: LowerTimeframe
    start: tuple[int, str]
    end: tuple[int, str]
    position: WavePosition
    statuses: dict[int, LegScaleStatus]
    blocked: dict[int, tuple[OutsideCandle, ...]]

    @property
    def fully_blocked(self) -> bool:
        """Every lower scale of the leg is blocked."""
        return set(self.blocked) == set(self.statuses)


def classify_outside_candle(candle: Candle, *, high_tied: bool, low_tied: bool) -> OutsideClass:
    """Class of an outside candle: flat, else tied, else single."""
    if candle.high == candle.low:
        return OutsideClass.FLAT
    return OutsideClass.TIED if high_tied or low_tied else OutsideClass.SINGLE


def outside_candles(
    anchored: Sequence[Pivot],
    level: Sequence[Pivot],
    candles: Sequence[Candle],
    *,
    first: int,
    last: int,
) -> tuple[OutsideCandle, ...]:
    """Outside candles of a leg's ``anchored`` pivots; ties are read from the scale's ``level``."""
    tied = {(p.index, p.kind) for p in level if p.tie_group is not None}
    reduced = same_bar_high_low_bars(_sanitize_ties(anchored, frozenset({first, last})))
    return tuple(
        OutsideCandle(
            index=i,
            candle=candles[i],
            high_tied=(i, "H") in tied,
            low_tied=(i, "L") in tied,
            at_end=i in (first, last),
            both_after_ties=i in reduced,
        )
        for i in sorted(same_bar_high_low_bars(anchored))
    )


def block_lifts(found: Iterable[OutsideCandle], ignored: frozenset[OutsideClass]) -> bool:
    """Whether no counted outside candle is left when the ``ignored`` classes do not count."""
    return all(c.cls in ignored for c in found)


def level_without(level: Sequence[Pivot], indices: frozenset[int]) -> tuple[Pivot, ...]:
    """``level`` without the pivots of the candles ``indices``, alternating again (R-PIV-3)."""
    return enforce_alternation([p for p in level if p.index not in indices], preserve_ties=True)


def measure(gold: GoldSet) -> tuple[list[MeasuredLeg], int]:
    """The R-PIV-6 blocked (d) legs of ``gold`` (automatic N) and the number of all (d) legs."""
    legs: list[MeasuredLeg] = []
    total = 0
    for key, label_file, count in gold.gold_counts():
        if label_file.lower is None:
            continue
        series = label_file.analysis_series()
        # The report was measured before R-UC-5 (P47).
        analysis = analysis_levels(
            series, select_pivot_scale(series), lower=label_file.lower, wave_ends=False
        )
        verifier = analysis.lower_verifier(DEFAULT_MAX_DEPTH)
        lower = analysis.lower
        assert verifier is not None and lower is not None
        audit = audit_count(series, count, key=key, lower=label_file.lower, strict=True)
        for leg, (a, b) in zip(audit.legs, pairwise(count.pivots), strict=True):
            if leg.lower is None:
                continue
            total += 1
            position = wave_position_for_label(b.label)
            diagnosis = verifier.diagnose(
                Pivot(a.bar, a.time, a.price, a.kind, LABEL_PIVOT_SCALE),
                Pivot(b.bar, b.time, b.price, b.kind, LABEL_PIVOT_SCALE),
                DEFAULT_MAX_DEPTH - 1,
                position,
            ).diagnosis
            if diagnosis is None:
                continue
            start, end = (diagnosis.start_bar, a.kind), (diagnosis.end_bar, b.kind)
            statuses = {lv.scale: lv.status for lv in diagnosis.levels}
            blocked: dict[int, tuple[OutsideCandle, ...]] = {}
            for scale, level in zip(lower.scales, lower.levels, strict=True):
                if statuses.get(scale) is not LegScaleStatus.OUTSIDE_BAR:
                    continue
                anchored = anchored_level(level, lower.candles, start=start, end=end, scale=scale)
                assert anchored is not None
                blocked[scale] = outside_candles(
                    anchored, level, lower.candles, first=start[0], last=end[0]
                )
            if blocked:
                legs.append(
                    MeasuredLeg(
                        key,
                        b.label,
                        (a.bar, b.bar),
                        lower,
                        start,
                        end,
                        position,
                        statuses,
                        blocked,
                    )
                )
    return legs, total


def lifted_scales(leg: MeasuredLeg, ignored: frozenset[OutsideClass]) -> tuple[int, ...]:
    """Blocked scales of ``leg`` that lose the block when ``ignored`` classes do not count."""
    return tuple(s for s, found in leg.blocked.items() if block_lifts(found, ignored))


def outcome_without(leg: MeasuredLeg, ignored: frozenset[OutsideClass]) -> tuple[bool, str]:
    """Whether the leg would be verified, and each scale's status, without ``ignored`` candles.

    Measurement assumption: an ignored outside candle is no boundary on its scale (both of its
    pivots leave the sequence, as ``without_outside_bars`` does on a count scale) and R-PIV-3
    is applied again; a leg end stays a pivot (P28.5). ``diagnose_leg`` then runs as today.
    """
    usable: dict[int, tuple[Pivot, ...]] = {}
    texts: dict[int, str] = {}
    for scale, level in zip(leg.lower.scales, leg.lower.levels, strict=True):
        gone = frozenset(c.index for c in leg.blocked.get(scale, ()) if c.cls in ignored)
        anchored = anchored_level(
            level_without(level, gone) if gone else level,
            leg.lower.candles,
            start=leg.start,
            end=leg.end,
            scale=scale,
        )
        if anchored is None:
            texts[scale] = "uç aşılıyor (R-PIV-3)"
        else:
            usable[scale] = anchored
    verified = False
    if usable:
        diagnosis = diagnose_leg(
            usable,
            start_bar=leg.start[0],
            end_bar=leg.end[0],
            scale=max(usable),
            remaining_depth=DEFAULT_MAX_DEPTH - 1,
            wave_position=leg.position,
        )
        verified = diagnosis.verified_scale is not None
        for lv in diagnosis.levels:
            if lv.verified:
                texts[lv.scale] = f"doğrulandı ({lv.candidates[0].structure.value})"
            elif lv.status is LegScaleStatus.SEARCHED:
                rules = "aday yok"
                if lv.candidates:
                    top = lv.candidates[0]
                    rules = f"{top.structure.value}: " + ", ".join(
                        v.rule_id.value + (f"({v.leg})" if v.leg else "") for v in top.violations
                    )
                texts[lv.scale] = f"arandı, doğrulanmadı ({rules})"
            elif lv.status is LegScaleStatus.SEARCH_BOUND:
                assert lv.sub_leg_count is not None
                texts[lv.scale] = f"arama sınırı ({lv.sub_leg_count + 1} pivot)"
            else:
                texts[lv.scale] = STATUS_TEXT[lv.status]
    return verified, "; ".join(f"{s}: {texts[s]}" for s in sorted(texts, reverse=True))


STATUS_TEXT: dict[LegScaleStatus, str] = {
    LegScaleStatus.ATOMIC: "atomik",
    LegScaleStatus.OUTSIDE_BAR: "R-PIV-6 sürüyor",
    LegScaleStatus.MISSING_ENDPOINT: "uç pivot değil",
    LegScaleStatus.DEPTH_BUDGET: "derinlik bütçesi",
}


def _name(key: str) -> str:
    """Short name of a gold count key: symbol, interval, start (and copy mark), count id."""
    stem, count = key.split("#", 1)
    symbol, interval, begin, rest = stem.split("_", 3)
    copy = " (1)" if rest.endswith("(1)") else ""
    return f"{symbol}_{interval} {begin}{copy}#{count}"


def _row(cells: Iterable[object]) -> str:
    return "| " + " | ".join(str(c) for c in cells) + " |"


def _table(header: Sequence[str], rows: Iterable[Iterable[object]]) -> str:
    return "\n".join([_row(header), _row("---" for _ in header), *(_row(r) for r in rows)])


def _unique(legs: Sequence[MeasuredLeg]) -> dict[tuple[str, int, int], OutsideCandle]:
    """Distinct (label file, scale, candle); the same candle is in legs of several counts."""
    return {
        (leg.key.split("#", 1)[0], scale, c.index): c
        for leg in legs
        for scale, found in leg.blocked.items()
        for c in found
    }


def render_class_table(legs: Sequence[MeasuredLeg]) -> str:
    """Outside candles per class: occurrences, distinct candles, pairs that contain one."""
    all_found = [c for leg in legs for found in leg.blocked.values() for c in found]
    pairs = [found for leg in legs for found in leg.blocked.values()]
    unique = _unique(legs)
    rows = []
    for cls in OutsideClass:
        mine = [c for c in all_found if c.cls is cls]
        rows.append(
            (
                cls.value,
                len(mine),
                sum(c.cls is cls for c in unique.values()),
                sum(any(c.cls is cls for c in found) for found in pairs),
                sum(c.high_tied and c.low_tied for c in mine),
                sum(c.both_after_ties for c in mine),
            )
        )
    rows.append(
        (
            "toplam",
            len(all_found),
            len(unique),
            len(pairs),
            sum(c.high_tied and c.low_tied for c in all_found),
            sum(c.both_after_ties for c in all_found),
        )
    )
    return _table(
        (
            "Sınıf",
            "Geçiş",
            "Farklı (dosya, ölçek, mum)",
            "İçeren (bacak, ölçek)",
            "Tepe ve dibin ikisi de eşit fitilli",
            "Eşit fitil indirgemesinden sonra da tepe+dip",
        ),
        rows,
    )


def render_example_table(legs: Sequence[MeasuredLeg]) -> str:
    """The first distinct candles of each class, one per leg."""
    rows = []
    for cls in OutsideClass:
        seen: set[tuple[str, int]] = set()
        for leg in legs:
            pick = next(
                (
                    (scale, c)
                    for scale, found in leg.blocked.items()
                    for c in found
                    if c.cls is cls and (leg.key.split("#", 1)[0], c.index) not in seen
                ),
                None,
            )
            if pick is None or len(seen) == EXAMPLES_PER_CLASS:
                continue
            scale, c = pick
            seen.add((leg.key.split("#", 1)[0], c.index))
            tied = [t for t, on in (("H", c.high_tied), ("L", c.low_tied)) if on]
            rows.append(
                (
                    cls.value,
                    _name(leg.key),
                    leg.label,
                    f"{leg.lower.interval}, {scale}",
                    f"{c.candle.timestamp:%Y-%m-%d %H:%M:%S}",
                    f"{c.candle.high:g} / {c.candle.low:g}",
                    ", ".join(tied) or "yok",
                )
            )
        if not seen:
            rows.append((cls.value, "yok", "", "", "", "", ""))
    return _table(
        ("Sınıf", "Altın sayım", "Bacak", "Alt, ölçek", "Mum (UTC)", "High / Low", "Eşit fitilli"),
        rows,
    )


def render_pair_table(legs: Sequence[MeasuredLeg]) -> str:
    """Every blocked (leg, scale) with its outside candles per class."""
    rows = []
    for leg in legs:
        for scale, found in leg.blocked.items():
            counts = Counter(c.cls for c in found)
            rows.append(
                (
                    _name(leg.key),
                    leg.label,
                    f"{leg.bars[0]}→{leg.bars[1]}",
                    leg.lower.interval,
                    scale,
                    *(counts[cls] for cls in OutsideClass),
                    "evet" if any(c.at_end for c in found) else "hayır",
                )
            )
    return _table(
        (
            "Altın sayım",
            "Bacak",
            "Barlar",
            "Alt",
            "Ölçek",
            "(i)",
            "(ii)",
            "(iii)",
            "Dış mum bacak ucunda",
        ),
        rows,
    )


def render_scenario_table(legs: Sequence[MeasuredLeg]) -> str:
    """Legs and (leg, scale) pairs that lose the block, and legs that would be verified."""
    full = [leg for leg in legs if leg.fully_blocked]
    pairs = sum(len(leg.blocked) for leg in legs)
    rows = []
    for name, ignored in SCENARIOS:
        rows.append(
            (
                name,
                f"{sum(len(lifted_scales(leg, ignored)) for leg in legs)}/{pairs}",
                f"{sum(bool(lifted_scales(leg, ignored)) for leg in legs)}/{len(legs)}",
                f"{sum(bool(lifted_scales(leg, ignored)) for leg in full)}/{len(full)}",
                f"{sum(outcome_without(leg, ignored)[0] for leg in legs)}/{len(legs)}",
            )
        )
    return _table(
        (
            "Varsayım",
            "Engeli kalkan (bacak, ölçek)",
            "En az bir ölçekte engeli kalkan bacak",
            "Bunlardan bugün her ölçekte engelli olan",
            "Doğrulanan bacak",
        ),
        rows,
    )


def render_outcome_table(legs: Sequence[MeasuredLeg]) -> str:
    """Each leg's lower scales when classes (ii) and (iii) are not counted."""
    rows = []
    for leg in legs:
        verified, text = outcome_without(leg, BOTH)
        rows.append((_name(leg.key), leg.label, "evet" if verified else "hayır", text))
    return _table(("Altın sayım", "Bacak", "Doğrulanır mı", "Alt ölçekler"), rows)


def render_report(directory: Path) -> str:
    """The whole ``docs/quality/P29_piv6_lower.md`` for the gold set in ``directory``."""
    legs, total = measure(discover_label_set(directory))
    pairs = [found for leg in legs for found in leg.blocked.values()]
    ends = sum(any(c.at_end for c in found) for found in pairs)
    distinct = {(leg.key.split("#", 1)[0], leg.bars) for leg in legs}
    sections = [
        "# P29 — Alt veride R-PIV-6 dış mum teşhisi",
        (
            "Üretim (yeniden üretilebilir, elle düzenlenmez):\n\n"
            f"```\n.venv312/Scripts/python.exe {COMMAND}\n```\n\n"
            "Yalnızca ölçüm: motor, pivotlar ve kural belgesi değişmedi. Oto N, `data/labels`."
        ),
        "## P29.1 — Güncel veriyle P28 raporu",
        P29_1_TEXT,
        "## P29.2 — Dış mum sınıfları",
        (
            f"Alt veride doğrulanmayan (d) bacak: {total}. R-PIV-6'ya en az bir alt ölçekte "
            f"takılan: {len(legs)} ({len(distinct)} farklı bar aralığı), her alt ölçekte "
            f"takılan: {sum(leg.fully_blocked for leg in legs)}. Takılan (bacak, ölçek): "
            f"{len(pairs)}; {ends} tanesinde dış mum bacağın ucunda, {len(pairs) - ends} "
            "tanesinde yalnızca içinde."
        ),
        CLASS_TEXT,
        render_class_table(legs),
        "### Örnekler",
        render_example_table(legs),
        "### (Bacak, ölçek) bazında",
        render_pair_table(legs),
        "## Sayılmasaydı (yalnızca betikte)",
        SCENARIO_TEXT,
        render_scenario_table(legs),
        "### (ii) ve (iii) sayılmasa bacak bacak sonuç",
        render_outcome_table(legs),
        "Karar soruları: `PROGRESS.md` > \"Kural soruları\" (P29.3).",
    ]
    return "\n\n".join(sections) + "\n"


P29_1_TEXT = (
    "Veri: `data/labels`, genişletilmiş backfill'den sonra (2026-12-10 16:51); kopyası "
    "`data/labels_snapshots/P29`. P28'e göre yalnızca 5 alt CSV değişti: iki uca tam üst mumlar "
    "halinde mum eklendi (AVAX 5m 504 → 528, SOL 5m 105 → 117, SOL 1m 245 → 255, SOL 1s "
    "9960 → 10080 ve 1980 → 2100). Eski alt mumların hiçbiri silinmedi ya da değişmedi.\n\n"
    "`gold_report.py --phase P28 --out gold_tmp.md` bu veriyle çalıştırıldı: çıktı dondurulmuş "
    "`P28_gold_report.md` ile satır satır aynı, **fark yok**. Eklenen mumlar ilk pivottan önce "
    "ve son pivottan sonra; bacak uçları da P28.5'ten beri pay olmadan pivot sayılıyor. Bu veride "
    "pay hiçbir bacağın sonucunu değiştirmedi. Canlı veri testleri yeşil; tick uyarıları aynı "
    "3 satır. Aşağıdaki dış mum ölçümü de P28 ve P29 verisiyle aynı sonucu verir."
)
CLASS_TEXT = (
    "Dış mum: o alt ölçekte hem tepe hem dip pivotu olan alt mum. Her mum tek sınıfa girer, "
    "öncelik (iii), (ii), (i). Eşit fitil grubu, pivot motorunun `tie_group`'udur: fiyatı tam "
    "eşit, art arda gelen aynı tür pivotlar (aralarında karşı tür pivot olabilir). 'Geçiş' aynı "
    "mumu her bacak ve ölçekte ayrı sayar. 'İndirgemeden sonra da tepe+dip': ayrıştırıcının "
    "eşit fitil indirgemesi (`_sanitize_ties`: uç olan üye, yoksa ilki) uygulandığında mum yine "
    "iki pivotu birden taşıyor."
)
SCENARIO_TEXT = (
    "Engel, ölçekte sayılan hiçbir dış mum kalmazsa kalkar. Engelin kalkması doğrulama "
    "değildir; son sütun ve alttaki tablo bunu ayrıca ölçer. Ölçüm varsayımı (kural değil): "
    "sayılmayan dış mum o ölçekte sınır olmaz (iki pivotu da diziden çıkar, sayım ölçeğindeki "
    "bugünkü davranış gibi), R-PIV-3 yeniden uygulanır, bacak uçları pivot kalır (P28.5). "
    "'Arama sınırı': teşhis 40'tan fazla pivotu aramaz; bu bacakların doğrulanıp "
    "doğrulanmayacağı ölçülmedi."
)


def main(argv: Sequence[str] | None = None) -> int:
    """Print or write the report."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    if args.out is not None and refuse_if_frozen(args.out, "piv6_lower_report"):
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
