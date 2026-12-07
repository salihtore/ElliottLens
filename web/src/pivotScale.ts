/**
 * P12.7 "Oto N" (R-PIV-5): without a user-given N the API selects the pivot scale itself.
 */

/** ``pivot_scale`` for the analysis request: null = let the API choose (R-PIV-5). */
export function requestPivotScale(auto: boolean, n: number): number | null {
  return auto ? null : n;
}

/** Status-bar text: the user N, or "oto" with the N the API selected once known. */
export function pivotScaleStatus(
  auto: boolean,
  n: number,
  analysis: { pivot_scale: number; pivot_scale_auto?: boolean } | null,
): string {
  if (!auto) {
    return `N ${n}`;
  }
  return analysis?.pivot_scale_auto ? `N oto → ${analysis.pivot_scale}` : "N oto";
}
