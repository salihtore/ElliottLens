import type { RankedCountDto } from "./types";

/** Return the requested ranked count, falling back to the best available count. */
export function selectRankedCount(
  counts: readonly RankedCountDto[],
  selectedRank: number | null,
): RankedCountDto | null {
  if (selectedRank !== null) {
    const selected = counts.find((count) => count.rank === selectedRank);
    if (selected) {
      return selected;
    }
  }
  return counts[0] ?? null;
}
