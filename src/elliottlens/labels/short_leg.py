"""LBL-SHORT-LEG: labeling guideline on leg length (P25.4, docs/contracts/label_format.md).

Not an Elliott rule (no ``R-*`` id, not in ``docs/elliott_rules.md``): a hand-made leg shorter
than ``SHORT_LEG_MIN_CANDLES`` candles (both end candles included) cannot show its inner
structure on the label's own candles. Such a leg is a check warning (an error until the P35
gate: the audit no longer searches inner structure) unless the label file carries lower
timeframe candles (v2.1) and the leg spans at least ``SHORT_LEG_MIN_CANDLES`` lower candles between its R-FRC-5 lower ends (inside each end bar, the earliest lower candle
holding the bar's extreme). Pure and deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise

from elliottlens.labels.types import LabelCount, LabelFile
from elliottlens.parser.lower_tf import align_candles, leg_lower_candle_count

LBL_SHORT_LEG = "LBL-SHORT-LEG"
#: Contract "LBL-SHORT-LEG": minimum leg length in candles, end candles included.
SHORT_LEG_MIN_CANDLES: int = 8


@dataclass(frozen=True, slots=True)
class ShortLeg:
    """A leg below the threshold on both timeframes.

    Attributes:
        label: Leg label (label of its end pivot).
        leg_index: 0-based leg of the count.
        start_bar: Start bar.
        end_bar: End bar.
        candles: Length in label candles (end candles included).
        lower_candles: Length in lower candles; ``None`` when not measurable there.
        lower_given: Whether the file has lower timeframe candles at all.
    """

    label: str
    leg_index: int
    start_bar: int
    end_bar: int
    candles: int
    lower_candles: int | None
    lower_given: bool = False

    @property
    def message(self) -> str:
        """Human readable finding (Turkish, like the other ``LBL-*`` messages)."""
        text = (
            f"bacak {self.label} ({self.start_bar}->{self.end_bar}) {self.candles} mum "
            f"< {SHORT_LEG_MIN_CANDLES}"
        )
        if not self.lower_given:
            return text + "; alt zaman dilimi verisi yok (lower_candles_file)"
        if self.lower_candles is None:
            return text + "; alt zaman dilimi mumları bacağın her mumunu kapsamıyor"
        return text + f"; alt zaman diliminde de {self.lower_candles} mum < {SHORT_LEG_MIN_CANDLES}"


def short_legs(label_file: LabelFile, count: LabelCount) -> tuple[ShortLeg, ...]:
    """The legs of ``count`` that fail LBL-SHORT-LEG on its own timeframe, in count order."""
    lower = None
    given = label_file.lower_of(count)
    if given is not None:
        lower = align_candles(label_file.candles_of(count), given.series, given.interval)
    out: list[ShortLeg] = []
    for index, (a, b) in enumerate(pairwise(count.pivots)):
        candles = b.bar - a.bar + 1
        if candles >= SHORT_LEG_MIN_CANDLES:
            continue
        lower_candles = (
            None
            if lower is None
            else leg_lower_candle_count(
                lower[0],
                lower[1],
                start_bar=a.bar,
                start_kind=a.kind,
                end_bar=b.bar,
                end_kind=b.kind,
            )
        )
        if lower_candles is not None and lower_candles >= SHORT_LEG_MIN_CANDLES:
            continue
        out.append(
            ShortLeg(b.label, index, a.bar, b.bar, candles, lower_candles, lower is not None)
        )
    return tuple(out)


__all__ = ["LBL_SHORT_LEG", "SHORT_LEG_MIN_CANDLES", "ShortLeg", "short_legs"]
