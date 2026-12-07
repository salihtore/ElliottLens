import type { NearMissDto, NearMissViolationDto } from "./types.ts";

/** Turkish label for a near-miss violation's location (leg label or the whole pattern). */
export function violationLocation(violation: NearMissViolationDto): string {
  if (violation.leg === null) {
    return "tüm yapı";
  }
  return /^\d+$/.test(violation.leg) ? `${violation.leg}. bacak` : `${violation.leg} bacağı`;
}

/** One-line summary of a near miss: structure, bar range, violations, pivots, variants. */
export function nearMissSummary(item: NearMissDto): string {
  const parts = [
    item.structure,
    `bar ${item.start_bar}–${item.end_bar}`,
    `N=${item.scale}`,
    `${item.violation_count} ihlal`,
    `pivotlar ${item.pivot_indices.join("-")}`,
  ];
  if ((item.variant_count ?? 1) > 1) {
    parts.push(`${item.variant_count} varyant`);
  }
  return parts.join(" · ");
}
