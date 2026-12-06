import type { CandleDto, InProgressWaveDto, PivotDto, WaveNodeDto } from "./types";

/**
 * Distinct color palette indexed by Elliott Wave nesting degree (0 = primary/root).
 */
export const DEGREE_COLORS: readonly string[] = [
  "#FFD54A", // degree 0: yellow
  "#22D3EE", // degree 1: cyan
  "#86EFAC", // degree 2: green
  "#C4B5FD", // degree 3: violet
  "#F9A8D4", // degree 4: pink
];

export const DEGREE_LINE_WIDTHS: readonly number[] = [3, 2, 2, 1, 1];

/** Base-degree, unverified sub-legs (R-FRC-4, R-DEC-7): thin gray line, no wave labels. */
export const UNVERIFIED_COLOR = "#6B7280";
export const UNVERIFIED_LINE_WIDTH = 1;

export interface LinePoint {
  time: number;
  value: number;
}

export interface DegreePolyline {
  degree: number;
  color: string;
  lineWidth: number;
  points: LinePoint[];
  dashed?: boolean;
  unverified?: boolean;
}

export interface WaveMarkerItem {
  time: number;
  price: number;
  position: "aboveBar" | "belowBar";
  color: string;
  shape: "circle";
  text: string;
  degree: number;
}

export interface InvalidationLine {
  price: number;
  color: string;
  title: string;
}

export function buildInvalidationLine(price: number | null): InvalidationLine | null {
  if (price === null || !Number.isFinite(price)) {
    return null;
  }
  return { price, color: "#f97316", title: "Geçersizleşme" };
}

export function colorForDegree(degree: number): string {
  const safeIdx = Math.max(0, degree) % DEGREE_COLORS.length;
  return DEGREE_COLORS[safeIdx];
}

export function lineWidthForDegree(degree: number): number {
  const idx = Math.min(Math.max(0, degree), DEGREE_LINE_WIDTHS.length - 1);
  return DEGREE_LINE_WIDTHS[idx];
}

export function isoToUnixSeconds(iso: string): number {
  return Math.floor(Date.parse(iso) / 1000);
}

/**
 * Extract degree-grouped polylines and pivot labels from a WaveNode count tree.
 * Child wave boundaries (degree >= 1) carry wave labels ("1".."5", "A".."E", "W".."Z").
 * Unverified (base-degree) children are drawn gray and never labeled (R-FRC-4, R-DEC-7).
 */
/**
 * Pivots used to resolve tree bars: count-level pivots plus fine verification pivots
 * (R-FRC-4). Fine pivots are lookup-only; a count-level pivot on the same bar wins.
 */
export function overlayPivots(
  pivots: readonly PivotDto[],
  verificationPivots: readonly PivotDto[] = [],
): PivotDto[] {
  const countBars = new Set(pivots.map((p) => p.index));
  return [...pivots, ...verificationPivots.filter((p) => !countBars.has(p.index))];
}

/**
 * R-DEC-5 geçici bitiş (P16.3): short note shown with the dashed tail when price after the
 * count end passed the end pivot in the count's direction. Null for a closed count.
 */
export function endProvisionalNote(endProvisional: boolean): string | null {
  return endProvisional
    ? "Son dalga açık (R-DEC-5): bitişten sonra fiyat bitiş pivotunu sayım yönünde aştı. Sayım geçerli; kesikli kuyruk etiketsiz."
    : null;
}

export function buildWaveOverlay(
  root: WaveNodeDto,
  pivots: readonly PivotDto[],
  candles: readonly CandleDto[],
  inProgress: InProgressWaveDto | null = null,
  endProvisional = false,
): { polylines: DegreePolyline[]; markers: WaveMarkerItem[] } {
  const pivotByIndex = new Map<number, PivotDto>();
  for (const pivot of pivots) {
    pivotByIndex.set(pivot.index, pivot);
  }

  const timeForBar = (barIndex: number): number | null => {
    const pivot = pivotByIndex.get(barIndex);
    if (pivot) {
      return isoToUnixSeconds(pivot.timestamp);
    }
    const candle = candles[barIndex];
    return candle ? isoToUnixSeconds(candle.timestamp) : null;
  };

  const priceForBar = (barIndex: number): number | null => {
    const pivot = pivotByIndex.get(barIndex);
    if (pivot) {
      return pivot.price;
    }
    const candle = candles[barIndex];
    return candle ? candle.close : null;
  };

  const polylines: DegreePolyline[] = [];
  const markers: WaveMarkerItem[] = [];

  const visit = (node: WaveNodeDto): void => {
    if (node.children.length > 0) {
      // Connect child wave boundaries at the child degree level (e.g. root's 1..5 at degree 1).
      const lineDegree = node.degree;
      const unverified = node.children.some((child) => !child.verified);
      const lineColor = unverified ? UNVERIFIED_COLOR : colorForDegree(lineDegree);
      const boundaryIndices: number[] = [
        node.children[0].start_pivot_index,
        ...node.children.map((c) => c.end_pivot_index),
      ];

      const points: LinePoint[] = [];
      for (const barIdx of boundaryIndices) {
        const t = timeForBar(barIdx);
        const v = priceForBar(barIdx);
        if (t !== null && v !== null) {
          points.push({ time: t, value: v });
        }
      }
      if (points.length >= 2) {
        polylines.push({
          degree: lineDegree,
          color: lineColor,
          lineWidth: unverified ? UNVERIFIED_LINE_WIDTH : lineWidthForDegree(lineDegree),
          points,
          ...(unverified ? { unverified: true } : {}),
        });
      }

      for (const child of node.children) {
        if (!child.verified) {
          continue;
        }
        const endPivot = pivotByIndex.get(child.end_pivot_index);
        const t = timeForBar(child.end_pivot_index);
        if (t !== null) {
          const isHigh = endPivot ? endPivot.kind === "H" : true;
          // R-DEC-5 geçici bitiş: the count's last label (root degree) is shown with "?".
          const openLast =
            endProvisional && node === root && child === node.children[node.children.length - 1];
          const labelSuffix = child.tentative || openLast ? "?" : "";
          markers.push({
            time: t,
            position: isHigh ? "aboveBar" : "belowBar",
            color: lineColor,
            shape: "circle",
            text: `${lineDegree === 0 ? `(${child.label})` : child.label}${labelSuffix}`,
            price: priceForBar(child.end_pivot_index) ?? 0,
            degree: lineDegree,
          });
        }
        visit(child);
      }
    }
  };

  visit(root);

  // R-DEC-5: the in_progress tail is drawn dashed and never labeled.
  if (inProgress) {
    const startTime = timeForBar(inProgress.start_bar);
    const endTime = timeForBar(inProgress.end_bar);
    if (startTime !== null && endTime !== null) {
      polylines.push({
        degree: 0,
        color: colorForDegree(0),
        lineWidth: lineWidthForDegree(0),
        dashed: true,
        points: [
          { time: startTime, value: inProgress.start_price },
          { time: endTime, value: inProgress.current_price },
        ],
      });
    }
  }
  markers.sort((a, b) => a.time - b.time || a.degree - b.degree);

  return { polylines, markers };
}
