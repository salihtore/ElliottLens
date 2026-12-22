export type PivotKind = "H" | "L";
export type ReviewDecision = "approve" | "reject" | "correct";

/** API schema version these types describe (P23.4, P24.6, P25.3, P27.2, P31.1, P32.3, P33.4, P36.2, P37.1, P38, P48, P53; `api_schema_version` in responses). */
export const API_SCHEMA_VERSION = "1.18";

export interface CandleDto {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
}

export interface PivotDto {
  index: number;
  timestamp: string;
  price: number;
  kind: PivotKind;
  scale: number;
  tie_group: number | null;
}

export interface WaveNodeDto {
  degree: number;
  label: string;
  structure: string;
  start_pivot_index: number;
  end_pivot_index: number;
  pivot_indices: number[];
  rules_used: string[];
  tentative: boolean;
  /** False for base-degree legs without interior pivots (R-FRC-4): never labeled. */
  verified: boolean;
  /** Pivot scale N whose pivots verified this node's internal structure. */
  verification_scale: number | null;
  /** R-FRC-4 (P15.3): scale the leg was verified on after any descent; null if unverified. */
  verified_scale?: number | null;
  /** R-FRC-5 (1.6): lower interval that verified this leg; absent without lower candles. */
  verified_timeframe?: string;
  /** R-FRC-5 (1.6): sub-wave count found on the lower timeframe (leaf node, no children). */
  lower_subwave_count?: number;
  /** R-CMB-4 (1.8): such a leaf is a combo that ends with a triangle. */
  triangle_ended?: boolean;
  children: WaveNodeDto[];
}

export interface ScoreBreakdownDto {
  total: number;
  fibonacci: number;
  alternation: number;
  time_ratio: number;
  /** Deprecated (schema 1.8): the overlap is a rule now (R-DIA-7); always 1. */
  diagonal_overlap?: number;
  /** G-DIA-2 (schema 1.8): share of the tree's diagonals that do not expand. */
  diagonal_shape?: number;
}

export interface InvalidationDto {
  price: number;
  rule_id: string;
  reason: string;
}

export interface RankedCountDto {
  rank: number;
  confidence: number;
  score_breakdown: ScoreBreakdownDto;
  invalidation: InvalidationDto;
  tree: WaveNodeDto;
  in_progress: InProgressWaveDto | null;
  /** R-DEC-5: later price already exceeded the invalidation level (ranked last). */
  invalidated_by_price?: boolean;
  /** R-FRC-4 (P11.4/P14.3): verified legs / attempted legs of the tree; reporting only. */
  verified_ratio?: number;
  /** P14.3: legs not attempted because of the depth budget (excluded from verified_ratio). */
  out_of_budget?: number;
  /** P15.6: shared id of counts with equal pivots and scores (rank of the first member). */
  tie_group?: number | null;
  /** R-DEC-5 geçici bitiş (P16.3): end pivot passed later in the count's direction; last wave open. */
  end_provisional?: boolean;
  /**
   * "diagonal_wave_1" (R-DIA-8, 1.8): not a correction but possibly wave 1 of a 3-3-3-3-3 diagonal.
   * "triangle_4bx" (R-TRI-2, 1.13): root triangle of a range analysis, possibly wave 4, B or X.
   */
  possible_role?: "diagonal_wave_1" | "triangle_4bx" | null;
  /**
   * G-HRM-1 (1.16): how evenly the corrections are sized, 0-1. Information only (no effect on
   * the order or the score); null with fewer than two corrections.
   */
  harmony_ratio?: number | null;
}

/** R-DEC-5 in_progress tail after the count end: dashed, unlabeled, never verified. */
export interface InProgressWaveDto {
  start_bar: number;
  end_bar: number;
  direction: "up" | "down";
  start_price: number;
  current_price: number;
  rule_id: "R-DEC-5";
  /** P20.3 (schema 1.3): next pivot candidate after the start pivot; information only. */
  tentative_extreme?: TentativeExtremeDto | null;
  /** P22.1 (schema 1.4): extreme in the count's direction; null unless end_provisional. */
  overshoot_extreme?: OvershootExtremeDto | null;
}

/**
 * P20.3 (R-DEC-5): unconfirmed extreme of the in_progress tail: the lowest low after a High
 * start pivot, the highest high after a Low one (earliest bar on ties). Not a pivot, never
 * labeled, no effect on the ranking.
 */
export interface TentativeExtremeDto {
  bar: number;
  timestamp: string;
  price: number;
  kind: PivotKind;
  rule_id: "R-DEC-5";
}

/**
 * P22.1 (R-DEC-5 geçici bitiş): how far price passed an end_provisional count's end: the
 * highest high after a High end pivot, the lowest low after a Low one (earliest bar on ties).
 * Information only.
 */
export interface OvershootExtremeDto {
  bar: number;
  timestamp: string;
  price: number;
  kind: PivotKind;
  rule_id: "R-DEC-5";
}

export interface AnalyzeResponseDto {
  /** API schema version of the response ("1.5", see API_SCHEMA_VERSION). */
  api_schema_version?: string;
  count_id: string;
  symbol: string | null;
  timeframe: string | null;
  analysis_mode: "recent" | "full";
  pivot_scale: number;
  /** R-PIV-5 (P12.7): true when the API selected pivot_scale (no N given). */
  pivot_scale_auto?: boolean;
  status: "counted" | "corrective_or_uncertain";
  fallback_label: string | null;
  tentative: boolean;
  total_valid_counts: number;
  pivots: PivotDto[];
  /** Fine-scale pivots referenced by trees (R-FRC-4 verification only; not count levels). */
  verification_pivots?: PivotDto[];
  ranked_counts: RankedCountDto[];
  verified_substructures: WaveNodeDto[];
  near_misses?: NearMissDto[];
  /** P14.2: true when the near-miss time budget ran out (partial result). */
  near_misses_truncated?: boolean;
  /** P15.5: "step_budget" (deterministic) or "clock_ceiling" (safety ceiling). */
  near_misses_truncated_reason?: "step_budget" | "clock_ceiling" | null;
  /** Analyzed candles; [] when requested with include_candles=false (P22.2). */
  candles: CandleDto[];
  diagnostics: AnalysisDiagnosticsDto;
  /** P24.3 (1.5): analyzed candle count (bar n = n-th candle), also with include_candles=false. */
  candle_count?: number;
  /** P24.3 (1.5): open time of the first analyzed candle (UTC, ISO 8601). */
  first_timestamp?: string;
  /** P24.3 (1.5): open time of the last analyzed candle (UTC, ISO 8601). */
  last_timestamp?: string;
  /** P27.2 (1.7): one-tick lower candle differences (information only), in bar order. */
  lower_warnings?: LowerWarningDto[];
  /** P36.2 (1.13): the analyzed range of a range analysis (bar 0 = its start); else null. */
  selection?: SelectionDto | null;
  /**
   * P37.1 (1.14): candidates whose only obstacle is R-FRC-3 (a leg's inner structure is not
   * verified); null unless the request had include_unverified: true. NOT counts: never draw
   * them as a count; ranked_counts, scores and order do not depend on them.
   * P38 (1.15), P52: the first three of every (first pivot, last pivot, structure), at most 10.
   */
  unverified_counts?: UnverifiedCountDto[] | null;
  /**
   * P37.1 (1.14) / P38 (1.15): number of (first pivot, last pivot, structure) groups found (a
   * minimum when unverified_truncated); else null.
   */
  total_unverified_counts?: number | null;
  /** P37.1 (1.14): true = the search bound was reached (narrower ranges not searched). */
  unverified_truncated?: boolean | null;
  /**
   * P38 (1.15), R-PIV-2: a count scale had more than 1024 equal-wick choices; only one
   * candle of every equal-wick group was used ("varyantlar kesildi"; P52: the one with more of its
   * two neighbouring legs verified inside). Always present.
   */
  variants_truncated?: boolean;
  /**
   * P48 (1.17), R-DEC-8: only when ranked_counts is empty: the best count dropped only for
   * R-UC-5. NOT a valid count: draw it with its warning, never track it. null otherwise.
   */
  fallback_count?: FallbackCountDto | null;
  /** P53 (1.18), R-PIV-5: selected and used ends of a range analysis; null without two turns. */
  range_ends?: RangeEndsDto | null;
  /** P53 (1.18): valid counts from the same start that stop before the end, at most 10. */
  early_counts?: RankedCountDto[];
  /** P53 (1.18): number of all such counts (not part of total_valid_counts). */
  total_early_counts?: number;
  /** P53 (1.18): set when neither ranked_counts nor early_counts has a count. */
  range_message?: string | null;
}

/** P53 (1.18), R-PIV-5: where the range really starts and ends. */
export interface RangeEndsDto {
  direction: "up" | "down";
  start: RangeEndDto;
  end: RangeEndDto;
}

/** P53 (1.18): one end as selected and as used; shift in candles, positive = later. */
export interface RangeEndDto {
  kind: PivotKind;
  selected_timestamp: string;
  selected_price: number;
  timestamp: string;
  price: number;
  shift: number;
}

/** P48 (1.17), R-DEC-8: the fallback count, its pivots and its R-UC-5 breaches (at least one). */
export interface FallbackCountDto {
  /** Same fields as a listed count; rank is 1, tie_group null, invalidated_by_price false. */
  count: RankedCountDto;
  /** Every pivot of count.tree, in bar order. */
  pivots: PivotDto[];
  violations: WaveEndViolationDto[];
}

/** P48 (1.17): a five-wave leg of the fallback count that is not at its extreme (R-UC-5). */
export interface WaveEndViolationDto {
  rule_id: "R-UC-5";
  message: string;
  /** Wave labels from the root to the leg (["C"], ["C", "5"]); [] = the whole count. */
  leg: string[];
  side: "start" | "end";
  /** Label of the point; "0" = the start of a first leg. */
  point: string;
  bar: number;
  timestamp: string;
  price: number;
  /** The real extreme inside the leg (earliest candle on equal wicks). */
  extreme_bar: number;
  extreme_timestamp: string;
  extreme_price: number;
  /** Lower timeframe whose candles both timestamps are (R-FRC-5); null = the analyzed ones. */
  interval: string | null;
}

/**
 * P37.1 (1.14): body field of `POST /analyze` and `POST /analysis-jobs` (default false).
 * true adds unverified_counts to the response; every other field stays the same.
 */
export interface AnalyzeUnverifiedOptionDto {
  include_unverified?: boolean;
}

/** P37.1 (1.14): why a leg is unverified (see docs/contracts/analysis_api.md). */
export type UnverifiedReason =
  | "LEG_TOO_SHORT"
  | "NO_INNER_PIVOT"
  | "OUTSIDE_BAR"
  | "INNER_COUNT_NOT_VERIFIED";

/** P37.1 (1.14): one leg of an unverified candidate; reason fields are null when verified. */
export interface UnverifiedLegDto {
  label: string;
  start_bar: number;
  end_bar: number;
  wanted: "motive" | "corrective";
  verified: boolean;
  structure: string | null;
  reason: UnverifiedReason | null;
  rule_id: string | null;
  message: string | null;
}

/** P37.1 (1.14): "inner structure not verified" candidate; rank orders this list only. */
export interface UnverifiedCountDto {
  rank: number;
  structure: string;
  scale: number;
  pivot_indices: number[];
  score: number;
  invalidation: InvalidationDto;
  invalidated_by_price: boolean;
  possible_role?: "diagonal_wave_1" | "triangle_4bx" | null;
  unverified_leg_count: number;
  legs: UnverifiedLegDto[];
  /**
   * P38 (1.15): a verified count has the same first and last pivot. A warning shown with the
   * candidate, not a filter.
   */
  verified_same_endpoints?: boolean;
}

/** P36.2 (1.13), P53: the used range (see range_ends) and the candles around it (margin_full = 4N). */
export interface SelectionDto {
  start: string;
  end: string;
  margin_before: number;
  margin_after: number;
  margin_full: number;
}

/**
 * P27.2 (1.7): a bar whose high/low is within one price tick of its lower candles' extreme.
 * Accepted as data rounding (data consistency, not an Elliott rule); more than one tick is
 * the LOWER_CANDLES_INCONSISTENT error.
 */
export interface LowerWarningDto {
  code: "LOWER_CANDLES_TICK";
  bar: number;
  timestamp: string;
  side: "high" | "low";
  price: number;
  lower_price: number;
  /** One unit of the finest decimal place among the prices (trailing zeros dropped). */
  tick: number;
  message: string;
}

export interface NearMissViolationDto {
  rule_id: string;
  message: string;
  /** Leg label ("1".."5", "A".."E", "W"...), null = whole pattern. */
  leg: string | null;
}

export interface NearMissLegDto {
  label: string;
  start_bar: number;
  end_bar: number;
  verified: boolean;
  structure: string;
}

/** P13.2: best rejected candidate with all its violations (only when no count exists). */
export interface NearMissDto {
  structure: string;
  scale: number;
  start_bar: number;
  end_bar: number;
  pivot_indices: number[];
  violation_count: number;
  violations: NearMissViolationDto[];
  legs: NearMissLegDto[];
  /** P14.2: candidates of the same structure + bar range merged into this best one. */
  variant_count?: number;
}

export interface RuleRejectionDiagnosticDto {
  rule_id: string;
  count: number;
  message: string;
}

export interface AnalysisDiagnosticsDto {
  pivot_counts_by_scale: Record<string, number>;
  attempted_groupings: number;
  rejected_by_rule: RuleRejectionDiagnosticDto[];
  /** R-FRC-4 verification-only scales below N (N/2, N/4, min 2). */
  verification_scales?: number[];
}

export interface AnalysisJobDto {
  job_id: string;
  status: "running" | "completed" | "failed";
  phase: string;
  processed_candles: number;
  total_candles: number;
  progress_percent: number;
  result: AnalyzeResponseDto | null;
  error: string | null;
}

/**
 * P22.2 query parameters of `POST /analyze` and `GET /sessions/{session_id}/analysis`.
 * include_candles (default true): false -> the response carries `candles: []`, every other
 * field unchanged.
 */
export interface AnalysisQueryDto {
  include_candles?: boolean;
}

// Live sessions (P20.1, docs/contracts/analysis_api.md):
//   POST   /sessions                      SessionCreateRequestDto -> 201 SessionDto
//   POST   /sessions/{session_id}/candles CandlesAppendRequestDto -> 200 SessionDto
//   GET    /sessions/{session_id}/analysis[?include_candles]     -> 200 AnalyzeResponseDto
//   DELETE /sessions/{session_id}                                -> 204
//   POST   /sessions/{session_id}/close  (no body; sendBeacon)   -> 204 (also unknown id)
// Errors: SessionErrorResponseDto with the HTTP status of SessionErrorCode.

/** A candle sent to a live session; only closed candles are accepted (timestamp = open time). */
export interface LiveCandleDto {
  timestamp: string;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
  /** false (a still-forming candle) is refused with CANDLE_NOT_CLOSED. */
  closed?: boolean;
}

/** Body of `POST /sessions`. */
export interface SessionCreateRequestDto {
  symbol: string;
  /** <count><s|m|h|d|w>, e.g. "5m", "1h" (case-sensitive). */
  interval: string;
  /** R-PIV-5: "auto" (default) selects the base scale N at every analysis. */
  pivot_scale?: number | "auto";
  candles: LiveCandleDto[];
  analysis_mode?: "recent" | "full";
  max_depth?: number;
  top_k?: number;
  /** R-FRC-5 (1.6): lower interval, an exact divisor of `interval`; required with lower_candles. */
  lower_interval?: string | null;
  /** R-FRC-5 (1.6): closed lower-timeframe candles covering the same bars. */
  lower_candles?: LiveCandleDto[] | null;
}

/** Body of `POST /sessions/{session_id}/candles`: newly closed candles, in order. */
export interface CandlesAppendRequestDto {
  candles: LiveCandleDto[];
  /** R-FRC-5 (1.6): newly closed lower candles (session created with lower_interval). */
  lower_candles?: LiveCandleDto[] | null;
}

/** Public state of a live session (response of create and append). */
export interface SessionDto {
  api_schema_version: string;
  session_id: string;
  symbol: string;
  interval: string;
  pivot_scale: number | "auto";
  analysis_mode: "recent" | "full";
  candle_count: number;
  last_timestamp: string;
  /** Last access + TTL: the session is dropped if not used before this time. */
  expires_at: string;
  /**
   * P24.5 (1.5): the next analysis rebuilds the structure (new pivot, N changed or nothing
   * analyzed yet; compared with the last analysis). false: a fast price-only update.
   */
  structure_changed: boolean;
}

/** Session error codes (HTTP status in docs/contracts/analysis_api.md). */
export type SessionErrorCode =
  | "INVALID_INTERVAL"
  | "CANDLE_NOT_CLOSED"
  | "INVALID_CANDLE"
  | "SESSION_CANDLE_LIMIT"
  | "OUT_OF_ORDER"
  | "DUPLICATE_TIMESTAMP"
  | "MISSING_CANDLE"
  | "IRREGULAR_INTERVAL"
  | "SESSION_NOT_FOUND"
  | "SESSION_LIMIT_REACHED"
  | "LOWER_INTERVAL_INVALID"
  | "LOWER_INTERVAL_NOT_DIVISOR"
  | "LOWER_CANDLES_MISALIGNED"
  | "LOWER_CANDLES_INCONSISTENT";

export interface SessionErrorIssueDto {
  code: string;
  /** Index of the offending candle in the request, null when not candle-specific. */
  index: number | null;
  message: string;
}

export interface SessionErrorDetailDto {
  code: SessionErrorCode;
  message: string;
  issues: SessionErrorIssueDto[];
}

/** Error body of the session endpoints. */
export interface SessionErrorResponseDto {
  detail: SessionErrorDetailDto;
}

/** 1.6: response of `GET /health`. */
export interface HealthResponseDto {
  status: string;
  /** ElliottLens package version. */
  version: string;
  api_schema_version: string;
}

/** 1.6: body of `POST /labels/check` (label_format JSON + its candle CSV text). */
export interface LabelCheckRequestDto {
  label_file: Record<string, unknown>;
  candles_csv: string;
  /** Label format v2.1: text of the CSV named by label_file.lower_candles_file (R-FRC-5). */
  lower_candles_csv?: string | null;
  /**
   * 1.10, label format v2.4: timeframe -> text of the CSV label_file.candles_files names, for
   * every timeframe but label_file.interval (that one is always read from candles_csv).
   */
  candles_csvs?: Record<string, string> | null;
  /** 1.11: true = the engine verifies legs without an inner count (default: user is trusted). */
  strict?: boolean;
}

/** 1.6: one check_label finding; leg_index is 0-based (leg "1" = 0). */
export interface LabelCheckIssueDto {
  /** "info" (1.10): nothing to fix, e.g. LBL-PRICE (pivot drawn off its candle's wick). */
  severity: "error" | "warning" | "info";
  code: string;
  message: string;
  count_id: string | null;
  label: string | null;
  leg_index: number | null;
  base_scale: number | null;
}

/**
 * 1.6: response of `POST /labels/check`; ok = no error-severity issue. 1.12: LBL-SHORT-LEG is a
 * warning, and LBL-PIVOT-SCALE (warning) names a pivot on none of the tool's scales.
 */
export interface LabelCheckResponseDto {
  api_schema_version: string;
  ok: boolean;
  /** 1.11: the condition of this check (the request's strict). */
  strict: boolean;
  /** LBL-SHORT-LEG threshold in candles (8); read it from here, do not hard-code it. */
  short_leg_min_candles: number;
  /** 1.11: legs per source, each leg once (all zero when the file does not import). */
  leg_summary: LabelCheckLegSummaryDto;
  issues: LabelCheckIssueDto[];
  /** 1.9: how each leg was judged, per audit (empty when the file does not import). */
  legs: LabelCheckLegDto[];
  /**
   * 1.10: each checked count's timeframe and normalized pivots (empty when the file does not
   * import). A count past the last candle is left out (LBL-BEYOND-LAST warning in issues).
   */
  counts: LabelCheckCountDto[];
}

/** 1.10: one count of the label file and the timeframe it was judged on. */
export interface LabelCheckCountDto {
  count_id: string;
  interval: string;
  pivots: LabelCheckPivotDto[];
}

/** 1.10: a pivot as drawn (time, price) and as the audit reads it (normalized_*). */
export interface LabelCheckPivotDto {
  label: string;
  kind: PivotKind;
  time: string;
  price: number;
  normalized_time: string;
  normalized_price: number;
}

/** 1.11: legs per source; rejected = legs of any source with verified false. */
export interface LabelCheckLegSummaryDto {
  user: number;
  label: number;
  engine: number;
  rejected: number;
}

/**
 * 1.9: one leg of a count in one audit; "label" = judged by its primary inner count, "user"
 * (1.11) = trusted, not checked (verified is true), "engine" = only with strict.
 */
export interface LabelCheckLegDto {
  count_id: string;
  label: string;
  leg_index: number;
  source: "user" | "label" | "engine";
  verified: boolean;
  audit: "auto" | "n_label";
  base_scale: number;
  inner_count_id: string | null;
}
