export type PivotKind = "H" | "L";
export type ReviewDecision = "approve" | "reject" | "correct";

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
  children: WaveNodeDto[];
}

export interface ScoreBreakdownDto {
  total: number;
  fibonacci: number;
  alternation: number;
  time_ratio: number;
  /** G-DIA-1 (P16.2): share of the tree's diagonals whose wave 4 enters wave 1. */
  diagonal_overlap?: number;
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
  /** P15.6: shared id of counts with equal pivots and scores (rank of the first member). */
  tie_group?: number | null;
  /** R-DEC-5 geçici bitiş (P16.3): end pivot passed later in the count's direction; last wave open. */
  end_provisional?: boolean;
}

/** R-DEC-5 in_progress tail after the count end: dashed, unlabeled, never verified. */
export interface InProgressWaveDto {
  start_bar: number;
  end_bar: number;
  direction: "up" | "down";
  start_price: number;
  current_price: number;
  rule_id: "R-DEC-5";
}

export interface AnalyzeResponseDto {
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
  candles: CandleDto[];
  diagnostics: AnalysisDiagnosticsDto;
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
