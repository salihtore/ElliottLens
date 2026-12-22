"""Pydantic request and response schemas for the ElliottLens FastAPI service."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

from elliottlens.labeling.reasons import REJECTION_REASON_CODES
from elliottlens.parser.decision import CountStatus
from elliottlens.parser.unverified import UnverifiedReason
from elliottlens.pivots.types import PivotKind
from elliottlens.scoring.ranking import DEFAULT_TOP_K, PossibleRole

# /analyze response schema. 1.0: implicit (no field, OpenAPI "0.0.1"); 1.1 (P16.2/P16.3):
# ``score_breakdown.diagonal_overlap``, ``ranked_counts[].end_provisional`` (R-DEC-5).
# 1.2 (P18.2): single ``diagonal`` + ``diagonal_variant`` (R-DIA-2/3), ``wxyxz``.
# 1.3 (P20.3): ``ranked_counts[].in_progress.tentative_extreme`` (R-DEC-5, information only).
# 1.4 (P22.3): ``ranked_counts[].in_progress.overshoot_extreme`` (R-DEC-5, information only;
# P22.1) and the ``include_candles`` query parameter (P22.2; false -> ``candles: []``).
# 1.5 (P24.6): ``candle_count`` / ``first_timestamp`` / ``last_timestamp`` (P24.3),
# ``SessionOut.structure_changed`` (P24.5), ``POST /sessions/{id}/close`` (P24.2), idempotent
# re-send of identical candles (P24.1), tree pivot guarantee in the contract (P24.4).
# 1.6 (P25.3): optional ``lower_candles`` + ``lower_interval`` on ``/analyze`` and sessions
# (R-FRC-5), tree nodes verified on them carry ``verified_timeframe``; ``/health`` reports
# ``version`` and ``api_schema_version``; ``POST /labels/check``.
# 1.7 (P27.2): lower candles within one price tick of a bar's high/low are accepted (data
# consistency, not an Elliott rule) and listed in ``lower_warnings`` (``LOWER_CANDLES_TICK``);
# ``POST /labels/check`` reports them as ``LBL-LOWER-TICK`` warnings.
# 1.8 (P31): the structures ``double_zigzag``, ``triple_zigzag``, ``double_combo`` and
# ``triple_combo`` replace ``wxy``/``wxyxz`` (R-WXY-1); ``ranked_counts[].possible_role``
# (R-DIA-8); optional tree key ``triangle_ended`` (R-CMB-4); ``score_breakdown.diagonal_shape``
# (G-DIA-2), ``score_breakdown.diagonal_overlap`` is deprecated and always 1.0 (R-DIA-7).
# 1.9 (P32.3): ``POST /labels/check`` reports every leg's source (``legs[]``: ``engine`` or
# ``label`` with ``inner_count_id``); inner counts of label format v2.3 are audited in their
# position and decide their parent leg; import errors ``LBL-INNER-*`` (``LBL-ALIGN`` is gone).
# 1.10 (P33.4, label format v2.4): ``POST /labels/check`` reports every count's timeframe and
# normalized pivots (``counts[]``), takes one CSV per timeframe (``candles_csvs``) and has the
# severity ``info`` (``LBL-PRICE``). 1.10 comes after 1.9: compare the parts as numbers.
# 1.11 (P35.2): ``POST /labels/check`` trusts the user on the legs without an inner count
# (``legs[].source`` ``user``, no R-FRC-3); request ``strict`` is the check of 1.10; response
# ``strict`` and ``leg_summary``. 1.12 (P35 gate): ``LBL-SHORT-LEG`` is a warning (no effect on
# ``ok``); new warning ``LBL-PIVOT-SCALE``.
# 1.13 (P36.2): range analysis: optional ``selection`` on ``/analyze`` (response ``selection``);
# ``ranked_counts[].possible_role`` ``triangle_4bx`` for a root triangle (R-TRI-2), only there.
# 1.14 (P37.1): optional ``include_unverified`` on ``/analyze`` (response ``unverified_counts``,
# ``total_unverified_counts``, ``unverified_truncated``); without it they are null.
# 1.15 (P38): ``variants_truncated`` (R-PIV-2 equal-wick variant limit, always present);
# ``unverified_counts[].verified_same_endpoints``; the unverified list keeps the best candidate
# per (first pivot, last pivot, structure), at most 10, and ``total_unverified_counts`` counts
# those groups.
# 1.16 (P47): ``ranked_counts[].harmony_ratio`` (G-HRM-1, information only). Same fields, new
# rules: R-UC-5 (a five-wave leg starts and ends at its extremes) and N = 9 besides the
# automatic N of a range analysis (R-PIV-5); ``POST /labels/check`` has the error ``R-UC-5``.
# 1.17 (P48): ``fallback_count`` (R-DEC-8): without a valid count, the best count dropped only
# for R-UC-5, with its breaches; else null. Every older field is unchanged.
# P52 keeps 1.17 (no field changes): up to three candidates per group in ``unverified_counts``;
# above the equal-wick limit the candle is chosen by the inner structure of its two legs.
# 1.18 (P53): a range analysis counts from the range's real start to its real end (R-PIV-5).
# ``range_ends`` (selected and used ends), ``early_counts`` and ``total_early_counts`` (counts
# that stop before the end), ``range_message``. ``selection`` and bar 0 are the used range. Other
# analyses: the defaults, nothing else changes.
# P54 keeps 1.18 (no field changes): the used range lies inside the selected one, ``range_ends``
# may be null in a range analysis too, and R-UC-5 also holds for its three-wave legs.
API_SCHEMA_VERSION: str = "1.18"


class CandleIn(BaseModel):
    """Single OHLCV candle bar input."""

    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = Field(ge=0.0, default=0.0)


class SelectionIn(BaseModel):
    """P36.2 (1.13): open times of the first and last selected candle (both in ``candles``)."""

    start: datetime
    end: datetime


class AnalyzeRequest(BaseModel):
    """Input payload for ``POST /analyze``."""

    candles: list[CandleIn]
    symbol: str | None = None
    timeframe: str | None = None
    analysis_mode: Literal["recent", "full"] = "recent"
    # R-PIV-5: ``None`` -> the base scale N is selected automatically.
    pivot_scale: int | None = Field(default=None, ge=1)
    max_depth: int = Field(default=2, ge=1, le=4)
    top_k: int = Field(default=DEFAULT_TOP_K, ge=1, le=10)
    truncated_start: bool = False
    check_gaps: bool = True
    # R-FRC-5 (P25.3): candles of one lower timeframe (a proper divisor of ``timeframe``)
    # that verify legs no R-FRC-4 scale verifies; both or neither.
    lower_candles: list[CandleIn] | None = None
    lower_interval: str | None = None
    # P36.2 (1.13): analyze only this range; the other ``candles`` are margin that confirms
    # pivots at its edges (R-PIV-1). ``None`` -> every candle is analyzed (no range analysis).
    selection: SelectionIn | None = None
    # P37.1 (1.14): also list the candidates whose only violation is R-FRC-3
    # (``unverified_counts``). The counts, scores and order do not depend on it.
    include_unverified: bool = False


class PivotOut(BaseModel):
    """Serialized pivot point extracted from OHLCV wicks."""

    index: int
    timestamp: datetime
    price: float
    kind: PivotKind
    scale: int
    tie_group: int | None = None


class ScoreBreakdownOut(BaseModel):
    """Guideline score breakdown for a single ranked count."""

    total: float
    fibonacci: float
    alternation: float
    time_ratio: float
    # Deprecated since 1.8: the overlap is a rule (R-DIA-7), every returned diagonal has it.
    diagonal_overlap: float = 1.0
    # G-DIA-2: share of the tree's diagonals that do not expand (1.0 without diagonal).
    diagonal_shape: float = 1.0


class InvalidationOut(BaseModel):
    """Structural invalidation level with governing rule ID."""

    price: float
    rule_id: str
    reason: str


class TentativeExtremeOut(BaseModel):
    """P20.3 (R-DEC-5): unconfirmed extreme of the ``in_progress`` tail — information only.

    The candidate for the next pivot: the lowest low after a High start pivot, the highest
    high after a Low one (earliest bar on equal prices). Not a pivot, never labeled, not in
    any count and no effect on the ranking.
    """

    bar: int
    timestamp: datetime
    price: float
    kind: PivotKind
    rule_id: Literal["R-DEC-5"] = "R-DEC-5"


class OvershootExtremeOut(BaseModel):
    """P22.1 (R-DEC-5 geçici bitiş): the tail's extreme in the count's direction — info only.

    Set only on an ``end_provisional`` count: the highest high after a High end pivot, the
    lowest low after a Low one (earliest bar on equal prices), i.e. how far price passed the
    end. Not a pivot, never labeled, not in any count and no effect on the ranking.
    """

    bar: int
    timestamp: datetime
    price: float
    kind: PivotKind
    rule_id: Literal["R-DEC-5"] = "R-DEC-5"


class InProgressWaveOut(BaseModel):
    """R-DEC-5 ``in_progress`` tail: the swing after the count's end, up to the last candle.

    Not labeled, not verified and not a count node; drawn dashed without a label.
    ``direction`` is the tail's net price move (count-end price -> last close).
    """

    start_bar: int
    end_bar: int
    direction: Literal["up", "down"]
    start_price: float
    current_price: float
    rule_id: Literal["R-DEC-5"] = "R-DEC-5"
    # P20.3: unconfirmed extreme since the start pivot (information only).
    tentative_extreme: TentativeExtremeOut | None = None
    # P22.1: extreme in the count's direction; null unless the count is end_provisional.
    overshoot_extreme: OvershootExtremeOut | None = None


class RankedCountOut(BaseModel):
    """Single ranked Elliott Wave count with confidence, invalidation, and wave tree."""

    rank: int
    confidence: float
    score_breakdown: ScoreBreakdownOut
    invalidation: InvalidationOut
    tree: dict[str, Any]
    in_progress: InProgressWaveOut | None = None
    # R-DEC-5: later price already exceeded the invalidation level (count ranked last).
    invalidated_by_price: bool = False
    # P11.4/P14.3 (R-FRC-4): verified legs / attempted legs of ``tree`` (legs never attempted
    # because of the depth budget are excluded and counted in ``out_of_budget``); reporting
    # only, not in the score.
    verified_ratio: float = 0.0
    out_of_budget: int = 0
    # P15.6: shared by counts with the same pivots and every score component equal (rank of
    # the group's first member); null without an equal partner. Counts are never merged.
    tie_group: int | None = None
    # R-DEC-5 geçici bitiş (P16.3): price after the end passed the end pivot in the count's
    # direction; the last wave is open ("5?", "C?"). Valid, not an invalidation, no rank effect.
    end_provisional: bool = False
    # R-DIA-8 (P31.1): a finished triple zigzag/combo whose end price later passed, with an
    # opposite pivot in between, is no correction: possibly wave 1 of a 3-3-3-3-3 diagonal.
    # Recent mode only; ``end_provisional`` is then false and waves 2-5 are not labeled.
    # R-TRI-2 (P36.2): ``triangle_4bx``: a root triangle (range analysis only) is possibly a
    # wave 4, B or X; ``end_provisional`` keeps its own meaning.
    possible_role: PossibleRole | None = None
    # G-HRM-1 (P47): how evenly the corrections are sized (0-1, 1 = they disappear on the same
    # higher timeframe). Information only: never in the order, the score or the validity. null
    # with fewer than two corrections (three legs) or without a known higher timeframe.
    harmony_ratio: float | None = None


class WaveEndViolationOut(BaseModel):
    """P48 (1.17): a five-wave leg of the fallback count that is not at its extreme (R-UC-5)."""

    rule_id: Literal["R-UC-5"] = "R-UC-5"
    message: str
    # Wave labels from the root down to the leg (["3"], ["C", "5"]); [] = the whole count.
    leg: list[str]
    # Which end of the leg, and the label of that point ("0" = the start of a first leg).
    side: Literal["start", "end"]
    point: str
    bar: int
    timestamp: datetime
    price: float
    # The real extreme inside the leg: its candle (the earliest on equal wicks) and wick.
    extreme_bar: int
    extreme_timestamp: datetime
    extreme_price: float
    # The leg was judged on these lower timeframe candles (R-FRC-5) and both timestamps are
    # theirs (the bars are the analyzed ones); null = on the analyzed candles.
    interval: str | None = None


class FallbackCountOut(BaseModel):
    """P48 (1.17), R-DEC-8: the best count dropped only for R-UC-5. Not a valid count."""

    # Same fields as a listed count; ``rank`` is always 1, ``tie_group`` null and
    # ``invalidated_by_price`` false (such a count is no fallback).
    count: RankedCountOut
    # Every pivot of ``count.tree`` in bar order (they need not be in the response's lists).
    pivots: list[PivotOut]
    # At least one.
    violations: list[WaveEndViolationOut]


class RuleRejectionDiagnostic(BaseModel):
    """Most common rule violation recorded while rejecting candidate counts."""

    rule_id: str
    count: int
    message: str


class NearMissViolationOut(BaseModel):
    """One violated rule of a near-miss candidate (P13.2)."""

    rule_id: str
    message: str
    # Leg label the violation is about ("1".."5", "A".."E", "W"/"X"/"Y"...); None = whole pattern.
    leg: str | None


class NearMissLegOut(BaseModel):
    """One leg of a near-miss candidate."""

    label: str
    start_bar: int
    end_bar: int
    verified: bool
    structure: str


class NearMissOut(BaseModel):
    """Best rejected candidate with every rule it violates (R-DEC-2; never drawn as a count)."""

    structure: str
    scale: int
    start_bar: int
    end_bar: int
    pivot_indices: list[int]
    violation_count: int
    violations: list[NearMissViolationOut]
    legs: list[NearMissLegOut]
    # P14.2: candidates of the same structure + bar range merged into this best one.
    variant_count: int = 1


class UnverifiedLegOut(BaseModel):
    """One leg of an unverified count (1.14, P37.1).

    ``wanted``: the inner structure the pattern needs, ``motive`` (5) or ``corrective`` (3).
    ``structure``: the verified structure; ``None`` for an unverified leg, which is never
    labeled as a 5 or a 3 (R-FRC-3). ``reason``, ``rule_id`` and ``message`` say why it is
    unverified and are ``None`` for a verified leg.
    """

    label: str
    start_bar: int
    end_bar: int
    wanted: Literal["motive", "corrective"]
    verified: bool
    structure: str | None
    reason: UnverifiedReason | None
    rule_id: str | None
    message: str | None


class UnverifiedCountOut(BaseModel):
    """A candidate that breaks no rule but R-FRC-3: the inner structure of at least one leg is
    not verified (1.14, P37.1). It is NOT a count and must not be drawn as one.

    ``rank`` orders this list only (same order as the counts: R-DEC-5, R-DEC-6, score);
    ``score`` is the guideline score of the boundaries, no confidence.
    """

    rank: int
    structure: str
    scale: int
    pivot_indices: list[int]
    score: float
    invalidation: InvalidationOut
    invalidated_by_price: bool
    possible_role: PossibleRole | None = None
    unverified_leg_count: int = Field(ge=1)
    legs: list[UnverifiedLegOut]
    # 1.15 (P38): a verified count (any of ``total_valid_counts``) has the same first and last
    # pivot. A warning, not a filter: the candidate stays in the list.
    verified_same_endpoints: bool = False


class AnalysisDiagnostics(BaseModel):
    """Explain pivot extraction and candidate rejection for one analysis request."""

    pivot_counts_by_scale: dict[int, int]
    attempted_groupings: int
    rejected_by_rule: list[RuleRejectionDiagnostic]
    # R-FRC-4: verification-only scales below the base N (N/2, N/4, at least 2).
    verification_scales: list[int] = []


class LowerWarningOut(BaseModel):
    """P27.2 (1.7): a bar whose high/low is within one tick of its lower candles' extreme.

    Accepted as data rounding (data consistency check of the R-FRC-5 input, not an Elliott
    rule); more than one tick is the ``LOWER_CANDLES_INCONSISTENT`` error. ``tick`` is one unit
    of the finest decimal place among the upper and lower prices (trailing zeros dropped).
    """

    code: Literal["LOWER_CANDLES_TICK"]
    bar: int = Field(ge=0)
    timestamp: datetime
    side: Literal["high", "low"]
    price: float
    lower_price: float
    tick: float
    message: str


class SelectionOut(BaseModel):
    """P36.2 (1.13): the analyzed range and the margin candles given around it.

    1.18: the range between the used ends (``range_ends``), not the one of the request.

    ``margin_full`` is the number of margin candles per side every count scale can use
    (R-PIV-1 on 4N); with fewer, pivots near that edge may be missing on the coarser scales.
    """

    start: datetime
    end: datetime
    margin_before: int = Field(ge=0)
    margin_after: int = Field(ge=0)
    margin_full: int = Field(ge=1)


class RangeEndOut(BaseModel):
    """P53 (1.18): one end of a range analysis, as selected and as used (R-PIV-5).

    ``kind``: ``L`` = a low, ``H`` = a high; both prices are the candles' wicks of that kind.
    ``shift``: candles from the selected end to the used one, positive = later.
    """

    kind: PivotKind
    selected_timestamp: datetime
    selected_price: float
    timestamp: datetime
    price: float
    shift: int


class RangeEndsOut(BaseModel):
    """P53 (1.18): where the range really starts and ends (R-PIV-5)."""

    direction: Literal["up", "down"]
    start: RangeEndOut
    end: RangeEndOut


class AnalyzeResponse(BaseModel):
    """Complete analysis response returned by ``POST /analyze`` and ``GET /counts/{id}``."""

    # Response schema version (also the OpenAPI version). Stored responses written before it
    # existed read as the current version's defaults.
    api_schema_version: str = API_SCHEMA_VERSION
    count_id: str
    symbol: str | None
    timeframe: str | None
    analysis_mode: Literal["recent", "full"]
    pivot_scale: int
    # R-PIV-5: True when ``pivot_scale`` was selected automatically (user gave no N).
    pivot_scale_auto: bool = False
    status: CountStatus
    fallback_label: str | None
    tentative: bool
    total_valid_counts: int
    pivots: list[PivotOut]
    # R-FRC-4: fine-scale pivots referenced by returned trees (verification only; not count
    # levels). Bars already in ``pivots`` are not repeated.
    verification_pivots: list[PivotOut] = []
    ranked_counts: list[RankedCountOut]
    verified_substructures: list[dict[str, Any]]
    # P13.2: only when no valid count exists; best 3 rejected candidates with all violations.
    near_misses: list[NearMissOut] = []
    # P14.2/P15.5: True when a near-miss budget ran out (partial near-miss result).
    near_misses_truncated: bool = False
    # P15.5: "step_budget" (deterministic) or "clock_ceiling" (safety ceiling); None if complete.
    near_misses_truncated_reason: Literal["step_budget", "clock_ceiling"] | None = None
    candles: list[CandleIn]
    diagnostics: AnalysisDiagnostics
    # P24.3 (1.5): the analyzed candle sequence (bar n = its n-th candle), also with
    # ``include_candles=false``: its length and first/last open times (UTC).
    candle_count: int = Field(ge=0)
    first_timestamp: datetime
    last_timestamp: datetime
    # P27.2 (1.7): one-tick lower candle differences, in bar order (empty without lower
    # candles or when they match exactly). Information only; the analysis is unchanged.
    lower_warnings: list[LowerWarningOut] = []
    # P36.2 (1.13): set only for a range analysis; bar 0 is then ``selection.start``.
    selection: SelectionOut | None = None
    # P37.1 (1.14): candidates whose only violation is R-FRC-3; no counts, apart from
    # ``ranked_counts``. All three are null unless ``include_unverified`` was true.
    # P38 (1.15), P52: the first three candidates of every (first pivot, last pivot, structure),
    # at most 10; ``total_unverified_counts`` is the number of those groups.
    unverified_counts: list[UnverifiedCountOut] | None = None
    total_unverified_counts: int | None = None
    # True: the search bound was reached; narrower ranges were not searched, the total is a minimum.
    unverified_truncated: bool | None = None
    # P38 (1.15), R-PIV-2: a count scale had more than 1024 equal-wick choices, so only one candle
    # of every equal-wick group was used (P52: the one with more of its two neighbouring legs
    # verified inside, the first one when equal). Always present; false otherwise.
    variants_truncated: bool = False
    # P48 (1.17), R-DEC-8: only when ``ranked_counts`` is empty, and null when every dropped
    # count breaks another rule too or is invalidated by price. Not a valid count: ``status`` and
    # ``total_valid_counts`` do not know it.
    fallback_count: FallbackCountOut | None = None
    # P53 (1.18), R-PIV-5: set only for a range analysis: the selected and the used ends; null
    # there too when the selection has no two usable turns (P54, see ``range_message``). Every
    # count starts at ``range_ends.start``; those in ``ranked_counts``, ``unverified_counts`` and
    # ``fallback_count`` end at ``range_ends.end``.
    range_ends: RangeEndsOut | None = None
    # The best valid counts that stop before the end, at most 10, ranked on their own (rank 1..),
    # and how many there are. ``status`` and ``total_valid_counts`` do not know them.
    early_counts: list[RankedCountOut] = []
    total_early_counts: int = 0
    # "bu başlangıçtan sayım bulunamadı" when neither list has a count; no other start is tried.
    # P54: another text when the selection has no two usable turns (every list is empty then).
    range_message: str | None = None

    @model_validator(mode="before")
    @classmethod
    def range_from_candles(cls, data: Any) -> Any:
        """A response stored before 1.5 has no range fields: read them from its ``candles``."""
        if isinstance(data, dict) and "candle_count" not in data and data.get("candles"):
            candles = data["candles"]

            def stamp(c: Any) -> Any:
                return c["timestamp"] if isinstance(c, dict) else c.timestamp

            return {
                **data,
                "candle_count": len(candles),
                "first_timestamp": stamp(candles[0]),
                "last_timestamp": stamp(candles[-1]),
            }
        return data


class LiveCandleIn(CandleIn):
    """Candle sent to a live session (P20.1): only closed candles are accepted.

    ``timestamp`` is the candle's open time; ``closed: false`` (e.g. a still-forming kline)
    is refused with ``CANDLE_NOT_CLOSED``.
    """

    closed: bool = True


class SessionCreateRequest(BaseModel):
    """Input payload for ``POST /sessions`` (P20.1)."""

    symbol: str = Field(min_length=1)
    # Candle interval: <count><s|m|h|d|w>, e.g. "5m", "1h" (case-sensitive; "1M" refused).
    interval: str
    # R-PIV-5: "auto" -> the base scale N is selected for every analysis.
    pivot_scale: Annotated[int, Field(ge=1, strict=True)] | Literal["auto"] = "auto"
    candles: list[LiveCandleIn] = Field(min_length=1)
    analysis_mode: Literal["recent", "full"] = "recent"
    max_depth: int = Field(default=2, ge=1, le=4)
    top_k: int = Field(default=DEFAULT_TOP_K, ge=1, le=10)
    # R-FRC-5 (P25.3): lower timeframe of the session (closed candles only, like ``candles``).
    lower_interval: str | None = None
    lower_candles: list[LiveCandleIn] | None = None


class CandlesAppendRequest(BaseModel):
    """Input payload for ``POST /sessions/{id}/candles`` (P20.1): newly closed candles."""

    candles: list[LiveCandleIn] = Field(min_length=1)
    # R-FRC-5 (P25.3): newly closed lower timeframe candles (session needs ``lower_interval``).
    lower_candles: list[LiveCandleIn] | None = None


class SessionOut(BaseModel):
    """Public state of a live session (P20.1)."""

    api_schema_version: str = API_SCHEMA_VERSION
    session_id: str
    symbol: str
    interval: str
    pivot_scale: int | Literal["auto"]
    analysis_mode: Literal["recent", "full"]
    candle_count: int
    last_timestamp: datetime
    # Last access + TTL: the session is dropped if not used before this time.
    expires_at: datetime
    # P24.5 (1.5): the next analysis rebuilds the structure (a new pivot was confirmed, N
    # changed, or nothing analyzed yet; compared with the session's last analysis). False:
    # it only updates the price-dependent part (R-DEC-5, in_progress), fast.
    structure_changed: bool


class HealthResponse(BaseModel):
    """Service liveness payload (P25.3: package version and API schema version)."""

    status: Literal["ok"] = "ok"
    version: str
    api_schema_version: str = API_SCHEMA_VERSION


class LabelCheckRequest(BaseModel):
    """Input payload for ``POST /labels/check`` (P25.3, crypto-chart request 9).

    ``label_file`` is a label file of ``docs/contracts/label_format.md`` (schema_version 1 or
    2); ``candles_csv`` is the text of the CSV its ``candles_file`` names. P25.4 (v2.1):
    ``lower_candles_csv`` is the text of the CSV its ``lower_candles_file`` names (R-FRC-5).
    1.10 (v2.4): ``candles_csvs`` maps a timeframe to the text of the CSV ``candles_files`` names
    for it. The file's own ``interval`` is always read from ``candles_csv``: an entry for it, or
    for a timeframe ``candles_files`` does not name, is ignored.
    1.11 (P35): ``strict`` true has the engine verify the legs without an inner count
    (R-FRC-3/4/5, the check of 1.10); by default the user is trusted on them.
    """

    label_file: dict[str, Any]
    candles_csv: str
    lower_candles_csv: str | None = None
    candles_csvs: dict[str, str] | None = None
    strict: bool = False


class LabelCheckIssueOut(BaseModel):
    """One finding of ``POST /labels/check``.

    ``severity`` "error" blocks the import (label contract ``LBL-*`` codes); "warning" does
    not (v1 conversion notes, ``LBL-SHORT-LEG`` and ``LBL-PIVOT-SCALE`` since 1.12, Elliott rule
    findings ``R-*`` of the audit); "info" (1.10) needs no
    change (``LBL-PRICE``: a pivot drawn off its candle's wick, free price). ``label`` is the
    pivot label, ``leg_index`` the 0-based leg of the count ending at that pivot (the first
    leg for the count's first pivot); ``None`` when the finding has no place in a count.
    ``base_scale`` is the scale N of a rule finding (auto N or N_label), else ``None``.
    """

    severity: Literal["error", "warning", "info"]
    code: str
    message: str
    count_id: str | None = None
    label: str | None = None
    leg_index: int | None = None
    base_scale: int | None = None


class LabelCheckLegOut(BaseModel):
    """One leg of a count in one audit of ``POST /labels/check`` (1.9, P32.3).

    ``source``: ``"label"`` when the leg's primary inner count (label format v2.3,
    ``inner_count_id``) decides it; otherwise ``"user"`` (1.11: trusted, not checked) or, with
    ``strict``, ``"engine"`` (R-FRC-3/4/5). ``verified``: the inner count is valid (label), the
    engine verified the leg (engine); always true for user: accepted, not checked. ``audit``:
    ``"auto"`` (automatic N, R-PIV-5) or ``"n_label"`` (N_label, P19.2); ``base_scale`` is
    that N. ``leg_index`` is 0-based, ``label`` the label of the leg's end pivot.
    """

    count_id: str
    label: str
    leg_index: int
    source: Literal["user", "label", "engine"]
    verified: bool
    audit: Literal["auto", "n_label"]
    base_scale: int
    inner_count_id: str | None = None


class LabelCheckLegSummaryOut(BaseModel):
    """Legs of a checked label file per source (1.11, P35.2), each leg counted once.

    ``rejected``: legs of any source with ``verified`` false. All zero when the file is not
    imported.
    """

    user: int
    label: int
    engine: int
    rejected: int


class LabelCheckPivotOut(BaseModel):
    """One pivot of a checked count (1.10, label format v2.4).

    ``time`` / ``price``: as drawn (the label file). ``normalized_time`` / ``normalized_price``:
    the point the audit reads: the candle's high (H) or low (L), R-MEAS-1; at the ends of an
    inner count on a smaller timeframe, the parent pivot's price and the candle holding it.
    """

    label: str
    kind: Literal["H", "L"]
    time: datetime
    price: float
    normalized_time: datetime
    normalized_price: float


class LabelCheckCountOut(BaseModel):
    """One count of a checked label file (1.10): the timeframe it was judged on, its pivots."""

    count_id: str
    interval: str
    pivots: list[LabelCheckPivotOut]


class LabelCheckResponse(BaseModel):
    """Output payload for ``POST /labels/check``: ``ok`` = no error, i.e. the import succeeds
    (1.12: ``LBL-SHORT-LEG`` is a warning). ``short_leg_min_candles`` is the ``LBL-SHORT-LEG``
    threshold used (P25.4; clients read it from here). ``legs`` (1.9): every leg's source per audit; ``counts``
    (1.10): every checked count's timeframe and normalized pivots, in file order. A count left out
    because it reaches past the last candle (``LBL-BEYOND-LAST`` warning) is in neither. Both are
    empty when the file is not imported. ``strict`` (1.11) is the request's; ``leg_summary``
    (1.11): legs per source."""

    api_schema_version: str = API_SCHEMA_VERSION
    ok: bool
    strict: bool
    short_leg_min_candles: int
    leg_summary: LabelCheckLegSummaryOut
    issues: list[LabelCheckIssueOut]
    legs: list[LabelCheckLegOut] = Field(default_factory=list)
    counts: list[LabelCheckCountOut] = Field(default_factory=list)


class ReviewDecisionRequest(BaseModel):
    """Human review decision submitted for a saved analysis count."""

    decision: Literal["approve", "reject", "correct"]
    reason: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def validate_rejection_reason(self) -> ReviewDecisionRequest:
        if self.decision == "reject" and self.reason not in REJECTION_REASON_CODES:
            allowed = ", ".join(sorted(REJECTION_REASON_CODES))
            raise ValueError(f"Rejected counts require a reason tag from: {allowed}")
        return self


class ReviewDecisionResponse(BaseModel):
    """Persisted human review decision."""

    decision_id: int
    count_id: str
    decision: Literal["approve", "reject", "correct"]
    reason: str | None
    created_at: datetime


__all__ = [
    "API_SCHEMA_VERSION",
    "AnalysisDiagnostics",
    "AnalyzeRequest",
    "AnalyzeResponse",
    "CandleIn",
    "CandlesAppendRequest",
    "HealthResponse",
    "InProgressWaveOut",
    "InvalidationOut",
    "LiveCandleIn",
    "LowerWarningOut",
    "OvershootExtremeOut",
    "PivotOut",
    "RankedCountOut",
    "ReviewDecisionRequest",
    "ReviewDecisionResponse",
    "RuleRejectionDiagnostic",
    "ScoreBreakdownOut",
    "SessionCreateRequest",
    "SessionOut",
    "TentativeExtremeOut",
    "UnverifiedCountOut",
    "UnverifiedLegOut",
]
